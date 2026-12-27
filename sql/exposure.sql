-- The caller supplies the viewer, the Friday and a list of candidate record IDs.
WITH selected AS (
    SELECT as_of, record_id, account_id, opportunity_id
    FROM visible_records
    WHERE viewer_id = ? AND as_of = ? AND record_id IN (/*ids*/)
),
deals AS (
    SELECT DISTINCT as_of, account_id, opportunity_id
    FROM selected
    WHERE opportunity_id IS NOT NULL
),
amounts AS (
    SELECT o.stage, o.amount_cents
    FROM deals AS d
    JOIN opportunities AS o
      ON o.as_of = d.as_of
     AND o.account_id = d.account_id
     AND o.opportunity_id = d.opportunity_id
)
SELECT (SELECT COUNT(*) FROM selected) AS mentions,
       (SELECT COUNT(DISTINCT account_id) FROM selected) AS accounts,
       COUNT(*) AS opportunities,
       COALESCE(SUM(CASE WHEN stage = 'open' THEN amount_cents ELSE 0 END), 0) AS open_cents,
       COALESCE(SUM(CASE WHEN stage = 'closed_lost' THEN amount_cents ELSE 0 END), 0) AS lost_cents
FROM amounts;
