// Node 24. Run the speech bubble of the original's townspeople with a small
// stand-in for React and a clock, a tab and chances of our own.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {GAME, table} from './people_data.mjs';

const files = {
  shared, people:table,
  hook:['apps/web/src/hooks/useNpcDialogue.ts',
    '244dd174aa1ff87238fc6e811cd803d7eff9ec49fb04df50003c2165ad5fb658'],
  reaction:['apps/web/src/hooks/useNpcActivityReaction.ts',
    '24c0a882cdcba7d7d2dabef2b3cf21cbf7e2991044c2a6b67805cd552856489e'],
  rotation:['apps/web/src/lib/npcLineRotation.ts',
    '3738c486060b6b4bd661f180e93fac661fd12cc9cc744fe6a02bb5be0f3dcd4b'],
  tracker:['apps/web/src/lib/activityTracker.ts',
    'd759f6824779e42a006d54e230842eb6ed1cae7c1ea8586f13a172cbb94566e2'],
};
// Of these only the parts named below are read.
const quoted = {
  banner:['apps/web/src/components/common/NpcDialogueBanner.tsx',
    '2e0fdf431cd4896b7f9e99218f03e0d972a048504db589d0c95f6a9dd3145718'],
  journey:['apps/web/src/components/screens/Exploration.tsx',
    '1afac82e47c784a8a5c55bce302adaf70eb127633627bac405d21816e90082d1'],
};
export const sources = {files,quoted};

const reactStub = stub('export const current = {hooks:null};' + ['useState','useEffect','useRef','useCallback']
  .map(name => 'export const ' + name + ' = (...args) => current.hooks.' + name + '(...args);').join(''));
const apiStub = stub('export const current = {line:null};'
  + 'export async function getNpcActivityReaction() { return {data:{reaction:current.line === null ? null : {line:current.line}}}; }');

// What the hooks need of React. A change of state renders again. Then the
// cleanups of all changed effects run, and then these effects.
function component(current,render) {
  const slots = [];
  let at, queue, stale;
  const slot = first => slots[at++] ??= first;
  const same = (a,b) => !!a && a.length === b.length && a.every((x,i) => Object.is(x,b[i]));
  const hooks = {
    useState(value) {
      const s = slot({value});
      return [s.value,to => { if (!Object.is(s.value,to)) { s.value = to; stale = true; } }];
    },
    useRef:value => slot({current:value}),
    useCallback(f,deps) {
      const s = slot({});
      if (!same(s.deps,deps)) Object.assign(s,{f,deps});
      return s.f;
    },
    useEffect(run,deps) {
      const s = slot({});
      if (!same(s.deps,deps)) queue.push([s,run]);
      s.deps = deps;
    },
  };
  const update = () => {
    do {
      [at,queue,stale] = [0,[],false];
      current.hooks = hooks;
      render();
      for (const [s] of queue) s.clean?.();
      for (const [s,run] of queue) s.clean = run();
    } while (stale);
  };
  update();
  return {refresh() { if (stale) update(); },unmount() { for (const s of slots) s.clean?.(); }};
}

export async function bubble(game = GAME,start) {
  const source = pinned(game,files,{
    react:reactStub, '@/lib/api':apiStub, './activityTracker':'tracker',
    '@pocketrealm/shared/constants/gameConstants':'shared', '@pocketrealm/shared/constants/npcDialogue':'people',
  });
  const [{NPC_DIALOGUE:people,getNpcLine},{NPC_DIALOGUE_CONSTANTS:constants},hook,reaction,rotation,react,api] = await Promise.all(
    [source.urls.people,source.urls.shared,source.urls.hook,source.urls.reaction,source.urls.rotation,reactStub,apiStub].map(url => import(url)));
  source.close();
  const text = {};
  for (const [name,[path,hash]] of Object.entries(quoted)) {
    const bytes = execFileSync('git',['-C',game,'show',revision + ':' + path]);
    assert.equal(createHash('sha256').update(bytes).digest('hex'),hash,path);
    text[name] = bytes.toString();
  }
  const part = (name,from,to) => {
    const parts = text[name].split(from);
    assert.equal(parts.length,2,from);
    return parts[1].split(to)[0];
  };
  // The banner itself is markup, so only its effects are run.
  for (const line of ['const fetchedActivityLine = useNpcActivityReaction(npcKey, showDialogue && activityLineOverride == null);',
    'const activityLine = activityLineOverride ?? fetchedActivityLine;','const displayLine = activityLine ?? line;']) part('banner',line,';');
  const effects = Function('useEffect','setLine','getNextNpcLine','NPC_DIALOGUE_CONSTANTS','npcKey','event',
    part('banner','// Set initial line and update when event/npcKey changes','if (!showDialogue'));
  const journey = Function('playbackData','NPC_DIALOGUE_CONSTANTS','getNpcLine',
    'return playbackData' + part('journey','strangerLineRef.current = playbackData','null;') + 'null');

  const kept = Object.fromEntries(['setTimeout','setInterval','clearTimeout','clearInterval','sessionStorage'].map(name =>
    [name,Object.getOwnPropertyDescriptor(globalThis,name)]));
  const {random} = Math, {now:date} = Date;
  const timers = new Map(), tab = new Map();
  let now = start, count = 0, lot = 0, asked, shown, view;
  const timer = every => (run,wait) => (timers.set(++count,{run,at:now + wait,every:every && wait}),count);
  const stop = id => { timers.delete(id); };
  const replace = {setTimeout:timer(false),setInterval:timer(true),clearTimeout:stop,clearInterval:stop,sessionStorage:{
    get length() { return tab.size; },
    key:i => [...tab.keys()][i] ?? null,
    getItem(key) { asked = key; return tab.get(key) ?? null; },
    setItem(key,value) { tab.set(key,value); },
  }};
  for (const [name,value] of Object.entries(replace)) Object.defineProperty(globalThis,name,{value,configurable:true,writable:true});
  Date.now = () => now;
  // The draw behind the last question to the tab takes the line with this number among those left.
  Math.random = () => {
    const [,key,event] = asked.split(':'), all = people[key].lines[event].length;
    const left = all - JSON.parse(tab.get(asked) ?? '[]').length || all;
    return (lot % left + 0.5) / left;
  };
  const settle = async () => {
    // The reaction arrives after a few turns of the promise queue.
    for (let i = 0; i < 9; i++) await null;
    shown?.refresh();
  };
  return {
    // The time of the next change by itself.
    next:() => Math.min(...[...timers.values()].map(t => t.at)),
    lot(number) { lot = number; },
    async open(key,remark) {
      api.current.line = remark;
      shown = component(react.current,() => {
        const {dialogueEvent,triggerDialogueEvent} = hook.useNpcDialogue(key);
        const [line,setLine] = react.useState(null);
        const said = reaction.useNpcActivityReaction(key,true);
        effects(react.useEffect,setLine,rotation.getNextNpcLine,constants,key,dialogueEvent);
        view = {line:said ?? line,trigger:triggerDialogueEvent};
      });
      await settle();
    },
    async at(time) {
      for (;;) {
        const due = [...timers].filter(([,t]) => t.at <= time).sort(([a,x],[b,y]) => x.at - y.at || a - b)[0];
        if (!due) break;
        const [id,t] = due;
        now = t.at;
        if (t.every) t.at += t.every; else timers.delete(id);
        t.run();
        await settle();
      }
      now = time;
    },
    async act(event) {
      view.trigger(event);
      await settle();
    },
    line:() => view.line,
    leave() { shown.unmount(); shown = null; assert.equal(timers.size,0); },
    tab() { tab.clear(); },
    // What the end of a journey shows, for one number in both draws.
    stranger(number) {
      const lines = people['mysterious-stranger'].lines.idle.length, own = Math.random;
      const draws = [(number % 20 + 0.5) / 20,(Math.floor(number / 20) % lines + 0.5) / lines];
      Math.random = () => draws.shift();
      const line = journey({},constants,getNpcLine);
      Math.random = own;
      return line;
    },
    close() {
      for (const [name,value] of Object.entries(kept)) {
        if (value) Object.defineProperty(globalThis,name,value); else delete globalThis[name];
      }
      Math.random = random;
      Date.now = date;
    },
  };
}
