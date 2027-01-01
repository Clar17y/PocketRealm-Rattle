-- The tables of the road scenes (ROADS.md) for a database that no TypeScript server migrates. That server's own migration
-- makes the same tables. The scenes themselves are in its next migration, which also runs alone. Their chances are
-- rows of numbers.sql.
BEGIN;

CREATE TABLE "road_scenes" (
  "key" VARCHAR(48) NOT NULL,
  "title" VARCHAR(96) NOT NULL,
  "text" TEXT NOT NULL,
  "place" VARCHAR(16),
  "zones" JSONB NOT NULL DEFAULT '[]',
  "after_scene" VARCHAR(48),
  "after_option" VARCHAR(32),
  "options" JSONB NOT NULL,

  CONSTRAINT "road_scenes_pkey" PRIMARY KEY ("key")
);

-- The scenes that a player has met. One without a choice waits for it.
CREATE TABLE "player_road_scenes" (
  "player_id" TEXT NOT NULL,
  "scene_key" VARCHAR(48) NOT NULL,
  "zone_id" TEXT NOT NULL,
  "times" INTEGER NOT NULL DEFAULT 1,
  "met_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "choice" VARCHAR(32),
  "chosen_at" TIMESTAMP(3),

  CONSTRAINT "player_road_scenes_pkey" PRIMARY KEY ("player_id", "scene_key"),
  CONSTRAINT "player_road_scenes_player_id_fkey" FOREIGN KEY ("player_id")
    REFERENCES "players"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "player_road_scenes_scene_key_fkey" FOREIGN KEY ("scene_key")
    REFERENCES "road_scenes"("key") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "player_road_scenes_zone_id_fkey" FOREIGN KEY ("zone_id")
    REFERENCES "zones"("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- What a choice changes in a zone for some hours, only for this player. Servers add these rows to the world events of the
-- zone. They are not in "world_events", because a server that doesn't know them yet would apply them to everybody.
CREATE TABLE "player_zone_effects" (
  "player_id" TEXT NOT NULL,
  "zone_id" TEXT NOT NULL,
  "source" VARCHAR(48) NOT NULL,
  "title" VARCHAR(128) NOT NULL,
  "description" TEXT NOT NULL,
  "effect_type" VARCHAR(32) NOT NULL,
  "effect_value" DOUBLE PRECISION NOT NULL,
  "target_family" TEXT,
  "target_resource" VARCHAR(64),
  "started_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  "expires_at" TIMESTAMP(3) NOT NULL,

  CONSTRAINT "player_zone_effects_pkey" PRIMARY KEY ("player_id", "zone_id", "source"),
  CONSTRAINT "player_zone_effects_player_id_fkey" FOREIGN KEY ("player_id")
    REFERENCES "players"("id") ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT "player_zone_effects_zone_id_fkey" FOREIGN KEY ("zone_id")
    REFERENCES "zones"("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- Whoever leaves the zone can't decide any more. The scene counts as never met, so chance can bring it again. This is a
-- trigger because players move in many ways, and because every server on this database has to keep to it. It runs with the
-- rights of its owner: a server that doesn't know road scenes may have none to their tables, but moves players too.
-- It names the schema, or a role could put a table of its own in the place of this one and act as the owner.
CREATE FUNCTION "leave_road_scene"() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
  DELETE FROM "public"."player_road_scenes" WHERE "player_id" = NEW."id" AND "choice" IS NULL;
  RETURN NULL;
END;
$$;

CREATE TRIGGER "leave_road_scene" AFTER UPDATE OF "current_zone_id" ON "players"
  FOR EACH ROW WHEN (OLD."current_zone_id" IS DISTINCT FROM NEW."current_zone_id")
  EXECUTE FUNCTION "leave_road_scene"();

COMMIT;
