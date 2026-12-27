-- One monetary contribution per explicitly linked opportunity.
WITH linked AS (
    SELECT DISTINCT f.account_id, f.opportunity_id
    FROM ms_feedback AS f
    JOIN ms_grants AS g ON g.account_id = f.account_id
    WHERE g.viewer = ? AND f.occurred <= ?
      AND f.opportunity_id IS NOT NULL
)
SELECT COUNT(*) AS deals, COALESCE(SUM(o.cents), 0) AS open_cents
FROM linked AS l
JOIN ms_opportunities AS o
  ON o.account_id = l.account_id AND o.id = l.opportunity_id
WHERE o.opened <= ? AND (o.closed IS NULL OR o.closed > ?)
