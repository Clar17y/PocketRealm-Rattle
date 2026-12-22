// This file runs beside turnCalculator.ts in an isolated copy of the pinned game.
import { expect, it } from 'vitest';
import { calculateTimeToCapMs } from './turnCalculator';

it('requires a whole free tick even when only 99 hundredths are missing', () => {
  expect(calculateTimeToCapMs(64_799, 1, 64_800, 1)).toBe(1_000);
});

it('distinguishes one and two Champion ticks on either side of an exact gap', () => {
  expect(calculateTimeToCapMs(95_038, 1.1, 95_040, 89)).toBe(2_000);
  expect(calculateTimeToCapMs(95_038, 1.1, 95_040, 90)).toBe(1_000);
  expect(calculateTimeToCapMs(95_038, 1.1, 95_040, 91)).toBe(1_000);
});
