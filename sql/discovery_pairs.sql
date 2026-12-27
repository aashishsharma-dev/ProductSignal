-- Scoped first. Diagonal entries allow missing vectors to be detected even on a single row.
WITH scope AS MATERIALIZED (
    SELECT r.record_id, v.embedding
    FROM visible_discovery AS r
    LEFT JOIN request_vectors AS v ON v.account_id = r.account_id
        AND v.model_key = %(model)s AND v.body_hash = sha256(convert_to(r.body,'UTF8'))
    WHERE r.as_of = %(day)s AND r.viewer_id = %(viewer)s AND r.extra <= %(expanded)s
)
SELECT a.record_id AS lhs, b.record_id AS rhs, 1 - (a.embedding <=> b.embedding) AS score, false AS preset
FROM scope a JOIN scope b ON a.record_id <= b.record_id
UNION ALL
SELECT a.record_id, t.topic, 1 - (a.embedding <=> q.embedding), true
FROM scope a CROSS JOIN unnest(%(topics)s::text[], %(hashes)s::bytea[]) AS t(topic, hash)
LEFT JOIN query_vectors q ON q.model_key=%(model)s AND q.query_hash=t.hash
