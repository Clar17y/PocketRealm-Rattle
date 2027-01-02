-- The two tables in which all servers of PocketRealm save how quickly they answer and how many players they have. The text below
-- is the migration 20270102140000_measure_server_speed of its TypeScript server, whose page shows them.
CREATE TABLE "server_speeds" (
    "bucket_seconds" INTEGER NOT NULL,
    "bucket_start" TIMESTAMP(3) NOT NULL,
    "server" VARCHAR(16) NOT NULL,
    "request" VARCHAR(100) NOT NULL,
    "histogram" INTEGER[],
    "failures" INTEGER NOT NULL,

    CONSTRAINT "server_speeds_pkey" PRIMARY KEY ("bucket_seconds","bucket_start","server","request")
);

CREATE TABLE "server_players" (
    "bucket_seconds" INTEGER NOT NULL,
    "bucket_start" TIMESTAMP(3) NOT NULL,
    "server" VARCHAR(16) NOT NULL,
    "player_minutes" INTEGER NOT NULL DEFAULT 0,
    "peak_players" INTEGER NOT NULL DEFAULT 0,
    "simulated_minutes" INTEGER NOT NULL DEFAULT 0,

    CONSTRAINT "server_players_pkey" PRIMARY KEY ("bucket_seconds","bucket_start","server")
);
