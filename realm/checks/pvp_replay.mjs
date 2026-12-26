// Node 24. node realm/checks/pvp_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';
import {revision} from '../../inventory/pinned.mjs';
import {reference,source_sha256} from './pvp-reference.mjs';
import {TROPHIES,fixture as trader,world} from './vex-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
const now = 1700000000000, last32 = 2**32-1;
const range = (from,to,step = 1) => Array.from({length:Math.floor((to-from)/step)+1},(_,i) => from+i*step);
const codes = {ENCOUNTER_SITE_LOCKED:1,EXPEDITION_LOCKED:2,SELF_CHALLENGE:3,IS_RECOVERING:4,NO_HP:5,
  NOT_IN_TOWN:6,INSUFFICIENT_LEVEL:7,ON_COOLDOWN:8,NOT_FOUND:9,TARGET_INSUFFICIENT_LEVEL:10,
  OUT_OF_BRACKET:11,INSUFFICIENT_TURNS:12};
const scoutCodes = {ENCOUNTER_SITE_LOCKED:1,EXPEDITION_LOCKED:2,IS_RECOVERING:3,NOT_IN_TOWN:4,NOT_FOUND:5,
  INSUFFICIENT_TURNS:6};
const sparCodes = {NOT_FOUND:1,IS_RECOVERING:2,BLOCKED:3,INSUFFICIENT_TURNS:4};
const code = (table,{refused,message}) => {
  if (!refused) return 0;
  assert.ok(table[refused],refused+' '+message);
  return table[refused];
};
// Every subset of these flags, first flag fastest.
const every = n => range(0,2**n-1).map(bits => range(0,n-1).map(i => !!(bits & 1 << i)));

// One slot is normal, condition, pool, threshold, then, effect (dash = absent).
const slots = (...xs) => xs.map(x => typeof x === 'number' ? [x,0,0,0,50,'-'] : x);
const below = (pool,pct,yes,no) => [no,1,pool,pct,yes,'-'];
const above = (pool,pct,yes,no) => [no,2,pool,pct,yes,'-'];
const effect = (kind,name,yes,no) => [no,kind,0,0,yes,name];

async function corpus(game) {
  const ref = await reference(game);
  const {kit,actions,templates,person,group,poolBits} = ref;
  const inputs = [], outputs = [], marks = {};
  const count = {fights:0,traded:0,rounds:0,draws:0,used:0,victories:0,defeats:0,limitDraws:0,knockoutDraws:0,
    attackerFirst:0,defenderFirst:0,critical:0,magic:0,leech:0,exhausted:0,pinned:0,avoidedCounter:0,
    avoidedWard:0,limited:0,immune:0,refreshed:0,revived:0,swallowed:0,survivedZero:0,paidLate:0,lowPools:0,unlockedOnly:0,settled:0,
    unfinishedCredit:0,clamped:0,challenges:0,admitted:0,scouts:0,spars:0,ladders:0,widened:0,
    clocks:0,escapes:0,clean:0,reports:0,savedDraws:0,savedVictories:0,savedDefeats:0,savedEscapes:0};
  const kinds = {}, acted = [new Set(),new Set()];
  const add = (request,answer) => {
    inputs.push(request.join('\t'));
    outputs.push('OK\t'+answer.join('\t'));
  };

  const bare = await kit([]), old = await kit([1,2,3,4]);
  const kits = [bare,old,await kit([3,7,13,24,27,36]),await kit([41]),await kit([42]),await kit([43]),
    await kit([33,14,28,34,8,16,17,18,5,26]),await kit([30,24,28,36,3,7,15,23,5,19]),
    await kit([32,24,28,36,3,7,15,9]),await kit([4,1,2,3],[4]),await kit([42,14],[42]),await kit([43,24],[43,24])];
  // Goods from Vex. His original purchase sets the stone, and a piece whose
  // stone works is recorded 130 above its own number.
  const vex = await trader(game), stones = {};
  for (const kind of range(33,36)) {
    const offer = kind < 35 ? 4 : 5, target = vex.piece(kind,{bonusStats:null});
    const store = world(9999,[target,...vex.trophies(TROPHIES[offer%2],[9,0,0])]);
    assert.ok((await vex.buy(store,vex.keys[offer],target.id)).result);
    stones[kind] = store.items.find(p => p.id === target.id).bonusStats;
  }
  const trades = [];
  for (const kinds of [[33,34,137],[35,36,138],[33,36,138,8,16,17,18,5]]) {
    const gear = await kit(kinds,[],stones);
    trades.push({...gear,codes:gear.worn.map(kind => stones[kind] ? kind+130 : kind)});
  }
  // Vitality, Strength, Dexterity, Intelligence, Luck, Evasion.
  const profiles = [[104,0,0,0,0,0],[0,0,0,0,0,104],[5,99,0,0,0,0],[5,0,99,0,0,0],[5,0,0,99,0,0],
    [17,21,12,14,19,20],[20,0,0,0,84,0],[40,0,0,0,0,40],[60,20,0,0,0,24]];
  const novice = [1,1,1], cap = [100,100,100], veteran = [85,93,97];
  const mixed = [slots(12,23,34,0),slots(26,26,26,0,4),slots(13,24,15,30,44),
    slots(16,effect(3,'Battle Cry',17,0),27,effect(5,'Eagle Eye',27,23),19),slots(45,39,48,49,47,36,42),
    slots(35,38,29,33,34,43),slots(below(0,65,6,10),above(1,25,2,7),below(2,50,8,46),11,0),
    slots(effect(6,'Potion Sickness',11,0),effect(4,'Potion Sickness',34,10),6,7,8),
    slots(effect(7,'-',9,41),effect(8,'-',9,5),4,21,32),
    slots(3,above(1,10,0,3),above(2,10,34,3),below(1,20,7,23)),slots(10,11,6,8,7,9,0),
    slots(26,24,45,44,26,34),slots(16,27,39,48,11,49,12),slots(below(0,100,6,0),below(2,80,8,34),above(1,25,23,7),13,15),
    slots(4,5,3),slots(29,37,40,28,0),slots(effect(4,'Pinned',5,4),26,effect(8,'-',36,34))];

  // A friendly spar gives the whole fight without an escape draw. It also
  // proves that nothing but turns and one letter changes.
  async function fight(a,b,seed,limits = {}) {
    const g = group({now,seed,members:[a,b],friends:[[1,2]]}), before = JSON.stringify(g.state);
    const {result,fight:raw,crash,refused} = await g.spar(1,1);
    if (crash) throw crash;
    assert.ok(result && raw,refused);
    assert.equal(JSON.stringify(g.state),before);
    assert.deepEqual([g.spent,g.letters.length],[[200],1]);
    const {cursor,used} = g.stream(), log = result.combat.log, rows = ref.events(log);
    const damage = [0,0], hits = ref.hits(raw.log);
    for (const e of log) if (e.damage) damage[Number(e.actor === 'combatantB')] += e.damage;
    const outcome = {draw:0,victory:1,defeat:2}[raw.outcome];
    const [[hpA,staminaA,manaA],[hpB,staminaB,manaB]] = ['A','B'].map(side =>
      ['Hp','Stamina','Mana'].map(pool => raw['combatant'+side+pool+'Remaining']));
    assert.deepEqual([result.attackerHpRemaining,result.defenderHpRemaining],[hpA,hpB]);
    add(['FIGHT',...a.words,a.hp,a.stamina,a.mana,...b.words,seed],[outcome,raw.totalRounds,cursor,rows.length,
      hpA,poolBits(staminaA),poolBits(manaA),hits.playerHitsLanded,damage[0],
      hpB,poolBits(staminaB),poolBits(manaB),hits.mobHitsLanded,damage[1],...rows.flat()]);
    tally(raw,rows,{a,b,outcome,used,staminaA,manaA,staminaB,manaB,...limits});
    return {raw,rows,used,outcome,line:inputs.length-1};
  }
  function tally(raw,rows,{outcome,used,staminaA,manaA,staminaB,manaB}) {
    count.fights++;
    count.rounds += raw.totalRounds;
    count.used += used;
    count[['draws','victories','defeats'][outcome]]++;
    if (!outcome) count[raw.combatantAHpRemaining ? 'limitDraws' : 'knockoutDraws']++;
    const last = rows.at(-1), effects = [new Map(),new Map()];
    if (last[at.stamina] !== poolBits(staminaA) || last[at.mana] !== poolBits(manaA) ||
      last[at.stamina2] !== poolBits(staminaB) || last[at.mana2] !== poolBits(manaB)) count.paidLate++;
    let hp = [];
    for (const e of rows) {
      const [kind,,side,action,exhausted,pinned,,,critical,magic,healed] = e;
      kinds[kind] = (kinds[kind] ?? 0)+1;
      if (action < 50) acted[side].add(action);
      if (kind === 'Hit' && healed) count.leech++;
      count.critical += critical;
      count.magic += magic;
      count.exhausted += exhausted;
      count.pinned += pinned;
      if (kind === 'Avoided') {
        const stance = rows.find(r => r[at.round] === e[at.round] && r[at.side] === 1-side && [4,5].includes(r[at.action]));
        count[stance[at.action] === 5 ? 'avoidedWard' : 'avoidedCounter']++;
      }
      const name = e[at.effect], after = [e[at.hp],e[at.hp2]];
      if (kind === 'Spell' && actions[action].effect && name === '-') count.limited++;
      if (kind === 'Hit' && action === 26 && name === '-') count.immune++;
      if (name !== '-' && kind !== 'Harm' && kind !== 'Cure') {
        const lasting = effects[e[at.target]];
        if (lasting.get(name) >= e[at.round]) count.refreshed++;
        lasting.set(name,e[at.round]+e[at.duration]-1);
      }
      if (kind === 'Cure' && hp[side] === 0 && after[side]) count.revived++;
      hp = after;
    }
    const lead = rows.find(e => e[0] !== 'Recovery');
    count[lead[2] ? 'defenderFirst' : 'attackerFirst']++;
  }

  // Every action on both sides, paid, short of each pool and locked.
  const targets = [slots(0,1,2),slots(4),slots(5),slots(26,45),slots(30,21,36),slots(3)];
  let seed = 0x5eed;
  const word = () => (seed = (Math.imul(seed,1664525)+1013904223) >>> 0);
  for (const [id,{cost}] of actions.entries()) {
    const rotation = slots(id,0);
    for (const [i,target] of targets.entries()) {
      const b = person({gear:kits[(id+i)%kits.length],profile:profiles[(id+i)%profiles.length],levels:cap,
        rotation:target});
      const hero = (more = {}) => person({gear:kits[(2*id+i)%kits.length],profile:profiles[(id+2*i)%profiles.length],
        levels:cap,rotation,...more});
      await fight(hero(),b,word());
      await fight(b,hero(),word());
      const pools = [[cost.stamina,cost.mana],[cost.stamina-1,cost.mana],[cost.stamina,cost.mana-1],[0,0]][i%4];
      await fight(hero({stamina:Math.max(0,pools[0]),mana:Math.max(0,pools[1])}),b,word());
      count.lowPools++;
      if (id >= 12) {
        await fight(hero({reset:true}),b,word());
        count.unlockedOnly++;
      }
    }
  }
  // Every pair of longer rotations with changing gear, levels and pools.
  for (const [i,one] of mixed.entries()) for (const [j,two] of mixed.entries()) for (const k of range(0,2)) {
    const n = i*mixed.length+j+k*7;
    const a = person({gear:kits[n%kits.length],profile:profiles[(i+k)%profiles.length],levels:k ? cap : veteran,
      rotation:one});
    const b = person({gear:kits[(n+5)%kits.length],profile:profiles[(j+2*k)%profiles.length],
      levels:k === 2 ? veteran : cap,rotation:two});
    const start = k === 1 ? {hp:1+n%a.hp,stamina:n%(a.stamina+1),mana:(3*n)%(a.mana+1)} : {};
    await fight({...a,...start},b,word());
  }
  // A potion whose other branch is a potion too is paid for in vain. With a
  // plain other branch that one acts instead.
  for (const id of range(6,11)) for (const stamina of [0,4,5,60]) {
    const a = person({gear:old,profile:profiles[5],levels:veteran,stamina,
      rotation:slots(above(0,0,6+(id+1)%6,id),below(0,100,id,12),above(0,0,id,0))});
    const b = person({gear:bare,profile:profiles[4],levels:veteran,rotation:slots(above(0,0,id,6+(id+1)%6),34,0)});
    await fight(a,b,word());
    await fight(b,a,word());
  }
  // Every main hand, working and broken, against both reactions. Four crafted
  // weapons are always stored with their rolls and never as a plain kind.
  for (const [i,t] of templates.slice(0,43).entries()) {
    if (t.slot !== 'main_hand' || i >= 36 && i < 40) continue;
    for (const broken of [[],[i+1]]) for (const reaction of [4,5]) {
      const gear = await kit([i+1,14],broken);
      const a = person({gear,profile:profiles[2+i%4],levels:cap,rotation:slots(0,34,23,12,26,1,2)});
      const b = person({gear:kits[(i+1)%kits.length],profile:profiles[i%2],levels:cap,rotation:slots(reaction,0)});
      await fight(a,b,word());
      await fight(b,a,word());
    }
  }
  // Goods from Vex against each other and against everything else.
  for (const [i,gear] of trades.entries()) for (const [j,other] of [...trades,...kits].entries()) {
    const a = person({gear,profile:profiles[(i+j)%profiles.length],levels:cap,rotation:mixed[(3*i+j)%mixed.length]});
    const b = person({gear:other,profile:profiles[(2*i+j)%profiles.length],levels:cap,rotation:mixed[(i+2*j)%mixed.length]});
    await fight(a,b,word());
    await fight(b,a,word());
    count.traded += 2;
  }
  // Fractional pools decide conditions at every percentage.
  for (const pool of [0,1,2]) for (const pct of [1,5,10,20,25,35,50,65,75,80,99,100]) {
    const rotation = slots(above(pool,pct,0,3),below(pool,pct,2,0),12,34);
    const a = person({gear:old,profile:profiles[5],levels:novice.map((n,i) => i === pool ? 60 : 20+n),
      rotation:slots(above(pool,pct,0,3),below(pool,pct,2,0)),stamina:0,mana:0});
    const b = person({gear:bare,profile:profiles[7],levels:cap,rotation});
    await fight(a,b,word());
    await fight(b,a,word());
  }
  // Burning damage fells both sides at once. HP and seeds were found with the
  // original.
  for (const [profile,rotation,hp,seed] of [[[0,0,0,104,0,0],slots(30,21,24,15),45,12],
    [[104,0,0,0,0,0],slots(30,21,24,15),452,163],[[60,0,0,0,0,0],slots(24,3,3),390,97],
    [[30,0,0,0,0,0],slots(15,3),242,993]]) {
    const burn = person({gear:bare,profile,levels:cap,rotation});
    const twice = await fight({...burn,hp},burn,seed);
    assert.deepEqual([twice.outcome,twice.raw.combatantAHpRemaining,twice.raw.combatantBHpRemaining],[0,0,0]);
    marks.double ??= twice.line;
  }
  // Healing over time meets the same damage. It can lift a side back above
  // zero, or vanish into the damage below zero.
  const patient = rotation => person({gear:bare,profile:[20,0,0,60,0,0],levels:cap,rotation});
  const burner = rotation => person({gear:bare,profile:[60,0,0,0,0,20],levels:cap,rotation});
  for (const [mine,theirs,hp,seed,lifted] of [[slots(45,3),slots(30,3),44,39,1],[slots(45,3),slots(30,3),52,23,0],
    [slots(45,45,3),slots(21,21,30),149,4,1],[slots(3,45),slots(24,24,24),112,3,1]]) {
    const {rows} = await fight({...patient(mine),hp},burner(theirs),seed);
    const cures = rows.filter((e,i) => e[at.kind] === 'Cure' && rows[i-1][at.hp] === 0);
    assert.equal(cures.some(e => e[at.hp] > 0),!!lifted);
    if (!lifted) count.swallowed += cures.length;
  }
  // Nothing stops a spar without HP. Only healing or a win in the first round
  // avoids the defeat after it.
  for (const rotation of [slots(3),slots(17),slots(36,3),slots(45,1)]) for (const i of range(0,9)) {
    const a = person({gear:kits[6+i%2],profile:profiles[2+i%3],levels:cap,rotation,hp:0});
    const b = person({gear:bare,profile:profiles[i%2],levels:cap,rotation:i%4 < 2 ? slots(3) : slots(0,3)});
    const {outcome} = await fight(a,b,word());
    if (outcome !== 2) count.survivedZero++;
  }
  // Two sides that only defend reach the round limit.
  const wall = person({gear:kits[6],profile:profiles[0],levels:cap,rotation:slots(3)});
  marks.limit = (await fight(wall,wall,1)).line;

  // A strong attacker wins, a weak one loses and two walls draw.
  const strong = person({gear:kits[6],profile:profiles[2],levels:cap,rotation:slots(12,1)});
  const weak = person({gear:bare,profile:[0,0,0,0,0,0],levels:novice,rotation:slots(0)});
  const casts = [[wall,wall],[strong,weak],[{...weak,hp:1},strong]];
  const record = rating => {
    const best = word()%40, streak = word()%(best+1);
    return {rating,wins:best+word()%200,losses:word()%200,draws:word()%50,winStreak:streak,
      bestWinStreak:best,bestRating:rating+word()%300};
  };
  const listed = r => [r.rating,r.wins,r.losses,r.draws,r.winStreak,r.bestWinStreak,r.bestRating];
  async function settle(outcome,own,other) {
    const ratings = [{playerId:1,...record(own)},{playerId:2,...record(other)}];
    const g = group({now,seed:word(),members:casts[outcome],ratings});
    const answer = await g.challenge(1,2);
    // The original request fails after a saved win because of one statistic.
    if (outcome === 1) assert.equal(answer.crash?.message,'Unknown argument playerStats.pvpWins');
    else assert.ok(answer.result,answer.refused ?? answer.crash?.stack);
    const [match] = g.state.pvpMatch, change = match.attackerRatingChange || 0;
    assert.equal(match.winnerId,[null,1,2][outcome]);
    if (answer.result) assert.equal(answer.result.winnerId,match.winnerId);
    const [a,b] = g.state.pvpRating;
    // Only the defender's history stops at a rating of zero.
    assert.equal(match.defenderRatingChange,b.rating-other);
    if (own+change >= 0) assert.equal(a.rating-own,change);
    else assert.equal(a.rating,0);
    add(['SETTLE',outcome,...listed(ratings[0]),...listed(ratings[1])],
      [Math.max(change,0),Math.max(-change,0),Number(!answer.crash),...listed(a),...listed(b)]);
    count.settled++;
    if (answer.crash) count.unfinishedCredit++;
    if (own+change < 0 || other-change < 0) count.clamped++;
  }
  marks.settle = inputs.length;
  // Every rating difference up to a thousand lies inside this bracket.
  for (const d of range(-1000,1000)) for (const outcome of [0,1,2]) {
    const own = Math.max(1000,4*Math.abs(d));
    await settle(outcome,own,own+d);
  }
  for (const own of [0,1,5,10,15,16,17,31,32,33,99,100,133]) for (const other of [0,1,15,16,17,40,100]) {
    if (other < ref.bracket(own).lower) continue;
    for (const outcome of [0,1,2]) await settle(outcome,own,other);
  }
  // With an accepted statistic the same win completes.
  {
    const g = group({now,seed:1,members:casts[1],ratings:[{playerId:1,...record(1000)},{playerId:2,...record(1000)}],
      credit:true});
    assert.equal((await g.challenge(1,2)).result.winnerId,1);
  }

  // What else a challenge saves: the attacker's pools, rounded down or as the
  // escape leaves them, and the wear of every working piece on both sides.
  // The defender's own pools stay as they were.
  marks.saved = inputs.length;
  const type = piece => templates[piece.id%1000-1].itemType;
  const armed = [...kits,...trades].filter(({mask,worn}) => ['weapon','armor'].every(wanted =>
    [1,2,3,4].filter(k => mask & 1 << (k-1)).concat(worn.filter(Boolean)).some(id => type({id}) === wanted)));
  for (const [i,one] of mixed.entries()) for (const [j,two] of mixed.entries()) {
    const n = i*mixed.length+j, start = word();
    const a = person({gear:armed[n%armed.length],profile:profiles[(i+2*j)%profiles.length],levels:cap,rotation:one});
    const b = person({gear:armed[(n+3)%armed.length],profile:profiles[(2*i+j)%profiles.length],levels:cap,rotation:two,
      level:10+n%91});
    const g = group({now,seed:start,members:[a,b],ratings:[1,2].map(playerId => ({playerId,rating:1000})),credit:true});
    const before = structuredClone(g.state), {result,refused,crash} = await g.challenge(1,2);
    assert.ok(result,refused ?? crash?.stack);
    const [{currentHp,currentStamina,currentMana},other] = g.state.player;
    assert.deepEqual(other,before.player[1]);
    const left = {};
    for (const [k,piece] of g.state.item.entries()) {
      assert.deepEqual([before.item[k].id,before.item[k].currentDurability],[piece.id,100]);
      (left[Math.floor(piece.id/1000)+type(piece)] ??= []).push(piece.currentDurability);
    }
    const wear = ['1weapon','1armor','2weapon','2armor'].map(key => {
      assert.equal(new Set(left[key]).size,1,key);
      return Math.round(left[key][0]*100);
    });
    add(['SAVED',...a.words,a.hp,a.stamina,a.mana,...b.words,start,b.level],[currentHp,currentStamina,currentMana,...wear]);
    count['saved'+(result.isDraw ? 'Draws' : result.winnerId === 1 ? 'Victories' : 'Defeats')]++;
    if (result.fleeOutcome) count.savedEscapes++;
  }

  // Every refusal alone and in combination, in the original order.
  marks.challenge = inputs.length;
  for (const [site,away,same,down,noHp,wild,novice9,waits,unknown,low,far,revenge] of every(12)) {
    if (same && (waits || unknown || low || far || revenge)) continue;
    for (const turns of same ? [500] : [249,250,499,500]) {
      const a = {...strong,site,away,recovering:down,hp:noHp ? 0 : strong.hp,town:!wild,level:novice9 ? 9 : 10,turns};
      const b = {...weak,level:low ? 9 : 10}, target = same ? 1 : unknown ? 9 : 2;
      const ratings = [{playerId:1,rating:1000},{playerId:2,rating:far ? 1251 : 1250}];
      const cooldowns = waits ? [{attackerId:1,defenderId:target,expiresAt:new Date(now+1)}] : [];
      const matches = revenge ? [{attackerId:2,defenderId:1,createdAt:new Date(now-1)}] : [];
      const g = group({now,seed:7,members:[a,b],ratings,cooldowns,matches}), before = JSON.stringify(g.state);
      const answer = await g.challenge(1,target), refusal = code(codes,answer);
      if (refusal) {
        assert.equal(JSON.stringify(g.state),before);
        assert.deepEqual([g.spent,g.letters],[[],[]]);
      } else {
        assert.equal(answer.crash?.message,'Unknown argument playerStats.pvpWins');
        assert.deepEqual(g.spent,[revenge ? 250 : 500]);
        count.admitted++;
      }
      add(['CHALLENGE',...[site,away,same,down,a.hp,a.town,a.level,waits,!unknown,b.level,1000,ratings[1].rating,
        revenge,turns].map(Number)],[refusal]);
      count.challenges++;
    }
  }
  for (const own of [0,1,99,100,101,133,134,399,400,401,402,403,1000,1001,1333,4000]) {
    const {lower,upper} = ref.bracket(own);
    for (const other of new Set([lower-1,lower,upper,upper+1].filter(x => x >= 0))) {
      const g = group({now,seed:7,members:[strong,weak],ratings:[{playerId:1,rating:own},{playerId:2,rating:other}]});
      add(['CHALLENGE',0,0,0,0,strong.hp,1,10,0,1,10,own,other,0,1000000],[code(codes,await g.challenge(1,2))]);
      count.challenges++;
    }
  }

  // Cooldown and revenge from a real fight, at both limits. It does not matter
  // who won that fight.
  const day = 86400000;
  for (const [outcome,members] of casts.entries()) for (const last of [946684800000,1700000000000,4102444799999-8*day]) {
    for (const later of [0,1,6*3600000-1,6*3600000,6*3600000+1,day,7*day-1,7*day,7*day+1]) {
      const g = group({now:last,seed:3,members,ratings:[{playerId:1,rating:1000},{playerId:2,rating:1000}],credit:true});
      const {spent} = g;
      assert.equal((await g.challenge(1,2)).result.winnerId,[null,1,2][outcome]);
      g.time.now = last+later;
      const back = await g.challenge(2,1), again = await g.challenge(1,2);
      assert.equal(back.result.isRevenge,spent[1] === 250);
      add(['CLOCK',last,last+later],[Number(code(codes,again) === 8),Number(spent[1] === 250),spent[1]]);
      count.clocks++;
    }
  }
  add(['CLOCK',0,now],[0,0,500]);

  // Escape on both sides of its limit, for every Evasion and defender level.
  for (const evasion of range(0,104)) {
    const vitality = Math.min(104-evasion,evasion%23);
    const a = {...person({gear:bare,profile:[vitality,0,0,0,0,evasion],levels:novice,rotation:slots(0)}),hp:1};
    const lose = async (level,last) => {
      const g = group({now,seed:evasion+17,members:[a,{...strong,level}],last,
        ratings:[{playerId:1,rating:1000},{playerId:2,rating:1000}]});
      const {result,crash} = await g.challenge(1,2);
      if (crash) throw crash;
      return {result,used:g.stream().used,hp:g.state.player[0].currentHp};
    };
    const first = await lose(10);
    assert.ok(first.result.fleeOutcome);
    for (const level of [10,11,25,50,75,100]) {
      const limit = Math.ceil(0.8*(1-ref.flee(evasion,level))*2**32);
      for (const w of [0,limit-1,limit,last32]) {
        const {result,hp,used} = await lose(level,{at:first.used,word:w});
        assert.equal(used,first.used);
        const clean = result.fleeOutcome === 'clean_escape';
        add(['ESCAPE',evasion,level,a.cap.hp,w],[Number(clean),hp]);
        count.escapes++;
        if (clean) count.clean++;
      }
    }
  }

  // Scouting costs, refusals and report. Refused scouts leave no notice.
  for (const [site,away,down,wild,unknown] of every(5)) for (const turns of [99,100]) {
    const a = {...strong,site,away,recovering:down,town:!wild,turns}, target = unknown ? 9 : 2;
    const g = group({now,members:[a,weak]});
    const answer = await g.scout(1,target), refusal = code(scoutCodes,answer);
    assert.equal(g.state.pvpScoutLog.length,Number(!refusal));
    assert.deepEqual(g.spent,refusal ? [] : [100]);
    add(['SCOUT',...[site,away,down,a.town,!unknown,turns].map(Number)],[refusal]);
    count.scouts++;
  }
  for (const [i,gear] of [...kits,...trades].entries()) for (const [j,rotation] of mixed.entries()) {
    const target = person({gear,profile:profiles[(i+j)%profiles.length],levels:i%2 ? cap : veteran,rotation,
      stamina:1,mana:0,hp:1,recovering:true,town:false});
    const {result,crash} = await group({now,members:[strong,target]}).scout(1,2);
    if (crash) throw crash;
    const t = result.templateInfo;
    add(['REPORT',...target.words],[['melee','ranged','magic'].indexOf(result.attackStyle),result.powerRating,
      t.templateLength,t.offensiveCount,t.defensiveCount,t.supportiveCount,target.cap.hp,t.maxStamina,t.maxMana]);
    count.reports++;
  }

  // The friend's block counts, the attacker's own does not.
  for (const [strangers,down,blocked,own] of every(4)) for (const turns of [199,200]) {
    const g = group({now,members:[{...weak,recovering:down,turns},weak],friends:strangers ? [] : [[2,1]],
      blocks:[...blocked ? [[2,1]] : [],...own ? [[1,2]] : []]});
    const refusal = code(sparCodes,await g.spar(1,1));
    assert.deepEqual([g.spent,g.letters.length],refusal ? [[],0] : [[200],1]);
    add(['SPAR',...[!strangers,down,blocked,turns].map(Number)],[refusal]);
    count.spars++;
  }

  // The ladder at every widening step, and with nine, ten or eleven inside.
  async function ladder(own,others) {
    const members = [strong,...others.map(() => weak)];
    const ratings = [own,...others].map((rating,i) => ({playerId:i+1,rating}));
    // A nearby member below level ten and one on cooldown never count.
    members.push({...weak,level:9},weak);
    ratings.push({playerId:others.length+2,rating:own},{playerId:others.length+3,rating:own});
    // The first opponent's cooldown ends at this moment.
    const cooldowns = [{attackerId:1,defenderId:others.length+3,expiresAt:new Date(now+1)},
      {attackerId:1,defenderId:2,expiresAt:new Date(now)}];
    const {result,crash} = await group({now,members,ratings,cooldowns}).ladder(1);
    if (crash) throw crash;
    const shown = new Set(result.opponents.map(o => o.playerId)), {lower,upper} = ref.bracket(own);
    assert.ok(result.opponents.every((o,i,all) => !i || all[i-1].rating >= o.rating));
    assert.ok([...shown].every(id => id > 1 && id < others.length+2));
    add(['LADDER',own,others.length,...others],[lower,upper,...others.map((_,i) => Number(shown.has(i+2)))]);
    count.ladders++;
    if (others.some((r,i) => shown.has(i+2) && (r < lower || r > upper))) count.widened++;
  }
  marks.ladder = inputs.length;
  for (const own of [0,40,100,133,399,400,401,1000,1333,2000,4000000000]) {
    const {lower,upper} = ref.bracket(own);
    const valid = xs => xs.filter(r => r >= 0 && r <= last32);
    const at = valid(range(0,11).flatMap(k => [lower-50*k-1,lower-50*k,upper+50*k,upper+50*k+1]));
    for (const r of new Set(at)) await ladder(own,[r]);
    for (const near of [0,8,9,10,11]) {
      await ladder(own,[...at,...Array(near).fill(own)]);
      for (const k of [1,4,9,10]) {
        await ladder(own,[...Array(near).fill(own),...valid([upper+50*k,lower-50*k-1,upper+50*k+1])]);
      }
    }
  }
  for (const n of [0,1,2,5,9,10,20,61]) for (const i of range(0,5)) {
    const own = word()%2400;
    await ladder(own,range(1,n).map(() => Math.max(0,own-900+word()%1800)));
  }

  // The number of pages is original. How many fights remain is our own rule.
  for (const [i,total] of [0,1,9,10,11,19,20,21,99,100,101,999,1000].entries()) {
    const newer = [0,1,50,98,99,100,101,last32][i%8];
    add(['KEEP',newer,total],[Number(newer < 100),ref.pagination(1,10,total).totalPages]);
  }

  for (const kind of ['Recovery','Stance','Avoided','Miss','Hit','Spell','NoPotion','Fall','Harm','Cure']) {
    assert.ok(kinds[kind],'Missing '+kind);
  }
  for (const [key,n] of Object.entries(count)) assert.ok(n > 0,'Missing '+key);
  const possible = new Set(range(0,49));
  for (const side of acted) assert.deepEqual(side,possible);
  // The probe's own refusals.
  const duel = (words,...pools) => ['FIGHT',...words,...pools,...wall.words,1].join('\t');
  const invalid = [['','unknown question'],['CLOCK\tx','bad word'],['CLOCK\t4102444800000\t1','bad time'],
    ['SPAR\t1\t0\t0\t200\t5','extra fields'],['SPAR\t2\t0\t0\t200','bad flag'],['LADDER\t5\t2\t1','missing field'],
    [duel(wall.words,wall.hp+1,0,0),'invalid combat stats'],[duel(wall.words,1,wall.stamina+1,0),'invalid combat stats'],
    [duel(wall.words,1,0,wall.mana+1),'invalid combat stats'],[duel(wall.words.with(-6,51),1,0,0),'INVALID_SLOT']];
  marks.invalid = inputs.length;
  for (const [request,reason] of invalid) {
    inputs.push(request);
    outputs.push('ERR\t'+reason);
  }
  return {inputs,outputs,marks,coverage:{...count,kinds,actions:acted.map(s => s.size),invalid:invalid.length}};
}

const header = 'outcome rounds seed lines hp stamina mana hits damage hp2 stamina2 mana2 hits2 damage2'.split(' ');
const fields = ('kind round side action exhausted pinned raw damage critical magic healed face score avoid chance '+
  'sample effect stat modifier duration target hp stamina mana hp2 stamina2 mana2').split(' ');
const at = Object.fromEntries(fields.map((name,i) => [name,i]));
function compare(inputs,expected,actual) {
  if (expected.equals(actual)) return;
  // The first difference, also when one text is only the start of the other.
  const differs = (xs,ys) => {
    const i = xs.findIndex((x,i) => x !== ys[i]);
    return i < 0 ? xs.length : i;
  };
  const wanted = expected.toString().split('\n'), lines = actual.toString().split('\n'), i = differs(wanted,lines);
  const want = wanted[i]?.split('\t') ?? ['EOF'], got = lines[i]?.split('\t') ?? ['EOF'], j = differs(want,got);
  const inside = j-1-header.length;
  const name = want[0] === 'OK' && inputs[i].startsWith('FIGHT') && j > 0 ? inside < 0 ? header[j-1] :
    'event '+(1+Math.floor(inside/fields.length))+' '+fields[inside%fields.length] : 'field '+j;
  throw Error('Probe mismatch at line '+(i+1)+' '+name+' expected '+want[j]+', received '+got[j]+
    ' ['+(inputs[i] ?? 'EOF')+']');
}

function controls(inputs,outputs,expected,marks) {
  const labels = [];
  compare(inputs,expected,encode(outputs));
  function change(name,index,replacement) {
    assert.notEqual(outputs[index],replacement,name);
    assert.throws(() => compare(inputs,expected,encode(outputs.with(index,replacement))),
      new RegExp('Probe mismatch at line '+(index+1)+' '),name);
    labels.push(name);
  }
  const edit = (index,field,value) => outputs[index].split('\t').with(field,value).join('\t');
  const events = 1+header.length, first = outputs[0].split('\t');
  change('outcome',0,edit(0,1,(Number(first[1])+1)%3));
  change('finalSeed',0,edit(0,3,0));
  change('paidPoolBit',0,edit(0,6,(BigInt(first[6])^1n).toString()));
  change('loggedMana',0,edit(0,events+fields.indexOf('mana'),0));
  change('hitChance',0,edit(0,events+fields.indexOf('chance'),0));
  change('wrongSide',0,edit(0,events+fields.indexOf('side'),1-Number(first[events+2])));
  const cut = first.slice(0,-fields.length);
  change('missingLine',0,cut.with(4,Number(first[4])-1).join('\t'));
  const swapped = [...first.slice(0,events),...first.slice(events+fields.length,events+2*fields.length),
    ...first.slice(events,events+fields.length),...first.slice(events+2*fields.length)];
  change('swappedLines',0,swapped.join('\t'));
  change('doubleKnockoutLost',marks.double,edit(marks.double,1,2));
  change('extraRound',marks.limit,edit(marks.limit,2,101));
  change('ratingChange',marks.settle,edit(marks.settle,1,1+Number(outputs[marks.settle].split('\t')[1])));
  const won = outputs.findIndex((line,i) => inputs[i].startsWith('SETTLE\t1\t'));
  change('winCredit',won,edit(won,3,1));
  change('unpaidPool',marks.saved,edit(marks.saved,3,1+Number(outputs[marks.saved].split('\t')[3])));
  const worn = outputs.findIndex((line,i) => i >= marks.saved && line.split('\t')[7] < 10000);
  change('defenderWithoutWear',worn,edit(worn,7,10000));
  change('refusalOrder',marks.challenge+4,'OK\t12');
  change('hiddenOpponent',marks.ladder,edit(marks.ladder,3,1-Number(outputs[marks.ladder].split('\t')[3])));
  change('invalidAccepted',marks.invalid,'OK');
  change('extraTab',0,outputs[0]+'\t');
  change('crlf',0,outputs[0]+'\r');
  for (const [name,index,bytes] of [['reordered',marks.settle,encode(outputs.with(marks.settle,outputs[marks.settle+1])
    .with(marks.settle+1,outputs[marks.settle]))],['omittedLine',outputs.length-1,encode(outputs.slice(0,-1))],
    ['missingLF',outputs.length,expected.subarray(0,-1)],['extraLine',outputs.length+1,encode([...outputs,''])]]) {
    assert.throws(() => compare(inputs,expected,bytes),new RegExp('Probe mismatch at line '+(index+1)+' '),name);
    labels.push(name);
  }
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/pvp_replay.mjs PROBE|--reference-only [--game PATH]');
  }
  const {inputs,outputs,marks,coverage} = await corpus(values.game);
  assert.equal(inputs.length,outputs.length);
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,expected,marks);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  // Freeze both streams before invoking the independent probe.
  assert.equal(hashes.input_sha256,'e5a4c0963fe5c813e2d072026784c6fe604fcf8d1fff93b5b967e39db17f25eb');
  assert.equal(hashes.output_sha256,'0a1e0d646e186be55b28c612dea09f62206dd41e4d0c79dfd7469a4b2c0290d6');
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{
      env:{},input:requests,timeout:120000,maxBuffer:expected.length+65536,
    });
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,
    ...coverage,negativeControls,...hashes,
    observed:'Pinned challenge, ladder, scouting, spar, rating, escape, lockout and pagination services with the '+
      'pinned template engine on synthetic members.',
    supplied:'In-memory database checked against the pinned schema, equipment totals from the pinned item '+
      'definitions, turn bank, clock and random stream. The number of kept fights is a native rule.'}));
}

if (import.meta.main) await replay();
