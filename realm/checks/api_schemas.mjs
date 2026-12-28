// Read declarations as data. Only the Zod forms in the pinned request schemas are needed.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {revision} from '../../inventory/pinned.mjs';

const files = new Map();
function source(file) {
  if (!files.has(file)) {
    const path = file.startsWith('shared/') ? 'packages/shared/src/' + file.slice(7)
      : 'apps/api/src/' + (/^(services|utils)\//.test(file) ? file : 'routes/' + file);
    const game = process.argv[4] ?? 'game';
    files.set(file, execFileSync('git', ['-C', game, 'show', revision + ':' + path + '.ts'], {
      encoding: 'utf8', env: {...process.env, GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: 'none'},
    }));
  }
  return files.get(file);
}

function declaration(file, name) {
  const start = new RegExp('const ' + name + '(?:: [^=]+)?\\s*=\\s*').exec(source(file));
  assert(start, file + '.' + name);
  return source(file).slice(start.index + start[0].length);
}

// Match one balanced group, splitting only its own commas. Ignore commas and braces in
// strings, comments and the two simple regular expression forms used by these schemas.
function group(text) {
  assert('([{'.includes(text[0]), text.slice(0, 50));
  const parts = [];
  let start = 1, depth = 1;
  const tokens = /'[^']*'|\/\/[^\n]*|\/\^[^/]+\$\/|[()[\]{},]/g;
  tokens.lastIndex = 1;
  for (let token; (token = tokens.exec(text));) {
    const c = token[0];
    if (c.length > 1) continue;
    if ('([{'.includes(c)) depth++;
    if (')]}'.includes(c)) depth--;
    if (!depth || (depth === 1 && c === ',')) {
      const part = text.slice(start, token.index).trim();
      if (part) parts.push(part);
      start = tokens.lastIndex;
      if (!depth) return [parts, text.slice(start)];
    }
  }
  throw Error('Unclosed schema expression');
}

function number(text) {
  if (/^-?[\d_]+(?:\.\d+)?$/.test(text)) return Number(text.replaceAll('_', ''));
  if (text.startsWith('TUTORIAL_')) return number(declaration('shared/constants/tutorialConstants', text).split(';')[0]);
  const [name, key] = text.split('.');
  const [entries] = group(declaration('shared/constants/gameConstants', name).replace(/\/\*[^]*?\*\//g, ''));
  const entry = entries.find(item => item.replace(/\/\/[^\n]*/g, '').trim().startsWith(key + ':'));
  assert(entry, text);
  return number(entry.split(key + ':')[1].trim());
}

function choices(text) {
  if (text.startsWith('[')) return group(text)[0].flatMap(item => {
    if (item.startsWith('...')) return choices(item.slice(3));
    assert.match(item, /^'[^']+'$/);
    return item.slice(1, -1);
  });
  const file = text.startsWith('SUPPORT_') || text === 'DISCORD_SUPPORT_BUTTON_STATUSES' ? 'shared/support/supportTickets'
    : text === 'DISCORD_NOTIFICATION_TYPES' ? 'shared/discord/discordNotifications'
    : text === 'RARITY_ENUM' ? 'player' : 'shared/types/player.types';
  return choices(declaration(file, text.split(' ')[0]));
}

function fields(file, text) {
  const entries = {};
  for (const part of group(text)[0]) {
    if (part === '...paginationSchema') {
      Object.assign(entries, fields('utils/routeHelpers', declaration('utils/routeHelpers', 'paginationSchema')));
      continue;
    }
    const [, key, expression] = /^(\w+):\s*([^]*)$/.exec(part) ?? [];
    assert(key && !entries[key], file + ' ' + part);
    entries[key] = field(file, expression);
  }
  return entries;
}

function field(file, expression) {
  if (expression === 'discordSnowflakeSchema') {
    const id = declaration('services/discordSchemas', expression).split(';')[0];
    const pattern = declaration('shared/discord/discordIds', 'DISCORD_SNOWFLAKE_REGEX').split(';')[0];
    return field(file, id.replace('DISCORD_SNOWFLAKE_REGEX', pattern));
  }
  const alias = /^(\w+)(?=\.|$)/.exec(expression)?.[1];
  if (alias === 'supportTicketStatusListSchema') {
    return {type: 'statuses', optional: true, choices: choices('SUPPORT_TICKET_STATUSES')};
  }
  if (alias && alias !== 'z') {
    const base = schema(file, alias);
    assert(['', '.optional()'].includes(expression.slice(alias.length)));
    return {...base, optional: expression.endsWith('.optional()')};
  }
  const [, coerce, type, rest] = /^z\.(coerce\.)?(\w+)(?:<AttributeType>)?([^]*)$/.exec(expression) ?? [];
  assert(type, expression);
  const [args, tail] = group(rest);
  const spec = {type, coerce: !!coerce};
  switch (type) {
    case 'custom': spec.choices = choices('ATTRIBUTE_TYPES'); break;
    case 'enum': spec.choices = choices(args[0]); break;
    case 'array': spec.item = field(file, args[0]); break;
    case 'record': spec.key = field(file, args[0]); spec.item = field(file, args[1]); break;
    case 'object': spec.fields = fields(file, args[0]); return spec;
    default: assert(['number', 'string', 'boolean'].includes(type), expression);
  }
  for (let more = tail; more;) {
    const [, op, rest] = /^\.(\w+)([^]*)$/.exec(more) ?? [];
    assert(op, more);
    const [[arg], next] = group(rest);
    more = next;
    switch (op) {
      case 'min': case 'max': spec[op] = number(arg); break;
      case 'positive': spec.min = 1; break; // all positive fields at this pin are integers
      case 'nonnegative': spec.min = 0; break;
      case 'refine':
        if (arg.includes('GATHERING_SKILLS')) spec.choices = choices('GATHERING_SKILLS');
        else spec.step = Number(arg.match(/% (\d+) === 0/)[1]);
        break;
      case 'default':
        spec.default = arg === 'null' ? null : arg.startsWith("'") ? arg.slice(1, -1) : number(arg);
        break;
      case 'or': return field(file, arg); // uuid or any nonempty string
      case 'regex': {
        spec.regex = arg;
        // The three Discord patterns accept runs of digits. Use their quantifiers as ordinary length bounds.
        const run = /^\/\^(?:\\d|\[a-f0-9\]|\[a-z0-9_\])\{(\d+)(?:,(\d+))?\}\$\/$/.exec(arg);
        if (run) Object.assign(spec, {digits: true, min: Number(run[1]), max: Number(run[2] ?? run[1])});
        break;
      }
      case 'transform':
        assert.equal(arg, '(value) => new Date(value)');
        assert(spec.datetime); // The API passes the validated text to the action.
        break;
      default:
        assert(['int', 'uuid', 'optional', 'nullable', 'datetime', 'trim', 'toUpperCase', 'toLowerCase', 'url', 'email'].includes(op), op);
        spec[op] = true;
    }
  }
  return spec;
}

function schema(file, name) {
  if (file === 'combat/sites' && name === 'siteId') {
    const uuid = declaration(file, name).split('.parse(')[0];
    return {type: 'object', fields: {id: field(file, uuid)}};
  }
  const text = file === 'notifications' && name === 'unsubscribeSchema'
    ? source(file).match(/const \{ endpoint \} = (z\.object\(.*?\))\.parse/)[1]
    : declaration(file, name);
  if (text.startsWith('z.enum(')) return {type: 'enum', choices: choices(group(text.slice(6))[0][0])};
  const extend = /^(\w+Schema)\.extend/.exec(text);
  if (extend) {
    const base = schema(extend[1] === 'createSupportTicketSchema' ? 'services/supportTicketSchemas' : file, extend[1]);
    const [[body], tail] = group(text.slice(extend[0].length));
    assert(tail.startsWith('.strict()'));
    return {type: 'object', fields: {...base.fields, ...fields(file, body)}, strict: true};
  }
  assert(text.startsWith('z.object('), file + '.' + name);
  const [[body], tail] = group(text.slice(8));
  return {type: 'object', fields: fields(file, body), strict: tail.startsWith('.strict()'), defaultEmpty: tail.startsWith('.default({})')};
}

export function routes() {
  const plan = readFileSync(new URL('./api_routes.txt', import.meta.url), 'utf8');
  return plan.trim().split(/\r?\n/).map(line => {
    const [method, path, head, variant, ...bindings] = line.split(' ');
    const groups = {};
    for (const binding of bindings) {
      const [where, file, name] = binding.split(/[=.]/);
      const spec = schema(file, name === 'siteId' ? name : name + 'Schema');
      assert(!groups[where] && spec.fields, binding);
      groups[where] = spec;
    }
    // Extra defaults and bounds applied by the handlers after Zod.
    if (variant === 'Signup') groups.body.fields.autoSignUp.default = false;
    if (variant === 'DiscordReplay') groups.query.fields.page.default = 1;
    if (variant === 'ContributeTurns') groups.body.fields.source.default = 'player';
    if (variant === 'Estimate') {
      const turns = groups.query.fields.turns;
      turns.min = number('EXPLORATION_CONSTANTS.MIN_EXPLORATION_TURNS');
      turns.max = number('EXPLORATION_CONSTANTS.MAX_EXPLORATION_TURNS');
    }
    const bot = path.startsWith('/api/v1/discord/') && path !== '/api/v1/discord/link';
    return {method, path, head, variant, groups, bot};
  });
}
