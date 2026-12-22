-- Берём первое поступление за всю историю до фильтра по дате.
WITH first_payment AS (
    SELECT booking_id, MIN(at_msk) AS paid_at
    FROM payments
    GROUP BY booking_id
),
sales AS (
    SELECT b.id, b.nights
    FROM bookings b
    JOIN first_payment p ON p.booking_id = b.id
    LEFT JOIN cancellations c ON c.booking_id = b.id
    WHERE substr(p.paid_at, 1, 10) = :day
      AND (c.at_msk IS NULL OR c.at_msk > p.paid_at)
)
SELECT :day AS day_msk,
       (SELECT COUNT(*) FROM leads WHERE substr(at_msk, 1, 10) = :day) AS unique_leads,
       COUNT(*) AS first_prepayments,
       COALESCE(SUM(nights), 0) AS sold_house_nights
FROM sales;
