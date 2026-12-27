-- Search every permitted request. Keep misses for the hybrid rule and the lesson.
WITH scoped AS MATERIALIZED (
    SELECT r.record_id, r.thread_id, r.account_id, a.name AS account_name,
           r.body, r.opportunity_id, o.stage, o.amount_cents,
           sha256(convert_to(r.body, 'UTF8')) AS body_hash
    FROM visible_records AS r
    JOIN accounts AS a USING (account_id)
    LEFT JOIN opportunities AS o ON o.as_of = r.as_of
      AND o.account_id = r.account_id AND o.opportunity_id = r.opportunity_id
    WHERE r.viewer_id = %(viewer)s AND r.as_of = %(day)s AND r.source = 'request'
),
scores AS (
    SELECT s.record_id, s.thread_id, s.account_id, s.account_name,
           s.body, s.opportunity_id, s.stage, s.amount_cents,
           1 - (v.embedding <=> q.embedding) AS similarity
    FROM scoped AS s
    LEFT JOIN request_vectors AS v ON v.account_id = s.account_id
      AND v.body_hash = s.body_hash AND v.model_key = %(model)s
    LEFT JOIN query_vectors AS q ON q.query_hash = %(target)s AND q.model_key = %(model)s
)
SELECT * FROM scores ORDER BY similarity DESC NULLS LAST, record_id
