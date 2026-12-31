// Who wins in the Arena if every hero chooses gear and points well. All have the same level, and each attacks in half of the fights.
import { G, LIGHT, POINTS, STYLES, actions, dice, gear, hero, job, rotation, spend } from './rules.mjs'

const NAMES = Object.keys(STYLES)
const TIERS = [5, 4, 3, 2, 1]

/** All choices in one kind of armour: older gear asks for fewer points, and the free ones make a hero stronger or healthier. */
function choices(style, kind) {
  const found = new Map()
  for (const tier of TIERS) for (const weapon of TIERS) for (const share of [0, 0.25, 0.5, 0.75, 1]) {
    const pieces = gear(style, { ...kind, tier, weapon }), points = spend(style, pieces, share)
    if (points.vitality < 0 || !pieces.some((item) => item.slot === 'main_hand')) continue
    found.set(JSON.stringify([pieces.map((item) => item.name), points]), { style, points, fighter: fighter(style, pieces, points) })
  }
  return [...found.values()]
}

function fighter(style, pieces, points) {
  const { stats, skills, attributes, worn, mana, stamina, ...regen } = hero(style, pieces, points)
  const actionId = job.talent ? STYLES[style].talent : LIGHT
  return {
    stats, template: rotation([actionId]), actionDefinitions: actions([actionId]),
    stamina: stamina(1), maxStamina: stamina(1), staminaRegenPerRound: regen.staminaRegenPerRound,
    mana, maxMana: mana, manaRegenPerRound: regen.manaRegenPerRound,
    perActionScaling: {
      skillLevels: skills, weaponRequiredSkill: style, equipmentAccuracy: worn.accuracy, attributes,
      weaponPower: { attack: worn.attack, rangedPower: worn.rangedPower, magicPower: worn.magicPower },
    },
  }
}

let series = 0
/** The first hero's share of the wins in percent, as attacker and as defender. The attacker does not win a draw. */
function wins(a, b, fights) {
  let won = 0
  series++
  const attack = (one, two) => G.runTemplateCombat({ ...one.fighter, id: 'attacker', name: 'attacker' },
    { ...two.fighter, id: 'defender', name: 'defender' }, { combatMode: 'pvp' }).outcome === 'victory'
  for (let i = 0; i < fights; i++) {
    dice(492871, job.level, series, i)
    won += attack(a, b) + !attack(b, a)
  }
  return (50 * won) / fights
}

const own = Object.fromEntries(NAMES.map((style) => [style, choices(style, {})]))
// The three heroes that all others have to beat. Each looks three times for the best answer to the other two and to itself.
let field = NAMES.map((style) => own[style].find((one) => one.points.vitality <= POINTS / 2))
const average = (one, fights) => field.reduce((sum, foe) => sum + (foe === one ? 50 : wins(one, foe, fights)), 0) / field.length
function best(list) {
  const first = list.map((one) => [average(one, 60), one]).sort(([a], [b]) => b - a).slice(0, 4).map(([, one]) => one)
  return first.map((one) => [average(one, 600), one]).sort(([a], [b]) => b - a)[0]
}
for (let turn = 0; turn < 3; turn++) field = NAMES.map((style) => best(own[style])[1])

const pairs = ([melee, ranged, magic]) => ({
  'ranged against melee': wins(ranged, melee, job.fights), 'magic against melee': wins(magic, melee, job.fights),
  'magic against ranged': wins(magic, ranged, job.fights),
})
const each = (value) => Object.fromEntries(NAMES.map((style, i) => [style, value(style, i)]))
const inSets = NAMES.map((style) => best(choices(style, { set: true })))
console.log(JSON.stringify({
  ...pairs(field),
  points: each((_, i) => field[i].points),
  'own armour': each((_, i) => average(field[i], job.fights)),
  'other armour': each((style) => Object.fromEntries(NAMES.map((name) => STYLES[name].armour).filter((armour) => armour !== STYLES[style].armour)
    .map((armour) => [armour, best(choices(style, { armour }))[0]]))),
  'raid set': each((_, i) => inSets[i][0]),
  'all in raid sets': pairs(inSets.map(([, one]) => one)),
}))
