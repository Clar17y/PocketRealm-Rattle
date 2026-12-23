import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { pinned, shared, stub } from '../inventory/pinned.mjs';

const game = fileURLToPath(new URL('../game/',import.meta.url));
const types = ['packages/shared/src/types/player.types.ts',
  'f2b754d62288280cb072c6f7edfa987efceebebe87350d0c2acc93e89dcad460'];
export const calculator = ['packages/game-engine/src/skills/xpCalculator.ts',
  'adb6c39f952fa4adb86d7bbd7bc393189eed5baec9c3562fb11fbfb373b68e54'];
const url = file => JSON.stringify(pathToFileURL(resolve(game,file[0])).href);
// The pinned calculator has two unmarked type imports under Node's type stripper.
export const barrel = stub('export * from '+url(shared)+'; export * from '+url(types)+
  '; export const SkillType=undefined,SkillXpResult=undefined;');
const source = pinned(game,{shared,types,calculator},{'@pocketrealm/shared':barrel});
export const xp = await import(source.urls.calculator);
const skills = await import(source.urls.types);
source.close();
export const groups = [skills.COMBAT_SKILLS,skills.GATHERING_SKILLS,skills.PROCESSING_SKILLS,skills.CRAFTING_SKILLS];

// Project only the rolling state and credit amounts. The separate service
// fixture checks the assumptions about successful writes and buff consumption.
export function history(input, output, offset=0) {
  const {a,b,guild,shop,uses,events} = input;
  const left = {...a}, right = {...b};
  let remaining = uses;
  output[offset++] = xp.getWindowsPerDay();
  output[offset++] = xp.getWindowCap(a.type);
  output[offset++] = xp.getWindowCap(b.type);
  output[offset++] = events.length;
  for (const {which,now,raw} of events) {
    const w = which ? right : left;
    const spent = Number(remaining>0);
    remaining -= spent;
    const reset = xp.shouldResetWindowCap(new Date(w.anchor),new Date(now));
    if (reset) {
      w.anchor = now;
      w.balance = 0;
    }
    const grant = xp.applyXpGain(0,1,w.balance,raw,w.type);
    const base = grant.xpAfterEfficiency;
    const bonus = Math.min(guild/100+(spent?shop/100:0),0.5);
    const adjusted = bonus>0 ? Math.floor(base*(1+bonus)) : base;
    w.balance += base;
    output[offset++] = Number(reset);
    output[offset++] = w.anchor;
    output[offset++] = w.balance;
    output[offset++] = base;
    output[offset++] = adjusted;
    output[offset++] = xp.calculateCharacterXpGain(adjusted);
    output[offset++] = Number(grant.atDailyCap);
    output[offset++] = spent;
    output[offset++] = remaining;
    output[offset++] = grant.efficiency;
  }
  output[offset++] = left.anchor;
  output[offset++] = left.balance;
  output[offset++] = right.anchor;
  output[offset++] = right.balance;
  output[offset++] = remaining;
}
