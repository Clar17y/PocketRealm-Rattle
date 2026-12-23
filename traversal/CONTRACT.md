# Checked exploration and travel tapes, v1

The [original study](../exploration/README.md) checks the rate calculation and a single transition. Compose those steps and prove the **entire ordered numerical trace**, including which draw is next. Use the pinned [two simulation functions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/probabilityModel.ts#L112-L188) without changing the game or the earlier checked code.

## Exploration

The caller supplies finite normalized options and an output slice with one entry per requested turn, from zero through 2,500. Use spawn, site and resource factors in [0,1,000]. The optional cache rate and exit base are in [−1,20]. Absent cache uses the original default, present zero stays zero. The exit is resolved with progress in [−100,200] using the [earlier rules](../exploration/CONTRACT.md). For an already resolved unscaled exit use zero progress. A checked entry point must connect those inputs to the five rates, initial flags, complete output slice and ending state. Initial event availability is one, and exit is available precisely for a positive resolved exit chance.

A continuation entry point accepts the five final rates and either value for each of the two availability flags. The draw slice contains at least six binary64 values in [0,1) per remaining turn. Positive zero represents either sign. Process exactly the requested turns. At each turn use four draws for ambush, site, resource and cache in that order. Then use a draw for exit only when it is still available. Use the next draw for event only when still available. Use the original strict comparison and event chance of 0.0001. A successful exit or event removes just that opportunity for the rest of this simulation.

Represent the ordered outcome list by the mask at each one-based turn. Its low six bits in order stand for ambush, site, resource, cache, exit and event. Zero records a turn with no outcomes. Reconstruct the original order by visiting turns in order and set bits from low to high. Check this decoding against the full JavaScript outcome arrays. Return both ending flags and the number of draws consumed. The latter is at least four per turn and at most six. No dependence on the initial contents of the output buffer is permitted. A continuation can use any input tape suffix with six values per remaining turn, including unused padding. The flags and consumed cursor must be sufficient to continue from a prior result.

## Travel

Use one draw per turn, an output slice of the same length and a strict cutoff of 0.04. The length ranges from zero through 2,500. Each entry is exactly zero or one. A one at index i represents an ambush on turn i+1. Prove the entire output slice and the exact draw count.

## Controls and limits

The [formal model](specs/Lib.antt) describes ordered lists by induction, advancing the draw tape by the actual cost of each step. The implementation must terminate, stay in bounds and establish equality for all admissible input and output slices. Preserve zero-length, full-length, early discovery, simultaneous discovery, stale-buffer and split-batch cases. Test the alternative algorithm against the same predicates. Compare a correctly continued exploration with a new call that starts both one-time opportunities again. Treat any difference as a simulation observation. Application requests, storage, option object decoding, generation of random bits and live rewards are outside this study.
