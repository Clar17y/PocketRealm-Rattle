import assert from 'node:assert/strict';
import { engine } from '../exploration/game.mjs';
export { engine };

export const labels = ['ambush','encounter_site','resource_node','hidden_cache','zone_exit','event_discovery'];

export function call(turns,tape,offset,exit) {
  const saved = Math.random;
  let cursor = offset;
  let actual;
  try {
    Math.random = () => {
      if (cursor>=tape.length) throw Error('Input tape exhausted');
      return tape[cursor++];
    };
    actual = engine.simulateExploration(turns,exit);
  } finally {
    Math.random = saved;
  }
  const masks = new Array(turns).fill(0);
  for (const {type,turnOccurred} of actual) {
    const bit = labels.indexOf(type);
    assert.ok(bit>=0 && turnOccurred>=1 && turnOccurred<=turns);
    masks[turnOccurred-1] |= 1<<bit;
  }
  const decoded = [];
  for (let i=0;i<turns;i++) for (let k=0;k<6;k++) {
    if (masks[i]&(1<<k)) decoded.push({type:labels[k],turnOccurred:i+1});
  }
  assert.deepEqual(decoded,actual);
  const x = exit>0 && !masks.some(m=>m&16);
  const e = !masks.some(m=>m&32);
  return {used:cursor-offset,x:+x,e:+e,masks,decoded};
}
