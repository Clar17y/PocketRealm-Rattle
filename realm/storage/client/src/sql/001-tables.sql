-- Version 1 of the tables. The program runs each statement by itself, all in one transaction.
CREATE TABLE worlds (
    id bigint PRIMARY KEY,
    revision bigint NOT NULL CHECK (revision >= 0),
    format integer NOT NULL,
    updated timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE records (
    world bigint NOT NULL REFERENCES worlds (id),
    name text NOT NULL,
    bytes bytea NOT NULL CHECK (octet_length(bytes) > 0),
    PRIMARY KEY (world, name)
);

-- For queries by people. The game never reads it.
CREATE TABLE players (
    world bigint NOT NULL REFERENCES worlds (id),
    slot integer NOT NULL,
    name text NOT NULL,
    level integer NOT NULL,
    gold bigint NOT NULL,
    zone text NOT NULL,
    updated timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (world, slot)
);
