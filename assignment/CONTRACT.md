# Ordered encounter assignments, v1

Start from the pinned [room role function](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/encounterRolePromotion.ts) and the [earlier proof of counts and a single slot](../roles/CONTRACT.md). Compute the ordered codes for **every** position from the original draws, the counts for each section, the mini-boss flag and the exact number of draws consumed. The [formal rule](specs/Lib.antt) includes the ranks of later positions. No elite counts, ranks or role masks are supplied by the caller.

## Layout, inputs and draw order

The caller supplies zero through four rooms in increasing order with distinct room numbers. Empty rooms, including an empty last room, are valid. There are at most twenty mobs. Split the mob rolls into the prefix from all earlier rooms in their given order and the suffix belonging to the final room. A zero-room layout has no positions. A single room has an empty prefix. Each returned code goes back to the same input position and therefore the same room. The caller retains the room labels and handles object construction.

Use one recorded binary64 draw in [0,1) per mob, then the promotion draw whenever there are at least three rooms and at least one mob. An empty or singleton final room still uses that extra draw in an active site. The separately supplied promotion value is ignored on inactive sites. Use the default chances 0.10 for elites and 0.35 for a mini-boss, or the supplied binary64 chances in [0,1]. Comparisons are strict. Neither a zero nor a one chance lets the caller skip an applicable draw.

## Ordered result

Each mob initially rolls elite when its draw is below the elite chance. Preserve the [existing promotion logic](../roles/CONTRACT.md#role-planning), including removal of the elite in the final slot when replaced by a mini-boss, clearing a lone early elite before replacing it, the four-room minimum and transfer toward available final slots. The original planner has a fixed 0.35 gate. Pass its gate a zero for a successful custom promotion comparison and a one for a failed comparison. These are internal comparison values. Only the recorded draw is consumed.

For each section, count later slots of the same original class **after** the possible clear and boss reservation. Process the latest surplus elites or latest required trash first. Code 0 is trash, 1 elite and 2 mini-boss. A mini-boss can only occupy the last position in a final room with at least two mobs. It never contributes to either rank. Prove both output slices in order, including original flags, counts, draw use, promotion and termination. Prior output buffer contents must be irrelevant.

Replay the existing site and exhaustive role grids with canonical draws for each original mask. Compare additional raw draws with chance overrides, ties, adjacent binary64 values, empty and full sections and generated sites. Challenge changes in right-to-left placement, draw use and class counts. Verify an equivalent implementation against the unchanged rule. Room object construction, resolution of omitted options, actual random number generation, family-member selection, storage and combat remain outside the theorem.
