-- Private state and two nonunique indexes for season merges. No public rows change.
CREATE SCHEMA IF NOT EXISTS rattle;

-- Every action that changes something leaves one row in the same transaction. If the answer to
-- a COMMIT gets lost, its row says whether the action is saved. Cleanup removes rows older than one hour.
CREATE TABLE IF NOT EXISTS rattle.receipts (
    action uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    made timestamptz NOT NULL DEFAULT now()
);

-- Fixed windows per account for login and per email digest for password reset.
CREATE TABLE IF NOT EXISTS rattle.attempts (
    subject text PRIMARY KEY,
    until_ms bigint NOT NULL,
    tries integer NOT NULL
);

-- Who may speak or train again at which time of the server's clock. The original keeps these keys in Redis.
-- The chat uses chat_activity:PLAYER:KIND, a practice fight training:cooldown:PLAYER.
CREATE TABLE IF NOT EXISTS rattle.cooldowns (
    subject text PRIMARY KEY,
    until_ms bigint NOT NULL
);

-- A manual room fight can outlive its site.
CREATE TABLE IF NOT EXISTS rattle.room_fights (
    player_id text NOT NULL,
    site_id text NOT NULL,
    expires_ms bigint NOT NULL,
    state jsonb NOT NULL,
    PRIMARY KEY (player_id, site_id)
);

CREATE TABLE IF NOT EXISTS rattle.expedition_fights (
    expedition_id text NOT NULL,
    player_id text NOT NULL,
    room integer NOT NULL,
    expires_ms bigint NOT NULL,
    state jsonb NOT NULL,
    PRIMARY KEY (expedition_id, player_id)
);

-- Only the latest committed phase can suppress another announcement.
CREATE TABLE IF NOT EXISTS rattle.roulette_phase (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    round_id text NOT NULL,
    phase text NOT NULL
);

-- CREATE INDEX IF NOT EXISTS asks for the owner of the table and waits for all open writes to it
-- before it looks for the index. So look first. Then a start beside a running server holds up nobody.
DO $indexes$ BEGIN
    IF to_regclass('rattle.receipts_made') IS NULL THEN
        CREATE INDEX receipts_made ON rattle.receipts (made);
    END IF;
    IF to_regclass('rattle_encounter_sites_source_log_id') IS NULL THEN
        CREATE INDEX rattle_encounter_sites_source_log_id ON encounter_sites(source_log_id);
    END IF;
    IF to_regclass('rattle_player_equipment_item_id') IS NULL THEN
        CREATE INDEX rattle_player_equipment_item_id ON player_equipment(item_id);
    END IF;
END $indexes$;

CREATE TABLE IF NOT EXISTS rattle.merge_failures (
    season_id text NOT NULL, player_id text NOT NULL, failed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (season_id,player_id)
);

-- End-time ranks outlive the seasonal characters. Never cascade a player deletion here.
CREATE TABLE IF NOT EXISTS rattle.season_board (
    season_id text NOT NULL,
    category text NOT NULL,
    place bigint NOT NULL,
    player_id text NOT NULL,
    account_id text NOT NULL,
    username text NOT NULL,
    score bigint NOT NULL,
    PRIMARY KEY (season_id, player_id, category),
    UNIQUE (season_id, category, place)
);

-- Weekly leaderboards. NULL earned means that the piece still needs a transaction.
CREATE TABLE IF NOT EXISTS rattle.week_jobs (
    job bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    monday bigint NOT NULL,
    realm text NOT NULL,
    category text NOT NULL,
    earned integer,
    UNIQUE (monday, realm, category)
);
CREATE TABLE IF NOT EXISTS rattle.week_scores (
    monday bigint NOT NULL,
    realm text NOT NULL,
    category text NOT NULL,
    id text NOT NULL,
    points bigint NOT NULL,
    bot boolean NOT NULL,
    PRIMARY KEY (monday, realm, category, id)
);

-- Overflow that has not yet been claimed.
CREATE TABLE IF NOT EXISTS rattle.pending_loot (
    player_id text NOT NULL,
    session_id text NOT NULL,
    items jsonb NOT NULL,
    expires_at bigint NOT NULL,
    PRIMARY KEY (player_id, session_id)
);
