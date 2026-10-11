SELECT
    PULocationID,
    COUNT(*) AS trips,
    ROUND(AVG(fare_amount), 6) AS avg_fare
FROM block3_benchmark_trips
GROUP BY PULocationID
ORDER BY PULocationID;