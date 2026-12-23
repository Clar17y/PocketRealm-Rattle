import { damage, math, HIT_CURVE_CONSTANTS } from '../measure/combat.mjs';

export { damage, math };
export const modes = ['pvp', 'pve_open_world', 'pve_expedition', 'pve_boss'];
export const curves = modes.map(mode => HIT_CURVE_CONSTANTS[mode]);

// Reconstruct the internal base and power separately in the reference only.
export function resolve(mode, hitScore, avoidScore, hitRollValue) {
  return damage.resolveHitCheck({combatMode:modes[mode], hitScore, avoidScore, hitRollValue});
}
