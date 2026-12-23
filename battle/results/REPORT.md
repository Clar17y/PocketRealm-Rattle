# When an extra point costs the fight

At 34 stamina, Devastating Blow is too expensive. The player defends automatically, survives the enemy’s hit and wins in round two. At 35 stamina the player starts channeling and dies before the attack executes. The extra point enables the action that exposes the player to the lethal hit.

## One difference in the opening state

The player has 10 HP. The enemy has one HP, acts first and lands a noncritical hit with raw damage ten. Neither fighter has armour. The two runs share the same random tape, opponent and next slot. In round two the enemy defends and the player can make a normal attack.

| Opening resource | Resolved move | Damage received | Remaining HP | Outcome |
|---|---|---:|---:|---|
| 34 stamina | Defend | 6 | 4 | Win in round two |
| 35 stamina | Devastating Blow | 15 | 0 | Loss in round one |
| 19 mana | Defend | 6 | 4 | Win in round two |
| 20 mana | Minor Heal | 15 | 0 | Loss in round one |

The [game records](reference.json) include the two pairs at rows 1,819–1,820 and 13,819–13,820. Defend reduces damage by 35%, then rounds down. Both affordable moves channel, multiplying the incoming attack by 1.5. Neither player gets to execute the channeled move. Both pay for it. The earlier [cost study](../../duel/results/REPORT.md) showed why a final log entry can miss that debit.

## Where the outcome changes

The [fixture](../reference.mjs) tested each starting HP from 1 through 100 against every fixed incoming raw damage from 1 through 60. It paired just below the action cost with exactly the cost. All attacks use natural twenties and noncritical damage. Each action contributes 6,000 pairs. The damage and action choices deliberately favor a decisive first hit.

![At the same incoming damage, the player can live while defending and die while channeling. At damage ten the interval is seven to fifteen HP.](threshold.svg)

| Resource change | Win both | Lose with more | Win with more | Lose both |
|---|---:|---:|---:|---:|
| 34 to 35 stamina | 3,270 | 1,568 | 0 | 1,162 |
| 19 to 20 mana | 3,270 | 1,568 | 0 | 1,162 |

In this grid the player wins exactly when the opening hit is survivable. For input damage *d*, count the integers strictly above the defended amount and at most the channeled amount. For ten damage this includes 7 through 15 HP. The [independent check](../model.py) recovered all 1,568 changes for each choice both from this inequality and from full simulation. It matched the [24,000 projected fights](model.json) over 36,946 rounds and 168,648 draws. These are constructed cases. They do not measure the rate of such reversals in the game.

## What is now proved

The [checked kernel](../src/lib.rt) transforms the two fighters, a supplied tape and an existing output buffer. The [specification](../specs/Lib.antt) fixes both actions before execution, keeps fortification snapshots, charges the losing actor and credits full damage. It also models effect refresh in place, healing after temporarily negative HP, and simultaneous death. The final round settles deaths before timing out.

The tape has room for two initiative rolls followed by at most four draws per actor per round. The checked helpers require sufficient elements at each read. The loop proves the return cursor never exceeds two plus eight times the completed rounds, which never exceed 100. The [termination measure](../proofs/Invariants.antt) is the number of unused trace positions. The exact result includes every prior value beyond the active trace. The adapter checks the game input ranges. Its transport and the equality to TypeScript are outside the theorem.

The 802 positions are a safe allocation. In the [100-round timeout test](../src/tests.rt) each fighter lands 89 hits that use four draws each. Including initiative that consumes exactly 714 draws. Changing every unused draw preserved all 100 rows. Moving the final hit roll from 0.499 to 0.500 made it miss, saved two draws and left A with 12 HP instead of 11.

The earlier worker and both complete workers matched all **27,968 fights** byte for byte. The two earlier grids cover 2,048 full battles and 1,920 targeted effect cases. The third grid covers the new threshold pairs. The comparison concerns the numerical projection and omits display messages, variable hit chances, longer templates, inventory and persistent state.

## A correct rewrite that the tactic could not prove

The loop accumulates A’s total as `total + row.0.2`. Changing only that expression to `row.0.2 + total` failed its exact-result obligation. Addition of the bounded unsigned values commutes. There was no overflow failure or solver counterexample. In a [separate checked helper](../commuted.rt) we evaluated the reversed expression and required the result to equal the original sum. The helper and the surrounding loop then passed against the unchanged specification. The [control script](../controls.py) reproduces both outcomes.

This is a limitation of the proof tactic on this program. The failing expression did not reveal a gameplay bug. The same script independently challenges 23 deliberate faults in action order, draws, debit, effects, damage accounting and trace writes. Each fault failed its named obligation twice. Seven supplied concrete witnesses. The script refused 92 corrupted diagnostic copies. Six [native test groups](../src/tests.rt) passed, along with 35 malformed-input controls and repeated use of a buffer for alternating long and short fights.

## What full battle verification cost in this implementation

The [old worker](../../duel/replay/src/main.rt) orchestrates verified steps in its adapter. The [new worker](../replay/src/main.rt) calls a verified recursive loop. Both produce the same four scalars and fourteen fields per round, using the same inputs. The older worker writes a flat array of 32-bit values. The newer one writes pairs of structured records with wider damage and healing fields. It carries explicit immutable snapshots between functions. We did not isolate the cost of each design choice.

Each row shows median milliseconds per 2,048 fights. Parentheses contain the middle 50% of warm passes. The [game panel](timing.json) ran first. The [numeric panel](numeric.json) replaced the game with a numeric Node control while keeping the same three compiled workers.

| Panel | Worker | Ordered | Shuffled |
|---|---|---:|---:|
| Game | Game projection | 147.223 (144.697–152.475) | 148.685 (144.852–152.400) |
| Game | Rust | 2.343 (2.261–2.602) | 2.393 (2.297–2.526) |
| Game | Rattle step | 3.279 (3.140–3.511) | 3.290 (3.183–3.466) |
| Game | Rattle loop | 9.051 (8.664–9.525) | 9.109 (8.698–9.385) |
| Numeric | Numeric Node | 7.205 (6.600–7.769) | 6.585 (5.881–7.428) |
| Numeric | Rust | 2.314 (2.215–2.455) | 2.377 (2.277–2.542) |
| Numeric | Rattle step | 3.242 (3.119–3.453) | 3.274 (3.145–3.507) |
| Numeric | Rattle loop | 8.959 (8.577–9.286) | 8.792 (8.501–9.278) |

The Node ratio compares the Node worker in that panel with the full Rattle worker. A positive percentage means the full worker took longer than the previous step-based Rattle worker. The last column counts paired passes won by the full version.

| Panel | Order | Node / full | Full time vs step | Full faster than step |
|---|---|---:|---:|---:|
| Game | ordered | 16.27× | +176.0% | 0/128 |
| Game | shuffled | 16.32× | +176.9% | 0/128 |
| Numeric | ordered | 0.80× | +176.3% | 0/128 |
| Numeric | shuffled | 0.75× | +168.5% | 0/128 |

The complete Rattle worker took **2.69–2.77 times as long** as the earlier one and lost all 512 paired passes against it. In the numeric panel the complete worker beat numeric Node on only 17 of 256 passes. Rust had the lowest warm median in each panel and order. The original game builds a full log and its worker projects that log back into numerical records. Comparing with that path alone would obscure the result against numeric Node.

### Fresh processes

Median milliseconds except for peak memory. The filesystem cache was warm. Total includes startup, parsing, buffer setup, the first pass, checksum, output, memory sampling and exit. The full output comparison follows shutdown. Peak is the individual worker's Linux VmHWM after output and before exit. Git child processes are excluded. Only game mode loads the original game modules. The native workers were already compiled.

| Panel | Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---|---:|---:|---:|---:|---:|
| Game | ordered | Game projection | 248.121 | 58.211 | 339.277 | 708.034 | 137.54 |
| Game | ordered | Rust | 1.000 | 14.682 | 2.253 | 54.860 | 16.25 |
| Game | ordered | Rattle step | 0.453 | 20.835 | 3.196 | 41.570 | 24.02 |
| Game | ordered | Rattle loop | 0.440 | 23.631 | 8.715 | 58.402 | 24.73 |
| Game | shuffled | Game projection | 240.451 | 56.771 | 340.032 | 706.214 | 132.58 |
| Game | shuffled | Rust | 0.941 | 14.464 | 2.275 | 52.981 | 16.25 |
| Game | shuffled | Rattle step | 0.444 | 19.663 | 3.136 | 39.705 | 24.18 |
| Game | shuffled | Rattle loop | 0.448 | 22.672 | 8.874 | 57.161 | 24.73 |
| Numeric | ordered | Numeric Node | 29.779 | 35.518 | 83.901 | 246.419 | 101.85 |
| Numeric | ordered | Rust | 0.916 | 14.385 | 2.190 | 53.613 | 16.25 |
| Numeric | ordered | Rattle step | 0.443 | 20.232 | 3.189 | 39.973 | 24.01 |
| Numeric | ordered | Rattle loop | 0.449 | 23.240 | 9.038 | 57.756 | 24.73 |
| Numeric | shuffled | Numeric Node | 28.639 | 34.712 | 53.799 | 189.901 | 99.14 |
| Numeric | shuffled | Rust | 0.934 | 15.101 | 2.202 | 54.642 | 16.25 |
| Numeric | shuffled | Rattle step | 0.453 | 20.543 | 3.096 | 41.325 | 24.18 |
| Numeric | shuffled | Rattle loop | 0.435 | 23.873 | 8.751 | 59.858 | 24.73 |

The earlier Rattle worker had the lowest median fresh total in all four comparisons. The complete Rattle worker had lower totals than either Node worker and higher totals than Rust. Process results depend on parsing, output representation and initialization. They do not estimate service latency.

### How to read the panels

The [driver](../../measure/phase_benchmark.py) used [balanced rotations](../../measure/matched.py) on Linux CPU 15, Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Each panel ran in original order and then shuffled with seed 20261222, moving whole input and answer pairs together. At each order, eight process groups ran twelve discarded and sixteen retained passes each. Thirteen fresh groups ran with the first discarded. Positions and immediate neighbors were balanced. Passes within a process are correlated. Each panel separately matched all 1,896 checksums of 30,044,506 and 168 output files. The [reader](check.py) checks the tables and common source and executable hashes.

## Building and authoring

The [build record](build.json) separates elapsed time and theorem actions. Four test obligations failed in the first 17.35-second build. The initial corrected library and test commands took 17.20 and 22.40 seconds. Requiring sufficient tape on every read removed a fallback and gave 18.52 and 23.42 seconds. The O3 link took 20.45 seconds and peaked at 1,399,096 KiB. Library and test theorem actions took 5.58 and 7.13 seconds. The adapter theorem and verdict took 5.52 and 5.88 seconds. These timings include cached dependencies and overlapping actions. Rust compilation took 0.64 seconds with different checks.

The [damage library](../../damage/src/lib.rt) now exposes a checked operation for an already scaled value. The earlier damage and duel executables retained their original hashes. The damage verification rerun passed both versions and all twelve previous fault checks. The first integrated launcher used the wrong test label for the earlier worker. The next run exposed the addition issue above. The final run checked the earlier worker and both full programs, including their O3 verdicts and all three grids.

The formal model, library and adapter tasks took about 170, 447 and 253 seconds respectively. These durations include tool waits but omit host work on the stronger read invariant, the addition helper, experiments, integration, report and independent review. This was an automated study with no human code repair. It gives no direct measure of human development speed. [Reproduction](../README.md).
