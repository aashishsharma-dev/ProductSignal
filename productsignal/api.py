"""Local read API. The launcher binds an identity and database for the server."""
import argparse
from contextlib import closing, contextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import discovery, extraction_report, feedback, feedback_groups, qwen, second_pass, vectors
from . import quality, scaled, enterprise, assistant, briefing, briefing_ai, dashboard, knowledge, knowledge_ai, scorecard, review_queue as reviews
from .embeddings import FOLDER
from .fixtures import read
from .reasoning import Answer, PROMPT
from .excel import excel_signal
from .hybrid import hybrid, preview
from .fixtures import ROOT, SAMPLE_DAY, load_samples, offline
from .semantic import DEFAULT_CUT, ModelUnavailable, compare


class SnapshotQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: date | None = None

    @field_validator("as_of", mode="before")
    @classmethod
    def iso_day(cls, value):
        if value is not None and date.fromisoformat(value).isoformat() != value:
            raise ValueError("Use YYYY-MM-DD")
        return value


class ExtractionInput(SnapshotQuery):
    source: str = Field(pattern=r"^[a-z_]{1,30}$")
    native_id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,100}$")


class ReviewQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: Literal["2027-01-26", "2027-02-02", "2027-02-09"] = reviews.WEEKS[0]


class BriefingQuery(ReviewQuery):
    as_of: Literal["2027-01-26", "2027-02-02", "2027-02-09"] = reviews.WEEKS[-1]


class AssistantInput(BriefingQuery):
    question: str = Field(min_length=2, max_length=280)
    focus: Literal["export", "import", "mixed", "search", "retention"] | None = None
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    live: bool = Field(default=False, strict=True)

    @field_validator("question")
    @classmethod
    def question_text(cls, value):
        text = " ".join(value.split())
        if len(text) < 2 or not text.isprintable():
            raise ValueError("Ask one short question")
        return text


class KnowledgeQuery(BriefingQuery):
    topic: Literal["retention","export","search","schedule","security"] = "retention"


class KnowledgeInput(KnowledgeQuery):
    query: str | None = Field(default=None, min_length=3, max_length=240)
    live: bool = Field(default=False, strict=True)

    @field_validator("query")
    @classmethod
    def plain_question(cls, value):
        if value is not None and (len(value.strip()) < 3 or not value.isprintable()):
            raise ValueError("Ask one short, printable question.")
        return value.strip() if value else None


class ComparisonQuery(SnapshotQuery):
    threshold: float = Field(default=DEFAULT_CUT, ge=0, le=1, allow_inf_nan=False)


class Metrics(BaseModel):
    mentions: int
    accounts: int
    opportunities: int
    open_cents: int
    lost_cents: int


class FeedbackVersion(BaseModel):
    updated_at: str
    body: str
    raw: dict


class FeedbackItem(BaseModel):
    source: str
    native_id: str
    account_id: str
    account_name: str
    occurred_at: str
    updated_at: str
    body: str
    opportunity_id: str | None
    stage: str | None
    amount_cents: int | None
    voice: str
    filename: str
    body_field: str
    account_field: str
    history: list[FeedbackVersion]


class FeedbackGroup(BaseModel):
    indices: list[int]
    accounts: int


class FeedbackReport(BaseModel):
    as_of: date
    storage: str
    records: int
    versions: int
    accounts: int
    channels: int
    opportunities: int
    open_cents: int
    items: list[FeedbackItem]
    groups: list[FeedbackGroup] | None


class DiscoveryQuery(SnapshotQuery):
    expanded: bool = True
    floor: float = Field(default=discovery.FLOOR, ge=0.20, le=1, allow_inf_nan=False)
    minimum: int = Field(default=discovery.MIN_ACCOUNTS, ge=2, le=5)


class ExportCheck(BaseModel):
    decision: Literal["include", "review", "exclude"]
    reason: str


class DiscoveryRow(BaseModel):
    record_id: str
    account_id: str
    account_name: str
    opportunity_id: str | None
    amount_cents: int | None
    stage: str | None
    body: str
    extra: bool
    presets: list[str]
    export_check: ExportCheck | None


class PairScore(BaseModel):
    left: str
    right: str
    score: float


class Group(BaseModel):
    representative: str
    excerpt: str
    metrics: Metrics
    presets: list[str]
    evidence: list[DiscoveryRow]
    weakest: float
    links: list[PairScore]


class DiscoveryReport(BaseModel):
    as_of: date
    expanded: bool
    floor: float
    minimum: int
    source: Literal["pgvector", "replay"]
    requests: int
    comparisons: int
    signals: list[Group]
    below_minimum: list[Group]
    singletons: list[DiscoveryRow]
    preset_matches: dict[str, list[str]]
    preset_cut: float


class VectorQuery(ComparisonQuery):
    topic: Literal["excel", "security", "greeting"] = "excel"
    compare: bool = False


class VectorSelection(BaseModel):
    ids: list[str]
    metrics: Metrics
    elapsed_ms: float
    encoded: int


class RankedRequest(BaseModel):
    account_id: str
    account_name: str
    record_id: str
    thread_id: str
    body: str
    opportunity_id: str | None
    stage: str | None
    amount_cents: int | None
    score: float
    python_score: float | None


class VectorReport(BaseModel):
    as_of: date
    topic: str
    target: str
    threshold: float
    dimensions: int
    model: str
    pgvector: VectorSelection
    python: VectorSelection | None
    comparison: Literal["off", "measured", "unavailable"]
    requests: list[RankedRequest]


class Prediction(BaseModel):
    text: str
    phrase: str | None
    rule: bool
    score: float
    semantic: bool


class ScoredRequest(Prediction):
    record_id: str
    account_id: str
    account_name: str
    thread_id: str
    opportunity_id: str | None
    stage: str | None
    amount_cents: int | None


class Comparison(BaseModel):
    as_of: date
    target: str
    model: str
    dimensions: int
    threshold: float
    source: Literal["local", "replay", "pgvector"]
    elapsed_ms: dict[str, float | None]
    requests: list[ScoredRequest]
    metrics: dict[str, Metrics]
    practice: list[Prediction]
    benchmark: dict


class Intent(Prediction):
    candidate: bool
    decision: Literal["include", "review", "exclude", "skip"]
    reason: str
    cues: list[str]


class HybridRequest(ScoredRequest, Intent):
    pass


class HybridReport(BaseModel):
    as_of: date
    threshold: float
    source: Literal["local", "replay", "pgvector"]
    requests: list[HybridRequest]
    metrics: dict[str, Metrics]
    practice: list[Intent]
    benchmark: dict


class Trial(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=400)


class TrialResult(BaseModel):
    threshold: float
    source: Literal["local"]
    result: Intent


Disposition = Literal["include", "exclude", "review", "skip"]


class Assessment(BaseModel):
    before: Disposition
    after: Disposition
    cautious: Disposition
    reason: str
    cautious_reason: str
    attempted: bool
    answer: Answer | None
    tokens: int | None
    elapsed_ms: float


class ReasonedTrial(BaseModel):
    baseline: Intent
    result: Assessment


class ReasonedRequest(HybridRequest):
    result: Assessment


class ReasonedSnapshot(BaseModel):
    as_of: date
    source: Literal["local", "replay", "pgvector"]
    requests: list[ReasonedRequest]
    before: Metrics
    after: Metrics


class Evidence(BaseModel):
    record_id: str
    account_id: str
    account_name: str
    excerpt: str
    matched_phrase: str
    opportunity_id: str | None


class Deal(BaseModel):
    opportunity_id: str
    account_id: str
    stage: Literal["open", "closed_lost", "closed_won"]
    amount_cents: int


class Snapshot(BaseModel):
    as_of: date
    metrics: Metrics
    evidence: list[Evidence]
    deals: list[Deal]


class Guidance(BaseModel):
    document_id: str
    title: str
    body: str


class Recommendation(BaseModel):
    category: Literal["product_gap", "insufficient_evidence"]
    action: Literal["open_discovery", "monitor", "verify_capability", "no_action"]
    evidence_ids: list[str]
    discovery_accounts: int


class ExcelSignal(BaseModel):
    signal: Literal["excel_export"]
    currency: Literal["USD"]
    current: Snapshot
    previous: Snapshot | None
    change: Metrics | None
    guidance: Guidance | None
    recommendation: Recommendation


def fixture_db():
    return closing(offline())


@contextmanager
def postgres_db(socket):
    """Read both weeks and their grants from a consistent database snapshot."""
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(host=socket, dbname="postgres", user="productsignal",
                         row_factory=dict_row) as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        yield db


def create_app(viewer="pm-1", database=fixture_db, review_database=None):
    api = FastAPI(title="ProductSignal", version="1.0.0", redoc_url=None,
                  description="Local Meridian Systems demo. The server selects the simulated viewer.")
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @api.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home():
        return dashboard_page() if viewer == "pm-1" else lesson()

    @api.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
    def dashboard_page():
        return dashboard.page()

    @api.get("/enterprise/discovery", response_class=HTMLResponse, include_in_schema=False)
    def scale_page():
        return dashboard.page(scaled=True)

    @api.get("/enterprise", response_class=HTMLResponse, include_in_schema=False)
    def enterprise_page():
        return dashboard.page(enterprise=True)

    @api.get("/assistant", response_class=HTMLResponse, include_in_schema=False)
    def assistant_page():
        return dashboard.page(assistant=True)

    @api.get("/evaluation/quality", response_class=HTMLResponse, include_in_schema=False)
    def quality_page():
        return dashboard.page(quality=True)

    @api.get("/evaluation", response_class=HTMLResponse, include_in_schema=False)
    def evaluation_page():
        return dashboard.page(evaluation=True)

    @api.get("/weekly", response_class=HTMLResponse, include_in_schema=False)
    def lesson():
        return (ROOT / "productsignal" / "lesson.html").read_text(encoding="utf-8")

    @api.get("/api/signals/excel-export", response_model=ExcelSignal,
             responses={404: {"description": "Snapshot unavailable"}})
    def excel_export(filters: Annotated[SnapshotQuery, Query()], response: Response):
        """Return authorized workbook requests and associated USD cents.

        Omit as_of for the latest snapshot or supply YYYY-MM-DD.
        Change compares the same scope seven days earlier. Null means no baseline.
        Pipeline is an association and does not measure revenue lost.
        """
        day = filters.as_of.isoformat() if filters.as_of else None
        with database() as db:
            result = excel_signal(db, viewer, day)
        if result is None:
            raise HTTPException(404, "Snapshot unavailable")
        response.headers["Cache-Control"] = "no-store"
        return result

    @api.get("/review", response_class=HTMLResponse, include_in_schema=False)
    def review_lesson():
        return (ROOT / "productsignal" / "review.html").read_text(encoding="utf-8")

    @contextmanager
    def pm_session(response, write=False):
        response.headers["Cache-Control"] = "no-store"
        if viewer != "pm-1":
            raise HTTPException(403, "PM review only")
        if review_database is None and database is not fixture_db:
            raise HTTPException(503, "Review storage is not configured")
        connect = review_database or (lambda write: reviews.local_queue(
            ROOT / ".runtime/reviews.sqlite3", write))
        try:
            with connect(write) as pair:
                yield pair
        except reviews.Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.get("/api/dashboard")
    def dashboard_view(filters: Annotated[BriefingQuery, Query()], response: Response):
        """PM overview, visible customer excerpts and dated product guidance in one read."""
        with pm_session(response) as pair:
            return dashboard.build(*pair, viewer, filters.as_of)

    @api.get("/api/enterprise")
    def enterprise_view(filters: Annotated[SnapshotQuery, Query()], response: Response):
        """Read the authorized Meridian source history through a reporting Friday."""
        day = filters.as_of.isoformat() if filters.as_of else enterprise.WEEKS[-1]
        if day not in enterprise.WEEKS:
            raise HTTPException(422, "Select an enterprise reporting Friday")
        with pm_session(response) as (source, _):
            try:
                return enterprise.permitted(source,viewer,day)
            except PermissionError as exc:
                raise HTTPException(403, "Enterprise dataset unavailable for this viewer") from exc

    @api.get("/api/enterprise/discovery")
    def scale_view(filters: Annotated[SnapshotQuery, Query()], response: Response):
        """Recluster only this PM's dated sources using recorded MiniLM similarities."""
        data = enterprise_view(filters,response)
        try:
            return dict(data, analysis=scaled.discover(data))
        except vectors.Incomplete as exc:
            raise HTTPException(503, "Discovery needs a compatible local model run") from exc

    @api.post("/api/enterprise/discovery/live")
    def scale_live(request: Request, filters: SnapshotQuery, response: Response):
        """Local CPU only. Recheck the current role and input after inference."""
        origin = request.headers.get("origin")
        if (request.query_params or request.headers.get("x-productsignal-discovery")!="1"
                or request.headers.get("sec-fetch-site")=="cross-site"
                or (origin and origin!=str(request.base_url).rstrip("/"))):
            raise HTTPException(403, "Use the local discovery page")
        data = enterprise_view(filters,response)
        try:
            analysis = scaled.live(data)
        except (ImportError, OSError, ValueError, RuntimeError, vectors.Incomplete) as exc:
            raise HTTPException(503, "Local MiniLM unavailable for this run") from exc
        if enterprise_view(filters,response)!=data:
            raise HTTPException(409, "The source records changed during discovery")
        return dict(data,analysis=analysis)

    @api.get("/api/assistant")
    def assistant_start(filters: Annotated[BriefingQuery, Query()], response: Response):
        """Dated suggestions and an example based on the current PM view."""
        return assistant.menu(dashboard_view(filters, response))

    @api.post("/api/assistant")
    def assistant_turn(request: Request, filters: AssistantInput, response: Response):
        """Rebuild the authorized facts each turn. Never trust chat text as evidence."""
        origin = request.headers.get("origin")
        if (request.query_params or request.headers.get("x-productsignal-assistant") != "1"
                or request.headers.get("sec-fetch-site") == "cross-site"
                or (origin and origin != str(request.base_url).rstrip("/"))):
            raise HTTPException(403, "Use the local assistant page")

        def snapshot():
            board = dashboard_view(BriefingQuery(as_of=filters.as_of), response)
            if reviews.signature(board) != filters.version:
                raise HTTPException(409, "The review changed. Start a fresh conversation.")
            return board

        board = snapshot()
        # No transaction remains open during encoding or generation.
        with second_pass.on_demand() as complete:
            turn = assistant.answer(board, filters.question, filters.focus,
                                    complete=complete if filters.live else None)
        snapshot()
        return turn

    @api.get("/api/evaluation/quality")
    def discovery_quality(request: Request, response: Response):
        """A fixed benchmark. Refuse viewer drift or any change in the enterprise input."""
        if request.query_params:
            raise HTTPException(422, "This comparison accepts no query parameters")
        snapshot = enterprise_view(SnapshotQuery(),response)
        try:
            return quality.load(snapshot)
        except PermissionError as exc:
            raise HTTPException(403, "This snapshot differs from the evaluated PM view") from exc
        except (ValueError,KeyError,OSError,TypeError) as exc:
            raise HTTPException(503, "Check the discovery evaluation archive") from exc

    @api.get("/api/evaluation")
    def evaluation_report(request: Request, response: Response):
        """Read the graded synthetic comparison. No model calls or evaluation writes."""
        if request.query_params:
            raise HTTPException(422, "This fixed report accepts no parameters")
        with pm_session(response) as (source, _):
            try:
                return scorecard.permitted(source, viewer)
            except PermissionError as exc:
                raise HTTPException(403, "Evaluation unavailable for this account scope") from exc
            except (KeyError, TypeError, ValueError, OSError) as exc:
                raise HTTPException(503, "Rebuild the evaluation report") from exc

    def review_result(week, response, command=None):
        with pm_session(response, command is not None) as pair:
            return reviews.queue(*pair, viewer, week, command)

    @api.get("/knowledge", response_class=HTMLResponse, include_in_schema=False)
    def knowledge_page():
        return (ROOT / "productsignal" / "knowledge.html").read_text(encoding="utf-8")

    def knowledge_answer(filters, response):
        topic, day = filters.topic, filters.as_of
        question = filters.query or knowledge.QUESTIONS[topic]
        def gather():
            with pm_session(response) as (source,store):
                packet = knowledge.retrieve(source,day,question)
                packet["context"] = (knowledge.signal_context(source,store,viewer,day,topic)
                                     if question == knowledge.QUESTIONS[topic] else None)
                packet["topic"] = topic
                return packet
        start = gather()
        if not filters.live or not start["source"]:
            return knowledge_ai.compose(start)
        with second_pass.on_demand() as generate:
            result = knowledge_ai.compose(start,complete=generate)
        if gather() != start:
            raise HTTPException(409,"The evidence changed. Ask again.")
        return result

    @api.get("/api/knowledge")
    def product_guidance(filters: Annotated[KnowledgeQuery, Query()], response: Response):
        """Dated product guidance for a curated example. No live text generation."""
        return knowledge_answer(KnowledgeInput(**filters.model_dump()),response)

    @api.post("/api/knowledge")
    def ask_knowledge(request: Request, filters: KnowledgeInput, response: Response):
        """Search customer-safe documentation locally and optionally run Qwen."""
        origin = request.headers.get("origin")
        if (request.headers.get("x-productsignal-knowledge") != "1" or
                request.headers.get("sec-fetch-site") == "cross-site" or
                (origin and origin != str(request.base_url).rstrip("/"))):
            raise HTTPException(403, "Use the local knowledge page")
        return knowledge_answer(filters,response)

    @api.get("/briefing", response_class=HTMLResponse, include_in_schema=False)
    def executive_page():
        return (ROOT / "productsignal" / "briefing.html").read_text(encoding="utf-8")

    def brief_facts(day, response):
        with pm_session(response) as pair:
            return briefing.facts(*pair, viewer, day)

    @api.get("/api/briefing")
    def executive_brief(filters: Annotated[BriefingQuery, Query()], response: Response):
        """Executive briefing with recorded, exact-input drafts where available."""
        return briefing_ai.compose(brief_facts(filters.as_of, response))

    @api.post("/api/briefing/generate")
    def generate_brief(request: Request, filters: BriefingQuery, response: Response):
        """Generate locally from server-selected evidence. No saves or external calls."""
        origin = request.headers.get("origin")
        if (request.headers.get("x-productsignal-briefing") != "1" or
                request.headers.get("sec-fetch-site") == "cross-site" or
                (origin and origin != str(request.base_url).rstrip("/"))):
            raise HTTPException(403, "Use the local briefing page")
        start = brief_facts(filters.as_of, response)
        # Release the read transaction before starting the local model.
        with second_pass.on_demand() as generate:
            result = briefing_ai.compose(start, complete=generate)
        if start != brief_facts(filters.as_of, response):
            raise HTTPException(409, "The review changed. Refresh the briefing.")
        return result

    @api.get("/api/review")
    def review_inbox(filters: Annotated[ReviewQuery, Query()], response: Response):
        """View the dated PM queue, including completed decisions and review history."""
        return review_result(filters.as_of, response)

    @api.post("/api/review")
    def review_save(request: Request, command: reviews.Command, response: Response):
        """Append a local decision with a unique request ID and the expected signal version."""
        origin = request.headers.get("origin")
        if (request.headers.get("x-productsignal-review") != "1" or
                request.headers.get("sec-fetch-site") == "cross-site" or
                (origin and origin != str(request.base_url).rstrip("/"))):
            raise HTTPException(403, "Use the local review page")
        return review_result(command.as_of, response, command)

    @api.get("/extraction", response_class=HTMLResponse, include_in_schema=False)
    def extraction_lesson():
        return (ROOT / "productsignal" / "extraction.html").read_text(encoding="utf-8")

    @api.get("/api/extraction", response_model=extraction_report.Report)
    def excerpts(filters: Annotated[SnapshotQuery, Query()], response: Response):
        """Classify exact, visible source spans using recorded local model responses."""
        response.headers["Cache-Control"] = "no-store"
        connection = closing(feedback.fixture()) if database is fixture_db else database()
        with connection as db:
            return extraction_report.report(db, viewer, filters.as_of or extraction_report.TUESDAY)

    @api.post("/api/extraction/live", response_model=extraction_report.Source)
    def extract_one(request: ExtractionInput, response: Response):
        """Run local Qwen for one permitted revision. Never persist the interpretation."""
        response.headers["Cache-Control"] = "no-store"
        connection = closing(feedback.fixture()) if database is fixture_db else database()
        with connection as db:
            result = extraction_report.live_one(
                db, viewer, request.as_of or extraction_report.TUESDAY, request.source, request.native_id)
        if result is None:
            raise HTTPException(404, "Record unavailable")
        return result

    @api.get("/feedback", response_class=HTMLResponse, include_in_schema=False)
    def feedback_lesson():
        return (ROOT / "productsignal" / "feedback.html").read_text(encoding="utf-8")

    @api.get("/api/feedback", response_model=FeedbackReport)
    def feedback_inbox(filters: Annotated[SnapshotQuery, Query()], response: Response):
        """Latest authorized feedback by end of UTC day. Optional groups use recorded scores."""
        connection = closing(feedback.fixture()) if database is fixture_db else database()
        with connection as db:
            report = feedback.inbox(db, viewer, filters.as_of or feedback.FRIDAY)
        report["groups"] = feedback_groups.preview(report["items"])
        response.headers["Cache-Control"] = "no-store"
        return report

    @api.get("/discovery", response_class=HTMLResponse, include_in_schema=False)
    def discovery_lesson():
        return (ROOT / "productsignal" / "discovery.html").read_text(encoding="utf-8")

    @api.get("/api/discovery", response_model=DiscoveryReport)
    def discover_signals(filters: Annotated[DiscoveryQuery, Query()], response: Response):
        """Group visible requests by pairwise similarity. Extra examples exist on January 15 only."""
        day = filters.as_of.isoformat() if filters.as_of else SAMPLE_DAY
        try:
            connection = closing(offline(expanded=filters.expanded)) if database is fixture_db else database()
            with connection as db:
                result = discovery.discover(db, viewer, day=day, expanded=filters.expanded,
                                            floor=filters.floor, minimum=filters.minimum)
        except vectors.Incomplete as error:
            raise HTTPException(503, str(error)) from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        if result is None:
            raise HTTPException(404, "Snapshot unavailable")
        response.headers["Cache-Control"] = "no-store"
        return result

    @api.get("/compare", response_class=HTMLResponse, include_in_schema=False)
    def comparison_lesson():
        return (ROOT / "productsignal" / "compare.html").read_text(encoding="utf-8")

    @api.get("/api/signals/excel-export/compare", response_model=Comparison)
    def compare_methods(filters: Annotated[ComparisonQuery, Query()], response: Response):
        """Compare candidates on the same permitted records. No recommendation changes.

        The optional threshold affects only this request. Benchmark scores always
        describe the frozen experiment at its development-selected threshold.
        """
        day = filters.as_of.isoformat() if filters.as_of else None
        try:
            with database() as db:
                result = compare(db, viewer, day, filters.threshold, prefer_store=False)
        except ModelUnavailable:
            raise HTTPException(503, "No verified local model or matching replay. Rules remain available.")
        if result is None:
            raise HTTPException(404, "Snapshot unavailable")
        response.headers["Cache-Control"] = "no-store"
        return result

    @api.get("/hybrid", response_class=HTMLResponse, include_in_schema=False)
    def hybrid_lesson():
        return (ROOT / "productsignal" / "hybrid.html").read_text(encoding="utf-8")

    @api.get("/api/signals/excel-export/hybrid", response_model=HybridReport)
    def hybrid_report(filters: Annotated[ComparisonQuery, Query()], response: Response):
        """Combine rule and embedding hits. Only included requests count in validated exposure."""
        day = filters.as_of.isoformat() if filters.as_of else None
        try:
            with database() as db:
                result = hybrid(db, viewer, day, filters.threshold)
        except ModelUnavailable:
            raise HTTPException(503, "No verified local model or matching replay.")
        if result is None:
            raise HTTPException(404, "Snapshot unavailable")
        response.headers["Cache-Control"] = "no-store"
        return result

    @api.post("/api/signals/excel-export/preview", response_model=TrialResult)
    def try_sentence(trial: Trial, response: Response):
        """Score one synthetic sentence in memory at the default cutoff. No database access."""
        response.headers["Cache-Control"] = "no-store"
        try:
            return preview(trial.text)
        except ModelUnavailable:
            raise HTTPException(503, "Custom text requires the local model. Try a preset instead.")

    @api.get("/reasoning", response_class=HTMLResponse, include_in_schema=False)
    def reasoning_lesson():
        return (ROOT / "productsignal" / "reasoning.html").read_text(encoding="utf-8")

    @api.get("/api/evaluations/reasoning")
    def reasoning_report():
        """Saved synthetic experiment. No customer records or live inference."""
        report = read(ROOT / "productsignal" / "reasoning_report.json")
        return dict(report, prompt=PROMPT, installed=qwen.installed() and (FOLDER / "model.onnx").is_file())

    @api.post("/api/signals/excel-export/reasoning/preview", response_model=ReasonedTrial)
    def reason_preview(request: Trial, response: Response):
        """Try one fictional input. Only Lesson 5 review decisions can use Qwen."""
        response.headers["Cache-Control"] = "no-store"
        try:
            return second_pass.trial(request.text)
        except ModelUnavailable:
            raise HTTPException(503, "Live MiniLM required. Recorded examples remain available.")

    @api.post("/api/signals/excel-export/reasoning", response_model=ReasonedSnapshot)
    def reason_snapshot(filters: Annotated[SnapshotQuery, Query()], response: Response):
        """Run the cautious experiment on a scoped snapshot without saving decisions."""
        response.headers["Cache-Control"] = "no-store"
        day = filters.as_of.isoformat() if filters.as_of else None
        try:
            with database() as db:
                result = second_pass.snapshot(db, viewer, day)
        except ModelUnavailable:
            raise HTTPException(503, "Missing verified encoder or replay.")
        if result is None:
            raise HTTPException(404, "Snapshot unavailable")
        return result

    @api.get("/vectors", response_class=HTMLResponse, include_in_schema=False)
    def vector_lesson():
        return (ROOT / "productsignal" / "vectors.html").read_text(encoding="utf-8")

    @api.get("/api/vectors/search", response_model=VectorReport)
    def vector_search(filters: Annotated[VectorQuery, Query()], response: Response):
        """Exact pgvector ranking of permitted requests. Optional live Python comparison.

        Scores use six decimals. The threshold selects the candidate IDs for exposure.
        Both included and below-cutoff rows are returned for inspection.
        """
        response.headers["Cache-Control"] = "no-store"
        day = filters.as_of.isoformat() if filters.as_of else None
        try:
            with database() as db:
                result = vectors.search(db, viewer, day, filters.topic, filters.threshold, filters.compare)
        except vectors.Incomplete as error:
            raise HTTPException(503, str(error))
        if result is None:
            raise HTTPException(404, "Snapshot unavailable")
        return result

    return api


app = create_app()  # Importable offline app for uvicorn and HTTP tests.


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", nargs="?", help=argparse.SUPPRESS)
    parser.add_argument("--viewer", choices=["pm-1", "seller-1", "seller-2"], default="pm-1")
    parser.add_argument("--port", type=int, default=8012)
    args = parser.parse_args()
    database = fixture_db
    review_database = None
    if args.socket:
        from .ingest import connect_local, sync
        with connect_local(args.socket) as db:
            sync(db)
            feedback.ingest(db)
            feedback.followup(db)
            feedback.followup(db, ROOT / "data/review/weeks.json")
            with db.transaction():
                load_samples(db)
            try:
                print("Vector refresh", vectors.prepare(db, args.viewer, expanded=True), flush=True)
                print("Knowledge passages",knowledge.prepare(db),flush=True)
            except (ImportError, OSError, RuntimeError, ValueError) as error:
                print("Vector refresh unavailable.", type(error).__name__,
                      "Existing lessons can use replay.", flush=True)
        database = lambda: postgres_db(args.socket)
        review_database = lambda write: reviews.postgres_queue(args.socket, write)
    print("ProductSignal", args.viewer, "PostgreSQL" if args.socket else "SQLite fixture", flush=True)
    uvicorn.run(create_app(args.viewer, database, review_database), host="127.0.0.1", port=args.port,
                proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
