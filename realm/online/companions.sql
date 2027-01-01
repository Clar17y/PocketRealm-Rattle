-- The two tables of the raids for one player, for a database that no TypeScript server migrates. That server's own
-- migration 20270101170000_add_companion_raids is the same. COMPANIONS.md
BEGIN;

-- CreateTable
CREATE TABLE "companions" (
    "id" VARCHAR(32) NOT NULL,
    "name" VARCHAR(64) NOT NULL,
    "role" VARCHAR(16) NOT NULL,
    "description" TEXT NOT NULL,
    "price" INTEGER NOT NULL,
    "sort_order" INTEGER NOT NULL,
    "hp" INTEGER NOT NULL,
    "accuracy" INTEGER NOT NULL,
    "defence" INTEGER NOT NULL,
    "magic_defence" INTEGER NOT NULL,
    "dodge" INTEGER NOT NULL,
    "damage_min" INTEGER NOT NULL,
    "damage_max" INTEGER NOT NULL,
    "damage_type" TEXT NOT NULL,
    "crit_chance" DOUBLE PRECISION NOT NULL,
    "crit_damage" DOUBLE PRECISION NOT NULL,
    "stamina" INTEGER NOT NULL,
    "stamina_regen" INTEGER NOT NULL,
    "mana" INTEGER NOT NULL,
    "mana_regen" INTEGER NOT NULL,
    "actions" JSONB NOT NULL,

    CONSTRAINT "companions_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "companion_raids" (
    "id" TEXT NOT NULL,
    "player_id" TEXT NOT NULL,
    "theme_id" VARCHAR(64) NOT NULL,
    "status" VARCHAR(16) NOT NULL DEFAULT 'in_progress',
    "attempt" INTEGER NOT NULL DEFAULT 1,
    "current_room" INTEGER NOT NULL DEFAULT 0,
    "round_number" INTEGER NOT NULL DEFAULT 0,
    "rooms" JSONB NOT NULL,
    "mobs" JSONB NOT NULL,
    "party" JSONB NOT NULL,
    "round_logs" JSONB NOT NULL DEFAULT '[]',
    "tokens_earned" INTEGER NOT NULL DEFAULT 0,
    "started_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "completed_at" TIMESTAMP(3),

    CONSTRAINT "companion_raids_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "companion_raids_player_id_started_at_idx" ON "companion_raids"("player_id", "started_at");

-- AddForeignKey
ALTER TABLE "companion_raids" ADD CONSTRAINT "companion_raids_player_id_fkey" FOREIGN KEY ("player_id") REFERENCES "players"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- Their strength comes from simulated raids: with a level 15 player in ordinary gear and any sensible three others,
-- each of them wins about as often. "actions" are played one per round, then from the start again.
INSERT INTO "companions" (
  "id", "name", "role", "description", "price", "sort_order",
  "hp", "accuracy", "defence", "magic_defence", "dodge", "damage_min", "damage_max", "damage_type",
  "crit_chance", "crit_damage", "stamina", "stamina_regen", "mana", "mana_regen", "actions"
)
VALUES
  ('torvin', 'Torvin Oakhelm', 'tank',
    'A shield bearer with a loud voice. Most enemies go for Torvin instead of you.', 2500, 1,
    330, 32, 90, 50, 4, 12, 32, 'physical', 0.05, 0, 160, 22, 50, 5, '["taunt", "power_strike"]'),
  ('ysolde', 'Ysolde Fairweather', 'healer',
    'A healer who tends the weakest of you, or whoever you point out. Throws fire in between.', 2500, 2,
    200, 32, 30, 45, 12, 9, 25, 'magic', 0.05, 0, 100, 10, 180, 25, '["heal_ally", "fire_bolt"]'),
  ('tamsin', 'Tamsin Reed', 'damage',
    'An archer who takes down one enemy after the other and hardly ever misses.', 2500, 3,
    145, 34, 34, 15, 14, 10, 27, 'physical', 0.1, 0.1, 140, 16, 50, 5, '["aimed_shot"]'),
  ('corvin', 'Corvin Emberly', 'damage',
    'A mage who covers the whole room with frost and burns what still stands.', 2500, 4,
    145, 32, 18, 40, 11, 12, 31, 'magic', 0.05, 0, 100, 10, 170, 20, '["frost_nova", "fire_bolt", "fire_bolt"]'),
  ('ragna', 'Ragna Coldiron', 'damage',
    'An axe fighter who strikes at everybody around her and shrugs off most blows.', 2500, 5,
    180, 32, 55, 22, 4, 9, 24, 'physical', 0.05, 0.1, 150, 24, 50, 5, '["cleave", "power_strike", "rending_slash"]'),
  ('nim', 'Nim Thistledown', 'damage',
    'A hexer who weakens the attacks of an enemy, which helps most against a boss.', 2500, 6,
    145, 34, 25, 30, 16, 8, 22, 'magic', 0.05, 0, 100, 10, 160, 16, '["enfeeble", "fire_bolt", "fire_bolt"]')
ON CONFLICT ("id") DO NOTHING;

COMMIT;
