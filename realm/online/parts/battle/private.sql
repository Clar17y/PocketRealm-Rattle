-- Install with the other private server tables. A site may disappear before the final round.
CREATE TABLE IF NOT EXISTS rattle.room_fights (
    player_id text NOT NULL,
    site_id text NOT NULL,
    expires_ms bigint NOT NULL,
    state jsonb NOT NULL,
    PRIMARY KEY (player_id, site_id)
);

CREATE TABLE IF NOT EXISTS rattle.cooldowns (
    subject text PRIMARY KEY,
    until_ms bigint NOT NULL
);
