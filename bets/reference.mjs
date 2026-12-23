import assert from 'node:assert/strict';
import { bits, fromBits, generator, grid } from '../measure/grid.mjs';
import { reason, token } from './game.mjs';

const next = generator(20270109);
const samples = grid('ordered/bets/value');
const tokens = grid('ordered/bets/token');
const summary = {rows:0,tokens:0,reasons:Array(11).fill(0),classes:Array(39).fill(0),
  kinds:Array(10).fill(0),edges:0,underflow:0,maxLength:0,checksum:0,examples:[]};
const units = s => Array.from({length:s.length},(_,i)=>s.charCodeAt(i));
function numeric(s) {
  assert.ok(s.length<=32);
  const value = token(s);
  summary.classes[value]++;
  summary.tokens = tokens.write([s.length,...units(s)],[value]);
}
function sample(kind,text,raw=bits(10),save=false) {
  assert.ok(text.length<=32);
  const code = reason(kind,text,fromBits(raw));
  summary.rows = samples.write([kind,raw,text.length,...units(text)],[code]);
  summary.reasons[code]++;
  summary.kinds[kind]++;
  summary.checksum += code;
  summary.maxLength += +(text.length===32);
  if (save) summary.examples.push({id:summary.rows,kind,text,amountBits:String(raw),reason:code});
}

for (const [kind,text] of [[0,'1e2'],[1,'1e2,2'],[0,'0x10'],[1,'0x10,19'],[1,',1'],
    [1,'1.0000000000000001,2'],[1,'1.0000000000000002,2'],[1,'1e-324,1'],[1,'3e-324,1'],
    [1,'Infinity,1'],[1,'+0x1,2'],[8,'1,02,4.0,5'],[7,'col01']]) {
  sample(kind,text,bits(10),true);
}
for (const raw of [bits(1000.5),bits(1001),bits(Infinity),bits(-0)]) sample(1,'bad',raw,true);

const odd = ['',' ','+','-','0','-0','+0','-.','-0.1','0.','00','02','0x10','0X0','-0x1','+0o7',
  '0O20','0B10','0x','0x1p2','1_0','1.','1.e+1','.1e1','1E-0','1e','e1','1e+','1..0','1e1.0',
  'Infinity','+Infinity','-Infinity','Inf','inf','NaN','-NaN','null','1 2',' 3  ','1e-324','3e-324',
  '1e+400','-1e-9999','36.000000000000001','0'.repeat(31)+'1','9'.repeat(32),'1'.repeat(32),
  '１２','٣','\ufeff1','\u180e1','\u200b1','\ud800','\udfff','\u0000','1\u0000','1\u2028','\u00a0-0'];
for (const text of odd) {
  numeric(text);
  sample(0,text);
  if (text.length<=30) {
    sample(1,text+',1');
    sample(1,'2,'+text);
  }
  if (text.length<=26) sample(8,'1,2,4,'+text);
}

// Every single UTF-16 unit, in isolation and before the digit one.
for (let i=0;i<65536;i++) {
  const s = String.fromCharCode(i);
  numeric(s);
  numeric(s+'1');
  if (s.trim()==='' || i<128) {
    sample(0,s+'-0.1');
    sample(1,s+'1,2');
    sample(8,'1,2,4,5'+s);
  }
}
const alphabet = ' .+-eExobIN0123456789_';
for (const x of alphabet) for (const y of alphabet) for (const z of alphabet) numeric(x+y+z);

function fixed(n,d) {
  const s = n.toString().padStart(d+1,'0');
  return s.slice(0,-d)+'.'+s.slice(-d);
}
// Decimal strings straddling the true binary64 midpoints on both sides of each
// legal positive pocket. The lower spacing differs at exact powers of two.
for (let k=1;k<=36;k++) for (const digits of [14,15,16,17,18,20,24,26,28,29,30]) {
  const scale = 10n**BigInt(digits);
  for (const side of [-1,1]) {
    const step = side===-1 ? bits(k)-1n : bits(k)+1n;
    const delta = Math.abs(fromBits(step)-k);
    const denominator = 1n<<BigInt(1-Math.log2(delta));
    const edge = scale/denominator;
    for (const tweak of [-1n,0n,1n]) {
      const t = fixed(BigInt(k)*scale+BigInt(side)*(edge+tweak),digits);
      if (t.length>32) continue;
      numeric(t);
      summary.edges++;
      const adjacent = String(k%3===0?k-1:k+1);
      if (t.length+1+adjacent.length<=32) sample(1,t+','+adjacent);
    }
  }
}
for (let shift=323;shift<=356;shift++) {
  const edge = (10n**BigInt(shift))/(1n<<1075n);
  for (const n of [edge-1n,edge,edge+1n]) for (const sign of ['','-']) {
    if (n<0n) continue;
    const t = sign+String(n)+'e-'+shift;
    if (t.length>32) continue;
    numeric(t);
    summary.underflow++;
    if (t.length<=30) sample(1,t+',1');
  }
}
for (let base of [2,8,16]) {
  const prefix = base===2?'0b':base===8?'0o':'0x';
  for (let n=0;n<=255;n++) {
    const s = prefix+n.toString(base);
    numeric(s);
    numeric(s.toUpperCase());
    numeric(s+'z');
    sample(1,s+','+(n+1));
  }
}

for (let i=0;i<=37;i++) {
  sample(0,String(i));
  for (let j=0;j<=37;j++) sample(1,i+','+j);
}
function permute(prefix,rest) {
  if (!rest.length) sample(8,prefix.join(','));
  for (const n of rest) permute([...prefix,n],rest.filter(x=>x!==n));
}
for (let i=1;i<=32;i++) if (i%3!==0) permute([],[i,i+1,i+3,i+4]);
const labels = ['1-12','13-24','25-36','col1','col2','col3'];
for (let k=0;k<10;k++) {
  for (const s of labels) for (const t of [s,s+' ',s.toUpperCase(),' '+s,s+'\u0000']) sample(k,t);
  for (const amount of [-Infinity,-Number.MAX_VALUE,-0,0,Number.MIN_VALUE,0.5,1,2,999,1000,
      1001,1000.5,2**32,2**53,Number.MAX_VALUE,Infinity,NaN]) {
    for (const offset of [-1n,0n,1n]) {
      const raw = BigInt.asUintN(64,bits(amount)+offset);
      sample(k,'bad',raw);
      sample(k,'1,2',raw);
    }
  }
}
// Mix grammar families with ordinary generated requests and raw amount words.
const chars = '0123456789.xEXBOabcde+- \t,';
while (summary.tokens<200000) {
  const n = next()%33;
  const s = Array.from({length:n},()=>chars[next()%chars.length]).join('');
  numeric(s);
  if (n<=30 && summary.rows<35000) sample(1,s+',1');
}
while (summary.rows<120000) {
  const kind = next()%10;
  const n = next()%39;
  let s;
  switch (kind) {
    case 0: s = String(n)+['','.9','foo','e2',' ','0','\u0000'][next()%7]; break;
    case 1: s = n+','+(n+[1,3,2,0][next()%4]); break;
    case 6: case 7: s = labels[next()%6]; break;
    case 8: s = [n,n+1,n+3,n+4].join(','); break;
    default: s = String(next()); break;
  }
  if (next()%4===0) s=odd[next()%odd.length];
  const raw = next()%8===0 ? (BigInt(next())<<32n)+BigInt(next()) : bits(1+next()%1000);
  sample(kind,s,raw);
}
assert.equal(samples.close(),120000);
assert.equal(tokens.close(),200000);
assert.ok(summary.reasons.every(n=>n>0));
assert.ok(summary.classes.every(n=>n>0));
console.log(JSON.stringify(summary,null,2));
