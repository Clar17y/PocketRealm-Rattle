// Line-oriented replay pairs. Every result has the same sequential ID as its inputs.
import { openSync, writeSync, closeSync } from 'node:fs';

export function grid(prefix) {
  const a = openSync(prefix + '.in', 'w'), b = openSync(prefix + '.expected', 'w');
  let count = 0, inputs = '', outputs = '';
  function flush() {
    if (writeSync(a, inputs) !== inputs.length || writeSync(b, outputs) !== outputs.length) throw Error('Short write');
    inputs = outputs = '';
  }
  return {
    write(input, result) {
      count++;
      inputs += count + '\t' + input.join('\t') + '\n';
      outputs += count + '\t' + result.join('\t') + '\n';
      if (inputs.length > 262144) flush();
      return count;
    },
    close() { flush(); closeSync(a); closeSync(b); return count; },
  };
}

const view = new DataView(new ArrayBuffer(8));
export function bits(value) {
  view.setFloat64(0, value);
  return view.getBigUint64(0);
}

export function fromBits(value) {
  view.setBigUint64(0, value);
  return view.getFloat64(0);
}

export function generator(seed) {
  let state = seed;
  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return state >>> 0;
  };
}
