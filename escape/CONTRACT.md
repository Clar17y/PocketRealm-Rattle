# After combat, v1

Check the pinned [PvE escape functions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/hp/fleeMechanics.ts), [defeat helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/routeHelpers.ts#L213-L263), [enemy calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/persistedMobRegen.ts) and [persisted enemy lookup](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/persistedMobService.ts). Each random draw is a recorded nonnegative finite binary64 number below one. Resolve real clocks to nonnegative integer milliseconds in the declared range. All floating-point operations including constants round separately to binary64. No new random choices are permitted.

## Defeat of the player

Inputs are evasion level and enemy level each 0 through 1,000,000, player maximum HP 1 through 1,000,000, available gold 0 through 2,147,483,647 and one draw. Start at 0.5, add the signed level difference times 0.03, clamp to [0.05, 0.95]. Return the exact bits of this chance. The helper reads the player's gold before it uses the draw.

* A draw at or above the chance knocks the player out (0). HP becomes zero, recovery costs one turn per maximum HP, gold lost is floor(gold times 0.30). The helper calls recovery, then respawn, then death tracking.
* Below the chance, first divide the draw by the chance. A ratio below 0.8 gives a wounded escape (1), one HP and floor(gold times 0.15) lost. Otherwise the escape is clean (2), leaving at least one HP or floor(maximum HP times 0.15) if greater, with floor(gold times 0.05) lost. Both escapes set HP without entering recovery. Encode a null recovery cost as zero.
* In all outcomes decrement gold only for a strictly positive loss, before the HP or recovery calls. Return the loss and the proposed balance after natural subtraction. For the helper trace use decimal digits 1 for read, 2 for draw, 3 for debit, 4 for setting HP, 5 for entering recovery, 6 for respawn and 7 for death tracking, concatenated in order. Count only these calls, excluding internals of the services.

This contract concerns the PvE helper. The separate player-versus-player challenge uses a different guaranteed-escape rule with no gold loss. A database accepting all writes, concurrent changes to gold, achievement notifications, actual HP timestamps and the choice of town are outside this numeric projection.

## Surviving enemy

A stored entry has positive maximum HP up to 1,000,000 and saved HP from zero through that maximum. The damaged-at and read timestamps each range from 0 to 31,536,000,999 ms. Use an existence flag (0 or 1) and a recorded re-encounter draw. The standalone HP calculation is provided even for a counterfactual absent row.

1. Use zero for negative elapsed time. Divide the millisecond difference by 60,000 for minutes. Compute maximum HP times (minutes times 1) divided by 100. If this raw gain is at least one, floor it. Otherwise give one point only if at least one minute has elapsed. Clamp the sum of saved HP and gain at maximum. In particular, do not assume the minimum point repeats once per minute. Clipping an oversized nonnegative gain to an unsigned 32-bit value before a wide sum cannot affect the capped answer under this maximum.
2. A missing row gives status 0. A fully healed existing enemy gives status 1 and requests deletion. Neither case calls the generator. Otherwise consume one draw. Strictly above 0.30 gives status 2, leave persisted but do not return. At or below 0.30 gives status 3, return the regenerated HP. The read does not update the stored HP or damage time. Encode no returned HP as zero separately from status.
3. Check the distinct behavior of saving a new injury, overwriting an old injury, saving full health and subsequent reads in synthetic storage. No proof is claimed for row choice, saving, cleanup, timing of concurrent damage or request isolation.

## Boss contribution

The separate [score](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/bossContribution.ts) has four independent unsigned 32-bit counts. Add total damage and total healing, add the separately rounded product of damage absorbed and 0.9, then add ten times the number of rounds survived. Return exact binary64 bits. Ranking and allocation of rewards are excluded.

The [formal predicates](specs/Lib.antt) define the checked pure functions. Test adjacent outcomes on identical tapes, including equality at both flee boundaries, a missing or healed enemy leaving the next draw unconsumed, zero debits, full-width inputs, backwards time, and read-after-read with no new damage.
