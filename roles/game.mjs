import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

const source = pinned(fileURLToPath(new URL('../game/', import.meta.url)), {
  shared,
  layout: ['packages/game-engine/src/exploration/roomGenerator.ts',
    'be7a88e977762eb9b5aa7cec9272f89733df03aaf9585163199c8d2dc16b1094'],
  promotion: ['packages/game-engine/src/exploration/encounterRolePromotion.ts',
    'bd4aff5ce5317834a1a8f8557d89714defde49e5395a98c54a4b8a3acdb66c66'],
}, { '@pocketrealm/shared': 'shared' });
export const layout = await import(source.urls.layout);
export const promotion = await import(source.urls.promotion);
source.close();

export const sizes = ['small','medium','large'];

// One bit per initial roll, low bit first. Reconstruct canonical boundary
// draws for the game worker. Optional draws are used only for reference checks.
export function assign(count, a, b, c, d, mask, bossDraw, draws) {
  const sizes = [a,b,c,d];
  const rooms = sizes.slice(0,count).map((mobCount, i) => ({roomNumber:i+1, mobCount}));
  const n = a+b+c+d;
  let used = 0;
  const roles = promotion.assignEncounterRolesToRooms(rooms, {
    rng() {
      const i = used++;
      if (i > n) throw Error('Exhausted promotion tape');
      if (i === n) return bossDraw;
      return draws ? draws[i] : (mask >>> i) & 1 ? 0 : 0.10;
    },
  });
  if (roles.length !== n) throw Error('Changed assignment length');
  let elites = 0, bosses = 0, early = 0, final = 0, slot = 0;
  for (const room of rooms) {
    for (let j = 0; j < room.mobCount; j++) {
      const {room: id, role} = roles[slot];
      if (id !== room.roomNumber) throw Error('Changed room order');
      if (role === 'mini_boss') bosses |= 1 << slot;
      else if (role === 'elite') {
        elites |= 1 << slot;
        if (id === count) final++;
        else early++;
      } else if (role !== 'trash') throw Error('Unexpected role');
      slot++;
    }
  }
  return [used, elites, bosses, early, final, early+final];
}
