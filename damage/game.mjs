import { damage } from '../measure/combat.mjs';
export { damage };

export const styles = ['melee','ranged','magic','weapon'];

// Synchronous scope only. Reuse one original random callback replacement
// across a whole batch and reset its four decisions for each attack.
export function withRolls(run) {
  const original = Math.random;
  let die, initiative, raw, critical, cursor;
  function project(low, high, speed, dodge, evasion, defence, bonus, multiplier, a, b, c, d) {
    die = a;
    initiative = b;
    raw = c;
    critical = d;
    cursor = 0;
    const first = damage.rollD20();
    const order = damage.rollInitiative(speed);
    const roll = damage.rollDamage(low, high);
    const crit = damage.isCriticalHit(bonus);
    if (cursor !== 4) throw Error('Incorrect draw count');
    const hit = damage.calculateFinalDamage(roll, defence, crit, multiplier);
    return [first, order, roll, Number(crit), hit.actualMultiplier, damage.calculateDefenceReduction(defence),
      damage.calculateAvoidScore({dodge,evasion}), damage.applyDefenceReduction(roll,defence), hit.damage];
  }
  try {
    Math.random = () => {
      switch (cursor++) {
        case 0: return die;
        case 1: return initiative;
        case 2: return raw;
        case 3: return critical;
        default: throw Error('Unexpected extra draw');
      }
    };
    return run(project);
  } finally {
    Math.random = original;
  }
}
