// The pinned unsigned-bit fixtures preserve both signs of zero on the hit path.
import { curves,damage,modes } from '../accuracy/game.mjs';
import { engine,getScaledZoneExitChance } from '../exploration/game.mjs';
export { curves,damage,modes,engine,getScaledZoneExitChance };

export function estimate(n,exit,numeric,sp,spawn,sip,site,rp,resource,cp,cache,lp,legacy) {
  const third = numeric ? (sp ? spawn : undefined) : {
    spawnRateMultiplier:sp ? spawn : undefined,
    encounterSiteRateMultiplier:sip ? site : null,
    resourceNodeRateMultiplier:rp ? resource : undefined,
    hiddenCacheChanceOverride:cp ? cache : null,
  };
  return engine.estimateExploration(n,exit,third,lp ? legacy : null);
}
