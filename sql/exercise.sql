-- Practice on synthetic rows. The CLI binds viewer and Friday in that order.
-- Goal: one row per account with at least three sales notes.
-- Include the note count and the count of distinct opportunities.
-- Replace this preview. Keep both permission and date predicates.
SELECT account_id, record_id, source, opportunity_id
FROM visible_records
WHERE viewer_id = ? AND as_of = ?
ORDER BY account_id, record_id;
