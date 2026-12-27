// Node 24. node realm/checks/account_replay.mjs (PROBE | --reference-only) [--game PATH] [--zod PATH]
// --zod names the index.js of the original's zod 3.25.76. The rows stay the same.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {parseArgs} from 'node:util';
import {pathToFileURL} from 'node:url';
import {revision} from '../../inventory/pinned.mjs';
import {fixture,source_sha256} from './account-reference.mjs';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = lines => Buffer.from(lines.join('\n')+'\n');
const hex = text => Buffer.from(text).toString('hex');
const [OPENED,REFUSED,COUNTED,LOCKED] = [0,1,2,3];
const minute = 60000;
// Base health and at most 137 from equipment with the goods of Vex. With 160 points in Vitality that is 1,037.
const health = vitality => 100+5*vitality+137;

// A small fixed generator, so that both streams can be frozen.
function draws(seed) {
  return () => {
    seed = Math.imul(seed ^ seed >>> 15,1 | seed)+0x6d2b79f5 | 0;
    const mixed = Math.imul(seed ^ seed >>> 14,61 | seed);
    return ((mixed ^ mixed >>> 7) >>> 0)/2**32;
  };
}

export async function corpus(options) {
  const f = await fixture(options);
  const inputs = [], outputs = [], marks = {}, coverage = {};
  const count = key => { coverage[key] = (coverage[key] ?? 0)+1; };
  function add(kind,request,...values) {
    count(kind);
    inputs.push(request.join('\t'));
    outputs.push(['OK',...values.map(Number)].join('\t'));
  }
  try {
    // Lengths are UTF-16 units, the common list folds case and only the
    // Kelvin sign folds to an ASCII letter.
    const password = text => add('passwords',['PASSWORD',hex(text)],f.password(text));
    assert.equal(f.words.length,838);
    marks.common = inputs.length;
    for (const word of f.words) {
      const mixed = [...word].map((c,i) => i % 2 ? c.toUpperCase() : c).join('');
      for (const text of [word,word.toUpperCase(),mixed,word+'!',word.slice(1),' '+word]) password(text);
      if (word.includes('k')) password(word.replace('k','\u212a'));
      if (word.includes('s')) password(word.replace('s','\u017f'));
      if (word.includes('i')) password(word.replace('i','\u0130'));
    }
    for (const c of ['a','\u00e9','\u20ac','\u{1f511}']) {
      for (const units of [0,1,2,8,9,10,11,12,98,99,100,101,102,200]) {
        const wide = Math.floor(units/c.length);
        for (const tail of ['','x','\0',' ']) password(c.repeat(wide)+tail);
      }
    }
    marks.short = inputs.findIndex(r => r === 'PASSWORD\t'+hex('a'.repeat(8)+'x'));

    // The game has no limit on codes. The original limits registrations by address.
    assert.deepEqual([f.registrations.windowMs,f.registrations.max],[15*minute,5]);
    // The original supplies the options of its limiter. This is the plain
    // fixed window that they describe: it starts with its first request.
    const next = draws(36);
    for (const [name,{windowMs,max}] of Object.entries(f.limits)) {
      for (let run = 0; run < 60; run++) {
        const times = [], open = [];
        let now = Math.floor(next()*1e6), start = null, used = 0;
        for (let i = 0; i < 40; i++) {
          now += Math.floor(next()*(run % 3 ? windowMs/8 : 5000));
          if (start === null || now >= start+windowMs) { start = now; used = 0; }
          if (now === start+windowMs-1) continue;
          times.push(now);
          open.push(++used <= max);
        }
        add('attemptWindows',['ATTEMPTS',name,...times],...open);
      }
    }
    // The reset limit is code of the original, on Redis with a supplied clock.
    for (let run = 0; run < 60; run++) {
      f.fresh();
      const times = [], open = [];
      let now = Math.floor(next()*1e6);
      for (let i = 0; i < 24; i++) {
        now += Math.floor(next()*(run % 3 ? 20*minute : 1000));
        times.push(now);
        open.push(await f.recovery(now));
      }
      add('recoveryWindows',['ATTEMPTS','recovery',...times],...open);
    }

    // While a name is locked, the original still says 401 to a wrong password
    // and 423 to the right one. The adaptation gives both the same answer.
    marks.login = inputs.length;
    for (let run = 0; run < 400; run++) {
      f.fresh();
      const events = [], codes = [];
      let now = Math.floor(next()*1e6);
      const right = [0,0.05,0.2,0.5][run % 4], pace = [1000,minute,4*minute,10*minute][run >> 2 & 3];
      for (let i = 0; i < 30; i++) {
        now += 1+Math.floor(next()*pace);
        const good = next() < right, locked = await f.locked(now), status = await f.login(now,good);
        assert.equal(status,good ? locked ? 423 : 200 : 401);
        if (locked && !good) count('hiddenGuesses');
        events.push(now,+good);
        codes.push(locked ? LOCKED : good ? OPENED : COUNTED);
      }
      add('signIns',['LOGIN',...events],...codes);
    }
    for (const known of [false,true]) {
      for (const locked of [false,true]) {
        for (const good of [false,true]) {
          f.fresh();
          if (locked) for (let i = 0; i < 5; i++) await f.login(i,false);
          const status = await f.login(10,good,known);
          assert.equal(status,known && good ? locked ? 423 : 200 : 401);
          add('entries',['ENTRY',+known,+locked,+good],known ? locked ? LOCKED : good ? OPENED : COUNTED : REFUSED);
        }
      }
    }

    // One code, used by wrong and right guesses around its last moment. A
    // refused password must not use it up.
    const hour = 60*minute, other = '0'.repeat(64);
    marks.codes = inputs.length;
    for (let run = 0; run < 200; run++) {
      f.fresh();
      const issued = Math.floor(next()*1e9), token = await f.forgot(issued), events = [], open = [];
      const near = [issued,issued+1,issued+hour-1,issued+hour,issued+hour+1,issued+2*hour];
      let now = near[run % near.length];
      for (let i = 0; i < 6; i++) {
        const good = run % 5 < 3 ? next() < 0.4 : i === run % 6;
        if (next() < 0.3) assert.equal(await f.reset(now,token,'short'),false);
        events.push(now,+good);
        open.push(await f.reset(now,good ? token : other,'a long password'));
        now += Math.floor(next()*(run % 2 ? 1000 : hour/3));
      }
      add('codes',['REDEEM',issued,...events],...open);
    }
    f.fresh();
    const first = await f.forgot(1), second = await f.forgot(2);
    assert.deepEqual([await f.reset(3,first,'a long password'),await f.reset(3,second,'a long password')],[false,true]);
    assert.ok(f.resetHasNoLimiter);

    // The original only defines the idle limit. Its last second, and that of
    // the whole session, stay out.
    for (const issued of [0,1,123456789]) {
      const end = f.expires(issued);
      assert.equal(end,issued+30*f.day);
      for (const age of [0,1,f.day-1000,f.day+1000,3*f.day,end-issued-1000,end-issued,end-issued+1000,40*f.day]) {
        for (const idle of [0,1,f.day/2,f.day-1000,f.day,f.day+1000,2*f.day]) {
          const now = issued+age, used = now-idle;
          if (used >= issued) add('sessions',['SESSION',issued,used,now],now < end && used > f.cutoff(now));
        }
      }
    }

    // The settings route itself, its database fields and their defaults.
    assert.equal(f.names.length,20);
    marks.settings = inputs.length;
    for (const [i,name] of f.names.entries()) {
      const rarity = name.endsWith('Rarity'), number = typeof f.initial(name) === 'number' && /Ms$|Turns$|Percent$/.test(name);
      const values = number ? Array.from({length:name.endsWith('Turns') ? 2611 : 1111},(_,v) => v) : Array.from({length:9},(_,v) => v);
      for (const value of [...values,2500,5000,65536,0xffffffff]) {
        const sent = number ? value : rarity ? f.ranks[value] ?? 'mythic' : [false,true][value] ?? value;
        add('settings',['SETTING',i+1,value],await f.setting(name,sent));
      }
    }
    for (const id of [0,21,0xffffffff]) add('unknownSettings',['SETTING',id,1],false);
    marks.defaults = inputs.length;
    add('defaults',['DEFAULTS'],...f.names.map(f.initial));

    for (let threshold = 0; threshold < 6; threshold++) {
      for (let item = 1; item < 6; item++) add('rarities',['ASKS',threshold,item],f.asks(threshold,item));
    }
    // The expression of the combat screen with the pinned threshold.
    for (let max = 1; max <= health(160); max++) {
      for (const hp of new Set([0,Math.floor(max/4)-1,Math.floor(max/4),Math.ceil(max/4),Math.ceil(max/4)+1,max])) {
        if (hp >= 0 && hp <= max) add('health',['HURT',hp,max],hp/max < f.threshold);
      }
    }

    marks.rest = inputs.length;
    async function rest(percent,hp,stamina,mana,tax,turns) {
      const expected = await f.rest(percent,hp,stamina,mana,tax,turns);
      if (expected === null) return;
      add('rests',['REST',percent,...hp,...stamina,...mana,tax,turns],expected);
      if (tax > 0) count('taxedRests');
    }
    for (const percent of [25,50,75,100]) {
      for (let vitality = 0; vitality <= 160; vitality++) {
        for (let missing = health(vitality); missing > 0; missing -= 7) {
          await rest(percent,[vitality,missing],[1,0],[1,0],0,95042);
        }
      }
      // A guild takes at most 20 percent.
      for (let i = 0; i < 4000; i++) {
        const [a,b,c] = [160,99,99].map(most => Math.floor(next()*(most+1)));
        const some = most => next() < 0.3 ? 0 : 1+Math.floor(next()*most);
        await rest(percent,[a,some(health(a))],[b+1,some(400)],[c+1,some(400)],[0,1,3,7,10,15,20][i % 7],[1,9,10,11,95042][i % 5]);
      }
    }

    for (const [a,b] of [['',''],['a',''],['ab','ab'],['ab','ac'],['ab','cb'],['ab','abc'],['\0','\0\0'],['0'.repeat(64),'0'.repeat(64)]]) {
      add('comparisons',['SAME',hex(a),hex(b)],a === b);
      add('comparisons',['SAME',hex(b),hex(a)],a === b);
    }
    return {inputs,outputs,marks,coverage};
  } finally {
    f.close();
  }
}

// Compare the unmodified stdout bytes, including the final line terminator.
function compare(inputs,expected,actual) {
  if (expected.equals(actual)) return;
  let offset = 0, line = 0;
  while (offset < expected.length && expected[offset] === actual[offset]) {
    if (expected[offset] === 10) line++;
    offset++;
  }
  throw Error('Probe mismatch at line '+(line+1)+' ['+(inputs[line] ?? 'EOF').slice(0,300)+']');
}

function controls(inputs,outputs,marks) {
  const labels = [], expected = encode(outputs);
  compare(inputs,expected,encode(outputs));
  function reject(name,index,bytes) {
    assert.throws(() => compare(inputs,expected,bytes),new RegExp('Probe mismatch at line '+(index+1)+' '));
    labels.push(name);
  }
  // Change one known answer of each rule to the likely wrong one.
  function change(name,index,from,to) {
    assert.ok(index >= 0,name);
    assert.equal(outputs[index],from,name);
    reject(name,index,encode(outputs.with(index,to)));
  }
  const find = request => inputs.indexOf(request);
  const flip = (name,index,field) => {
    const row = outputs[index].split('\t');
    change(name,index,outputs[index],row.with(field,row[field] === '0' ? '1' : '0').join('\t'));
  };
  change('commonAccepted',marks.common,'OK\t3','OK\t0');
  change('nineUnits',marks.short,'OK\t1','OK\t0');
  change('astralCountedOnce',find('PASSWORD\t'+hex('\u{1f511}'.repeat(5))),'OK\t0','OK\t1');
  const locked = outputs.findIndex((row,i) => i >= marks.login && row.includes('\t2\t2\t2\t2\t2\t3'));
  change('lockAtSix',locked,outputs[locked],outputs[locked].replace('\t2\t2\t2\t2\t2\t3','\t2\t2\t2\t2\t2\t2'));
  const used = outputs.findIndex((row,i) => i >= marks.codes && row.includes('\t1'));
  flip('codeRefused',used,outputs[used].split('\t').indexOf('1'));
  flip('stepIgnored',find('SETTING\t4\t105'),1);
  flip('boundRefused',find('SETTING\t4\t2500'),1);
  change('wrongDefault',marks.defaults,outputs[marks.defaults],outputs[marks.defaults].split('\t').with(8,1).join('\t'));
  flip('offAsks',find('ASKS\t0\t5'),1);
  flip('quarterIsHurt',find('HURT\t25\t100'),1);
  const short = outputs.findIndex((row,i) => i >= marks.rest && inputs[i].endsWith('\t9'));
  change('restAboveTheBank',short,'OK\t9','OK\t10');
  reject('missingLine',outputs.length-1,encode(outputs.slice(0,-1)));
  reject('extraLine',outputs.length,encode([...outputs,'']));
  reject('missingLF',outputs.length-1,expected.subarray(0,-1));
  return labels;
}

async function replay() {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},zod:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error('Usage: node realm/checks/account_replay.mjs PROBE|--reference-only [--game PATH] [--zod PATH]');
  }
  if (values.zod) assert.equal(JSON.parse(readFileSync(new URL('package.json',pathToFileURL(values.zod)))).version,'3.25.76');
  const {inputs,outputs,marks,coverage} = await corpus({
    game:values.game,zod:values.zod && pathToFileURL(values.zod).href,
  });
  const requests = encode(inputs), expected = encode(outputs);
  const negativeControls = controls(inputs,outputs,marks);
  const hashes = {source_sha256,input_sha256:hash(requests),output_sha256:hash(expected)};
  // Freeze both streams before invoking the independent probe.
  assert.equal(hashes.input_sha256,'d7ac6f21b7dee9a49621add06bdd9f6fce1cd0a4d41f5c9af6bcd1cfe3de4a0f');
  assert.equal(hashes.output_sha256,'9d3d1aff9e28c59b688fbf44e2edd156da3bdb7237415a2bb7337c6e2446ff64');
  if (positionals.length) {
    const result = spawnSync(positionals[0],[],{
      env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536,
    });
    if (result.error) throw result.error;
    assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
    assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
    compare(inputs,expected,result.stdout);
  }
  console.log(JSON.stringify({revision,compared:!!positionals.length,rows:inputs.length,
    ...coverage,negativeControls,...hashes,
    observed:'Pinned password rule, sign-in, lock, reset codes and their limit, limiter options, session limits, '+
      'settings route with its database defaults, rarity threshold and the quick rest action.',
    supplied:'Clock, Redis counters, account rows, equality in place of bcrypt, unsigned tokens and the fixed window '+
      'behind the limiter options. A locked name answers LOCKED to every password, where the original tells a wrong one apart. '+
      'The last second of a session stays out.'}));
}

if (import.meta.main) await replay();
