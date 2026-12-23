import { fileURLToPath } from 'node:url';
import { pinned, shared } from '../inventory/pinned.mjs';

const source = pinned(fileURLToPath(new URL('../game/',import.meta.url)),{
  shared,
  engine:['packages/game-engine/src/expedition/roomGenerator.ts',
    'ba01be80d886cc66efa6f2de5927e0b7a7792f3e1282ba7dc1a69157aac0c5c4'],
  definitions:['packages/shared/src/constants/expeditionDefinitions.ts',
    '0da8159fff86d619dc5c6d2ad8938d72410e9a463174fc75888e125c67ed5864'],
},{'@pocketrealm/shared':'shared','@pocketrealm/shared/constants/expeditionDefinitions':'definitions'});
export const {generateExpeditionRooms} = await import(source.urls.engine);
export const {EXPEDITION_THEMES:themes,EXPEDITION_ROOM_COMPOSITIONS:compositions} =
  await import(source.urls.definitions);
export const {EXPEDITION_CONSTANTS:constants} = await import(source.urls.shared);
source.close();

export const codes = ['trash','elite','mini_boss','event','final_boss'];
export const rosters = themes.map(t=>[...t.trash,...t.elites,t.miniBoss,...t.miniBossAdds,t.casterAdd,t.finalBoss.mob]);
export const positions = rosters.map(list=>new Map(list.map((mob,i)=>[mob.name,i])));

export function build(tier,theme,draws,ids) {
  let at = 0;
  const rooms = generateExpeditionRooms(tier,themes[theme],()=>{
    if (at===draws.length) throw Error('Unexpected draw');
    return draws[at++];
  },ids);
  return {rooms,used:at};
}
