# When fifteen turns of rest cost sixteen

23 December 2026 · HP, stamina, mana and the two turn-tax conversions

**The pinned rest service can charge one more turn than requested with no guild tax.** A synthetic player has 10 of 106 stamina. At skill level 2 the game recovers 5.6 stamina per turn. A 15-turn request restores 84 stamina. Binary64 division gives `84 / 5.6 = 15.000000000000002`. Rounding that up charges 16.

| Service probe | Observed behavior |
|---|---|
| Stamina 10/106, other pools full, 100 banked turns | 15 requested, 16 charged, stamina 94, 84 turns left |
| Mana 1/74, other pools full, 100 banked turns | 15 requested, 16 charged, mana 70, 84 turns left |
| Same stamina request with exactly 15 banked turns | Insufficient turns. No accepted write |
| Same request, simulated resource update loses its comparison | The bank proposal debits 16. The fixture discards it on the error |
| HP 10/105, one requested turn, other pools full | The proposed HP field is 12.2 |
| Full, invalid or recovering player | The service rejects the request before a successful write |

The [service fixture](game.mjs) runs the pinned [rest service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/hpService.ts#L79-L220), resource state, guild tax and turn-bank paths with synthetic rows. It supplies zero elapsed time, no guild membership, fixed equipment and a transaction stand-in. The [schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma) uses integer current HP. This experiment observes the attempted fractional value only. It neither predicts nor tests its conversion by a deployed database. No production data was used, and no gameplay rule was changed.

## What the proof establishes

The [contract](CONTRACT.md) and [binary64 definitions](specs/Lib.antt) were fixed at `d8ca809` before generating the [Rattle implementation](src/lib.rt). A separate author received the contract and language references without the expected data. Three total functions cover the indicated bounds.

- **read_pool** computes the effective level, maximum, three rates, current quantity and HP recovery values. Partial seconds contribute before flooring the gain. Recovering HP retains the stored value even if over the current maximum.
- **rest** computes the exact credited amount and final quantity, including fractional HP. Stamina and mana floor the credit. Positive requests have a minimum charge of one in the pure calculator, even if full. The service skips a full pool and rejects a request when all are full.
- **tax** computes effective turns and the inflated turn cost with the specified binary64 order. It excludes membership, tax collection and treasury distribution.

The proof checks fidelity to those rules, including their surprising cases. It does not guarantee that a request is a hard spending ceiling. That would be a different specification. The original and simplified kernels and an alternative using saturating addition before applying the cap all matched the game. The final checked library and alternative passed [six test groups](src/tests.rt) each. Both [linked executables](replay/BUILD.bazel) used verified whole-program O3 with no fallback or additional axioms. The [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) apply. The functional theorem excludes the wire format and live service.

## What the data show

| Reference cases | Coverage | Difference from Rattle |
|---|---|---:|
| 1,161,197 pool reads | Every stamina level triple in 0–100 and selected cap, time and recovery boundaries | 0 |
| 362,994 rest requests | Every level and turn count 1–1,000 on a large pool, plus full and nearly full cases | 0 |
| 1,995,924 tax conversions | Every rate 0–20% and turn count 0–95,042, plus 1,000,000 turns at each rate | 0 |

The [generator](reference.mjs) emits decimal integers for each floating value's exact 64-bit representation. The [independent model](model.py) rounds rational operations with integer significands, including ties to even. All three byte comparisons and all model checks agreed. See the [reference observations](results/summary.json) and [model record](results/model.json).

On the large-pool sweep of 101,000 cases per kind, turns used exceeded the request in **5,058 HP, 614 stamina and 312 mana cases**. This stress test removes cap interference. It does not model how often players reach those states. Separately, the real service probes above demonstrate examples inside ordinary stamina and mana capacities. Of the full rest grid, 72,585 rows produced a fractional final quantity.

Exact decimal tax arithmetic gave a different result for 298 effective-turn and 270 inflated-cost calculations. In all 298 the game returned one fewer effective turn. In all 270 it charged one more nominal turn. At 6% the game converts 2,150 to 2,020 effective turns, while exact arithmetic gives 2,021. Inflating a cost of 3,807 at the same rate gives 4,051 versus 4,050.

## Proof controls

All eight [faults](controls.py) reached a failed return obligation. Two emitted solver examples, for rounding skill levels up and using one fifth of max HP for recovery. The latter used a helper input of four HP, below a public character's minimum maximum. The [independent examples](results/model.json) exercise the intended domain. No rejected binary ran.

| Fault | Distinguishing example |
|---|---|
| Round the stamina level up | Levels 1, 0 and 0 give 0 instead of 1 |
| Discard partial seconds early | 500 ms at HP level 100 adds 2 instead of 0 |
| Disable all pools during recovery | Stamina at level 0 gains 1 after a second |
| Recover to 20% | Maximum HP 100 gives 25 instead of 20 |
| Floor HP credit | Resting one turn at level 1 credits 2.2 instead of 2 |
| Remove minimum charge | The full stamina calculator still uses one turn for a positive request |
| Cap the charge at requested turns | The 15-turn stamina example returns 16 |
| Round the inflated cost down | One turn at 1% costs 2 instead of 1 |

## Reproduce

Follow the [source and compiler setup](../README.md#reproduce-from-source). Node 24.24.0 loads the verified Git blobs without npm packages or a game server.

```bash
bash scripts/verify-resources.sh
bash scripts/benchmark-resources.sh
python3 resources/results/check.py ordered/resources --verify-sources
```

The benchmark needs Rust. Run `python3 resources/results/check.py` to audit the [saved timings](results/REPORT.md) with Python alone. Use `--verify-sources` at the measured revision for a source digest check.
