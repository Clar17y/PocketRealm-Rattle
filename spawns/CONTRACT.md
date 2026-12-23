# Spawn tiers, fallback and weighted draws, v1

Study the [tier helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/mobTierFilter.ts), [configuration lookup](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/utils/tierUtils.ts) and [weighted picker](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/pickWeighted.ts). Resolve JavaScript keys, nulls and missing fields in the caller. A null tier table defaults to tiers 1–4 at 0, 25, 50 and 75 percent. An empty table stays empty.

Use positive integer tier numbers through 1,000,000. Zero represents absence or no unlocked tier. Progress and thresholds are finite binary64 values in [-100,200]. Weights are finite in [-1,000,000,1,000,000] before a possible doubling. Input zeros have positive sign. Uniform draws are in [0,1). Use the original order, rounding separately to binary64 at every arithmetic operation.

## Filtering

A defined tier is unlocked when progress is at least its threshold. Disabled slots become zero. On a slice of these keys, find the greatest entry no larger than a supplied limit, or zero if none. This also gives the overall maximum with a sufficiently large limit. Determine whether there is a positive key different from a given maximum. Do not count the zero sentinel as another tier.

Find the highest unlocked configured tier independently of which mobs are present. Keep only mobs in defined, unlocked tiers. Keep their original order and identities. Double a retained weight exactly when the retained mobs span multiple distinct tiers and this mob is at the highest unlocked configured tier. If the newest unlocked tier has no mob, do not double the next one down. Preserve negative weights here. The picker applies its own nonnegative clamp.

## Random tier displacement

If there are no configured tiers, return the selected tier and take no draw. Otherwise take one draw. The ordered displacements are minus two, minus one, zero, one and two. Use strict comparisons at 0.10, then the running sum after adding 0.15, 0.50 and 0.15. Below the minimum configured tier, return the selected tier. Above the maximum, return the maximum. An internal gap remains a possible result. Use the full configured range, including locked tiers. The selected tier may be zero if none is unlocked.

## Candidate policy and weighted selection

Compare two callers on the same configuration, with no tracking or event weighting. For ordinary [ambushes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts), filter first. An empty filtered list stops before the displacement. Otherwise prefer the greatest retained tier at or below the displaced tier. If none qualifies, use all retained mobs. For [direct zone combat](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts) with no explicit target, displace the highest unlocked tier, then search the original mobs for that exact tier, then the current tier, then all mobs. The direct caller treats all remaining candidate tiers as unlocked when weighting. The candidate policy returns zero to mean all available candidates.

For an ordered list of candidate weights, add the nonnegative parts from left to right. Empty or zero total returns zero with no draw. For a positive total multiply it by one draw, then subtract the nonnegative weights in order. Return the first one-based position whose remaining roll is **at most** zero. If none qualifies return the last position. Do not skip zero weights. Test zero draw, exact boundary ties, a missing newest tier, gaps, empty lists, one tier, duplicate tiers, both fallback policies and mixed weights.

## Evidence boundary

Prove numeric membership, maximum under a limit, the distinct-tier predicate, per-row weights, displacement and its draw cost, the fallback choice and the complete ordered weighted picker on finite slices against the [formal definitions](specs/Lib.antt). Exercise the wiring and list construction independently against pinned functions and the two callers with synthetic services. Compare every retained position and weight, tier decisions, choice and draw count. Exclude the actual generator, mutations of service objects, family-specific adjustments, tutorial combat, explicit targets, rewards and persistence.
