// Node 24. What the pinned web client shows for skills and combat templates.
// tutorial_restart.py reads the native pages against these rows.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {compileFunction} from 'node:vm';
import {pinned, revision, shared, stub} from '../../inventory/pinned.mjs';
import {lesson} from './tutorial-reference.mjs';

const {values} = parseArgs({options:{game:{type:'string'}}});
const game = values.game ?? fileURLToPath(new URL('../../game/',import.meta.url));
const files = {
  shared,
  types:['packages/shared/src/types/player.types.ts',
    'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'],
  talents:['packages/shared/src/constants/talentTreeDefinitions.ts',
    '6f83f88bf1db051815c67b6d58ef241da1b0c0f5af9edb61a2f58745241acf01'],
  actions:['packages/shared/src/constants/combatActionDefinitions.ts',
    '4955b4b4bf2927feda8507800a7db9e643c550d86316593f93685eec418b9162'],
  xp:['packages/game-engine/src/skills/xpCalculator.ts',
    'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'],
  stamina:['packages/game-engine/src/resources/staminaCalculator.ts',
    '1e887335784bbb9cd82fbd8a7c51875eb937bbd459bb8807fd0d3af02882b28e'],
  mana:['packages/game-engine/src/resources/manaCalculator.ts',
    'f371e4978edebde5c8e6031d1baca8be83d35de78e663aef7e5687cf15d8944c'],
};
const href = name => JSON.stringify(pathToFileURL(resolve(game,files[name][0])).href);
const {urls, close} = pinned(game,files,{'./gameConstants':'shared',
  '@pocketrealm/shared':stub(`export * from ${href('shared')}; export * from ${href('types')};
    export const SkillType = undefined, SkillXpResult = undefined;`)});
const [types,talents,actions,xp,stamina,mana] = await Promise.all(['types','talents','actions','xp','stamina','mana']
  .map(name => import(urls[name]))).finally(close);

// The components need a browser, so take only the statements that calculate.
function source(path,digest) {
  const bytes = execFileSync('git',['-C',game,'show',revision+':'+path]);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),digest,path);
  return bytes.toString();
}
const web = 'apps/web/src/';
const renderer = source(web+'app/game/renderers/characterScreenRenderers.tsx',
  'be38c5d795dd34ea1b7c93bc998ec07eb215ec05d1d13678600dc7a1baa59694');
for (const line of ['nextLevelXP: xpForLevel(skill.level + 1),',
  'xpRate: Math.round(calculateEfficiency(skill.dailyXpGained, skill.skillType as SkillType) * 100),']) {
  assert.ok(renderer.includes(line),line);
}
const screen = source(web+'components/screens/Templates.tsx',
  '640afb423e5ab44ac9579e613afdab571fb37dc0f04bae4fd028d9088c1f31a3');
const from = screen.indexOf('const cycleCost ='), to = screen.indexOf('// -- Rendering --',from);
assert.ok(from > 0 && to > from);
// A label is one line of text in a coloured element.
let labels = 0;
const text = screen.slice(from,to).replace(/<span className="[^"]*">([^<]*)<\/span>/g,(_,line) => {
  labels++;
  return '`'+line.replaceAll('{','${')+'`';
});
assert.equal(labels,2);
const {formatNumber} = await import(stub(stripTypeScriptTypes(source(web+'lib/format.ts',
  '6291987a33daaf4bbd1aa35a647c29d4a15457f7211f45b09fab6d331dd89b20'))));
const scope = ['editorSlots','BASE_ACTION_DEFINITIONS','staminaState','manaState'];
const preview = compileFunction('"use strict";'+stripTypeScriptTypes(text)+`return {
  cost:[cycleCost.stamina,cycleCost.mana], regained:[staminaPerCycle,manaPerCycle],
  labels:[sustainLabel(cycleCost.stamina,staminaPerCycle,staminaState.current,'Stamina'),
    sustainLabel(cycleCost.mana,manaPerCycle,manaState.current,'Mana')]};`,scope);

const play = source(web+'app/game/page.tsx',
  'cd32ca16fca04a0590cf8fe296328c44634e4ed05cf65a43a930ed2c3e8558fe');
const begin = play.indexOf('let lowest = '), end = play.indexOf('return lowest;',begin);
assert.ok(begin > 0 && end > begin);
const lowest = compileFunction('"use strict";'+stripTypeScriptTypes(play.slice(begin,end))+'return lowest;',
  ['skills','calculateEfficiency','SKILL_META']);

// The native order of the actions: the free ones, then those of the talent trees.
const ids = [...actions.ALWAYS_AVAILABLE_ACTION_IDS,
  ...talents.getAllTalentNodes().flatMap(node => node.unlocksAction ?? [])];
assert.equal(ids.length,50);
const NONE = ids.length;

function skill(kind,total,window) {
  const level = xp.levelFromXp(total);
  return {kind,xp:total,window,level,next:level < 100 ? xp.xpForLevel(level+1) : null,
    rate:Math.round(xp.calculateEfficiency(window,kind)*100)};
}
// All trades share one limit, and so do the three combat skills.
for (const kind of types.ALL_SKILLS) {
  assert.equal(xp.getWindowCap(kind),xp.getWindowCap(types.COMBAT_SKILLS.includes(kind) ? 'melee' : 'mining'));
}
const skills = [];
for (const kind of ['mining','melee']) {
  const cap = xp.getWindowCap(kind);
  const edges = [1,2,3,10,11,50,99,100].flatMap(level => [xp.xpForLevel(level)-1,xp.xpForLevel(level)]);
  for (const total of new Set([0,...edges.filter(x => x > 0),1e6+1])) skills.push(skill(kind,total,0));
  // Every whole percent with the last window that still shows it.
  let last = 100;
  for (let window = 0; window <= cap; window++) {
    const rate = Math.round(xp.calculateEfficiency(window,kind)*100);
    if (rate === last) continue;
    skills.push(skill(kind,cap,window-1),skill(kind,cap,window));
    last = rate;
  }
  skills.push(skill(kind,cap+1,cap+1));
}
// The hint about the XP rate names one skill. Each number is the used share of its limit.
const slow = [{},{melee:.01},{mining:.56},{woodcutting:.56,foraging:.56},{alchemy:.7,refining:.7,mining:.6},
  {magic:.7,ranged:.7,mining:.7},{melee:.6,mining:.8},{melee:.8,mining:.6}].map(shares => {
  const rows = Object.entries(shares).map(([kind,share]) => {
    const cap = xp.getWindowCap(kind);
    return skill(kind,cap,Math.round(cap*share));
  });
  const all = types.ALL_SKILLS.map(skillType => (
    {skillType,dailyXpGained:rows.find(r => r.kind === skillType)?.window ?? 0}));
  return {rows,...lowest(all,xp.calculateEfficiency,{})};
});

function pass(slots,pools,levels = [1,1,1]) {
  const [melee,ranged,magic] = levels;
  const states = [{current:pools[0],regenPerRound:stamina.calculateStaminaRegenPerRound(melee,ranged,1)},
    {current:pools[1],regenPerRound:mana.calculateManaRegenPerRound(magic)}];
  const editor = slots.map(([normal,then]) => ({actionId:ids[normal],...(then === NONE ? {} : {thenActionId:ids[then]})}));
  const {cost,regained,labels} = preview(editor,actions.BASE_ACTION_DEFINITIONS,...states);
  return {slots,pools,cost:cost.map(formatNumber),regained:regained.map(formatNumber),labels};
}
// Each action alone, each as the choice of another step, and longer templates.
const slots = [...ids.keys()].map(i => [[i,NONE]]);
slots.push(...ids.keys().map(i => [[(i*7+3)%NONE,i],[i,NONE]]));
for (let size = 1; size <= 15; size++) slots.push(Array.from({length:size},(_,i) => [(size*i)%NONE,i%3 ? NONE : (size+i*5)%NONE]));
const passes = slots.map((s,i) => pass(s,i%4 === 3 ? [i%104,i%54] : [100,50]));
const lessons = Array.from({length:13},(_,step) => lesson(step));
assert.ok(lessons.every(Array.isArray) && lesson(13) === null);
console.log(JSON.stringify({revision,lessons,skills,slow,passes}));
