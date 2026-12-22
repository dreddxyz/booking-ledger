SELECT :day AS day_msk,
       (SELECT COUNT(*) FROM leads WHERE substr(at_msk, 1, 10) = :day) AS unique_leads,
       COUNT(*) AS first_prepayments,
       COALESCE(SUM(nights), 0) AS sold_house_nights
FROM booking_history
WHERE substr(first_at, 1, 10) = :day;
