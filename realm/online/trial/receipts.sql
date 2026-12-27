-- What the server needs besides the original's tables. They stay as they are.
CREATE SCHEMA rattle;

-- Every action that changes something leaves one row in the same transaction. If the answer to
-- a COMMIT gets lost, its row says whether the action is saved. Cleanup removes rows older than one hour.
CREATE TABLE rattle.receipts (
    action uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    made timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX receipts_made ON rattle.receipts (made);

-- Fixed windows per account for login and per email digest for password reset.
CREATE TABLE rattle.attempts (
    subject text PRIMARY KEY,
    until_ms bigint NOT NULL,
    tries integer NOT NULL
);

-- Who may speak or train again at which time of the server's clock. The original keeps these keys in Redis.
-- The chat uses chat_activity:PLAYER:KIND, a practice fight training:cooldown:PLAYER.
CREATE TABLE rattle.cooldowns (
    subject text PRIMARY KEY,
    until_ms bigint NOT NULL
);

-- A manual room fight can outlive its site.
CREATE TABLE rattle.room_fights (
    player_id text NOT NULL,
    site_id text NOT NULL,
    expires_ms bigint NOT NULL,
    state jsonb NOT NULL,
    PRIMARY KEY (player_id, site_id)
);

-- Weekly leaderboards. NULL earned means that the piece still needs a transaction.
CREATE TABLE rattle.week_jobs (
    job bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    monday bigint NOT NULL,
    realm text NOT NULL,
    category text NOT NULL,
    earned integer,
    UNIQUE (monday, realm, category)
);
CREATE TABLE rattle.week_scores (
    monday bigint NOT NULL,
    realm text NOT NULL,
    category text NOT NULL,
    id text NOT NULL,
    points bigint NOT NULL,
    bot boolean NOT NULL,
    PRIMARY KEY (monday, realm, category, id)
);
