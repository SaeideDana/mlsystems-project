SELECT
    COALESCE(
        p.payment_type_name,
        'unknown id ' || CAST(t.payment_type AS VARCHAR)
    ) AS payment_type,
    COUNT(*) AS trips
FROM trips t
LEFT JOIN payment_type p
    ON p.payment_type_id = t.payment_type
GROUP BY 1
ORDER BY trips DESC;