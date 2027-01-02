-- The tables of the endless dungeon for a database that no TypeScript server migrates. The text below is that server's
-- migration 20270101190000_add_endless_dungeon.
-- CreateTable
CREATE TABLE "dungeon_floors" (
    "week" VARCHAR(10) NOT NULL,
    "floor" INTEGER NOT NULL,
    "mob_family_id" TEXT NOT NULL,
    "mobs" JSONB NOT NULL,
    "bonus_offer" JSONB NOT NULL,

    CONSTRAINT "dungeon_floors_pkey" PRIMARY KEY ("week","floor")
);

-- CreateTable
CREATE TABLE "dungeon_runs" (
    "id" SERIAL NOT NULL,
    "player_id" TEXT NOT NULL,
    "week" VARCHAR(10) NOT NULL,
    "level" INTEGER NOT NULL,
    "floor" INTEGER NOT NULL DEFAULT 1,
    "state" VARCHAR(16) NOT NULL DEFAULT 'ready',
    "hp" INTEGER NOT NULL,
    "stamina" INTEGER NOT NULL,
    "mana" INTEGER NOT NULL,
    "bonuses" JSONB NOT NULL DEFAULT '[]',
    "loot" JSONB NOT NULL DEFAULT '[]',
    "fight" JSONB,
    "step" INTEGER NOT NULL DEFAULT 0,

    CONSTRAINT "dungeon_runs_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "dungeon_records" (
    "week" VARCHAR(10) NOT NULL,
    "player_id" TEXT NOT NULL,
    "depth" INTEGER NOT NULL,
    "reached_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "dungeon_records_pkey" PRIMARY KEY ("week","player_id")
);

-- CreateIndex
CREATE INDEX "dungeon_floors_mob_family_id_idx" ON "dungeon_floors"("mob_family_id");

-- CreateIndex
CREATE UNIQUE INDEX "dungeon_runs_player_id_key" ON "dungeon_runs"("player_id");

-- CreateIndex
CREATE INDEX "dungeon_records_player_id_idx" ON "dungeon_records"("player_id");

-- AddForeignKey
ALTER TABLE "dungeon_floors" ADD CONSTRAINT "dungeon_floors_mob_family_id_fkey" FOREIGN KEY ("mob_family_id") REFERENCES "mob_families"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "dungeon_runs" ADD CONSTRAINT "dungeon_runs_player_id_fkey" FOREIGN KEY ("player_id") REFERENCES "players"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "dungeon_records" ADD CONSTRAINT "dungeon_records_player_id_fkey" FOREIGN KEY ("player_id") REFERENCES "players"("id") ON DELETE CASCADE ON UPDATE CASCADE;
