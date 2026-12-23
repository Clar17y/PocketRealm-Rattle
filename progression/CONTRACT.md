# Skill and character XP, v1

The [engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/skills/xpCalculator.ts) and [grant service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts) calculate two related awards. The engine projects an unboosted award. The service credits a boost afterward, recomputes the skill level and bases character XP on the boosted amount. Keep both outcomes.

## Thresholds, time and groups

All values below are unsigned unless a floating-point calculation is specified. For level 0 or 1 the threshold is zero. For levels 2–100 the threshold is the smaller of 100 and ten times level, multiplied by level squared. For any u64 total, the returned level must be 1 through 100, affordable, with the next level unaffordable unless already 100. Skill and character levels use this same bracket. The XP gap for any supplied level 1–100 and current total saturates at zero. The gap at 100 is always zero.

Use category 0 for combat and the calculator's default case, 1 for gathering, 2 for processing and 3 for crafting. Each day has two 12-hour windows. Combat has a 7,000 XP window cap and the other categories 10,000. A local hour 0–23 selects an informational index by integer division by 12. The actual reset compares elapsed milliseconds since the recorded reset with 43,200,000. The two timestamps are each 0 through 31,536,000,999. A clock going backwards does not reset.

## Proposed award

The wire inputs after ID are category, skill total, stored skill level, window total, raw gain, guild boost percent, shop boost percent, character total, stored character level, attribute points, last reset ms, now ms and local hour. Skill and character totals, window total, raw gain and attribute points range independently from 0 through 1,000,000,000. The two stored levels are each 1 through 100. Each whole boost percentage is 0 through 100 inclusive. The timestamps and hour are as above. Explicitly include stored levels inconsistent with their XP totals. Skill and character points never go negative.

1. Clear the effective window total on reset. At or above the cap efficiency is zero. Otherwise divide the effective window total by its cap in binary64, square that rounded ratio and subtract the square from one, bounded below by zero. Multiply raw gain by efficiency, then round to nearest with positive half ties up. Add that gain to the window without clamping. Determine cap status on this unboosted sum. Project the base skill level from the unboosted total.
2. Divide both percentage inputs by 100 separately in binary64, add, then cap the sum at 0.5. If positive, multiply the rounded base gain by one plus this factor and floor. Add this boosted gain to the skill total. Award one skill point per positive level increase relative to the stored level. An inconsistent high stored level can move down without deducting points.
3. Floor the product of the boosted gain and binary64 0.3. Add this character gain to character XP. Recompute character level and add one attribute point per positive level increase compared with the stored character level. Every binary64 operation rounds separately.

The [formal definitions](specs/Lib.antt) govern these numeric functions. Record the exact bits of the engine efficiency. Return cap, window index, reset flag, efficiency, base gain, base projected level, new window total, cap flag, boosted gain, new skill total, adjusted level, skill points gained, character gain, character total, character level and attribute points. The level differences determine the Boolean level-up fields and must match the service. Test derived quantities and both sides of every level threshold.

Observe transaction and buff calls using synthetic storage. Row locking, actual buff availability, rollback, concurrency, enum decoding, real calendars, database field ranges and persistence are outside the pure proof. The caller supplies a resolved category and local hour. These are experimental bounds and do not assert that every combination occurs in play.
