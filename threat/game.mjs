import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

export const threatSource = ['packages/game-engine/src/combat/threatSystem.ts',
  '19e02e441bf768a4e9e1b3c00373c468a4f03f254d1f73b363a4eac8218d9d3a'];
const hooks = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {shared, threat:threatSource},
  {'@pocketrealm/shared':'shared'});
export const threat = await import(hooks.urls.threat);
hooks.close();

const update = [null, threat.addDamageThreat, threat.addHealThreat, threat.applyTaunt];

// Input IDs are integer codes. The game sees strings and one live Set per read.
export function step(actor, action, amount, rows) {
  const ids = rows.map(r => String(r[0]));
  const table = threat.initThreatTable(ids);
  const fresh = table.every((entry,i) => entry.playerId === ids[i]
    && entry.threat === 0 && entry.tauntRoundsRemaining === 0);
  if (!fresh) throw Error('Unexpected initial threat');
  const alive = [new Set(), new Set(), new Set()];
  for (let i = 0; i < rows.length; i++) {
    const [, half, timer, mask] = rows[i];
    table[i].threat = half / 2;
    table[i].tauntRoundsRemaining = timer;
    for (let j = 0; j < 3; j++) if (mask & (1 << j)) alive[j].add(ids[i]);
  }
  const read = j => Number(threat.getSingleTarget(table, alive[j]) ?? 0);
  const before = read(0);
  if (action) update[action](table, String(actor), amount);
  const after = read(1);
  const proposed = table.map(e => [2*e.threat, e.tauntRoundsRemaining]);
  threat.tickTaunts(table);
  const ticked = read(2);
  const result = [before, after, ticked];
  for (let i = 0; i < table.length; i++) {
    result.push(...proposed[i], 2*table[i].threat, table[i].tauntRoundsRemaining);
  }
  return result;
}
