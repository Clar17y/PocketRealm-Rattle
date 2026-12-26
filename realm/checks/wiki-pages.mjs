// Takes a page of the wiki apart and compares it with what the original says.
// Every line with a number needs one expectation, and every table is compared
// whole. So no number can stay unchecked.

const units = ['half', 'halves', 'quarters?', 'thirds?', 'fifths?', 'tenths?', 'twice', 'doubled?', 'hundred'];
export const small = ['two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven',
  'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen', 'twenty'];
// The words one, once and first are no numbers here. They are everywhere.
const number = new RegExp('[+−]?\\d+(?:,\\d{3})*(?:\\.\\d+)?[%×]?|[½¼¾²³]|\\b(?:' + [...small, ...units].join('|') + ')\\b', 'gi');

const plain = html => html.replace(/<[^>]*>/g, '').replace(/&(lt|gt|quot|#39|amp);/g,
  (_, name) => ({lt:'<', gt:'>', quot:'"', '#39':"'", amp:'&'})[name]);
export const numbers = text => (text.match(number) ?? []).map(t => t.toLowerCase());

/// Every number in the text of a page and where it stands.
export function tokens(body) {
  const start = Math.max(body.indexOf('<article'), 0);
  return [...body.slice(start).matchAll(/>([^<]+)</g)].flatMap(t =>
    [...t[1].matchAll(number)].map(m => ({at:start + t.index + 1 + m.index, word:m[0]})));
}

/// Lines with numbers and tables, in the order of the page.
export function blocks(body) {
  const start = body.indexOf('<article');
  const found = [];
  for (const [, tag, text, table] of body.slice(start < 0 ? 0 : start)
    .matchAll(/<(h[123]|p|li|pre|small)(?: class="notice")?>(.*?)<\/\1>|<table>(.*?)<\/table>/gs)) {
    if (table) {
      found.push({table:Array.from(table.matchAll(/<tr>(.*?)<\/tr>/gs), r =>
        Array.from(r[1].matchAll(/<t[hd][^>]*>(.*?)<\/t[hd]>/gs), c => plain(c[1])))});
    } else {
      for (const line of text.split(/[\t\n]/).map(plain)) if (numbers(line).length) found.push({line});
    }
  }
  return found;
}

/// Expected blocks are {line, numbers} with the beginning of the line, or
/// {table} with all cells. Returns the differences and what was compared.
export function compare(expected, body) {
  const problems = [];
  const counts = {lines:0, tables:0, rows:0, numbers:0};
  const found = blocks(body);
  for (let i = 0; i < Math.max(found.length, expected.length); i++) {
    const [is, want] = [found[i], expected[i]];
    if (!is || !want) {
      problems.push({missing:is ? 'expectation' : 'text', at:JSON.stringify(is ?? want).slice(0, 300)});
      break;
    }
    if (Boolean(is.table) !== Boolean(want.table) || is.line && !is.line.startsWith(want.line)) {
      problems.push({order:JSON.stringify(is).slice(0, 200), wanted:JSON.stringify(want).slice(0, 200)});
      break;
    }
    if (is.table) {
      counts.tables++;
      for (let r = 0; r < Math.max(is.table.length, want.table.length); r++) {
        const [row, right] = [is.table[r], want.table[r]].map(c => c?.join(' | '));
        counts.rows++;
        counts.numbers += numbers(row ?? '').length;
        if (row !== right) problems.push({row, wanted:right});
      }
    } else {
      const shown = numbers(is.line);
      counts.lines++;
      counts.numbers += shown.length;
      if (shown.join(' ') !== want.numbers.join(' ')) problems.push({line:is.line, shown:shown.join(' '), wanted:want.numbers.join(' ')});
    }
  }
  return {problems, counts};
}
