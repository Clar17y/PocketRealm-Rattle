// Node 24. node realm/checks/bestiary_replay.mjs (PROBE | --reference-only) [--game PATH]
import assert from 'node:assert/strict';
import {BOSSES, WILD, fixture, source_sha256} from './bestiary-reference.mjs';
import {replay} from './forge_replay.mjs';

// Both sides of every limit of the screen, and the largest count of eleven forms.
const KILLS = [1, 2, 3, 4, 5, 9, 10, 11, 24, 25, 26, 11 * 0xffffffff];
const ALL = 0b111_1111_1110;

export async function corpus(game) {
  const f = await fixture(game);
  const rows = new Map(), counts = {}, shown = {};
  function row(op, input, expected) {
    const question = [op, ...input].join('\t'), answer = ['OK', ...expected].join('\t');
    // The same question must always have the same answer. Count it once.
    assert.equal(rows.get(question)?.expected ?? answer, answer, question);
    if (!rows.has(question)) counts[op] = (counts[op] ?? 0) + 1;
    rows.set(question, {input: question, expected: answer});
  }
  const creatures = Array.from({length: WILD}, (_, i) => i);
  const forms = mask => Array.from({length: 10}, (_, i) => i + 1).filter(k => mask & 1 << k);
  const see = part => { shown[part] = (shown[part] ?? 0) + 1; };

  // What the open window says, without its headings and descriptions.
  function page(answer, id, survived) {
    const {lines, drops, variants, warned} = f.page(answer, id);
    const after = title => lines[lines.findIndex(l => l === title) + 1];
    const value = label => {
      const text = lines.find(l => l.startsWith(label + ': ')).slice(label.length + 2);
      see(label + (text.startsWith('???') ? ' hidden' : ''));
      return text.startsWith('???') ? '-' : text;
    };
    const told = title => { const open = !after(title).startsWith('???'); see(title + (open ? '' : ' hidden')); return +open; };
    const [name, level, defeated, tier] = lines;
    const kills = +defeated.match(/^Defeated (\d+) times$/)[1];
    const values = ['HP', 'Accuracy', 'Defence'].map(value);
    const partial = lines.includes('Stats (Partial)');
    assert.equal(partial, values.includes('-'));
    const met = lines.at(-1) === 'Mastered' ? 10 : +lines.at(-1).match(/^(\d+)\/10( Mastered)?$/)[1];
    assert.equal(met, variants.filter(v => v !== '???').length);
    if (met === 10) see('Mastered');
    if (drops.length) see('Known Drops');
    const out = [0, tier, name, level.slice('Level '.length), kills, after('Found In'), ...values,
      ...['Appearance', 'Behaviour', 'Lore'].map(told), met, drops.length,
      ...drops.flatMap(d => [d.name, d.rarity, d.percent, d.low, d.high])];
    const title = lines.findIndex(l => l.startsWith('Boss Rotation'));
    assert.equal(title >= 0, BOSSES.includes(id));
    if (title >= 0) {
      const [, revealed, total] = lines[title].match(/^Boss Rotation \((\d+)\/(\d+) revealed\)$/).map(Number);
      assert.equal(revealed, survived);
      const moves = lines.slice(title + 1, title + 1 + total).map((l, i) => l.match(`^R${i + 1} (.*)$`)[1]);
      out.push(revealed, total, ...moves.filter(m => m !== '???').flatMap(m => {
        const [, action, target] = m.match(/^(.*) \((AoE|Single)\)$/);
        see('Move');
        return [action, +(target === 'AoE'), +warned.includes(action)];
      }));
    }
    return out;
  }

  // Every creature at every count. Its variants and survived rounds change along.
  for (const [n, kills] of KILLS.entries()) {
    const mask = id => [0, ALL, 1 << 1 + (id + n) % 10, ALL ^ 1 << 1 + (id + n) % 10][(id + n) % 4];
    const survived = [0, 1, 2, 3, 4, 5, 9][n % 7];
    const answer = await f.ask({kills: Object.fromEntries(creatures.map(id => [id, kills])),
      marks: creatures.flatMap(id => forms(mask(id)).map(k => [id, k, 1])),
      turns: Object.fromEntries(f.zones.map((z, i) => [i, z.turnsToExplore])), survived: Object.fromEntries(BOSSES.map(b => [b, survived]))});
    for (const id of creatures) row('CREATURE', [id, 0, kills, mask(id), survived], page(answer, id, survived));
  }
  for (const id of BOSSES) for (const survived of [0, 1, 2, 3, 4, 5, 9]) for (const mask of [0, ALL]) {
    const answer = await f.ask({kills: {[id]: 7}, marks: forms(mask).map(k => [id, k, 1]), survived: {[id]: survived}});
    row('CREATURE', [id, 0, 7, mask, survived], page(answer, id, survived));
  }

  // Unbeaten creatures on both sides of the opening of every tier. One of them won
  // against the player, which leaves rows without a victory.
  for (const at of [0, 0.25, 0.5, 0.75, 1]) for (const step of [-1, 0, 1]) {
    const turns = f.zones.map(z => Math.min(z.turnsToExplore ?? 0, Math.max(0, at * (z.turnsToExplore ?? 0) + step)));
    const {tiles} = f.list(await f.ask({kills: {3: 0}, marks: [[3, 4, 0]], turns}));
    for (const {id, text} of tiles) {
      if (id === null) { assert.equal(text, '???'); continue; }
      const tier = text.match(/^Locked — (\w+)$/)?.[1];
      assert.ok(tier || text === '???', text);
      see(tier ? 'Locked' : 'Unknown');
      row('CREATURE', [id, turns[f.zones.indexOf(f.wild[id].zone)], 0, 0, 0], tier ? [2, tier] : [1]);
    }
  }

  // The order of the list and its heading for many different sets of victories.
  let seed = 1;
  const draw = () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 2 ** 32;
  for (let n = 0; n < 40; n++) {
    const kills = creatures.map(id => n === 0 ? 0 : n === 1 ? 1 : n === 2 ? +(id === 106) : draw() < n / 40 ? Math.ceil(draw() * 60) : 0);
    const {heading, tiles} = f.list(await f.ask({kills: Object.fromEntries(kills.entries())}));
    const [, beaten, listed] = heading.match(/^Monsters (\d+)\/(\d+)$/);
    const wild = tiles.filter(t => t.id !== null);
    assert.equal(wild.length, WILD);
    assert.ok(wild.every(t => !kills[t.id] || t.text === `${f.wild[t.id].name} x${kills[t.id]}`));
    row('LIST', kills, [beaten, listed, ...wild.map(t => t.id)]);
  }

  // The variants at every limit. Their victories come from one or from many creatures.
  for (const total of [0, 1, 2, 3, 4, 9, 10, 11, 0xffffffff]) for (const spread of [false, true]) {
    const parts = spread ? creatures.map(id => Math.floor(total / WILD) + +(id < total % WILD)) : [total];
    const answer = await f.ask({marks: f.prefixes.flatMap((_, i) => parts.map((n, id) => [id, i + 1, n]))});
    assert.ok(answer.prefixSummary.every(p => p.totalKills === total));
    row('AMONG', creatures.map(id => parts[id] ?? 0), [total]);
    for (const [i, lines] of f.variants(answer).entries()) {
      const [title, about, ...facts] = lines;
      if (title === '???') { assert.deepEqual([total, about], [0, 'Encounter this prefix to learn about it.']); row('VARIANT', [i + 1, total], [0]); continue; }
      assert.match(title, RegExp(`^\\w+ ${total} defeated$`));
      const missing = facts[0].match(/^Defeat (\d+) more to reveal effects\.$/)?.[1];
      see(missing ? 'Effects hidden' : 'Effects');
      if (facts[1]) see('Spell');
      row('VARIANT', [i + 1, total], [1, missing ?? 0, about, ...(missing ? [] : [...facts[0].match(/[A-Z]+ [\d.]+x/g), ...facts.slice(1)])]);
    }
  }
  for (const part of ['HP', 'Accuracy', 'Accuracy hidden', 'Defence', 'Defence hidden', 'Appearance', 'Behaviour', 'Behaviour hidden',
    'Lore', 'Lore hidden', 'Known Drops', 'Mastered', 'Move', 'Locked', 'Unknown', 'Effects', 'Effects hidden', 'Spell']) assert.ok(shown[part], part);
  assert.ok(!shown['HP hidden'] && !shown['Appearance hidden']);
  return {rows: [...rows.values()], summary: {counts, shown, source_sha256}};
}

if (import.meta.main) await replay('bestiary_replay', corpus,
  'Supplied victories, marks, explored turns and survived rounds. No HTTP, DB or browser.', {
  source_sha256: 'de0596001f972f5a8c8830e5dcfce62df1e696faebacac47a6d60c2fcc40ef6d',
  input_sha256: '4036d26663fb2eb18fd1d894d65eeed3690f850b8525b17abf52cb4f0d928af0',
  output_sha256: '5636b02245ac5cc328b435b65cf85a3d54a55971affbc8acced6c1255b726d50',
});
