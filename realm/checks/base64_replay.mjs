import {randomBytes} from 'node:crypto';
import {compare} from './live_compare.mjs';

const url = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
const bcrypt = './ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
const rows = [];
for (let n = 0; n <= 512; ++n) {
  const bytes = randomBytes(n), hex = bytes.toString('hex'), text = bytes.toString('base64url');
  rows.push(['url ' + hex, text], ['bcrypt ' + hex, [...text].map(c => bcrypt[url.indexOf(c)]).join('')]);
}
compare(rows);
