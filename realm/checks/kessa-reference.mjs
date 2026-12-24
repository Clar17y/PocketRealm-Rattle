// Node 24, offline. Run the pinned claim handler and direct encounter route.
// Only request translation, item serials and persistence belong to the port.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {registerHooks, stripTypeScriptTypes} from 'node:module';
import {resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared} from '../../inventory/pinned.mjs';
import {fixture as outfit} from './outfit-reference.mjs';
import {fixture as upkeep} from './upkeep-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}}});
const game = resolve(values.game ?? fileURLToPath(new URL('../../game/', import.meta.url)));
process.env.GIT_NO_LAZY_FETCH = '1';
process.env.GIT_ALLOW_PROTOCOL = 'none';
const gear = await outfit(game);
const shop = await upkeep(game);
const source = pinned(game, {
  shared,
  durability:['apps/api/src/services/durabilityService.ts',
    'dee9eed9cd19f2388b0427b2cce7746f9639c38e591942e46c6b1701d0eeade1'],
}, {});
const {STARTER_LOADOUT} = await import(source.urls.shared);
const {countCombatHits} = await import(source.urls.durability);
source.close();

// Older fixtures hard-code the game URL. Redirect only those local loaders,
// retaining their git show and digest checks. Supply the equipment service's
// real totals in place of hunt's unarmed stub, without editing any game code.
const loaders = new Set(['../../threat/game.mjs','../../measure/combat.mjs','../../prefixes/game.mjs',
  './wild-reference.mjs','./hunt-reference.mjs'].map(path => new URL(path,import.meta.url).href));
const root = pathToFileURL(game + sep).href.replaceAll("'",'%27');
const hooks = registerHooks({load(url, context, next) {
  const loaded = next(url,context);
  if (!loaders.has(url)) return loaded;
  let source = loaded.source.toString().replace(/new URL\('(?:\.\.\/){1,2}game\//g, () => "new URL('" + root);
  if (url.endsWith('/hunt-reference.mjs')) {
    const marker = 'export const getEquipmentStats = () => ';
    assert.ok(source.includes(marker));
    source = source.replace(marker, marker + 'prisma.totals ?? ');
    source += '\nexport {startZoneCombat,levelFromXp};';
  }
  return {...loaded,source};
}});
const hunt = await import('./hunt-reference.mjs');
hooks.deregister();
const {epoch, playerId, skill, levelFromXp, characterLevelFromXp, prisma, AppError} = hunt;
const {runTemplateCombat} = await import('../../measure/combat.mjs');
const styles = ['melee','ranged','magic'];
const ids = styles.map(name => STARTER_LOADOUT.starterWeaponIds[name]);
const template = kind => gear.templates[kind-1];
for (const [i,name] of styles.entries()) {
  const t = template(41+i);
  assert.deepEqual([t.id,t.requiredSkill,t.requiredLevel,t.slot,t.sellPrice,t.maxDurability],
    [ids[i],name,1,'main_hand',0,70]);
}

// Compile the original schema and route only. A minimal enum parser accepts
// the same three typed requests. Bad transport forms are local HTTP cases.
const route = execFileSync('git',['-C',game,'show',revision+':apps/api/src/routes/player.ts'],{encoding:'utf8'});
assert.equal(createHash('sha256').update(route).digest('hex'),
  '0813a39574a58cdeaee031d4691b1059dff8ae92b229900334835b305a2a0887');
const begin = route.indexOf('const starterWeaponSchema =');
const end = route.indexOf('// GET /api/v1/player/buffs',begin);
assert.ok(begin >= 0 && end > begin);
const register = compileFunction(stripTypeScriptTypes(route.slice(begin,end)),
  ['z','playerRouter','asyncHandler','STARTER_LOADOUT','prisma','AppError']);
let handler;
const z = {enum:choices => choices, object:({weaponType}) => {
  assert.deepEqual(weaponType,styles);
  return {parse(body) {
    if (!weaponType.includes(body.weaponType)) throw new AppError(400,'Style','INVALID_STYLE');
    return body;
  }};
}};
const db = {};
register(z,{post(path,fn) {
  assert.equal(path,'/starter-weapon');
  handler = fn;
}},fn => fn,STARTER_LOADOUT,db,AppError);

async function claim(s, style) {
  const weaponType = styles[style], kind = 41+style;
  const id = 1_000_000_000 + (s.next-1)*1000 + (kind-1)*5 + 1;
  let created, response;
  db.item = {
    findFirst(query) {
      assert.deepEqual(query,{where:{ownerId:playerId,templateId:{in:ids}},select:{id:true}});
      return s.item ? {id:s.item.id} : null;
    },
    create({data,select}) {
      assert.ok(!s.item && !created);
      assert.deepEqual(select,{id:true});
      assert.deepEqual(data,{ownerId:playerId,templateId:ids[style],rarity:'common',quantity:1,
        maxDurability:70,currentDurability:70});
      created = {kind,id,current:data.currentDurability*100,maximum:data.maxDurability,worn:false,stored:false};
      return {id};
    },
  };
  db.itemTemplate = {findUnique(query) {
    assert.deepEqual(query,{where:{id:ids[style]},select:{id:true,maxDurability:true}});
    return template(kind);
  }};
  try {
    await handler({player:{playerId},body:{weaponType}},{json(value) { response = value; }});
  } catch (error) {
    assert.ok(error instanceof AppError && error.status === 400 && !created && !response);
    return error.code;
  }
  assert.deepEqual(response,{success:true,itemId:id,weaponType});
  assert.ok(created);
  s.item = created;
  s.next++;
  s.ranged ??= skill();
  s.magic ??= skill();
  s.legacy = false;
  return null;
}

const levels = s => styles.map(k => levelFromXp(s[k]?.xp ?? 0));
function skills(s) {
  const read = skillType => {
    const row = s[skillType];
    return {skillType,level:levelFromXp(row.xp),xp:BigInt(row.xp),
      dailyXpGained:row.window,lastXpResetAt:new Date(row.reset_at)};
  };
  return {
    findMany:() => styles.map(read),
    findUnique:({where}) => read(where.playerId_skillType.skillType),
    update({where,data}) {
      const row = s[where.playerId_skillType.skillType];
      row.xp = Number(data.xp);
      row.window = data.dailyXpGained;
      if (data.lastXpResetAt) row.reset_at = +data.lastXpResetAt;
      assert.equal(data.level,levelFromXp(row.xp));
    },
  };
}

async function fight(state,mob) {
  const {kind,current,maximum,worn} = state.item;
  assert.ok(worn && current);
  const weapon = template(kind), name = weapon.requiredSkill;
  const {totals} = await gear.stats(0,0,[[kind,1,1,...gear.statNames.map(() => 0)]]);
  const [melee,ranged,magic] = levels(state);
  // The original services share a Prisma singleton. Release it before the
  // independent upkeep fixture reads the log and writes weapon durability.
  let step, hits;
  try {
    step = await hunt.withDraft(state,['fight',{mob},null],async (s,trace) => {
      prisma.totals = totals;
      prisma.playerEquipment.findUnique = () => ({item:{template:weapon}});
      prisma.playerSkill = skills(s);
      let rounds;
      prisma.combat = (a,b,options) => {
        assert.equal(a.perActionScaling.weaponRequiredSkill,name);
        assert.deepEqual(a.perActionScaling.skillLevels,{melee,ranged,magic});
        const {attack,rangedPower,magicPower} = totals;
        assert.deepEqual(a.perActionScaling.weaponPower,{attack,rangedPower,magicPower});
        s.last = [epoch,mob,trace.prefix,a.stats.hp,a.stamina,a.mana,melee,trace.enemy,s.seed,s.gold];
        s.history = {kind,ranged,magic};
        const result = runTemplateCombat(a,b,options);
        hits = countCombatHits(result.log);
        rounds = Array(result.totalRounds);
        for (const e of result.log) {
          if (e.combatantAAction) rounds[e.round-1] = [e.round,e.combatantAHpAfter,e.combatantBHpAfter];
        }
        rounds[rounds.length-1] = [result.totalRounds,result.combatantAHpRemaining,result.combatantBHpRemaining];
        return result;
      };
      const {combat,rewards,pendingLootSessionId} = await hunt.startZoneCombat({
        player:{playerId,username:'Player'},body:{zoneId:hunt.zoneId,mobTemplateId:hunt.mobs[mob].id},
      });
      assert.deepEqual([combat.attackSkill,combat.outcome,pendingLootSessionId,trace.charges],
        [name,'victory',null,1]);
      assert.equal(rewards.skillXpGrants.length,1);
      const [grant] = rewards.skillXpGrants;
      assert.deepEqual([grant.skillType,grant.newTotalXp,grant.characterXpAfter],
        [name,s[name].xp,s.character_xp]);
      s[name].points += grant.skillPointsGained;
      s.last.push(grant.boostedXpAfterEfficiency,grant.characterXpGain);
      return {name,rounds};
    });
  } finally {
    for (const key of Object.keys(prisma)) delete prisma[key];
  }
  assert.equal(step.code,null);
  const {stored} = step;
  [stored.item.current] = await shop.wear(kind,current,maximum,hits.playerHitsLanded,
    hits.mobHitsLanded,Number(stored.last[2] !== 0));
  assert.ok(stored.item.current < current);
  return step;
}

const games = [];
const starter = 'starter-weapon', duplicate = 'ALREADY_CLAIMED';
function campaign(group,initial) {
  let s = structuredClone(initial);
  const steps = [];
  games.push({group,initial,steps});
  async function post(action, fields={}, expected=null, restart=false) {
    const form = {rev:s.rev,...fields}, before = structuredClone(s);
    const step = {action,form,restart};
    const item = s.item;
    let code = null;
    if (form.rev !== s.rev) code = 'STALE_FORM';
    else if (action === starter) {
      code = Number.isInteger(form.style) ? await claim(s,form.style) : 'INVALID_FORM';
    } else if (action === 'fight') {
      const {stored,result} = await fight(s,form.mob);
      s = stored;
      step.kill = result;
    } else if (action === 'recover') {
      // The hunt fixture opens empty workshop and hunt rows in its draft.
      // Recovery only publishes the changed player fields.
      const result = await hunt.submit(s,['recover',{},null]);
      assert.equal(result.code,null);
      for (const key of Object.keys(s)) s[key] = result.stored[key];
      for (const key of Object.keys(prisma)) delete prisma[key];
    } else if (action === 'unequip') {
      assert.ok(item.worn && form.slot === 101);
      item.worn = false;
    } else if (action === 'equip') {
      if (item?.id !== form.item) code = 'NOT_FOUND';
      else if (s.recovery) code = 'IS_RECOVERING';
      else {
        assert.equal(await gear.equip(item.kind,1,characterLevelFromXp(s.character_xp),...levels(s),1,1),'OK');
        item.worn = true;
      }
    } else if (action === 'sell-gear') {
      assert.ok(!s.zone && !item.worn && !item.stored && form.item === item.id);
      const [price] = await shop.price(item.kind,item.current,item.maximum,1);
      if (!price) code = 'NOT_SELLABLE';
    } else {
      assert.deepEqual([form.item,form.quantity],[item.id+18,1]);
      if (action === 'discard') {
        assert.equal(form.stash,Number(item.stored));
        if (item.worn) code = 'ITEM_EQUIPPED';
        else delete s.item;
      } else {
        assert.ok(!s.zone && !item.worn);
        assert.equal(action,item.stored ? 'withdraw' : 'deposit');
        item.stored = !item.stored;
      }
    }
    assert.equal(code,expected,group+' '+action+' '+JSON.stringify(form)+' got '+code);
    step.code = code;
    if (code) assert.deepEqual(s,before);
    else {
      if (!['fight','recover'].includes(action)) s.rev++;
      assert.equal(s.rev,before.rev+1);
      step.after = structuredClone(s);
    }
    steps.push(step);
    return s;
  }
  const retry = () => {
    const {action,form} = steps.at(-1);
    return post(action,form,'STALE_FORM',true);
  };
  return {post,retry};
}

function town(legacy=false) {
  return {legacy,next:1,rev:legacy ? 37 : 0,turns:legacy ? 1000 : 86400,carry:0,turn_at:epoch,
    champion_until:0,hp:legacy ? 35 : 0,hp_at:epoch,stamina:18,stamina_at:epoch,mana:5,mana_at:epoch,
    recovery:legacy ? 0 : 125,bout:[0,0,0,0,0],zone:0,previous:0,discovered_at:0,seed:12345,
    gold:0,character_xp:0,attributes:0,nodes:styles.map(() => ({remaining:0,decayed:0})),
    skills:styles.map(() => skill()),stock:Array(6).fill(0)};
}

await hunt.fixedClock(async () => {
  for (const style of styles.keys()) {
    const {post,retry} = campaign('town-'+styles[style],town(true));
    await post(starter,{},'INVALID_FORM');
    await post(starter,{style:'-1'},'INVALID_FORM');
    await post(starter,{style:3},'INVALID_STYLE');
    const {item:{id}} = await post(starter,{style});
    await retry();
    await post(starter,{style},duplicate);
    await post('sell-gear',{item:id},'NOT_SELLABLE');
    const move = {item:id+18,quantity:1};
    await post('deposit',move);
    await post(starter,{style:(style+1)%3},duplicate,true);
    await post('equip',{item:id});
    await post('discard',{...move,stash:1},'ITEM_EQUIPPED');
    await post('unequip',{slot:101});
    if (style) await post('withdraw',move);
    await post('discard',{...move,stash:Number(!style)});
    await retry();
    await post(starter,{style:(style+1)%3});
    await post('equip',{item:id},'NOT_FOUND',true);
  }
  {
    const {post,retry} = campaign('fallen',town());
    const {item:{id}} = await post(starter,{style:2});
    await post('equip',{item:id},'IS_RECOVERING',true);
    await post('recover');
    await post('equip',{item:id});
    await retry();
  }
  const forest = {...hunt.field(0),next:1,turns:2500,stamina:103,mana:53};
  for (const [style,name] of styles.entries()) {
    const {post,retry} = campaign('forest-'+name,forest);
    const {item:{id}} = await post(starter,{style});
    await post('equip',{item:id});
    await retry();
    await post(starter,{style:(style+2)%3},duplicate);
    const first = await post('fight',{mob:0});
    await retry();
    // Retain that replay but seed both XP totals one below level two.
    // The first kill rolls over an expired window. The second uses level two.
    const near = structuredClone(first);
    const xp = hunt.xpForLevel(2)-1;
    // An idle skill keeps its original reset time through discard and reclaim.
    // The staff also competes with a higher Ranged level at entry.
    near.ranged = skill(name === 'magic' ? hunt.xpForLevel(3) : 0,0,60000);
    near.magic = skill(0,0,120000);
    Object.assign(near,{hp:125,stamina:103,mana:53,seed:0,character_xp:xp,[name]:skill(xp,7000,43200000)});
    const level = campaign('level-'+name,near);
    const upgraded = await level.post('fight',{mob:1});
    assert.deepEqual([upgraded[name].points,upgraded[name].reset_at,upgraded.attributes],[1,epoch,1]);
    await level.post('fight',{mob:1},null,true);
    await level.post('unequip',{slot:101});
    await level.post('discard',{item:id+18,quantity:1,stash:0});
    const replacement = await level.post(starter,{style:(style+1)%3},null,true);
    await level.post('equip',{item:replacement.item.id});
    await level.post('fight',{mob:1},null,true);
    await level.retry();
  }

  // A real pre-claim encounter and an existing, overfull legacy inventory.
  const prior = await hunt.submit(forest,['fight',{mob:0},null]);
  assert.equal(prior.result.outcome,'victory');
  const full = prior.stored;
  full.journey = {progress:5400,exits:0,next_id:4,gear:[25,...Array(19).fill(0)],nodes:[],
    drops:Array(12).fill(0),sites:[{id:3,at:epoch,family:0,size:0,count:2,slots:[1,0,0,1,1,0,0,1]}],
    summary:{at:epoch,offered:100,spent:100,tier:1,before:5300,prior_exits:0,
      skill_xp:0,character_xp:0,lost:0,start_hp:125,end_hp:125},events:[[42,2,3,0,0,2,0,0]]};
  const {post,retry} = campaign('overfull',full);
  await post(starter,{style:1});
  await retry();
});
console.log(JSON.stringify({revision,epoch,games}));
