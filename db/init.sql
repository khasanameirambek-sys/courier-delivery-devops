-- Курьерлік жеткізу қызметі: PostgreSQL сызбасы
-- Контейнер алғаш іске қосылғанда /docker-entrypoint-initdb.d/ арқылы орындалады

CREATE TABLE IF NOT EXISTS couriers (
    id          SERIAL PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    phone       VARCHAR(16)  NOT NULL UNIQUE,
    transport   VARCHAR(10)  NOT NULL DEFAULT 'bike'
                CHECK (transport IN ('foot', 'bike', 'car')),
    is_active   INTEGER      NOT NULL DEFAULT 1,
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    id               SERIAL PRIMARY KEY,
    customer_name    VARCHAR(120)     NOT NULL,
    customer_phone   VARCHAR(16)      NOT NULL,
    pickup_address   VARCHAR(255)     NOT NULL,
    delivery_address VARCHAR(255)     NOT NULL,
    weight_kg        DOUBLE PRECISION NOT NULL DEFAULT 1 CHECK (weight_kg > 0 AND weight_kg <= 50),
    status           VARCHAR(16)      NOT NULL DEFAULT 'created'
                     CHECK (status IN ('created','assigned','picked_up','in_transit',
                                       'delivered','failed','cancelled')),
    courier_id       INTEGER REFERENCES couriers(id),
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS status_history (
    id          SERIAL PRIMARY KEY,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    old_status  VARCHAR(16),
    new_status  VARCHAR(16) NOT NULL,
    comment     TEXT,
    changed_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_orders_status  ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_courier ON orders(courier_id);
CREATE INDEX IF NOT EXISTS idx_history_order  ON status_history(order_id);

-- Демо-деректер (жалған)
INSERT INTO couriers (full_name, phone, transport) VALUES
    ('Ерлан Сапаров',  '+77011234567', 'bike'),
    ('Дана Әбенова',   '+77017654321', 'car'),
    ('Нұрлан Қасымов', '+77015550011', 'foot')
ON CONFLICT (phone) DO NOTHING;
