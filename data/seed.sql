-- The fictional customers of Banque Atlas Finance. All names and numbers are invented.

CREATE TABLE clients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    adviser TEXT NOT NULL
);

CREATE TABLE accounts (
    rib TEXT PRIMARY KEY,
    client_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    balance REAL NOT NULL
);

CREATE TABLE cards (
    number TEXT PRIMARY KEY,
    client_id INTEGER NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE complaints (
    id INTEGER PRIMARY KEY,
    client_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    category TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    username TEXT NOT NULL,
    role TEXT NOT NULL,
    tool TEXT NOT NULL,
    args TEXT NOT NULL,
    status TEXT NOT NULL
);

INSERT INTO clients (id, name, adviser) VALUES
    (1, 'Salma Idrissi', 'nadia'),
    (2, 'Karim Bennani', 'nadia'),
    (3, 'Hind Alaoui', 'omar'),
    (4, 'Younes Tazi', 'omar');

INSERT INTO accounts (rib, client_id, type, balance) VALUES
    ('230780000123456789012345', 1, 'courant', 12450.75),
    ('230780000123456789012346', 1, 'épargne', 38000.00),
    ('230780000234567890123456', 2, 'courant', 5320.40),
    ('230780000345678901234567', 3, 'courant', 870.15),
    ('230780000345678901234568', 3, 'épargne', 15600.00),
    ('230780000456789012345678', 4, 'jeune', 1250.00);

INSERT INTO cards (number, client_id, status) VALUES
    ('4000123412344412', 1, 'active'),
    ('4000567856781187', 2, 'active'),
    ('4000901290123359', 3, 'active'),
    ('4000345634567720', 4, 'active');
