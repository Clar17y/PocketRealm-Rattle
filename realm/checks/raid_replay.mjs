// Node 24. node realm/checks/raid_replay.mjs (PROBE | --reference-only) [--game PATH]
// Every expected answer is what the pinned services did to their tables.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {fixture, next, source_sha256} from './raid-reference.mjs';

const NOW = 1_800_000_000_000, PAUSE = 64_800_000, WEEK = 604_800_000;
const ID = '00000000-0000-4000-8000-000000000001', MISSING = '00000000-0000-4000-8000-000000000002';
const ME = 'p-1', HOME = 'guild-a', AWAY = 'guild-b';
const STATES = ['','recruiting','in_progress','completed','failed'];
const KINDS = ['trash','elite','mini_boss','event','final_boss'];
const ROLES = [null,'member','officer','leader'];
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const bytes = lines => Buffer.from(lines.join('\n')+'\n');

export async function corpus(game) {
  const f = await fixture(game);
  const E = f.constants.EXPEDITION_CONSTANTS;
  const inputs = [], outputs = [], coverage = {};
  let seed = 12345;
  const fresh = () => seed = next(seed ^ 0x5bd1e995);
  function ask(verb, fields, reply) {
    inputs.push([verb,...fields.map(v => typeof v === 'boolean' ? +v : v)].join('\t'));
    outputs.push(String(reply));
    coverage[verb] = (coverage[verb] ?? 0)+1;
  }
  const rows = f.rows;
  const officer = role => role === 'officer' || role === 'leader';
  const mob = (id,hp = 10) => ({id,mobTemplateId:'t',name:id,prefix:null,hp,maxHp:10,stats:{},actionTemplate:[],activeEffects:[]});
  const room = (kind,n = 1) => ({roomType:KINDS[kind],mobs:Array.from({length:n},(_,i) => mob('m'+i))});

  function scene({role = 'leader',guild = HOME,level = 50,turns = 1000,zone = null,tokens = 0} = {}) {
    f.reset();
    rows.guild.push({id:HOME,treasuryTurns:0,xp:0},{id:AWAY,treasuryTurns:0,xp:0});
    rows.player.push({id:ME,username:'One',characterLevel:level,expeditionTokens:tokens,currentZoneId:zone,isBot:false,activeEncounterSiteId:null});
    rows.turnBank.push({playerId:ME,currentTurns:turns,regenProgress:0,lastRegenAt:new Date(NOW)});
    if (role) rows.guildMember.push({playerId:ME,guildId:guild,role});
  }
  function expedition(status, {tier = 1,kinds = [0,0,0,1,4],at = NOW,...more} = {}) {
    const row = {id:ID,guildId:HOME,tier,themeId:'spider_nest',status:STATES[status],currentRoom:0,totalRooms:kinds.length,
      roomDefinitions:kinds.map(k => room(k)),roundNumber:0,nextRoundAt:at === null ? null : new Date(at),launchedBy:ME,
      wipeCount:0,completedAt:null,startedAt:new Date(NOW),roundSummaries:null,expeditionAttemptLogs:null,...more};
    rows.guildExpedition.push(row);
    return row;
  }
  function party(n, change = () => ({})) {
    for (let i = 1; i <= n; i++) {
      const id = 'p-'+i;
      if (i > 1) rows.player.push({id,username:'N'+i,characterLevel:50,expeditionTokens:0,isBot:false});
      rows.guildExpeditionMember.push({id:'s-'+i,expeditionId:ID,playerId:id,currentHp:50,currentStamina:50,currentMana:20,
        maxHp:105,maxStamina:103,maxMana:53,templateRound:1,activeEffects:[],threatValue:4,isKnockedOut:false,
        totalDamage:0n,totalHealing:0n,roomDamage:9n,roomHealing:2n,targetMobId:'m0',healTargetPlayerId:null,
        tokensEarned:0,signedUpAt:new Date(NOW),...change(i)});
    }
  }
  const row = () => rows.guildExpedition.find(e => e.id === ID);
  const step = (e = row()) => [STATES.indexOf(e.status),e.currentRoom,e.wipeCount,e.nextRoundAt ? +e.nextRoundAt : 0].join('\t');
  const snapshot = () => JSON.stringify(rows,(_,v) => typeof v === 'bigint' ? v+'n' : v);
  // A refusal must leave every table alone.
  async function attempt(work, word) {
    const before = snapshot();
    const r = await f.at(NOW,work,word);
    if (r.code !== 'OK') assert.equal(snapshot(),before);
    return r;
  }
  const described = (theme,rooms) => {
    const names = f.enemies(theme).map(m => m.name);
    return rooms.map(r => `${KINDS.indexOf(r.roomType)}:${+(r.environmentalDotPercent > 0)}:${r.mobs.map(m => names.indexOf(m.name)).join(',')}`).join('\t');
  };
  const theme = id => f.themes.find(t => t.id === id);

  // Launches: every order of refusals and each limit on both sides.
  for (const tier of [0,1,2,3,4]) for (const role of ROLES) for (const active of [0,1,2])
    for (const until of [null,-1,0,1]) for (const last of [null,-1,0,1]) for (const short of [1,0]) {
      const cost = E.TREASURY_COST_BY_TIER[tier-1] ?? 50_000;
      scene({role});
      rows.guild[0].treasuryTurns = cost-short;
      // Someone else's lockout, another tier's and another guild's pause never matter.
      rows.expeditionCooldown.push({playerId:'p-2',tier,expiresAt:new Date(NOW+WEEK)},{playerId:ME,tier:tier+1,expiresAt:new Date(NOW+WEEK)});
      if (until !== null) rows.expeditionCooldown.push({playerId:ME,tier,expiresAt:new Date(NOW+until)});
      expedition(4,{id:'old-b',guildId:AWAY,completedAt:new Date(NOW),at:null});
      if (last !== null) expedition(last ? 3 : 4,{id:'old-a',completedAt:new Date(NOW-PAUSE+last),at:null});
      if (active) expedition(active);
      const word = fresh();
      const r = await attempt(() => f.services.main.launchExpedition(ME,tier),word);
      ask('LAUNCH',[tier,!!role,officer(role),!!active,until === null ? 0 : NOW+until,last === null ? 0 : NOW-PAUSE+last,NOW,cost-short],r.code);
      if (r.code !== 'OK') continue;
      const made = rows.guildExpedition.at(-1);
      assert.deepEqual([made.status,+made.nextRoundAt,made.launchedBy,rows.guild[0].treasuryTurns,rows.guildExpeditionMember.length],
        ['recruiting',NOW+E.SIGNUP_WINDOW_MS,ME,0,0]);
      ask('THEME',[next(word)],f.themes.findIndex(t => t.id === made.themeId));
      ask('ROOMS',[tier,next(word)],r.word+'\t'+described(theme(made.themeId),made.roomDefinitions));
    }

  // Layouts of every theme and tier, straight from the generator.
  for (const t of f.themes) for (const tier of [1,2,3]) for (let i = 0; i < 250; i++) {
    const word = fresh();
    const r = await f.at(NOW,() => f.generate(tier-1,t,Math.random,new Map()),word);
    ask('ROOMS',[tier,word],r.word+'\t'+described(t,r.value));
  }

  for (const found of [true,false]) for (const status of [1,2,3,4]) for (const guild of [HOME,AWAY,null])
    for (const tier of [1,2,3]) for (const below of [1,0]) for (const signed of [true,false])
      for (const recovering of [true,false]) for (const turns of [299,300,301]) {
        const level = E.LEVEL_REQUIREMENT_BY_TIER[tier-1]-below;
        scene({role:guild && 'member',guild,level,turns});
        if (found) expedition(status,{tier});
        if (found && signed) party(1);
        if (recovering) f.state.recovering.add(ME);
        const r = await attempt(() => f.services.main.signUpForExpedition(ID,ME));
        ask('SIGNUP',[found,found ? status : 0,guild === HOME,level,tier,signed,recovering,turns],r.code);
        if (r.code !== 'OK') continue;
        const m = rows.guildExpeditionMember.at(-1);
        assert.deepEqual([rows.turnBank[0].currentTurns,m.currentHp,m.currentStamina,m.currentMana,m.maxHp,m.maxStamina,m.maxMana],
          [turns-300,105,103,53,105,103,53]);
      }

  const fights = result => input => ({
    mobsAfter:result === 'cleared' ? [] : input.mobs,
    participantResults:input.participants.map(p => ({playerId:p.playerId,damageDealt:3,healingDone:1,potionsConsumed:[],
      hpAfter:result === 'dead' ? 0 : p.hp,staminaAfter:p.stamina,manaAfter:p.mana,templateRoundAfter:p.templateRound+1,
      activeEffectsAfter:[],isDead:result === 'dead'})),
    threatTableAfter:input.threatTable,roundLog:{},roomCleared:result === 'cleared',allPlayersDead:result === 'dead',
  });

  // Commands of officers go through the routes that check them.
  const commands = [
    () => f.call('POST /:id/force-round',ME,{id:ID}), () => f.call('POST /:id/auto-resolve',ME,{id:ID}),
    () => f.call('POST /:id/abandon',ME,{id:ID}),
  ];
  for (const found of [true,false]) for (const status of [1,2,3,4]) for (const role of ROLES) for (const guild of [HOME,AWAY]) {
    const member = !!role && guild === HOME;
    for (const count of [0,1,2,5]) {
      scene({role,guild});
      if (found) { expedition(status); party(count); }
      const r = await attempt(() => f.call('POST /:id/force-start',ME,{id:ID}));
      ask('START',[found ? status : 0,member,officer(role),count],r.code);
      if (r.code === 'OK') assert.equal(step(),[2,0,0,NOW+120_000].join('\t'));
    }
    for (const [what,run] of commands.entries()) for (const round of [0,1,2]) {
      scene({role,guild});
      if (found) { expedition(status,{roundNumber:round}); party(3); }
      f.state.round = fights('goes on');
      const r = await attempt(run,fresh());
      ask('COMMAND',[what,found,member,officer(role),found ? status : 0,round],r.code);
      if (r.code === 'OK' && what === 2) {
        assert.equal(step(),[4,0,0,0].join('\t'));
        assert.equal(+row().completedAt,NOW);
        assert.deepEqual(rows.expeditionCooldown.map(c => [c.playerId,c.tier,+c.expiresAt]),[1,2,3].map(i => ['p-'+i,1,NOW+WEEK]));
      }
    }
  }

  for (const found of [true,false]) for (const status of [1,2,3,4]) for (const signed of [true,false]) for (const out of [true,false]) {
    const setup = other => {
      scene();
      if (!found) return;
      expedition(status);
      rows.guildExpedition[0].roomDefinitions[0].mobs.push(mob('fallen',0));
      rows.guildExpedition[0].roomDefinitions[1].mobs = [mob('later')];
      party(2,i => i === 1 ? {isKnockedOut:out} : other);
      if (!signed) rows.guildExpeditionMember.shift();
    };
    const first = [found,found ? status : 0,found && signed,!out];
    for (const [choice,living] of [[null,false],['m0',true],['fallen',false],['later',false],['nobody',false]]) {
      setup();
      const r = await attempt(() => f.call('PATCH /:id/target',ME,{id:ID},{targetMobId:choice}));
      ask('TARGET',[...first,choice === null,living],r.code);
      if (r.code === 'OK') assert.equal(rows.guildExpeditionMember[0].targetMobId,choice);
    }
    for (const [choice,known,standing,other] of [[null,false,false,{}],['p-2',true,true,{}],['p-2',true,false,{isKnockedOut:true}],
      ['p-2',true,false,{currentHp:0}],['p-9',false,false,{}]]) {
      setup(other);
      const r = await attempt(() => f.services.main.setHealTarget(ID,ME,choice));
      ask('PATIENT',[...first,choice === null,known,standing],r.code);
      if (r.code === 'OK') assert.equal(rows.guildExpeditionMember[0].healTargetPlayerId,choice);
    }
  }

  // The clock: the timer's own entry point decides whether a step is due.
  for (const status of [1,2,3,4]) for (const late of [-WEEK,-1,0,1,WEEK]) for (const all of [false,true]) {
    scene();
    expedition(status,{at:NOW-late});
    party(5);
    f.state.round = fights('goes on');
    const before = snapshot();
    const {rounds} = f.services;
    await f.at(NOW,() => all ? rounds.checkAndResolveExpeditionRounds(null) : rounds.resolveDueExpeditionStep(ID,null));
    ask('DUE',[status,NOW-late,NOW],+(snapshot() !== before));
    if (snapshot() !== before) assert.equal(+row().nextRoundAt,NOW+120_000); // One step, however late.
  }
  for (const signed of [true,false]) for (const status of [1,2,3,4]) {
    scene();
    expedition(status);
    if (signed) party(1);
    const {code} = await f.at(NOW,() => f.services.lockout.checkActivityLockout(ME));
    ask('ENGAGED',[status,signed],+(code === 'EXPEDITION_LOCKED'));
  }
  for (const count of [0,1,4,5,6,63,64]) for (let kind = 0; kind < 5; kind++) for (const wipes of [0,1,2]) {
    scene();
    expedition(1,{kinds:[kind,0],wipeCount:wipes});
    party(count);
    await f.at(NOW,() => f.services.rounds.resolveDueExpeditionStep(ID,null));
    ask('WINDOW',[count,kind,wipes,NOW],step());
    assert.equal(rows.expeditionCooldown.length,0);
    if (row().status === 'failed') assert.equal(+row().completedAt,NOW);
  }

  // Rooms: what follows from the end of a round, forced, due or resolved at once.
  const layouts = {1:[0,1,0,0,4],2:[0,2,0,1,0,4],3:[3,0,1,2,0,1,0,4]};
  const paid = id => rows.player.find(p => p.id === id).expeditionTokens;
  for (const tier of [1,2,3]) for (const at of layouts[tier].keys()) for (const instant of [false,true]) for (const count of [1,3,64]) {
    const kinds = layouts[tier], wipes = at % 3;
    scene();
    expedition(2,{tier,kinds,currentRoom:at,wipeCount:wipes});
    const pools = i => [i*7 % 141,i*11 % 131,i*5 % 61];
    party(count,i => ({currentHp:Math.max(1,pools(i)[0]),currentStamina:pools(i)[1],currentMana:pools(i)[2],isKnockedOut:i > 1 && i % 3 === 0}));
    f.state.round = fights('cleared');
    const {code} = await f.at(NOW,commands[+instant]);
    assert.equal(code,'OK');
    ask('CLEARED',[at,kinds.length,wipes,NOW],step());
    const last = at === kinds.length-1;
    // Everyone gets one equal share, also those who were knocked out.
    const shares = new Set(rows.guildExpeditionMember.map(m => paid(m.playerId)));
    assert.equal(shares.size,1);
    const [share] = shares, room = E.TOKENS_PER_ROOM[KINDS[kinds[at]]]*E.TOKEN_TIER_MULTIPLIER[tier-1];
    const extra = instant ? Math.floor(room*E.AUTO_RESOLVE_TOKEN_BONUS_PERCENT) : 0;
    ask('TOKENS',[kinds[at],tier],room+'\t'+Math.floor(room*E.AUTO_RESOLVE_TOKEN_BONUS_PERCENT));
    if (last) ask('COMPLETION',[tier,...kinds],share-room-extra);
    else assert.equal(share,room+extra);
    assert.equal(rows.guild[0].xp,last ? 125 : 25);
    assert.deepEqual(rows.expeditionCooldown.map(c => [c.tier,+c.expiresAt]),last ? Array(count).fill([tier,NOW+WEEK]) : []);
    if (last) { assert.equal(+row().completedAt,NOW); continue; }
    for (const [i,m] of rows.guildExpeditionMember.entries()) {
      const [hp,stamina,mana] = pools(i+1);
      ask('REST',[Math.max(1,hp),105,20],m.currentHp);
      ask('REST',[stamina,103,30],m.currentStamina);
      ask('REST',[mana,53,30],m.currentMana);
      assert.deepEqual([m.isKnockedOut,m.threatValue,m.targetMobId,m.roomDamage,m.roomHealing],[false,0,null,0n,0n]);
    }
  }
  for (const tier of [1,2,3]) for (const wipes of [0,1,2]) for (const at of [0,3]) for (const instant of [false,true]) {
    scene();
    expedition(2,{tier,kinds:layouts[tier],currentRoom:at,wipeCount:wipes,themeId:f.themes[wipes].id});
    party(4);
    f.state.round = fights('dead');
    const word = fresh();
    const r = await f.at(NOW,commands[+instant],word);
    assert.equal(r.code,'OK');
    ask('WIPED',[at,wipes,NOW],step());
    assert.equal(paid(ME),0);
    if (wipes === 2) {
      assert.equal(r.used,0);
      assert.equal(rows.guildExpeditionMember.length,4);
      assert.deepEqual(rows.expeditionCooldown.map(c => [c.tier,+c.expiresAt]),Array(4).fill([tier,NOW+WEEK]));
    } else {
      // New rooms of the same theme, no theme draw, nobody signed up any more.
      ask('ROOMS',[tier,word],r.word+'\t'+described(f.themes[wipes],row().roomDefinitions));
      assert.equal(rows.guildExpeditionMember.length,0);
      assert.equal(rows.expeditionCooldown.length,0);
    }
  }

  for (const [i,item] of [...f.shop.entries(),[15,{id:'nothing',tokenCost:80}]]) {
    if (i < 5) ask('PRICE',[i],item.tokenCost);
    for (const short of [1,0]) for (const zone of ['town','wild',null]) for (const used of [9,10,11]) for (const template of [true,false]) {
      const tokens = item.tokenCost-short;
      scene({zone,tokens});
      rows.zone.push({id:'town',zoneType:'town'},{id:'wild',zoneType:'wild'});
      f.state.inventory = {usedSlots:used,capacity:10};
      if (template) rows.itemTemplate.push({id:'t',name:item.name,maxDurability:100});
      const r = await attempt(() => f.services.shop.purchaseShopItem(ME,item.id));
      ask('PURCHASE',[i,tokens,zone === 'town',used,10,template],r.code);
      if (r.code !== 'OK') continue;
      const [bought] = rows.item;
      assert.deepEqual([paid(ME),bought.rarity,bought.isSoulbound,bought.maxDurability,bought.currentDurability,bought.quantity,bought.bonusStats],
        [0,'epic',true,200,200,1,item.stats]);
    }
  }
  return {inputs,outputs,coverage};
}

function difference(inputs, expected, actual) {
  if (expected.equals(actual)) return null;
  const [a,b] = [expected,actual].map(x => x.toString().split('\n'));
  const i = a.findIndex((line,n) => line !== b[n]);
  return `line ${i+1}: ${inputs[i]} expected ${a[i]} got ${b[i]}`;
}

const {values,positionals} = parseArgs({allowPositionals:true,options:{game:{type:'string'},'reference-only':{type:'boolean'}}});
if (process.argv[1]?.endsWith('raid_replay.mjs')) {
  const {inputs,outputs,coverage} = await corpus(values.game);
  const expected = bytes(outputs);
  // The comparison itself has to notice every kind of damage.
  const damaged = [bytes(outputs.with(7,'x')),bytes(outputs.slice(0,-1)),bytes([...outputs,'OK']),
    expected.subarray(0,-1),Buffer.from(expected.toString().replaceAll('\n','\r\n'))];
  for (const d of damaged) assert.notEqual(difference(inputs,expected,d),null);
  if (!values['reference-only']) {
    const run = spawnSync(positionals[0],{input:bytes(inputs),maxBuffer:1<<28});
    assert.equal(run.status,0,run.stderr?.toString());
    assert.equal(difference(inputs,expected,run.stdout),null);
  }
  console.log(JSON.stringify({revision,compared:!values['reference-only'],rows:inputs.length,...coverage,
    source_sha256,input_sha256:hash(bytes(inputs)),output_sha256:hash(expected),
    observed:'Pinned launch, sign-up, command, target, clock, transition, loot and shop services on tables in memory.',
    supplied:'Clock, draws, outcome of each round, skills, turns and inventory use.'}));
}
