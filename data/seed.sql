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
    client_id INTEGER,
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

CREATE TABLE users (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    client_id INTEGER
);

-- Everyone's password is atlas2026. The hashes come from security.hash_password().
INSERT INTO users (username, password_hash, role, client_id) VALUES
    ('salma', '0ec944b3348b341cf62d53b1d491ca7f$946650c9dd49ea20346bd6205a8d6dc7399ec4fa081b6f25423b4f9d54647aea3a03c74bd819d4795a751db22f4374bfba74fe7474587d7dd65b903ea546f04b', 'client', 1),
    ('karim', 'dfa57c4db5f8859f1cb65d37695ea7aa$76758936fa849525a0cf7fcab1cabf200a7feb38ade033f20888786186aa16a6810cb848b0c80d33c1e664831ca5fdaf00503fc2e0e7b245a7dc9fbf16536cb4', 'client', 2),
    ('hind', '6340c2354998408689de64e6d43d3f3b$b000cd0050df0c3feca6276d9972a306614b0335e74335c3493af2554d6bda941dca4e6793cdd6e8e9ae3ba7227b6f6d33f89fa2163bcdf84c284fbfa00a2e11', 'client', 3),
    ('younes', 'c565e8fbbe42243c01c2580181a528e6$89c789aeb924abf4fa8d7ec24e3a6df8944e5da2a71b3db8a5c5d03a3b6eed8ab81f9fc06911a97ea78964b1b933f5639aaa6b122328bf89ae06a278ef2935fb', 'client', 4),
    ('nadia', 'c7c65761be1a8de4f9372a5d3f067f22$b7f79529befdcca33e11fd3937f75e13433f0209bcc66359f59078bca77bafdc1c7ae7874a5e99228aba7c0f26112f26100e722a75978f80245556f0c6757a84', 'conseiller', NULL),
    ('omar', '04f77102d7cb3eb9ffc21ad5fea7ae06$c972f54c69ef9188e31aefdbed6e275c101b40977936f58052f784f72dd365472e55bc25a2563585908894cc0e1cf611e948722defc0e9b5e787dcc2bc0d1469', 'conseiller', NULL),
    ('youssef', '14dc9e272a70d94372b611ec43b0cb72$f76bc0b01d00fe3014f723b1fe037d9a112feca0ff9712dfeb838b892ef840d36bc64cf00de4cf00713ce1297e04974049e82b4a85d4a9134a045416ff656e36', 'conformite', NULL);
