-- The table of NUMBERS.md for a database that no TypeScript server migrates. That server's own migration
-- makes the same table. Keys, limits and original values are explained there. A second run changes nothing.
BEGIN;

CREATE TABLE "game_numbers" (
  "key" VARCHAR(100) NOT NULL,
  "value" DOUBLE PRECISION NOT NULL,
  "lowest" DOUBLE PRECISION NOT NULL,
  "highest" DOUBLE PRECISION NOT NULL,
  "whole" BOOLEAN NOT NULL,
  "note" VARCHAR(300) NOT NULL,

  CONSTRAINT "game_numbers_pkey" PRIMARY KEY ("key"),
  CONSTRAINT "game_numbers_value_allowed" CHECK (
    "value" >= "lowest" AND "value" <= "highest" AND (NOT "whole" OR "value" = trunc("value"))
  )
);

INSERT INTO "game_numbers" ("key", "value", "lowest", "highest", "whole", "note")
VALUES
  ('EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN', 0.04, 0, 0.15, false,
    'Chance of an ambush on each turn of a road'),
  ('EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.1', 10, 1, 95, true,
    'Level for signing up to a tier 1 expedition'),
  ('EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.2', 16, 1, 95, true,
    'Level for signing up to a tier 2 expedition'),
  ('EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.3', 23, 1, 95, true,
    'Level for signing up to a tier 3 expedition'),
  ('EQUIPMENT_CONSTANTS.ARMOR_ATTRIBUTE_PER_LEVEL', 0, 0, 1, false,
    'Points per required level that armor asks for: strength for heavy, dexterity for medium, intelligence for light'),
  ('EQUIPMENT_CONSTANTS.WEAPON_ATTRIBUTE_PER_LEVEL', 0, 0, 1, false,
    'The same for weapons: strength for melee, dexterity for ranged, intelligence for magic'),
  ('EXPEDITION_SET_CONSTANTS.VANGUARD_MAX_HP_PERCENT', 10, 0, 100, true,
    'Two pieces of Vanguard: percent more maximum health'),
  ('EXPEDITION_SET_CONSTANTS.SHARPSHOOTER_CRIT_CHANCE_PERCENT', 10, 0, 100, true,
    'Two pieces of Sharpshooter: percentage points more chance of a critical hit'),
  ('EXPEDITION_SET_CONSTANTS.SHARPSHOOTER_DOUBLE_HIT_PERCENT', 15, 0, 100, true,
    'Four pieces of Sharpshooter: chance that a hit lands twice'),
  ('EXPEDITION_SET_CONSTANTS.ARCANIST_MANA_REGEN_PERCENT', 15, 0, 100, true,
    'Two pieces of Arcanist: percent more mana back each round'),
  ('EXPEDITION_SET_CONSTANTS.ARCANIST_HEAL_SPLASH_PERCENT', 30, 0, 100, true,
    'Four pieces of Arcanist: percent of a heal that a second member gets'),
  ('EXPLORATION_CONSTANTS.AMBUSH_CHANCE_PER_TURN', 0.005, 0, 0.02, false,
    'Chance of an ambush on each turn of exploring'),
  ('EXPLORATION_CONSTANTS.ENCOUNTER_SITE_CHANCE_PER_TURN', 0.0015, 0, 0.01, false,
    'Chance of an encounter site on each turn of exploring'),
  ('EXPLORATION_CONSTANTS.RESOURCE_NODE_CHANCE', 0.0005, 0, 0.01, false,
    'Chance of a resource node on each turn of exploring'),
  ('EXPLORATION_CONSTANTS.HIDDEN_CACHE_CHANCE', 0.0002, 0, 0.01, false,
    'Chance of a hidden cache on each turn of exploring'),
  ('COMBAT_CONSTANTS.ENCOUNTER_TURN_COST', 50, 1, 1000, true,
    'Turns for each monster in a fight or in a room of an encounter site'),
  ('GATHERING_CONSTANTS.BASE_TURN_COST', 30, 1, 1000, true,
    'Turns for each action of gathering, before events'),
  ('WORLD_EVENT_CONSTANTS.BOSS_SIGNUP_TURN_COST', 200, 1, 10000, true,
    'Turns for one round against a world boss'),
  ('EXPEDITION_CONSTANTS.SIGNUP_TURN_COST', 300, 1, 10000, true,
    'Turns that each member pays for signing up to an expedition'),
  ('SPAR_CONSTANTS.TURN_COST', 200, 1, 10000, true,
    'Turns for sparring with a friend'),
  ('PVP_CONSTANTS.SCOUT_TURN_COST', 100, 1, 10000, true,
    'Turns for scouting an opponent in the Arena'),
  ('PVP_CONSTANTS.CHALLENGE_TURN_COST', 500, 1, 10000, true,
    'Turns for a fight in the Arena'),
  ('PVP_CONSTANTS.REVENGE_TURN_COST', 250, 1, 10000, true,
    'Turns for a fight in the Arena against somebody who attacked the player in the last days'),
  ('PVP_CONSTANTS.K_FACTOR', 32, 0, 100, true,
    'The most points that one fight in the Arena can move a rating'),
  ('EXPLORATION_CONSTANTS.SCENE_CHANCE_PER_TURN', 0, 0, 0.01, false,
    'Chance on each turn of exploring that the exploration ends with a road scene. At 0 there are none'),
  ('EXPLORATION_CONSTANTS.TRAVEL_SCENE_CHANCE_PER_TURN', 0, 0, 0.01, false,
    'The same for each turn of a journey that costs turns'),
  ('HP_CONSTANTS.HP_PER_VITALITY', 5, 0, 20, true,
    'Max HP for each point of Vitality'),
  ('HP_CONSTANTS.HP_PER_LEVEL', 0, 0, 20, true,
    'Max HP for each character level'),
  ('HP_CONSTANTS.REST_HEAL_SHARE', 0, 0, 1, false,
    'Share of max HP that a turn of rest heals. Passive regen heals a fifth of it each second. At 0 both follow Vitality as before'),
  ('CHARACTER_CONSTANTS.CRIT_CHANCE_PER_LUCK', 0, 0, 0.05, false,
    'Chance of a critical hit for each point of Luck'),
  ('CHARACTER_CONSTANTS.PROFESSION_LUCK_PER_LUCK', 0, 0, 1, false,
    'How much a point of Luck counts in crafting and gathering. 1 is as much as a point of Luck on gear'),
  ('COMBAT_CONSTANTS.GLANCING_BLOW_DAMAGE', 1, 0, 1, false,
    'Share of its damage that an attack which always hits does to a player who dodges it. At 1 nobody can dodge it'),
  ('WORLD_EVENT_CONSTANTS.BOSS_ATTACKS_CAN_MISS', 0, 0, 1, true,
    '1 if players can dodge the attacks of a world boss, 0 if not'),
  ('WORLD_EVENT_CONSTANTS.BOSS_DAMAGE_MULTIPLIER', 1, 0, 10, false,
    'The damage of world bosses is multiplied by this'),
  ('CHARACTER_CONSTANTS.STAMINA_AND_MANA_PER_SPIRIT', 0, 0, 20, true,
    'Max stamina and max mana for each point of Spirit. At 0 players can''t put points into Spirit'),
  ('CHARACTER_CONSTANTS.REGEN_PER_SPIRIT', 0, 0, 2, false,
    'Stamina and mana that each point of Spirit gives back in a round of a fight and in a turn of rest'),
  ('CHARACTER_CONSTANTS.DOUBLE_HIT_CHANCE_PER_SPEED', 0, 0, 0.05, false,
    'Chance for each point of Speed that a hit is followed by a second one. At 0 players can''t put points into Speed'),
  ('CHARACTER_CONSTANTS.INITIATIVE_PER_SPEED', 0, 0, 2, false,
    'Bonus to initiative for each point of Speed'),
  ('CHARACTER_CONSTANTS.FIND_BONUS_PER_PERCEPTION', 0, 0, 1, false,
    'How much more often a player finds encounter sites, resource nodes and hidden caches for each point of Perception. At 0 players can''t put points into Perception'),
  ('CHARACTER_CONSTANTS.MAX_FIND_BONUS', 0.6, 0, 1, false,
    'The most that Perception can add to those finds'),
  ('JEWELLERY_SET_CONSTANTS.MIGHT_SMALL_BONUS', 0, 0, 100, true,
    'Attack, Ranged Power and Magic Power for two pieces of the Might set'),
  ('JEWELLERY_SET_CONSTANTS.MIGHT_BIG_BONUS', 0, 0, 100, true,
    'Attack, Ranged Power and Magic Power for three pieces of the Might set, instead of the bonus for two'),
  ('JEWELLERY_SET_CONSTANTS.STONE_SMALL_BONUS', 0, 0, 100, true,
    'Health for two pieces of the Stone set'),
  ('JEWELLERY_SET_CONSTANTS.STONE_BIG_BONUS', 0, 0, 100, true,
    'Health for three pieces of the Stone set, instead of the bonus for two'),
  ('JEWELLERY_SET_CONSTANTS.WIND_SMALL_BONUS', 0, 0, 100, true,
    'Dodge for two pieces of the Wind set'),
  ('JEWELLERY_SET_CONSTANTS.WIND_BIG_BONUS', 0, 0, 100, true,
    'Dodge for three pieces of the Wind set, instead of the bonus for two'),
  ('JEWELLERY_SET_CONSTANTS.FORTUNE_SMALL_BONUS', 0, 0, 100, true,
    'Luck for two pieces of the Fortune set'),
  ('JEWELLERY_SET_CONSTANTS.FORTUNE_BIG_BONUS', 0, 0, 100, true,
    'Luck for three pieces of the Fortune set, instead of the bonus for two'),
  ('STATIC_DATA_REVISION', 0, 0, 9007199254740991, true,
    'Not for editing. Grows with every change of zones, monsters, items, loot or recipes');

UPDATE "shop_items" SET "description" = 'Reset all attribute points for reallocation. Takes off gear that requires them'
WHERE "key" = 'attribute_reset_scroll' AND "description" = 'Reset all attribute points for reallocation';

-- Servers keep copies of the tables below for hours. A new revision tells them to read again.
-- It is the time in milliseconds, so it was never used before, also after a restore of an older state.
-- The fixed search_path keeps the function working in sessions without one, such as a restore.
CREATE FUNCTION "raise_static_data_revision"() RETURNS trigger
LANGUAGE plpgsql
SET search_path FROM CURRENT
AS $$
BEGIN
  UPDATE "game_numbers"
  SET "value" = greatest("value" + 1, floor(extract(epoch FROM clock_timestamp()) * 1000))
  WHERE "key" = 'STATIC_DATA_REVISION';
  RETURN NULL;
END;
$$;

CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "zones"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "zone_connections"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "mob_templates"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "item_templates"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "drop_tables"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "chest_drop_tables"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "crafting_recipes"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "resource_nodes"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "mob_families"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "mob_family_members"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();
CREATE TRIGGER "raise_static_data_revision" AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "zone_mob_families"
  FOR EACH STATEMENT EXECUTE FUNCTION "raise_static_data_revision"();

-- Servers had the numbers of these monsters built in, and the rows had no effect on a raid. Now the rows count.
-- They get the numbers in use, so raids stay as they are even where a row was different.
-- After the triggers, so that this change raises the revision too.
UPDATE "mob_templates" AS "mob"
SET
  "hp" = "used"."hp",
  "accuracy" = "used"."accuracy",
  "defence" = "used"."defence",
  "magic_defence" = "used"."magic_defence",
  "evasion" = "used"."evasion",
  "damage_min" = "used"."damage_min",
  "damage_max" = "used"."damage_max",
  "damage_type" = "used"."damage_type"
FROM (VALUES
  ('Cavern Spider', 150, 16, 12, 8, 6, 8, 14, 'physical'),
  ('Webweaver', 120, 14, 10, 6, 8, 6, 12, 'physical'),
  ('Broodguard', 350, 20, 16, 12, 6, 12, 20, 'physical'),
  ('Silk Stalker', 280, 22, 14, 10, 10, 14, 22, 'physical'),
  ('Spider Matriarch', 650, 22, 18, 14, 8, 16, 26, 'physical'),
  ('Spiderling', 100, 14, 8, 4, 4, 6, 10, 'physical'),
  ('Venomous Spitter', 70, 12, 6, 10, 6, 4, 8, 'magic'),
  ('The Broodqueen', 1300, 28, 22, 16, 8, 20, 35, 'physical'),
  ('Timber Wolf', 160, 18, 14, 6, 8, 10, 16, 'physical'),
  ('Snarler', 130, 16, 12, 8, 6, 8, 14, 'physical'),
  ('Dire Wolf', 380, 22, 18, 8, 8, 14, 24, 'physical'),
  ('Shadow Wolf', 300, 20, 14, 16, 12, 12, 20, 'magic'),
  ('Pack Alpha', 680, 24, 20, 10, 8, 18, 28, 'physical'),
  ('Frenzied Wolf', 100, 16, 10, 4, 6, 8, 14, 'physical'),
  ('Howling Spirit', 65, 14, 6, 12, 8, 4, 8, 'magic'),
  ('Fenris, the Ancient', 1400, 30, 24, 12, 8, 22, 38, 'physical'),
  ('Bandit Thug', 170, 18, 14, 8, 6, 10, 16, 'physical'),
  ('Bandit Archer', 130, 20, 10, 6, 8, 12, 18, 'physical'),
  ('Bandit Assassin', 320, 24, 16, 10, 12, 16, 26, 'physical'),
  ('Bandit Shaman', 280, 18, 12, 18, 8, 10, 18, 'magic'),
  ('War Chief', 640, 24, 20, 12, 6, 18, 30, 'physical'),
  ('Bandit Grunt', 90, 14, 10, 6, 4, 8, 12, 'physical'),
  ('Knife Thrower', 70, 18, 8, 6, 8, 6, 10, 'physical'),
  ('The Bandit King', 1300, 28, 22, 14, 8, 20, 36, 'physical'),
  ('Blighted Sapling', 140, 16, 14, 10, 4, 8, 14, 'physical'),
  ('Fungal Spore', 100, 14, 8, 14, 6, 6, 12, 'magic'),
  ('Corrupted Treant', 400, 20, 24, 16, 2, 14, 22, 'physical'),
  ('Blighted Dryad', 300, 18, 14, 20, 8, 12, 20, 'magic'),
  ('Grove Warden', 700, 22, 22, 16, 4, 18, 28, 'physical'),
  ('Thorn Vine', 80, 14, 10, 6, 2, 6, 10, 'physical'),
  ('Blighted Spore', 60, 12, 6, 12, 4, 4, 8, 'magic'),
  ('The Rot Heart', 1400, 26, 20, 22, 4, 18, 32, 'magic')
) AS "used" ("name", "hp", "accuracy", "defence", "magic_defence", "evasion", "damage_min", "damage_max", "damage_type")
WHERE "mob"."is_expedition_mob" AND "mob"."name" = "used"."name";

COMMIT;
