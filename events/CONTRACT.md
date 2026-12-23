# Ordered world events and gathering yield, v1

The pinned [engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/events/applyEventModifiers.ts), [world service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/worldEventService.ts#L80-L141) and [gathering service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L295-L404) use related numerical rules. Round each floating-point operation and constant to binary64, preserve event order and compare exact result bits. The [formal definitions](specs/Lib.antt) describe the numeric functions.

## Filtering and folding

Treat family and resource identifiers as independent unsigned codes. Zero means absent. An event without either target applies everywhere. Otherwise, if both the family target and a family context are present, their equality decides the result, including when a second resource test would disagree. Failing that, if a resource target and resource context are present, their equality decides. Otherwise skip. The comparison domain uses identifiers 0 through 65,535.

Process applicable zone events in list order, then world events in list order. For each channel start at one and multiply left to right. An increase has factor one plus its value. A decrease has factor the greater of 0.1 and one minus the value. Ignore other tags. Encode the effective event as tag times 1,001 plus its integer percentage, from 0 through 1,000. Divide the percentage by 100 in binary64. Rejected events use zero.

| Channel | Rule | Increase tag | Decrease tag |
|---:|---|---:|---:|
| 0 | Mob damage | 1 | 2 |
| 1 | Mob HP | 3 | 4 |
| 2 | Mob spawn rate | 5 | 6 |
| 3 | Resource drop rate | 7 | 8 |
| 4 | Resource yield | 9 | 10 |

Prove the accumulator result on any finite slice of encoded events, including the empty slice and unknown tags. This is an equality about ordered floating-point operations. It is not an assertion that every possible list has a finite product. Test all channels, overlapping targets and order-sensitive cases. Also invoke the engine’s yield-only helper on the filtered list.

## Mob and turn cost

For a mob with HP, minimum damage and maximum damage each from 0 through 1,000,000, use the resolved HP and damage multipliers (nonnegative through 16). If both multipliers equal one, return the inputs unchanged and set the identity flag. Otherwise clear the flag and scale each input by its respective multiplier with the multiplier floored at 0.1. Round each scaled value to nearest with positive half ties up, then apply a floor of one. The flag describes the original function returning the same object, observed separately in the fixture.

The cost of one gathering action is 30 turns at a yield multiplier of one or more. Below one use the ceiling of 30 divided by the multiplier, in binary64. Check this as a floating-point function independently of any conversion to turns.

## Gathering projection

Inputs are post-tax available turns from 0 through 95,040, post-decay remaining capacity from 1 through 1,000,000, effective units per action before events from 0.1 through 100,000 and a resolved event multiplier from 0.01 through 16. The two latter inputs are finite binary64. Assume the other route guards passed. Treat affordability after tax separately from the initial minimum-turn guard.

1. Compute the event cost above. Take the smaller of floor(available turns divided by cost) and ceiling(capacity divided by units per action). If no action is possible set status 0, with zero spend and yields, unchanged capacity, no excess and no deletion.
2. On success set status 1. Pre-tax spend is actions times event cost. Multiply the action count by units per action, floor **once** and raise to at least one. Clip that intermediate yield at remaining capacity.
3. Only if the event multiplier is above one, multiply the clipped intermediate by it, floor, and raise to at least one. Otherwise return the clipped intermediate. This is the quantity sent to the stack operation. Do not clip again. Return nonnegative remaining capacity and excess units separately to represent the signed subtraction, and mark deletion if success leaves zero or negative capacity.

Prove the projected fields from resolved inputs. The caller handles strings, list assembly, service-level guards and effect eligibility composition, calculation of pre-event units, decay, tax inflation, conditional writes, chance rolls and persistence. Exercise real pinned service calls in a simulated environment where feasible. No proof covers the original objects, database transaction, scheduling of effects, rate limits, inventory durability or whether a bonus beyond capacity is desirable.
