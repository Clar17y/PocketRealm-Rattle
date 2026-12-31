// How often a party clears a raid on its first try. The monsters have the numbers of their rows, as on all servers.
import { ACTIONS, G, LIGHT, S, STYLES, THEMES, WARNED, actions, dice, gear, hero, job, rotation, spend } from './rules.mjs'

const C = S.EXPEDITION_CONSTANTS
const theme = structuredClone(THEMES.find((theme) => theme.id === job.theme))
const adds = [theme.regularAdd, theme.casterAdd]
for (const mob of [...theme.trash, ...theme.elites, theme.miniBoss, ...theme.miniBossAdds, theme.finalBoss.mob, ...adds]) {
  const row = job.mobs.find((row) => row.name === mob.name)
  mob.hp = row.hp
  Object.assign(mob.stats, {
    accuracy: row.accuracy, defence: row.defence, magicDefence: row.magic_defence, dodge: row.evasion,
    damageMin: row.damage_min, damageMax: row.damage_max,
  })
}
const summonPool = adds.map((mob, i) => ({
  id: `called-${i}`, mobTemplateId: mob.key, name: mob.name, prefix: null, hp: mob.hp, maxHp: mob.hp,
  stats: { ...mob.stats, hp: mob.hp, maxHp: mob.hp }, actionTemplate: mob.actionTemplate, activeEffects: [],
}))

// Three ways to play. The first hero protects the others, the second one heals or attacks with magic.
const WAYS = {
  'fixed roles': { healer: true }, 'plan with healer': { healer: true, plans: true }, 'plan without healer': { plans: true },
}
const POTION = job.potion

function party({ healer, plans }) {
  return Array.from({ length: job.size }, (_, i) => {
    const style = i === 0 ? 'melee' : i === 1 ? 'magic' : i % 2 ? 'melee' : 'ranged'
    const pieces = gear(style, { shield: i === 0, set: job.inSets })
    const { stats, hp, mana, stamina, skills, attributes, worn, ...self } = hero(style, pieces, spend(style, pieces, 0.5), true)
    const strike = STYLES[style].talent
    const habit = i === 0 ? ['taunt', LIGHT, LIGHT, LIGHT] : i === 1 && healer ? ['heal_ally', strike, LIGHT, LIGHT] : [strike, LIGHT]
    return {
      ...self, playerId: `p${i}`, level: job.level, attackStyle: style, stats, hp, maxHp: hp, mana, maxMana: mana,
      stamina: stamina(0), maxStamina: stamina(1), rested: stamina(0), templateRound: 1, habit: rotation(habit), template: rotation(habit),
      actionDefinitions: actions(habit), availablePotions: plans ? Array(5).fill(POTION) : [], activeEffects: [], threat: 0,
      targetMobId: null, healTargetPlayerId: null,
    }
  })
}

const DANGEROUS = new Set(['Cavern Spider', 'Broodguard', 'Dire Wolf', 'Bandit Assassin', 'Corrupted Treant', 'Knife Thrower',
  'Blighted Spore', 'Venomous Spitter', 'Howling Spirit'])
const once = (id) => rotation([id])
const affords = (hero, id) => hero.mana >= ACTIONS[id].cost.mana && hero.stamina >= ACTIONS[id].cost.stamina

/** A plan: everybody hits the most dangerous foe, blocks announced blows and drinks at about half health. */
function choose(group, foes, warnings) {
  const threat = (foe) => (DANGEROUS.has(foe.name) ? 500 : 0) + (foe.id.startsWith('mob-summon') ? 250 : 0) - foe.hp
  const target = foes.reduce((a, b) => (threat(b) > threat(a) ? b : a)).id
  const holder = group.reduce((a, b) => (b.threat > a.threat ? b : a))
  for (const hero of group) {
    hero.targetMobId = target
    hero.template = hero.habit
    const blow = warnings.find((it) => (it.targetMode === 'aoe' || hero === holder) && (WARNED[it.actionId]?.damageMultiplier ?? 0) >= 2)
    if (blow) {
      const block = WARNED[blow.actionId].damageType === 'magic' ? 'ward' : 'counter'
      hero.template = once(affords(hero, block) ? block : 'defend')
    } else if (hero.hp <= 0.53 * hero.maxHp && hero.availablePotions.length && affords(hero, 'use_hp_potion')
      && !hero.activeEffects.some((effect) => effect.stat === 'potionSickness')) {
      hero.template = once('use_hp_potion')
    }
  }
}

function rest(team) {
  for (const hero of team) {
    for (const [pool, most, part] of [['hp', hero.maxHp, C.REST_HP_REGEN], ['stamina', hero.rested, C.REST_STAMINA_REGEN],
      ['mana', hero.maxMana, C.REST_MANA_REGEN]]) hero[pool] = Math.min(most, hero[pool] + Math.floor(most * part))
    Object.assign(hero, { threat: 0, targetMobId: null, activeEffects: [] })
  }
}

/** One round, and then what the server keeps of each hero. */
function round(group, foes, room, roundNumber) {
  const threatTable = G.initThreatTable(group.map((hero) => hero.playerId))
  threatTable.forEach((entry, i) => { entry.threat = group[i].threat })
  const out = G.resolveRaidRound({
    mobs: foes, participants: group, roundNumber, threatTable, environmentalDotPercent: room.environmentalDotPercent, summonPool,
  })
  out.participantResults.forEach((after, i) => {
    const hero = group[i]
    Object.assign(hero, {
      hp: after.hpAfter, mana: Math.floor(after.manaAfter), stamina: Math.floor(after.staminaAfter),
      activeEffects: after.activeEffectsAfter, templateRound: after.templateRoundAfter, threat: out.threatTableAfter[i].threat,
    })
    for (const { templateId } of after.potionsConsumed)
      hero.availablePotions.splice(hero.availablePotions.findIndex((potion) => potion.templateId === templateId), 1)
  })
  return out
}

function cleared(team, plans) {
  const ids = new Map([...theme.trash, ...theme.elites, theme.miniBoss, ...theme.miniBossAdds, theme.finalBoss.mob, ...adds].map((mob) => [mob.key, mob.key]))
  for (const room of G.generateExpeditionRooms(theme.tier - 1, theme, Math.random, ids)) {
    if (room.roomIndex) rest(team)
    let foes = room.mobs, warnings = []
    for (let number = 1; foes.length; number++) {
      const group = team.filter((hero) => hero.hp > 0)
      // Nobody waits forever for two sides that can't hurt each other.
      if (!group.length || number > 300) return false
      if (plans) choose(group, foes, warnings)
      const out = round(group, foes, room, number)
      // A server stores the room after each round, so a boss gets its own copy of its attacks back.
      for (const foe of out.mobsAfter) if (foe.phaseTemplates) foe.actionTemplate = foe.actionTemplate.slice()
      foes = out.roomCleared ? [] : out.mobsAfter
      warnings = out.roundLog.telegraphs
    }
  }
  return true
}

const result = {}
for (const [way, habits] of Object.entries(WAYS)) {
  let won = 0
  for (let i = 0; i < job.raids; i++) {
    const team = party(habits)
    dice([492871, 985043][i % 2], i >> 1)
    won += cleared(team, habits.plans)
  }
  result[way] = (100 * won) / job.raids
}
console.log(JSON.stringify(result))
