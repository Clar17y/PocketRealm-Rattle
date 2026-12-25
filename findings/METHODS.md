# Appendix C: which method found what

Back to the [overall report](README.md). Each case names the report that describes it. "First" means the first version that was built, before the correction.

## Proofs

- **Missing conditions in new code.** The first integrated build of the first release stopped because a reused buffer had no proved length. Early builds of most areas stopped on test code that read a list without a proved bound. [First campaign](../realm/results/REPORT.md), [Hunts](../realm/wilds/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md).
- **An off-by-one that tests could have missed.** Changing `<` to `<=` in the very first rule made the compiler produce the input balance 1, cost 1. [Root index](../README.md#what-the-proof-caught).
- **A fault that passed all 28 original tests.** A wrong waiting time in turn regeneration failed its proof. [Regeneration](../regen/README.md).
- **What proofs did not see.** A proved potion rule failed 183 rounds against the game. A proved power function changed 24 hit chances. A first test accepted the wrong sign of zero. [Boss rounds](../boss/results/REPORT.md), [Hit probabilities](../accuracy/results/REPORT.md), [Curves](../curves/results/REPORT.md).

## Comparison with the original

- **Abilities chosen by name.** 207 room fights differed until a "Venomous" rat used spider abilities. Then 27 more differed because fighters were sent in the wrong order. [Rooms](../realm/rooms/results/REPORT.md).
- **Three forgotten table rows.** Twenty campaigns disagreed on the next random number because three gem rows, each needing a roll, were missing. [Hunts](../realm/wilds/results/REPORT.md).
- **A grant that was not a grant.** The comparison counted listed gloves as owned. A 25th item in a 24-slot bag exposed the error in the comparison itself. [Storage](../realm/pack/results/REPORT.md).
- **Recovery checked too late.** After a knockout the native game checked the location before recovery, although the knockout itself can move the player home. [Sites](../realm/vault/results/REPORT.md).
- **Errors in the fixtures.** A first fixture kept an exhausted deposit visible. Another sorted results back and hid a difference. [First trip](../realm/field/results/REPORT.md), [Rooms](../realm/rooms/results/REPORT.md).

## Deliberate faults

- **Weak or missing clauses.** Several areas had to add an exact rule before a fault could be refused for the right reason: the fare equation, the recipe table, the admission formula, the selection and rarity rules. [First trip](../realm/field/results/REPORT.md), [Workshop](../realm/workshop/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md).
- **A fault that missed its branch.** One planted fault did not reach the code it was meant to break. [Equipment](../realm/outfit/results/REPORT.md).
- **Wrong expectations about the solver.** In at least six releases a fault was refused without the concrete example the authors expected. The expectation was corrected and the clause kept. [Hunts](../realm/wilds/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md), [Rooms](../realm/rooms/results/REPORT.md), [Gear in combat](../realm/kit/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md), [Equipment](../realm/outfit/results/REPORT.md).

## HTTP campaigns, restarts and damaged files

- **A valid win refused.** The first native version answered a win at zero health with an error before saving. [Rooms](../realm/rooms/results/REPORT.md), [Sites](../realm/vault/results/REPORT.md).
- **A long absence.** A long-idle save showed none of its seven workshop forms, because the page and the action read the clock differently. [Workshop](../realm/workshop/results/REPORT.md).
- **A file near its limit.** A save of 65,516 bytes refused even to abandon a site, and later a discard. [Rooms](../realm/rooms/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md).
- **Bytes checked against themselves.** A sender's file replaced by another valid file of the same length and revision still allowed a paid letter. [Mail](../realm/mail/results/REPORT.md).
- **A role that the zone does not have.** After two areas began to share a battle engine, an earlier restart suite showed that a save could claim a mini-boss where none exists. [Attributes](../realm/attributes/results/REPORT.md).
- **A clock one millisecond back.** The server called a future-dated record a corrupt save. [Storage](../realm/pack/results/REPORT.md).

## Review

- **Mail, after every check had passed.** A letter of 1,000 characters with one line break was refused. Every form showed a number that changed when others wrote. The unit test for it could not have failed. [Mail](../realm/mail/results/REPORT.md).
- **History that a damaged file could rewrite.** Six altered files were accepted by the earlier program. [Combat styles](../realm/styles/results/REPORT.md).
- **A test too gentle to fail.** Gear started at 0.01 durability, so any wear broke it and a wrong multiplier would pass. [Gear in combat](../realm/kit/results/REPORT.md).
- **A missing direction.** Exploring after a hunt was tested, hunting after a journey was not. [Exploration](../realm/trail/results/REPORT.md).
- **The same item listed twice.** An upgraded piece also stayed in the grouped counts on the page. [Forge](../realm/forge/results/REPORT.md).
- **A session that another member can take.** Browsers send a cookie to every port of the same address. [Friends](../realm/friends/results/REPORT.md).
- **A link to a row that did not exist.** After a protected failure the receipt pointed at a numbered item that the page had grouped under another number. [Token shop](../realm/tokens/results/REPORT.md).
- **A list nobody checks.** Which action checks which achievement was copied from the original routes by hand and compared again in review. No program checks it. [Achievements](../realm/badges/results/REPORT.md).
- **A wrong count in a report.** [Equipment](../realm/outfit/results/REPORT.md).

## Play in a browser

- **Every form refused.** A no-referrer policy removed the origin that the server requires. No proof or test had exercised a real browser. [First campaign](../realm/results/REPORT.md).
- **A crashing character page.** After an earned point the page used an older limit of 104 points and failed, while the action itself was correct. Six of the reads in one sweep failed. [Attribute awards](../realm/rewards/results/REPORT.md).
- **A wrong explanation.** The guide said that visible health could never rise at once after spending a point. A browser session showed that it does. [Attributes](../realm/attributes/results/REPORT.md).
- **A link split in two.** At phone width a result link had two separate click areas. [Forge](../realm/forge/results/REPORT.md).

## Where reports and records differ

We compared the test counts, program sizes, build times and memory figures in the text of all 29 release reports with each report's own `build.json` and the other JSON files beside it.

The [test](test_figures.py) now repeats the comparison of test counts and program sizes for every release, including new ones. The comparison of build times and memory was done once by hand.

**No count, size or recorded build figure in a report contradicts its record.** What we found is prose without a record:

| Report | Stated in the text | Record |
|---|---|---|
| [First campaign](../realm/results/REPORT.md), [First trip](../realm/field/results/REPORT.md), [Workshop](../realm/workshop/results/REPORT.md), [Hunts](../realm/wilds/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md), [Rooms](../realm/rooms/results/REPORT.md), [Gear in combat](../realm/kit/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md), [Map](../realm/atlas/results/REPORT.md) | Duration of the full verification script, from 103 to 1,131 seconds | None. Later releases record it |
| [Templates](../realm/rotations/results/REPORT.md), [Tactics](../realm/tactics/results/REPORT.md) | Time and memory of the release rebuild | None |
| Several of the same early reports | Elapsed times of the automated workers | None |
| [Achievements](../realm/badges/results/REPORT.md) | 56 altered diagnostics refused | A log that is not checked in, as the report says |
| [Friends](../realm/friends/results/REPORT.md) | Two access checks by hand over 39 pages and 93 forms | None, as the report says |
| [Achievements](../realm/badges/results/REPORT.md), [Attribute awards](../realm/rewards/results/REPORT.md), [Family rewards](../realm/gifts/results/REPORT.md), [Rankings](../realm/standings/results/REPORT.md) | The browser session, and in one case two sweeps of page reads | None, as each report says |

Three further points for a reader of the older summaries:

- The [root index](../README.md) called the report of the first release "Measurements and limitations". It measures that release only. The index now names it "The first playable release".
- The records are not uniform. Six early releases count faults under other names, so the totals in the overall report cover 23 of 29 releases. Three releases record the full check under a different key.
- For two releases the recorded full check is a repeat of one part. The table in [Appendix A](AREAS.md) shows the first complete run.
