// Vary only the runtime's Math.pow path and compare to the pinned answer files.
// Read inputs and outputs separately. Score normalization and clamp are unchanged.
import { readFileSync } from 'node:fs';
import { bits,fromBits } from '../measure/grid.mjs';

const root = 'ordered/power/';
const rows = name => readFileSync(root+name,'utf8').trimEnd().split('\n');
const result = {};
for (const grid of ['prior','fresh','curve','forecast','raw']) {
  const reference = rows(grid+'.expected');
  const requests = grid==='raw' ? rows('raw.in') : null;
  const c = {powers:0,different:0};
  for (let i=0;i<reference.length;i++) {
    const fields = reference[i].split('\t');
    let x,y;
    if (grid==='raw') {
      const [,base,code] = requests[i].split('\t').map(BigInt);
      x = fromBits(base);
      y = code<4n ? [2.4,1.5,1.8,1.35][Number(code)] : Number(code)-3;
    } else if (grid==='curve'||grid==='forecast') {
      if (fields[1]!=='2') continue;
      x = fromBits(BigInt(fields[2]));
      y = fromBits(BigInt(fields[3]));
    } else {
      x = fromBits(BigInt(fields[3]));
      y = fromBits(BigInt(fields[4]));
    }
    const referenceBits = BigInt(fields.at(-1));
    const value = Math.pow(x,y);
    c.powers++;
    if (bits(value)!==referenceBits) {
      c.different++;
      c.first ??= {id:i+1,x,y,reference:fromBits(referenceBits),observed:value};
    }
  }
  result[grid] = c;
}
console.log(JSON.stringify(result,null,2));
