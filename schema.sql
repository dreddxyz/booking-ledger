-- Независимые источники могут приходить разными пакетами.
-- Сохраняем внешний ключ как значение и связываем записи при чтении.
CREATE TABLE IF NOT EXISTS leads (
    source TEXT NOT NULL,
    account TEXT NOT NULL,
    id TEXT NOT NULL,
    visit_id TEXT,
    at_msk TEXT NOT NULL,
    PRIMARY KEY (source, account, id)
);

CREATE TABLE IF NOT EXISTS visits (
    id TEXT PRIMARY KEY NOT NULL,
    at_msk TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    id TEXT PRIMARY KEY NOT NULL,
    source TEXT NOT NULL,
    account TEXT NOT NULL,
    lead_id TEXT NOT NULL,
    nights INTEGER NOT NULL CHECK (typeof(nights) = 'integer' AND nights > 0),
    at_msk TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    id TEXT PRIMARY KEY NOT NULL,
    booking_id TEXT NOT NULL,
    at_msk TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cancellations (
    booking_id TEXT PRIMARY KEY NOT NULL,
    at_msk TEXT NOT NULL
);

CREATE VIEW IF NOT EXISTS lead_visits AS
SELECT l.*, v.at_msk AS visited_at_msk
FROM leads l LEFT JOIN visits v ON v.id = l.visit_id;
