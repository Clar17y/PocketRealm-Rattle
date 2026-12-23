// Load the already pinned calculator and isolated service client.
import { calculator } from '../bank/game.mjs';
export { calculator,observe } from '../bank/game.mjs';

export const start = new Date('2026-12-01T00:00:00.000Z');
export const instant = (backward,elapsed) => new Date(+start+(backward ? -elapsed : elapsed));

// The public API exposes the whole and fractional fields separately.
export function project(now,carry,rate) {
  const whole = calculator.calculateAccruedTurns(start,now,rate,carry);
  return [Math.max(0,whole),Math.max(0,-whole),calculator.calculateTurnProgress(start,now,rate,carry)];
}
