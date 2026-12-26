// Node 24. The pinned bestiary route on in-memory rows and the pinned screen on
// its answer. Only the database, the session, frames and icons are replaced.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {stripTypeScriptTypes} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {compileFunction} from 'node:vm';
import {database, pinned, revision, shared, stub} from '../../inventory/pinned.mjs';

const files = {
  shared,
  prefixes: ['packages/shared/src/constants/mobPrefixes.ts',
    'e8d55dad51a14b3577a654e8da71b47ff6f03674362b2cb59f39a935f81a10d4'],
  tiers: ['packages/shared/src/utils/tierUtils.ts',
    '2a4cb8be2730ce1dbb992fcb353ef3bd44c123f7f2a9eaccaee85b4f440ff8c6'],
  route: ['apps/api/src/routes/bestiary.ts',
    '3b44cb8db0589a22a3f39591b56a3d5c66c9f46b3d551d303e0fe39caf0430b2'],
  texts: ['apps/api/src/services/bestiaryService.ts',
    '0454f57070e3f1927ca6515cfcaf136fc7b0e92f4a173445080e1844653b007c'],
  explored: ['apps/api/src/services/zoneExplorationService.ts',
    '461154bd6c594c72c052b32a6696952edb5bd993ddbb04c41041f43657816972'],
  actions: ['packages/shared/src/constants/bossTemplateDefinitions.ts',
    'f13ba66ced2026cd0f6845dfbedf8ce834d590468687e9eee27bed6109876d7e'],
  pictures: ['apps/web/src/lib/assets.ts',
    'fbeda3a8e62054e2c2e8260c8e14f055f8cdfdd7dae175b18e7dc08d9a9e2d35'],
  rarity: ['apps/web/src/lib/rarity.ts',
    '43c0e07e6350ef0a2dd1c585d558de936b7592a323d6fac2e71cc1c0cb143685'],
  ids: ['packages/database/prisma/seed-data/ids.ts',
    'e887fa28e21d53e7148fe87bffad68c4aa3222513265939f54a0b03b70c5f7aa'],
  mobs: ['packages/database/prisma/seed-data/mobs.ts',
    '5c800fef63476e705435d5012854772c19678e46d9ff5b326c9444c6b3cf8cea'],
  items: ['packages/database/prisma/seed-data/items.ts',
    '1acabc968c8c4ca7fdad80b22a12c32fe106dcc286a0dfce9755b5d20bdf5444'],
  drops: ['packages/database/prisma/seed-data/drops.ts',
    '127a186d703575d391c2f0a6919ddf87cb458e9e3007c24aba4202167f90242e'],
  flavour: ['packages/database/prisma/seed-data/mobFlavorText.ts',
    'd7bca81fbb362687840837db557e74b84c8f089989a2f56fd3dbc7bf99908d7c'],
};
const texts = {
  seed: ['packages/database/prisma/seed.ts',
    'd9ba7d6d201a550cca618653a65cc8b0740de08a6259c5c84ab55d66f4e3a1b2'],
  screen: ['apps/web/src/components/screens/Bestiary.tsx',
    'ae7afc4d4da9cd41fdcff64a3cc2406632cbec92283be98e04d70eede315b76c'],
  renderer: ['apps/web/src/app/game/renderers/coreScreenRenderers.tsx',
    '4da581ce1024396e84c4d29da1dfec292ea0c65466987baa205ef548396ff50c'],
  shell: ['apps/web/src/components/common/bestiary/BestiaryModalShell.tsx',
    '06fe9e092b288b281207817a2b39df2537accc969d6c1ab0d8f147a88a8280e8'],
  stats: ['apps/web/src/components/common/bestiary/MonsterStatBlock.tsx',
    'b6f743b8fd24a83ddf258519080b4008099927fcbd0346f08c9bc7e32959077a'],
  section: ['apps/web/src/components/common/CollapsibleLoreSection.tsx',
    '423f250769eacc296675013073d45b725875773189820daa7939828407864860'],
};
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
export const source_sha256 = hash(JSON.stringify({...files, ...texts}));
export const WILD = 107;
export const BOSSES = [14, 26];
const PLAYER = 'player';

function read(game, [path, digest]) {
  const bytes = execFileSync('git', ['-C', game, 'show', revision + ':' + path]);
  assert.equal(hash(bytes), digest, path);
  return bytes.toString();
}

function section(text, start, stop) {
  const i = text.indexOf(start), j = text.indexOf(stop, i + start.length);
  assert.ok(i >= 0 && j > i, start);
  return text.slice(i, j);
}

// Turns the elements of a TSX file into calls of h(tag, props, ...children) and
// leaves the rest alone. It knows only the syntax that these screens use.
export function elements(source) {
  let i = 0;
  const fail = what => assert.fail(`${what} at ${source.slice(i, i + 60)}`);
  const skip = () => { while (/\s/.test(source[i])) i++; };
  const match = re => {
    re.lastIndex = i;
    const found = re.exec(source);
    if (found) i = re.lastIndex;
    return found?.[0];
  };
  function code(close) {
    let text = '', depth = 0;
    while (i < source.length) {
      const c = source[i];
      if (match(/\/\/.*|\/\*[^]*?\*\//y)) continue;
      const quoted = match(/'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"/y);
      if (quoted) { text += quoted; continue; }
      if (c === '`') { text += template(); continue; }
      if (c === '<' && /[A-Za-z>]/.test(source[i + 1]) && /(?:^|[(,=?:&|>{[]|\breturn)\s*$/.test(text)) {
        text += element();
        continue;
      }
      if ('([{'.includes(c)) depth++;
      if (')]}'.includes(c) && depth-- === 0) return c === close ? text : fail('Unexpected ' + c);
      text += c;
      i++;
    }
    return close ? fail('No ' + close) : text;
  }
  function braces() {
    i++;
    const text = code('}');
    i++;
    return text;
  }
  function template() {
    let text = source[i++];
    while (source[i] !== '`') {
      if (source.startsWith('${', i)) { i++; text += '${' + braces() + '}'; }
      else text += match(/\\?[^]/y);
    }
    return text + source[i++];
  }
  function element() {
    i++;
    const tag = match(/[\w.]*/y), props = [], children = [];
    for (skip(); !/[/>]/.test(source[i]); skip()) {
      const name = match(/[\w-]+/y) ?? fail('No attribute');
      let value = 'true';
      if (match(/=/y)) value = source[i] === '{' ? braces() : match(/"[^"]*"/y) ?? fail('No value');
      props.push(JSON.stringify(name) + ': (' + value + ')');
    }
    const empty = match(/\/>/y);
    if (!empty) {
      i++;
      while (!source.startsWith('</', i)) {
        if (source[i] === '<') children.push(element());
        else if (source[i] === '{') { const text = braces(); if (text.trim()) children.push('(' + text + ')'); }
        else {
          const lines = match(/[^<{]+/y).split('\n');
          const words = lines.map((l, n) => (n ? l.trimStart() : l)).map((l, n) => (n < lines.length - 1 ? l.trimEnd() : l));
          const text = words.filter(Boolean).join(' ').replaceAll('&apos;', "'");
          assert.ok(!/&\w+;/.test(text), text);
          if (text) children.push(JSON.stringify(text));
        }
      }
      assert.equal(match(/<\/[\w.]*>/y), `</${tag}>`);
    }
    const kind = !tag ? 'null' : /^[a-z]/.test(tag) ? JSON.stringify(tag) : tag;
    return `h(${[kind, `{${props.join(', ')}}`, ...children].join(', ')})`;
  }
  return code();
}

const h = (tag, props, ...children) => ({tag, props, children});

function components(source, names, scope) {
  const body = source.replace(/^import\s[^;]*;/gm, '').replace(/^export /gm, '');
  const all = {h, ...scope};
  return compileFunction(`${stripTypeScriptTypes(elements(body))}\nreturn {${names}};`, Object.keys(all))(...Object.values(all));
}

// Calls every component, so that only plain tags and texts remain.
function expand(node) {
  if (node === null || node === undefined || typeof node === 'boolean') return [];
  if (Array.isArray(node)) return node.flatMap(expand);
  if (typeof node !== 'object') return [String(node)];
  const {tag, props, children} = node;
  if (typeof tag === 'function') return expand(tag({...props, children}));
  if (tag === null) return expand(children);
  return [{tag, props, children: expand(children)}];
}
const all = (nodes, test) => nodes.flatMap(n => typeof n === 'string' ? [] : [...(test(n) ? [n] : []), ...all(n.children, test)]);
// A span ends a word but not a line. Every other element is a line of its own.
function flow(nodes, out = ['']) {
  for (const n of nodes) {
    if (typeof n === 'string') { out[out.length - 1] += n; continue; }
    if (n.tag === 'span') { out[out.length - 1] += ' '; flow(n.children, out); out[out.length - 1] += ' '; continue; }
    out.push('');
    flow(n.children, out);
    out.push('');
  }
  return out;
}
const lines = nodes => flow(nodes).map(l => l.replace(/\s+/g, ' ').trim()).filter(Boolean);
const picture = src => src.match(/^\/assets\/\w+\/[a-z]+_(\w+)-pixelated-128\.webp$/)[1];

export async function fixture(game = fileURLToPath(new URL('../../game/', import.meta.url))) {
  const url = key => JSON.stringify(pathToFileURL(resolve(game, files[key][0])).href);
  const router = stub('export const routes = {}; export const Router = () => ({use() {}, get(path, run) { routes[path] = run; }});');
  const {urls, close} = pinned(game, files, {
    '@pocketrealm/shared': stub(['shared', 'prefixes', 'tiers'].map(key => `export * from ${url(key)};`).join('')),
    '@pocketrealm/shared/constants/bossTemplateDefinitions': 'actions', '@pocketrealm/database': database, express: router,
    '../constants/gameConstants': 'shared', './gameConstants': 'shared', './ids': 'ids',
    '../middleware/auth': stub('export const authenticate = null;'),
    '../utils/asyncHandler': stub('export const asyncHandler = run => run;'),
    '../services/zoneExplorationService': 'explored', '../services/bestiaryService': 'texts',
    '../services/expeditionBestiaryService': stub('export const getExpeditionBestiary = null;'),
    '../services/bossBestiaryService': stub('export const getWorldBossBestiary = null;'),
    crypto: stub('let n = 0; export const randomUUID = () => String(++n);'),
  });
  const loaded = {};
  try {
    // The original draws new identifiers for each seeding. Symbolic ones join the same rows.
    const {IDS} = await import(urls.ids);
    for (const [group, entries] of Object.entries(IDS)) for (const key of Object.keys(entries)) entries[key] = group + '.' + key;
    for (const key of Object.keys(files)) loaded[key] = await import(urls[key]);
  } finally {
    close();
  }
  const {routes} = await import(router), {prisma} = await import(database);
  const zoneRows = section(read(game, texts.seed), 'const explorationTiers =', 'const zonesWithFlavor');
  const zones = compileFunction(stripTypeScriptTypes(zoneRows) + '\nreturn zones;', ['IDS'])(loaded.ids.IDS);
  const items = new Map(loaded.items.getAllItemTemplates().map(t => [t.id, t]));
  const drops = loaded.drops.getAllDropTables();
  const templates = loaded.mobs.getAllMobTemplates().map(m => {
    const text = loaded.flavour.MOB_FLAVOR_TEXT[m.name];
    return {...m, zone: zones.find(z => z.id === m.zoneId), flavorAppearance: text?.appearance ?? null,
      flavorBehavior: text?.behavior ?? null, flavorLore: text?.lore ?? null,
      dropTables: drops.filter(d => d.mobTemplateId === m.id).map(d => ({...d, itemTemplate: items.get(d.itemTemplateId)}))};
  });
  // The native number of a creature is its place among those of the wild.
  const wild = templates.filter(m => !m.isExpeditionMob);
  assert.deepEqual([templates.length, wild.length, zones.length], [139, WILD, 11]);
  assert.deepEqual(templates.slice(0, WILD), wild);
  const number = new Map(wild.map((m, i) => [m.id, i]));
  const prefixes = loaded.prefixes.getAllMobPrefixes().map(p => p.key);
  const place = m => zones.indexOf(m.zone);

  // One answer of the route. `marks` holds [creature, variant from one, victories].
  // A plain creature has no description, as when its seed has none.
  async function ask({kills = {}, marks = [], turns = {}, survived = {}, plain = false}) {
    const id = n => wild[n]?.id ?? assert.fail('creature ' + n);
    const own = rows => ({findMany({where, select}) {
      assert.deepEqual(where, {playerId: PLAYER});
      return rows.map(row => { assert.deepEqual(Object.keys(row), Object.keys(select)); return row; });
    }});
    const client = {
      mobTemplate: {findMany({include, orderBy, take, ...rest}) {
        assert.deepEqual([rest, Object.keys(include), orderBy], [{}, ['zone', 'dropTables'], [{zoneId: 'asc'}, {name: 'asc'}]]);
        assert.ok(take >= templates.length);
        // The order of zones depends on the installation. This is the order of the map.
        const rows = templates.toSorted((a, b) => place(a) - place(b) || (a.name < b.name ? -1 : 1));
        return plain ? rows.map(m => ({...m, flavorAppearance: null, flavorBehavior: null, flavorLore: null})) : rows;
      }},
      playerBestiary: own(Object.entries(kills).map(([n, k]) => ({mobTemplateId: id(n), kills: k}))),
      playerBestiaryPrefix: own(marks.map(([n, k, won]) => ({mobTemplateId: id(n), prefix: prefixes[k - 1], kills: won}))),
      playerZoneExploration: own(Object.entries(turns).map(([z, n]) => ({zoneId: zones[z].id, turnsExplored: n}))),
      playerBossRotation: own(Object.entries(survived).map(([n, r]) => ({mobTemplateId: id(n), roundsRevealed: r}))),
    };
    assert.deepEqual(Object.keys(prisma), [], 'Expected an idle fixture client');
    Object.assign(prisma, client);
    let body;
    try {
      await routes['/']({player: {playerId: PLAYER}}, {set() {}, json(value) { body = JSON.parse(JSON.stringify(value)); }});
    } finally {
      for (const key of Object.keys(client)) delete prisma[key];
    }
    assert.equal(body.mobs.length, templates.length);
    return body;
  }

  const inner = ({children}) => children, nothing = () => null;
  const icons = Object.fromEntries(['BookOpen', 'MapPin', 'Sword', 'Shield', 'Heart', 'Lock', 'X', 'ChevronRight'].map(name => [name, nothing]));
  const frame = {...icons, PixelCard: inner, PixelButton: nothing, ModalOverlay: inner,
    useId: () => 'section', useSessionStorageToggle: () => [true, nothing]};
  const shell = components(read(game, texts.shell), 'BestiaryModalShell', frame);
  const stats = components(read(game, texts.stats), 'MonsterStatBlock', frame);
  const fold = components(read(game, texts.section), 'CollapsibleLoreSection', frame);
  const states = [];
  const {Bestiary} = components(read(game, texts.screen), 'Bestiary', {...frame, ...shell, ...stats, ...fold,
    ...loaded.shared, ...loaded.prefixes, ...loaded.tiers, ...loaded.rarity, ...loaded.pictures, Image: 'img',
    ScreenContainer: inner, FeatureTutorial: nothing, StatBar: nothing, RotationDisplay: nothing,
    useMemo: make => make(), useState: initial => [states.length ? states.shift() : initial, nothing]});
  // The mapping between the answer and the screen, without the frame around it.
  const mapping = section(read(game, texts.renderer), 'monsters={gc.bestiaryMobs.map(', '\n      prefixSummary=');
  const monsters = compileFunction('return ' + mapping.slice('monsters={'.length, mapping.lastIndexOf('}')) + ';',
    ['gc', 'monsterImageSrc', 'itemImageSrc']);

  // The first two states of the screen are the open creature and the open tab.
  function show(answer, open, tab, showBestiaryLore = true) {
    const rows = monsters({bestiaryMobs: answer.mobs}, loaded.pictures.monsterImageSrc, loaded.pictures.itemImageSrc);
    states.push(open === null ? null : rows.find(m => m.id === wild[open].id), tab);
    const tree = expand(h(Bestiary, {monsters: rows, prefixSummary: answer.prefixSummary, expeditionThemes: [], worldBosses: [], showBestiaryLore}));
    assert.deepEqual(states, []);
    return tree;
  }

  return {
    wild, zones, prefixes, ask,
    // The tiles in their order. One of an expedition creature has no number.
    list(answer) {
      const tree = show(answer, null, 'monsters');
      const order = answer.mobs.toSorted((a, b) => b.isDiscovered - a.isDiscovered);
      const tiles = all(tree, n => n.tag === 'button' && n.props.className === 'aspect-square');
      assert.equal(tiles.length, order.length);
      return {heading: lines(all(tree, n => n.tag === 'button'))[0], tiles: tiles.map((t, i) => {
        const [image] = all([t], n => n.tag === 'img');
        assert.equal(t.props.disabled, !order[i].isDiscovered);
        return {id: number.get(order[i].id) ?? null, text: lines([t]).join(' '),
          picture: t.props.disabled ? null : picture(image.props.src)};
      })};
    },
    // The open window in lines. `drops` holds what a line cannot say.
    page(answer, id, lore = true) {
      const tree = show(answer, id, 'monsters', lore);
      const [box] = all(tree, n => n.tag === 'div' && n.props.className === 'max-w-sm w-full max-h-[80vh] overflow-y-auto');
      const [head, ...goods] = all([box], n => n.tag === 'img');
      const colours = Object.values(loaded.rarity.RARITY_COLORS);
      const frames = all([box], n => n.props.style?.borderColor).map(n => colours.indexOf(n.props.style.borderColor) + 1);
      const mob = answer.mobs.find(m => m.id === wild[id].id);
      assert.equal(frames.length, goods.length);
      return {lines: lines([box]), picture: picture(head.props.src),
        variants: all([box], n => n.props.title).map(n => n.props.title),
        warned: all([box], n => n.props.className?.includes('font-bold') && n.tag === 'span'
          && n.props.className.includes('--rpg-red')).map(n => lines([n])[0]),
        drops: goods.map((g, i) => ({picture: picture(g.props.src), rarity: frames[i], name: mob.drops[i].item.name,
          percent: mob.drops[i].dropRate, low: mob.drops[i].minQuantity, high: mob.drops[i].maxQuantity}))};
    },
    variants(answer) {
      return all(show(answer, null, 'prefixes'), n => n.props.className?.startsWith('rounded-lg border-2')).map(n => lines([n]));
    },
  };
}
