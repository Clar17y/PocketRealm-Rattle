// The game's own rules from its compiled packages, dice with a seed, and the heroes of both measurements.
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const need = createRequire('/game/apps/api/package.json')
const constants = (name) => need(`/game/packages/shared/dist/constants/${name}.js`)
export const S = need('@pocketrealm/shared')
export const G = need('@pocketrealm/game-engine')
export const { BASE_ACTION_DEFINITIONS: ACTIONS, ALWAYS_AVAILABLE_ACTION_IDS: FREE } = constants('combatActionDefinitions')
export const { BOSS_ACTION_DEFINITIONS: WARNED } = constants('bossTemplateDefinitions')
export const { EXPEDITION_THEMES: THEMES } = constants('expeditionDefinitions')

/** What measure.py asks for, with the rows and the shared numbers of one version. */
export const job = JSON.parse(readFileSync(0, 'utf8'))
const NUMBERS = S.readGameNumbers(job.numbers)
export const POINTS = S.CHARACTER_CONSTANTS.STARTING_ATTRIBUTE_POINTS + job.level - 1

export const STYLES = {
  melee: { main: 'strength', armour: 'heavy', set: 'vanguard', power: 'attack', talent: 'power_strike' },
  ranged: { main: 'dexterity', armour: 'medium', set: 'sharpshooter', power: 'rangedPower', talent: 'aimed_shot' },
  magic: { main: 'intelligence', armour: 'light', set: 'arcanist', power: 'magicPower', talent: 'fire_bolt' },
}
export const LIGHT = S.SKILL_POINT_CONSTANTS.DEFAULT_ACTION_ID

let state = 0
/** Every fight and every raid begins with its own dice. A raid has the same ones in both versions. */
export function dice(...parts) {
  const factors = [1, 0x9e3779b1, 0x85ebca6b, 0x632be5ab]
  state = parts.reduce((sum, part, i) => (sum + Math.imul(part, factors[i])) >>> 0, 0)
}
Math.random = () => {
  let t = (state = (state + 0x6d2b79f5) >>> 0)
  t = Math.imul(t ^ (t >>> 15), t | 1)
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
  return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32
}

const STATS = ['attack', 'rangedPower', 'magicPower', 'accuracy', 'armor', 'magicDefence', 'health', 'dodge', 'luck',
  'critChance', 'critDamage', 'inventorySlots']
const worth = (item, stat) => item.base_stats[stat] ?? 0

/** The best piece for each slot that people can make at this level, up to these tiers. The shields come from quests. */
export function gear(style, { armour = STYLES[style].armour, tier = 5, weapon = 5, shield = true, set = false } = {}) {
  const { power, set: family } = STYLES[style]
  const best = {}
  const value = (item) => (item.slot === 'main_hand' ? worth(item, power) : item.slot === 'off_hand' ? worth(item, 'accuracy') : item.tier) * 1000
    + worth(item, power) + worth(item, 'armor') + worth(item, 'magicDefence') / 2 + 2 * worth(item, 'dodge')
    + worth(item, 'health') / 2 + worth(item, 'accuracy') + 100 * worth(item, 'critChance') + 10 * worth(item, 'critDamage')
  const fits = (item) => item.slot === 'main_hand' ? item.required_skill === style && item.tier <= weapon
    : item.slot === 'off_hand' ? shield : !item.weight_class || (item.weight_class === armour && item.tier <= tier)
  for (const item of job.gear) {
    if (item.required_level > (item.slot === 'main_hand' ? job.skill : job.level) || (item.rare && !job.rare) || !fits(item)) continue
    if (!best[item.slot] || value(item) > value(best[item.slot])) best[item.slot] = item
  }
  for (const item of set ? job.sets.filter((item) => item.set_id === family) : []) best[item.slot] = item
  return Object.values(best)
}

/** The attribute points without which nobody can wear these pieces. */
export function asked(pieces) {
  const points = {}
  for (const item of pieces) {
    const need = S.getRequiredAttribute({
      itemType: item.item_type, slot: item.slot, weightClass: item.weight_class, requiredSkill: item.required_skill, requiredLevel: item.required_level,
    }, NUMBERS)
    if (need) points[need.attribute] = Math.max(points[need.attribute] ?? 0, need.points)
  }
  return points
}

/** This share of the points goes to the style's attribute, or more if the gear asks for it, and the rest to health. */
export function spend(style, pieces, share) {
  const { main } = STYLES[style], points = asked(pieces)
  const others = Object.entries(points).reduce((sum, [name, count]) => sum + (name === main ? 0 : count), 0)
  points[main] = Math.max(points[main] ?? 0, Math.ceil((POINTS - others) * share))
  return { ...points, vitality: POINTS - others - points[main] }
}

/** A hero in these pieces. Only this style's skill is trained. In a raid the pieces of a raid set give their bonuses. */
export function hero(style, pieces, points, raid = false) {
  const attributes = { ...S.DEFAULT_PLAYER_ATTRIBUTES, ...points }
  const worn = Object.fromEntries(STATS.map((stat) => [stat, pieces.reduce((sum, item) => sum + worth(item, stat), 0)]))
  const setBonuses = S.getExpeditionSetBonuses(raid ? pieces.map((item) => item.set_id ?? null) : [], NUMBERS)
  const skills = { melee: 1, ranged: 1, magic: 1, [style]: job.skill }
  const health = G.calculateMaxHp({ vitalityLevel: attributes.vitality, equipmentHealthBonus: worn.health })
  const hp = health + S.percentOf(health, setBonuses.maxHpPercent), mana = G.calculateManaRegenPerRound(skills.magic)
  worn.critChance += setBonuses.critChancePercent / 100
  const stamina = (evasionLevel) => G.calculateMaxStamina({
    meleeLevel: skills.melee, rangedLevel: skills.ranged, evasionLevel, equipmentStaminaBonus: 0,
  })
  return {
    style, attributes, worn, skills, hp, stamina, setBonuses,
    stats: G.buildPlayerCombatStats(hp, hp, { attackStyle: style, skillLevel: job.skill, attributes }, worn),
    mana: G.calculateMaxMana({ magicLevel: skills.magic, equipmentManaBonus: 0 }),
    staminaRegenPerRound: G.calculateStaminaRegenPerRound(skills.melee, skills.ranged, 1),
    manaRegenPerRound: mana + (mana * setBonuses.manaRegenPercent) / 100,
  }
}
export const actions = (ids) => Object.fromEntries([...FREE, ...ids].map((id) => [id, ACTIONS[id]]))
export const rotation = (ids) => ids.map((actionId, sortOrder) => ({ actionId, sortOrder }))
