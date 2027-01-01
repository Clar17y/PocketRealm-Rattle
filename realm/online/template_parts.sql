-- The reactions and targets of combat templates (ANNOUNCED.md) for a database that no TypeScript server migrates. That
-- server's own migration makes the same two tables. With them monsters announce their strong attacks.
BEGIN;

CREATE TYPE "ReactionConditionType" AS ENUM ('resource_below', 'resource_above', 'has_buff', 'has_debuff', 'no_buff', 'no_debuff',
  'any_debuff', 'any_magic_dot', 'physical_announced', 'magic_announced', 'enemies_at_least', 'target_hp_below');
CREATE TYPE "Aim" AS ENUM ('weakest', 'strongest', 'announcing');

-- Whom the attack of a step hits. A step without a row hits the weakest enemy.
CREATE TABLE "combat_template_slot_aims" (
  "slot_id" TEXT NOT NULL,
  "aim" "Aim" NOT NULL,

  CONSTRAINT "combat_template_slot_aims_pkey" PRIMARY KEY ("slot_id"),
  CONSTRAINT "combat_template_slot_aims_slot_id_fkey" FOREIGN KEY ("slot_id")
    REFERENCES "combat_template_slots"("id") ON DELETE CASCADE ON UPDATE CASCADE
);

-- They come before the steps of their template in every round.
CREATE TABLE "combat_template_reactions" (
  "id" TEXT NOT NULL,
  "template_id" TEXT NOT NULL,
  "sort_order" INTEGER NOT NULL,
  "condition_type" "ReactionConditionType" NOT NULL,
  "resource" "ResourceType",
  "threshold" INTEGER,
  "effect_name" TEXT,
  "action_id" TEXT NOT NULL,
  "aim" "Aim",

  CONSTRAINT "combat_template_reactions_pkey" PRIMARY KEY ("id"),
  CONSTRAINT "combat_template_reactions_template_id_fkey" FOREIGN KEY ("template_id")
    REFERENCES "combat_templates"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
CREATE INDEX "combat_template_reactions_template_id_sort_order_idx" ON "combat_template_reactions"("template_id", "sort_order");

COMMIT;
