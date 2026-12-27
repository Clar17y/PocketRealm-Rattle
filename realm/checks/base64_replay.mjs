import {createHash} from 'node:crypto';
import {compare} from './live_compare.mjs';

const url = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
const bcrypt = './ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
const rows = [];
for (let n = 0; n <= 512; ++n) {
  // Fixed bytes that look random, so a failure can be repeated.
  const bytes = createHash('shake256', {outputLength: n + 1}).update(String(n)).digest().subarray(1), hex = bytes.toString('hex'), text = bytes.toString('base64url');
  rows.push(['url ' + hex, text], ['bcrypt ' + hex, [...text].map(c => bcrypt[url.indexOf(c)]).join('')]);
}
compare(rows);
