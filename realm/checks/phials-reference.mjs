import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {pinned} from '../../inventory/pinned.mjs';
import {reference} from './tactics-reference.mjs';
import {services} from './styles-gear.mjs';

// Wire order follows the two workshop stacks, seven world stacks and five
// artisan keys 100000276..100000280. Seed order differs from all three.
export const names = ['Minor Health Potion','Minor Stamina Potion','Health Potion','Greater Health Potion',
  'Resist Potion','Elixir of Power','Mana Potion','Focused Mana Potion','Greater Mana Potion',
  'Cleansing Potion','Stamina Potion','Greater Stamina Potion','Minor Mana Potion','Supreme Mana Potion'];

// Reuse the tactics fixture's pinned imports, stable template IDs and serial
// service boundary. Reopen only the modules needed for the expanded pool.
export async function phials(game = fileURLToPath(new URL('../../game/',import.meta.url))) {
  const {hunt,kit,mobs,actions} = await reference(game);
  const {state,prisma} = await import(services);
  const {urls,close} = pinned(game,{
    items:['packages/database/prisma/seed-data/items.ts',
      '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
    service:['apps/api/src/services/combatOrchestrationService.ts',
      '190f0423c4b0d886004469d425989ac9403b6d982db8ff9e3bd1a14744129bed'],
    potions:['apps/api/src/services/potionService.ts',
      'f5016f623518401c07c6d10db759e86c70569b5aa88cf193f8fb60db93ce1a44'],
    damage:['packages/game-engine/src/combat/damageCalculator.ts',
      'c2f15e960be28eb6a6e658f41bd931b77cbba2255290c2aba70309b64652447b'],
    engine:['packages/game-engine/src/combat/templateCombatEngine.ts',
      'bdae6d8f986f708ef7101d77851ba014dce910294bc805799a6b3f5be89e6a3a'],
    converter:['packages/game-engine/src/combat/mobTemplateConverter.ts',
      '307df903116144d9978986e6eb2c55ed14c9e0598963ab90559d6e9152cffcdb'],
    hp:['packages/game-engine/src/hp/hpCalculator.ts',
      '16bfb723ed681d697220c1e0db24ffd831df6f2a8379467a45a6a091c53289c8'],
  },{});
  const src = {};
  try {
    for (const url of Object.values(urls)) Object.assign(src,await import(url));
  } finally {
    close();
  }
  const gear = await kit([]);
  const items = src.getAllItemTemplates().filter(t => t.itemType === 'consumable');
  const drinks = names.map(name => items.find(t => t.name === name));
  assert.deepEqual(drinks.slice(9).map(t => t.id),['pots.antivenomPotion','pots.staminaPotion',
    'pots.greaterStaminaPotion','pots.minorManaPotion','pots.greaterManaPotion']);
  const ids = actions.map(a => a.id);

  return async function run({mob=0,seed=44,level=20,hp,stamina=100,mana=0,rotation,stock}) {
    // The legacy run supplies the exact same template, caps, regeneration,
    // equipment and probe fields, also checking the old nine-stack wire.
    const legacy = await hunt({gear,profile:[5,0,0,0,0,0],levels:[level,level,level],
      mob,prefix:0,seed,hp,stamina,mana,rotation,stock:stock.slice(0,9)});
    const fields = legacy.request.split('\t');
    assert.equal(fields.length,44+6*rotation.length);
    fields.splice(34,9,...stock);
    const request = ['P14',...fields].join('\t');
    const maxHp = src.calculateMaxHp({vitalityLevel:state.attributes.vitality,equipmentHealthBonus:0});
    const rows = drinks.map((template,id) => ({id,template,quantity:stock[id]}));
    const previous = prisma.item;
    let prep;
    try {
      prisma.item = {findMany({where}) {
        assert.deepEqual(where,{ownerId:'player',inStash:false,template:{itemType:'consumable'}});
        return rows.filter(row => row.quantity);
      }};
      prep = await src.preparePlayerForCombat('player',{maxHp});
    } finally {
      prisma.item = previous;
    }
    assert.equal(prep.potionPool.length,stock.reduce((a,b) => a+b,0));
    const playerStats = src.buildPlayerCombatStats(hp ?? maxHp,maxHp,
      {attackStyle:prep.attackSkill,skillLevel:prep.attackLevel,attributes:state.attributes},gear.equipment);
    const hero = src.buildPlayerTemplateCombatant({playerId:'player',username:'Player',playerStats,
      template:prep.playerTemplate,unlockedActions:prep.unlockedActions,
      perActionScaling:prep.perActionScaling,...prep.resources});
    const foe = src.mobToTemplateCombatant({...mobs[mob],currentHp:mobs[mob].hp});
    let used = 0, cursor = seed, result;
    const random = Math.random;
    try {
      Math.random = () => {
        used++;
        cursor = (Math.imul(cursor,1664525)+1013904223) >>> 0;
        return cursor / 2**32;
      };
      result = src.runTemplateCombat(hero,foe,{combatMode:'pve_open_world',potions:prep.potionPool});
    } finally {
      Math.random = random;
    }
    const {outcome,totalRounds,log,potionsConsumed} = result;
    const consumed = Array(14).fill(0);
    const rounds = Array.from({length:totalRounds},() => ({executed:0,potion:14}));
    for (const e of log) {
      const r = rounds[e.round-1];
      if (e.combatantAAction) {
        r.action = ids.indexOf(e.combatantAAction);
        if (e.actor === 'combatantA') r.executed = 1;
      }
      r.pools = pools(e.combatantAHpAfter,e.combatantAStaminaAfter,e.combatantAManaAfter,e.combatantBHpAfter);
    }
    for (const {round,name,templateId} of potionsConsumed) {
      const i = names.indexOf(name);
      assert.equal(drinks[i].id,templateId);
      assert.equal(rounds[round-1].potion,14);
      rounds[round-1].potion = i;
      assert.ok(++consumed[i] <= stock[i]);
    }
    await src.deductConsumedPotions('player',potionsConsumed,{item:{
      findMany({where}) {
        assert.equal(where.inStash,false);
        assert.equal(where.ownerId,'player');
        return rows.filter(r => r.template.id === where.templateId && r.quantity);
      },
      update({where,data}) { rows[where.id].quantity = data.quantity; },
      delete({where}) { rows[where.id].quantity = 0; },
    }});
    assert.deepEqual(rows.map(r => r.quantity),stock.map((n,i) => n-consumed[i]));
    // The dying second actor still pays after the last log entry.
    const final = pools(result.combatantAHpRemaining,result.combatantAStaminaRemaining,
      result.combatantAManaRemaining,result.combatantBHpRemaining);
    rounds.at(-1).pools = final;
    const head = [{victory:1,defeat:2,draw:3}[outcome],totalRounds,used,cursor,...final];
    const totals = [result.damageByScalingStat,result.resourceCostByScalingStat]
      .flatMap(s => [s.melee,s.ranged,s.magic]);
    const trace = [...head,...totals,...consumed,...rounds.flatMap(r => [...r.pools,r.action,r.executed,r.potion])];
    assert.ok(trace.every(x => x === (x >>> 0)));
    return {request,legacy,trace,rounds,consumed,log,outcome};
  };
}

function pools(hp,stamina,mana,enemy) {
  return [hp,Math.max(0,Math.floor(stamina)),Math.floor(mana),enemy];
}
