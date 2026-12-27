"""Keep the short Pages tour grounded in the same synthetic evidence as the dashboard."""
from html.parser import HTMLParser
import json
from productsignal.fixtures import ROOT


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.ids = set()
        self.sources = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("a", "link"):
            self.links.append(attrs["href"])
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if "data-record" in attrs:
            self.sources.append(attrs["data-record"])


def test_tour_excerpts_and_document_match_the_review():
    home = ROOT / "docs/index.html"
    tour = home.read_text()
    dashboard = (ROOT / "docs/dashboard/index.html").read_text()
    data, _ = json.JSONDecoder().raw_decode(dashboard.split("const saved = ", 1)[1])
    review = data["2027-02-09"]
    signal = next(s for s in review["signals"] if s["id"] == "workbooks")
    assert signal["accounts"] == len(set(r["account_id"] for r in signal["evidence"])) == 3
    assert sorted(Page(home).sources) == sorted(r["native_id"] for r in signal["evidence"])
    for record in signal["evidence"]:
        assert record["quote"] in tour and record["account_name"] in tour
    statement = signal["guidance"]["passage"]["text"].split(" Changing")[0]
    assert statement in tour and signal["guidance"]["source"].split()[0] in tour


def test_public_routes_are_relative_and_available():
    for path in (ROOT / "docs/index.html", ROOT / "docs/dashboard/index.html"):
        page = Page(path)
        for href in page.links:
            if href.startswith("https://github.com/"):
                continue
            assert not href.startswith(("/", "http:", "https:", "file:"))
            if href.startswith("#"):
                assert href[1:] in page.ids or href in {"#enterprise", "#assistant", "#evaluation"}
            else:
                assert (path.parent / href.split("#")[0]).is_file()
        assert "127.0.0.1" not in path.read_text()
