// Synthetic requests independent of the recordings. Change a single field in a valid
// request, including each nested field of a slot, condition, record or attachment.
import assert from 'node:assert/strict';

function sample(spec, key, variant) {
  if (spec.fields) return Object.fromEntries(Object.entries(spec.fields).map(([k, v]) => [k, sample(v, k, variant)]));
  if (spec.type === 'array') return [sample(spec.item, key, variant)];
  if (spec.type === 'record') return {[spec.key.choices?.[0] ?? 'x']: sample(spec.item, key, variant)};
  if (spec.choices) return spec.choices[0];
  if (spec.type === 'boolean') return true;
  if (spec.type === 'number') return Math.max(1, spec.min ?? 1);
  if (spec.uuid) return '00000000-1234-4123-8123-' + Buffer.from(key).toString('hex').slice(0, 12).padEnd(12, '0');
  if (spec.digits) {
    if (key === 'category') return 'pvp_rating';
    if (key === 'messageFingerprint') return 'af'.repeat(spec.min / 2);
    return Buffer.from(key).toString('hex').replace(/[a-f]/g, '0').padEnd(spec.min, '1').slice(0, spec.min);
  }
  if (spec.datetime) return '2026-01-01T00:00:00Z';
  if (spec.email) return 'one@example.invalid';
  if (spec.url) return 'https://example.invalid/';
  if (key === 'code' && variant === 'Discord') return ' abcd1234 ';
  if (key === 'publicId') return 'SUP-A';
  if (key === 'itemId' && variant === 'Item') return 'vanguard_head';
  if (key === 'tag') return 'abc';
  return {npcKey: 'town-guard', projectKey: 'guild_forge', upgradeKey: 'xp_boost', exchangeKey: 'fangstone',
    password: 'Secure_12345', newPassword: 'Other_12345', description: 'description', title: 'title'}[key] ?? 'example';
}

function expected(spec, input) {
  if (input === undefined) return spec.default;
  if (input === null) return null;
  if (spec.fields) {
    const result = {};
    for (const [key, child] of Object.entries(spec.fields)) {
      const value = expected(child, input[key]);
      const renamed = {type: 'kind', query: 'search', body: 'message'}[key] ?? key;
      if (value !== undefined) result[snake(renamed)] = value;
    }
    return result;
  }
  if (spec.type === 'array') return input.map(value => expected(spec.item, value));
  if (spec.type === 'record') return input;
  if (spec.type === 'statuses') return input.split(',').map(x => x.trim()).filter(Boolean);
  if (spec.coerce) return Number(input);
  if (spec.trim) input = input.trim();
  if (spec.toUpperCase) return input.toUpperCase();
  if (spec.toLowerCase) return input.toLowerCase();
  return input;
}

function snake(key) { return key.replace(/[A-Z]/g, c => '_' + c.toLowerCase()); }

function converted({variant, groups}, request) {
  const value = {};
  for (const [key, raw] of Object.entries(request.params)) value[snake(key)] = raw;
  for (const [where, spec] of Object.entries(groups)) {
    Object.assign(value, expected(spec, request[where] ?? {}));
  }
  if (variant === 'Subscribe') {
    Object.assign(value, value.keys);
    delete value.keys;
  }
  if (variant === 'Id') return {id: value.id ?? value.public_id ?? value.player_id};
  // Logout uses refreshSchema.safeParse and ignores the token when parsing fails.
  if (variant === 'Logout' && !value.refresh_token) delete value.refresh_token;
  const {query} = request;
  if (variant === 'ItemFilter') {
    if (query.search) value.search = query.search;
    if (query.type) value.kind = query.type;
  }
  if (variant === 'ZoneFilter' && query.zoneId) value.zone_id = query.zoneId;
  if (variant === 'Ranking' || variant === 'Crowns') value.around_me = query.around_me === 'true';
  if (variant === 'Ranking') {
    value.period = query.period === 'weekly' ? 'weekly' : 'alltime';
    if (query.seasonId) value.season_id = query.seasonId;
  }
  if (variant === 'Crowns' && Number(query.limit) > 0) value.limit = Number(query.limit);
  return value;
}

function adjacent(field, n, direction) {
  if (field.type !== 'number' || field.int) return n + direction * (field.step ?? 1);
  // Both decimal endpoints at this pin are positive. Step exactly one binary64 value.
  assert(n > 0);
  const view = new DataView(new ArrayBuffer(8));
  view.setFloat64(0, n);
  view.setBigUint64(0, view.getBigUint64(0) + BigInt(direction));
  return view.getFloat64(0);
}

function edge(spec, n) {
  if (spec.type === 'number') return n;
  if (spec.digits) return '1'.repeat(n);
  if (spec.type === 'array') return Array.from({length: n}, () => sample(spec.item, 'item'));
  const prefix = spec.url ? 'https://example.invalid/' : '';
  return prefix + 'X7zQ'.repeat(Math.ceil(n / 4)).slice(0, n - prefix.length);
}

// A passing schema can still be rejected by an immediate service check. Distinguish
// that refusal from a schema error so both sides of the boundary are observable.
const catalog = {npcKey: 'UNKNOWN_NPC', projectKey: 'INVALID_PROJECT', upgradeKey: 'INVALID_UPGRADE', exchangeKey: 'INVALID_EXCHANGE'};
const required = spec => !spec.optional && !Object.hasOwn(spec, 'default');

export function boundaries(route) {
  const {method, path, variant, groups} = route;
  const rows = [];
  const base = {params: {}, query: {}, body: {}};
  for (const [, key] of path.matchAll(/:(\w+)/g)) base.params[key] = key === 'category' ? 'pvp_rating' : key + '-raw';
  for (const [where, spec] of Object.entries(groups)) Object.assign(base[where], sample(spec, '', variant));
  if (variant === 'Explore') delete base.body.prospectingResourceNodeId;
  const invalid = {Signup: 'BOSS_SIGNUP_FAILED', Sites: 'INVALID_QUERY'}[variant] ?? 'VALIDATION_ERROR';

  function add(label, request, error, sender = route.bot ? 'bot' : 'admin') {
    const target = path.replace(/:(\w+)/g, (_, key) => request.params[key] ?? '');
    const query = new URLSearchParams(request.query).toString();
    const body = request.body === undefined ? '-' : Buffer.from(request.raw ?? JSON.stringify(request.body)).toString('hex');
    if (variant === 'Logout' && error === invalid) error = undefined;
    rows.push({label: method + ' ' + path + ' ' + label, path, variant, error,
      line: [method, target + (query ? '?' + query : ''), sender, body, 'schema'].join('\t'),
      value: error ? undefined : converted(route, request)});
  }
  add('valid', base);
  if (route.bot) add('admin without bot key', {...base, body: {}, query: {}}, 'BOT_UNAUTHORIZED', 'admin');
  if (route.head === 'payments::stripe_hook') add('raw before JSON', {...base, raw: '{'}, undefined, 'nobody');
  if (variant === 'DiscordAck') {
    const {deliveredIds, failedIds} = base.body;
    add('empty lists', {...base, body: {deliveredIds: [], failedIds: []}});
    add('repeated within list', {...base, body: {deliveredIds: [...deliveredIds, ...deliveredIds], failedIds}});
    add('overlapping lists', {...base, body: {deliveredIds, failedIds: [...failedIds, ...deliveredIds]}}, invalid);
  }
  if (variant === 'Explore') {
    const other = structuredClone(base);
    other.body.prospectingResourceNodeId = sample(groups.body.fields.prospectingResourceNodeId, 'other');
    add('both targets', other, invalid);
    delete other.body.trackingFamilyId;
    add('prospecting only', other);
  }
  for (const [where, spec] of Object.entries(groups)) {
    if (spec.defaultEmpty) add(where + ' absent', {...base, [where]: undefined});
    const minimal = structuredClone(base);
    for (const [key, field] of Object.entries(spec.fields)) if (!required(field)) delete minimal[where][key];
    const needsOne = where === 'body' && ['Settings', 'UpdateTicket'].includes(variant);
    add(where + ' minimal', minimal, needsOne ? invalid : undefined);
    if (spec.strict && where !== 'params') {
      const extra = structuredClone(base);
      extra[where].surplus = 'x';
      add(where + ' extra', extra, invalid);
    }
    for (const [key, field] of Object.entries(spec.fields)) visit(field, [where, key]);
  }

  function visit(field, keys) {
    const key = keys.at(-1);
    const label = keys.join('.');
    const change = (what, value, error) => {
      const request = structuredClone(base);
      const parent = keys.slice(0, -1).reduce((v, k) => v[k], request);
      if (value === undefined) delete parent[key];
      else parent[key] = value;
      if (variant === 'Explore' && key === 'prospectingResourceNodeId') delete request.body.trackingFamilyId;
      add(label + ' ' + what, request, error);
    };
    const isParam = keys[0] === 'params';
    if (typeof key === 'string' && !keys.slice(0, -1).includes('constantOverrides') && keys.at(-2) !== 'attributes') {
      const paired = ['condition', 'thenActionId', 'threshold', 'resource'].includes(key);
      change('omitted', undefined, isParam ? 'NO ROUTE' : required(field) || paired ? invalid : undefined);
    }
    if (field.nullable) change('null', null);
    if (field.key?.choices) change('unknown key', {unknown: 1}, invalid);
    if (field.type === 'boolean') change('false', false);
    if (field.type === 'statuses') change('multiple', 'new, accepted');
    if (field.type === 'string' && !field.min && !field.choices && !field.url && !field.uuid &&
        !field.email && !field.datetime && !field.regex && !isParam) {
      change('empty', '', key === 'itemId' && variant === 'Item' ? 'INVALID_ITEM' : undefined);
    }
    if (field.choices) {
      for (const choice of field.choices) change('choice ' + choice, choice);
      // A later original takes any move in a round. Without its tables the game refuses it after this check.
      change('outside choices', 'not_a_choice', variant === 'SiteRound' ? undefined : invalid);
    }
    if (field.uuid || field.url || field.datetime || field.email || field.regex) change('format', '!', invalid);
    if (field.digits) change('alphabet', 'A'.repeat(field.min), invalid);
    if (key === 'publicId') {
      for (const n of [0, 1, 16, 17]) change('suffix ' + n, 'SUP-' + 'A'.repeat(n), !n || n > 16 ? invalid : undefined);
    }
    if (field.int) change('fraction', (field.min ?? 1) + 0.5, invalid);
    if (field.coerce && keys[0] === 'body') change('coerce', '2');
    if (field.step) change('off step', field.min + 1, invalid);
    if (field.trim && !field.regex && !field.choices) {
      change('trim', key === 'tag' ? ' ab ' : '  ' + sample(field, key, variant) + '  ');
    }
    for (const [name, direction] of [['min', -1], ['max', 1]]) {
      if (field[name] === undefined) continue;
      const n = field[name];
      change(name + ' inside', edge(field, n), catalog[key]);
      if (n === 0 && field.type === 'array') {
        change('not an array', {}, invalid);
      } else {
        const error = isParam && n === 1 && field.type === 'string' ? 'NO ROUTE'
          : variant === 'Estimate' && key === 'turns' ? 'INVALID_TURNS' : invalid;
        change(name + ' outside', edge(field, adjacent(field, n, direction)), error);
      }
    }
    if (field.fields) {
      if (field.strict) change('extra', {...sample(field, key, variant), surplus: 'x'}, invalid);
      for (const [name, child] of Object.entries(field.fields)) visit(child, [...keys, name]);
    } else if (field.type === 'array') visit(field.item, [...keys, 0]);
    else if (field.type === 'record') visit(field.item, [...keys, field.key.choices?.[0] ?? 'x']);
  }

  const extras = {
    ItemFilter: {search: 'a', type: 'b'}, ZoneFilter: {zoneId: 'zone'}, Ranking: {around_me: 'true', period: 'weekly', seasonId: 'a'},
    Crowns: {around_me: 'true', limit: '1'},
  };
  if (extras[variant]) add('query', {...base, query: extras[variant]});
  if (variant === 'Crowns') add('zero', {...base, query: {limit: '0'}});
  if (variant === 'SpawnEvent') {
    for (const templateIndex of [67, 68]) add('template ' + templateIndex,
      {...base, body: {...base.body, templateIndex}}, templateIndex === 68 ? 'INVALID_TEMPLATE' : undefined);
  }
  if (variant === 'Upgrade') {
    for (const tier of [2, 10, 25, 26]) add('tier ' + tier, {...base, body: {...base.body, tier}},
      [10, 25].includes(tier) ? undefined : 'INVALID_TIER');
  }
  assert(rows.length);
  return rows;
}
