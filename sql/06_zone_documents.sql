-- Document-model counterpart to the star schema:
-- one JSON document PER PICKUP ZONE with zone info and nested aggregates
-- (trips per payment type, avg fare per dropoff borough).
-- Zones with zero pickups in the fact data get no document (asserted in build_star.py).
CREATE OR REPLACE TABLE pickup_zone_documents AS
SELECT z.LocationID AS location_id,
       to_json({
          location_id: z.LocationID,
          borough: z.Borough,
          zone: z.Zone,
          service_zone: z.service_zone,
          total_trips: pz.total_trips,
          avg_fare_amount: pz.avg_fare,
          trips_per_payment_type: pay.items,
          avg_fare_per_dropoff_borough: dz.items
       }) AS document
FROM zones z
JOIN (SELECT PULocationID,
             count(*) AS total_trips,
             avg(fare_amount) AS avg_fare
      FROM trips
      GROUP BY PULocationID) pz
  ON pz.PULocationID = z.LocationID
JOIN (SELECT t.PULocationID,
             list({'payment_type': coalesce(p.payment_type_name,
                                            'unknown id ' || t.payment_type),
                   'trips': t.n}
                  ORDER BY t.n DESC) AS items
      FROM (SELECT PULocationID, payment_type, count(*) AS n
            FROM trips GROUP BY ALL) t
      LEFT JOIN payment_type p ON p.payment_type_id = t.payment_type
      GROUP BY t.PULocationID) pay
  ON pay.PULocationID = z.LocationID
JOIN (SELECT t.PULocationID,
             list({'dropoff_borough': t.borough,
                   'avg_fare': t.a,
                   'trips': t.n}
                  ORDER BY t.n DESC) AS items
      FROM (SELECT t2.PULocationID, coalesce(d.Borough, 'unknown') AS borough,
                   avg(t2.fare_amount) AS a, count(*) AS n
            FROM trips t2
            LEFT JOIN zones d ON d.LocationID = t2.DOLocationID
            GROUP BY ALL) t
      GROUP BY t.PULocationID) dz
  ON dz.PULocationID = z.LocationID;
