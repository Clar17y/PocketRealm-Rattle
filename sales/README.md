# One gold piece, two boundaries

22 December 2026 · Bounded sale pricing and accounting

At 29/100 durability, a rare item with base price 25 gives a scaled price of 100. PocketRealm multiplies that by the binary64 result of 29/100, producing 28.999999999999996 before flooring. It pays **28 gold per unit**. Exact rational division pays 29. On a stack of ten that is 280 versus 290. Both checked Rattle implementations preserve the observed price.

A second boundary concerns storage. A balance of 2,147,483,447 can accept 200 gold and still fit a signed 32-bit integer. Crediting 201 produces a valid mathematical balance of 2,147,483,648. It does not fit the pinned schema's [Int gold field](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma). The returned fit flag makes this distinction explicit. This pilot makes no decision about changing the game, rejecting sales or widening columns.

## What the contract covers

The [human contract](CONTRACT.md) and [AnTT definitions](specs/Lib.antt) were fixed at `00e5fa4` before a separate agent wrote [the kernel](src/lib.rt) without seeing the expected outputs. It passed the native verifier and eight test groups on the first attempt. A [multiplication lemma](proofs/Lib.antt) bounds sold quantities times a u32 unit price using monotonicity. It permits at most 4,294,967,295,000,000 gold in that product even if the unit price takes the largest u32 value. The sum with the largest admitted initial balance fits u64.

The two total functions cover the exact quote and one sale decision. They check the rarity multiplier, missing durability conventions, strict half-durability threshold, minimum one for sellable units and ordered rejection reasons. Rejected decisions preserve both stock and balance. The proof fixes the proceeds, balance equation, stock conservation, write action and signed-storage fit indicator. The arithmetic kernel also admits zero stock and rejects a request for that stack. The wire pilot supplies positive stock, using a placeholder for absent rows.

The [alternative](variants.py) uses a different integer comparison for the half threshold and avoids pricing a rejected sale. Both implementations passed the same contract and tests. Both linked [O3 executables](replay/BUILD.bazel) matched the checked verdict, with fallback disabled and no added axioms. The [upstream trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) apply.

## Evidence from the pinned game

The [fixture](game.mjs) imports the original [TypeScript calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/inventory/sellPrice.ts) and [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts) from their pinned Git blobs. A synthetic transaction stages changes and publishes them only when the callback returns. It can also reject out-of-range wallet writes. No real database, account, service or credential is used.

| Cases | Actual reference | Result for both Rattle variants |
|---|---|---|
| 520,260 quotes | Pure game price calculator | All bytes matched |
| 181,926 individual decisions | Single-item service with in-memory storage | All bytes matched |
| 103,912 lookups across 4,098 bulk calls | Projected single-item decisions reconciled to the original bulk service | All bytes and aggregate counts and balances matched |

The [reference summary](results/reference.json) includes 51,110 partial updates, 51,296 deletes and 79,520 rejections across the six error codes. On 25,036 accepted rows the nominal ending balance exceeded signed 32-bit storage. Two of those deliberately started outside that storage range. The other 25,034 were rerun with a simulated range check, which rejected the write and preserved both item quantity and gold. The same control rejected six bulk calls. The sample deliberately stresses limits, so these are not estimates of actual player exposure.

The bulk service counts sold item rows, skips ineligible or missing items and issues one final credit. The [generator](reference.mjs) compares that result and the ordered removed IDs to the sequence of projected decisions. The 59,220 repeated requests include IDs already absent or ineligible. Only 19,114 lookups led to a sale. In the first batch an equipped item, a damaged but eligible item, its duplicate and a missing item lead to one removal and one payment of 280 gold.

The [independent integer model](model.py) checks every row and each bulk chain, including binary64 rounding to nearest with ties to even. Exact-rational pricing would change 48 quotes, 100 individual sale results and five bulk line outputs with the recorded incoming balances held fixed. See [the model output](results/model.json). The proof covers each line. The replay tests orchestration and duplicates empirically. A real transaction, concurrent sellers, authentication, route validation and client inventory updates are outside this proof. The simulated range failure is a property of the fixture.

## Deliberate failures

Each of eight changes failed its intended proof obligation. The verifier printed concrete examples for ignoring the whole-stack flag and allowing 2,147,483,648 as a signed balance. The first of these used zero stock in a helper, outside the positive-stock wire sample. Separate [fixture witnesses](results/model.json) show differences in actual replay rows for every fault.

| Change | First example in individual sales | Affected field |
|---|---:|---|
| Discount at exactly half | 6,787 | Earned 2 becomes 1 |
| Drop the minimum price | 6,435 | Earned 1 becomes 0 |
| Ignore whole-stack request | 6,407 | Success becomes invalid quantity |
| Reject an exact quantity | 6,403 | Success becomes invalid quantity |
| Check stash before equipment | 35,841 | Equipped becomes stashed |
| Halve proceeds | 6,403 | Earned 1 becomes 0 |
| Reverse update and delete | 6,403 | Delete becomes update |
| Include 2³¹ in signed range | 6,404 | Fit flag 0 becomes 1 |

The [control runner](verify.py) checks the specific goal and reported examples. A build error alone is insufficient. The wrong answers above come from applying the edits to known inputs in the model. No rejected Rattle binary was run.

## Reproduce

Use the [pinned setup](../README.md#reproduce-from-source). Node 24.24.0 loads the game blobs directly. The numeric benchmark requires Rust. Run these commands on Linux from the repository root.

```bash
bash scripts/verify-sales.sh
bash scripts/benchmark-sales.sh
python3 sales/results/check.py ordered/sales --verify-sources
```

To recompute the [timing tables](results/REPORT.md) from the saved data without compiling, run `python3 sales/results/check.py`. Add `--verify-sources` to require the working source files to match the measurement inputs.
