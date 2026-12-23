# Results and study links

Read the [assessment](README.md) for the scope of these comparisons and the [first collection](../evidence/README.md) for the original 28 workloads.

## Outcomes with all three numeric workers

Each of the 14 studies contributes one comparison in each input order, giving 28 comparisons per metric. Each column counts lower medians. For warm time the last column counts comparisons where the same worker had a lower median in every one of eight process groups, Rattle first and the other worker second.

| Metric | Other worker | Rattle lower | Other lower | Ties | All groups |
|---|---|---:|---:|---:|---:|
| Warm computation | Numeric Node | 14 | 14 | 0 | 14 / 14 |
| Fresh total | Numeric Node | 28 | 0 | 0 | — |
| Peak memory | Numeric Node | 28 | 0 | 0 | — |
| Warm computation | Rust | 2 | 26 | 0 | 2 / 26 |
| Fresh total | Rust | 15 | 13 | 0 | — |
| Peak memory | Rust | 22 | 6 | 0 | — |

## Warm computation

Each pair gives original order first and shuffled order second. Times are milliseconds per batch. Ratios divide a worker’s median by Rattle’s. Values above one favor Rattle. Use the ratios within a row because batch sizes and work per request differ.

| Evidence | Cases | Numeric Node ms | Rust ms | Rattle ms | Node / Rattle | Rust / Rattle |
|---|---:|---:|---:|---:|---:|---:|
| [Hit decisions and previews](https://github.com/Clar17y/PocketRealm-Rattle/blob/febc2e859a9d7ff3fa621581d0ca622a324a8958/curves/results/REPORT.md) | 100,000 | 11.232 / 11.270 | 8.767 / 8.844 | 8.138 / 8.202 | 1.38 / 1.37 | 1.08 / 1.08 |
| [Crafting and stored bonuses](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/results/REPORT.md) | 100,000 | 6.965 / 7.474 | 2.351 / 2.513 | 5.376 / 5.678 | 1.30 / 1.32 | 0.44 / 0.44 |
| [Party actions](https://github.com/Clar17y/PocketRealm-Rattle/blob/ed6f199218bf49cf05181e40c238929f51c0d9f1/participants/results/REPORT.md) | 20,000 | 5.956 / 5.928 | 2.657 / 2.661 | 3.179 / 3.170 | 1.87 / 1.87 | 0.84 / 0.84 |
| [Ordered healing](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/REPORT.md) | 30,000 | 4.656 / 4.960 | 1.993 / 2.149 | 2.474 / 2.663 | 1.88 / 1.86 | 0.81 / 0.81 |
| [Encounter roles](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/REPORT.md) | 50,000 | 2.366 / 2.438 | 1.096 / 1.104 | 4.347 / 4.416 | 0.54 / 0.55 | 0.25 / 0.25 |
| [Travel spawns](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/results/REPORT.md) | 50,000 | 6.057 / 6.069 | 3.330 / 3.339 | 6.975 / 7.103 | 0.87 / 0.85 | 0.48 / 0.47 |
| [Rolling XP](https://github.com/Clar17y/PocketRealm-Rattle/blob/af0a3fdd03607153bf14a12492e7c9d78adcc5d3/windows/results/REPORT.md) | 12,000 | 2.299 / 2.335 | 1.157 / 1.196 | 1.880 / 1.902 | 1.22 / 1.23 | 0.62 / 0.63 |
| [Wheel validation](https://github.com/Clar17y/PocketRealm-Rattle/blob/45da9c32bd3ff19221f3066a1830176b2aa2162c/bets/results/REPORT.md) | 120,000 | 5.588 / 6.128 | 3.911 / 4.608 | 6.263 / 7.056 | 0.89 / 0.87 | 0.62 / 0.65 |
| [Expedition rooms](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/REPORT.md) | 24,000 | 2.782 / 3.184 | 2.048 / 2.502 | 3.835 / 4.229 | 0.73 / 0.75 | 0.53 / 0.59 |
| [Ordered spell lists](https://github.com/Clar17y/PocketRealm-Rattle/blob/2672e812c747d513b68812fa83c29271d614df63/spellbook/results/REPORT.md) | 20,000 | 7.578 / 7.712 | 4.471 / 4.483 | 14.561 / 14.563 | 0.52 / 0.53 | 0.31 / 0.31 |
| [Monster rotations](https://github.com/Clar17y/PocketRealm-Rattle/blob/6ec2e2470ca8462c488d1ca8732201b5c2a89a70/rotation/results/REPORT.md) | 8,192 | 5.765 / 6.033 | 2.503 / 2.486 | 23.362 / 23.544 | 0.25 / 0.26 | 0.11 / 0.11 |
| [Duel loop](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/REPORT.md) | 2,048 | 7.205 / 6.585 | 2.314 / 2.377 | 8.959 / 8.792 | 0.80 / 0.75 | 0.26 / 0.27 |
| [World boss rounds](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/REPORT.md) | 24,000 | 12.371 / 12.896 | 4.144 / 4.438 | 7.383 / 7.707 | 1.68 / 1.67 | 0.56 / 0.58 |
| [Group raid rounds](https://github.com/Clar17y/PocketRealm-Rattle/blob/9d569ca37faa8290a791f9e14ecab07d4ca63bc7/raidround/results/REPORT.md) | 8,192 | 6.329 / 6.395 | 2.949 / 2.951 | 4.863 / 5.008 | 1.30 / 1.28 | 0.61 / 0.59 |

## Fresh processes

Each cell shows original / shuffled medians from twelve fresh workers. Elapsed time includes startup, input, computation, output, memory sampling and shutdown. Peak is the worker’s own Linux VmHWM before exit. Ten numeric Node workers also import the original game modules at startup. Only expedition rooms, monster rotations, the duel loop and group raid rounds avoid these imports. Elapsed times include that loading cost. Its effect on peak memory was not measured separately.

| Study | Node ms | Rust ms | Rattle ms | Node MiB | Rust MiB | Rattle MiB |
|---|---:|---:|---:|---:|---:|---:|
| Hit decisions and previews | 918.54 / 929.06 | 70.20 / 69.89 | 74.84 / 76.04 | 134.83 / 135.26 | 23.23 / 23.19 | 14.11 / 14.10 |
| Crafting and stored bonuses | 555.69 / 560.89 | 174.29 / 176.04 | 128.30 / 128.72 | 168.93 / 168.93 | 39.31 / 39.30 | 27.93 / 27.93 |
| Party actions | 449.88 / 430.19 | 78.32 / 77.89 | 80.29 / 78.73 | 127.56 / 127.98 | 32.15 / 32.13 | 26.99 / 26.98 |
| Ordered healing | 397.95 / 379.09 | 45.03 / 45.75 | 43.33 / 43.12 | 119.92 / 119.49 | 11.83 / 11.79 | 15.79 / 15.79 |
| Encounter roles | 273.57 / 276.54 | 21.15 / 22.06 | 24.46 / 24.65 | 160.44 / 160.47 | 12.90 / 12.92 | 10.62 / 10.62 |
| Travel spawns | 844.98 / 844.46 | 54.11 / 54.28 | 68.07 / 64.30 | 120.30 / 119.93 | 22.64 / 22.69 | 18.42 / 18.35 |
| Rolling XP | 259.03 / 264.55 | 32.92 / 34.21 | 29.09 / 29.86 | 130.61 / 131.11 | 8.39 / 8.39 | 7.71 / 7.71 |
| Wheel validation | 404.78 / 400.29 | 29.78 / 29.83 | 37.88 / 39.32 | 110.59 / 111.20 | 17.88 / 17.93 | 6.65 / 6.64 |
| Expedition rooms | 314.34 / 301.57 | 80.26 / 79.67 | 62.90 / 62.67 | 86.96 / 86.91 | 24.74 / 24.76 | 14.90 / 14.89 |
| Ordered spell lists | 350.26 / 330.14 | 74.96 / 77.88 | 61.17 / 62.51 | 206.17 / 204.13 | 64.32 / 64.32 | 31.08 / 31.08 |
| Monster rotations | 619.54 / 598.54 | 68.81 / 69.67 | 68.64 / 69.77 | 244.35 / 228.16 | 14.20 / 14.20 | 18.57 / 18.59 |
| Duel loop | 246.42 / 189.90 | 53.61 / 54.64 | 57.76 / 59.86 | 101.85 / 99.14 | 16.25 / 16.25 | 24.73 / 24.73 |
| World boss rounds | 502.77 / 472.32 | 85.19 / 87.08 | 65.21 / 66.65 | 139.11 / 140.75 | 17.63 / 17.64 | 17.24 / 17.25 |
| Group raid rounds | 204.99 / 185.61 | 44.34 / 41.62 | 30.75 / 29.94 | 99.51 / 98.34 | 18.77 / 18.77 | 8.78 / 8.78 |

## Earlier verified steps and complete transitions

Both Rattle workers ran in the same process groups on identical input and expected output files. The last column counts individual passes with lower time for the full version. A percentage above zero means it took longer. The implementations may use different algorithms, temporary storage and internal representations.

| Sample | Order | Earlier ms | Full ms | Change | Full faster |
|---|---|---:|---:|---:|---:|
| [Exploration sequences](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/results/timing.json) | ordered | 0.851 | 0.889 | +4.4% | 47/128 |
| [Exploration sequences](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/results/timing.json) | shuffled | 0.842 | 0.899 | +6.8% | 33/128 |
| [Ordered healing](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/numeric.json) | ordered | 1.995 | 2.474 | +24.0% | 0/128 |
| [Ordered healing](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/numeric.json) | shuffled | 2.159 | 2.663 | +23.3% | 1/128 |
| [Encounter roles](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/numeric.json) | ordered | 0.886 | 4.444 | +401.4% | 0/128 |
| [Encounter roles](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/numeric.json) | shuffled | 0.913 | 4.494 | +392.1% | 0/128 |
| [Expedition rooms](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/numeric.json) | ordered | 2.707 | 3.835 | +41.7% | 4/128 |
| [Expedition rooms](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/numeric.json) | shuffled | 2.932 | 4.229 | +44.2% | 1/128 |
| [Duel loop](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/numeric.json) | ordered | 3.242 | 8.959 | +176.3% | 0/128 |
| [Duel loop](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/numeric.json) | shuffled | 3.274 | 8.792 | +168.5% | 0/128 |
| [World boss rounds](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/numeric.json) | ordered | 4.008 | 7.383 | +84.2% | 0/128 |
| [World boss rounds](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/numeric.json) | shuffled | 4.314 | 7.707 | +78.6% | 0/128 |

## Engineering record

Elapsed seconds for the recorded library build, native tests and checked O3 link. Peak is the link command’s resident memory. The final column gives the time recorded for the library implementation task, summing when split across assignments. Wheel validation includes both the token library and the outer validator. Times include waits and omit separate specifications, fixtures, adapters, alternative algorithms, follow-up proofs, review and integration. Retries, caches and prior dependencies differ. Do not add the columns together.

| Build record | Library s | Tests s | Link s | Peak MiB | Implementation task s |
|---|---:|---:|---:|---:|---:|
| [Hit decisions and previews](https://github.com/Clar17y/PocketRealm-Rattle/blob/febc2e859a9d7ff3fa621581d0ca622a324a8958/curves/results/build.json) | 21.51 | 19.57 | 19.39 | 1,406.9 | 403 |
| [Crafting and stored bonuses](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/results/build.json) | 17.75 | 20.89 | 17.73 | 1,408.2 | 537 |
| [Exploration sequences](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/results/build.json) | 17.69 | 22.16 | 15.46 | 1,378.4 | 687 |
| [Party actions](https://github.com/Clar17y/PocketRealm-Rattle/blob/ed6f199218bf49cf05181e40c238929f51c0d9f1/participants/results/build.json) | 17.69 | 19.49 | 15.68 | 1,366.2 | 595 |
| [Ordered healing](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/build.json) | 17.10 | 23.07 | 18.00 | 1,359.3 | 493 |
| [Encounter roles](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/build.json) | 16.32 | 22.02 | 17.58 | 1,368.2 | 289 |
| [Travel spawns](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/results/build.json) | 19.49 | 27.14 | 17.52 | 1,370.1 | 391 |
| [Rolling XP](https://github.com/Clar17y/PocketRealm-Rattle/blob/af0a3fdd03607153bf14a12492e7c9d78adcc5d3/windows/results/build.json) | 23.34 | 30.04 | 18.36 | 1,364.3 | 517 |
| [Wheel validation](https://github.com/Clar17y/PocketRealm-Rattle/blob/45da9c32bd3ff19221f3066a1830176b2aa2162c/bets/results/build.json) | 17.87 | 19.48 | 16.51 | 1,386.4 | 771 |
| [Expedition rooms](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/build.json) | 14.04 | 20.49 | 31.60 | 5,304.8 | 855 |
| [Ordered spell lists](https://github.com/Clar17y/PocketRealm-Rattle/blob/2672e812c747d513b68812fa83c29271d614df63/spellbook/results/build.json) | 18.56 | 24.91 | 17.09 | 1,365.6 | 437 |
| [Monster rotations](https://github.com/Clar17y/PocketRealm-Rattle/blob/6ec2e2470ca8462c488d1ca8732201b5c2a89a70/rotation/results/build.json) | 17.02 | 21.02 | 25.98 | 1,349.2 | 376 |
| [Duel loop](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/build.json) | 18.52 | 23.42 | 20.45 | 1,366.3 | 447 |
| [World boss rounds](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/build.json) | 18.59 | 23.55 | 20.03 | 1,348.9 | 1,212 |
| [Group raid rounds](https://github.com/Clar17y/PocketRealm-Rattle/blob/9d569ca37faa8290a791f9e14ecab07d4ca63bc7/raidround/results/build.json) | 17.47 | 20.67 | 16.39 | 1,356.3 | 892 |

## Study links

Each link opens a specific historical revision. The first data link selects the main comparison, except for transport, whose calls are measured separately. Additional series support replication, algorithm comparisons and sensitivity tests.

| PR | Study | Scope | Evidence | Main data | Additional data |
|---|---|---|---|---|---|
| [#48](https://github.com/Clar17y/PocketRealm-Rattle/pull/48) | Group raid rounds | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/9d569ca37faa8290a791f9e14ecab07d4ca63bc7/raidround/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/9d569ca37faa8290a791f9e14ecab07d4ca63bc7/raidround/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/9d569ca37faa8290a791f9e14ecab07d4ca63bc7/raidround/results/timing.json) | — |
| [#47](https://github.com/Clar17y/PocketRealm-Rattle/pull/47) | World boss rounds | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/REPORT.md) | [numeric](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/numeric.json) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/0fa587bd62ec84e0649c8046b8105ca5ddee0f6d/bossround/results/timing.json) |
| [#46](https://github.com/Clar17y/PocketRealm-Rattle/pull/46) | Duel loop | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/REPORT.md) | [numeric](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/numeric.json) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/92addb24d4d483182bb145566b38493261c96614/battle/results/timing.json) |
| [#45](https://github.com/Clar17y/PocketRealm-Rattle/pull/45) | Monster rotations | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/6ec2e2470ca8462c488d1ca8732201b5c2a89a70/rotation/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/6ec2e2470ca8462c488d1ca8732201b5c2a89a70/rotation/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/6ec2e2470ca8462c488d1ca8732201b5c2a89a70/rotation/results/timing.json) | [lengths](https://github.com/Clar17y/PocketRealm-Rattle/blob/6ec2e2470ca8462c488d1ca8732201b5c2a89a70/rotation/results/lengths.json) |
| [#44](https://github.com/Clar17y/PocketRealm-Rattle/pull/44) | Ordered spell lists | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/2672e812c747d513b68812fa83c29271d614df63/spellbook/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/2672e812c747d513b68812fa83c29271d614df63/spellbook/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/2672e812c747d513b68812fa83c29271d614df63/spellbook/results/timing.json) | — |
| [#42](https://github.com/Clar17y/PocketRealm-Rattle/pull/42) | Expedition rooms | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/REPORT.md) | [numeric](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/numeric.json) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/55136f72125d95e826c55b64fa9156f6edab2cd8/rooms/results/timing.json) |
| [#41](https://github.com/Clar17y/PocketRealm-Rattle/pull/41) | Wheel validation | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/45da9c32bd3ff19221f3066a1830176b2aa2162c/bets/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/45da9c32bd3ff19221f3066a1830176b2aa2162c/bets/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/45da9c32bd3ff19221f3066a1830176b2aa2162c/bets/results/timing.json) | — |
| [#40](https://github.com/Clar17y/PocketRealm-Rattle/pull/40) | Rolling XP | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/af0a3fdd03607153bf14a12492e7c9d78adcc5d3/windows/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/af0a3fdd03607153bf14a12492e7c9d78adcc5d3/windows/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/af0a3fdd03607153bf14a12492e7c9d78adcc5d3/windows/results/timing.json) | — |
| [#39](https://github.com/Clar17y/PocketRealm-Rattle/pull/39) | Travel spawns | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/results/timing.json) | [contrast](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/results/contrast.json), [repeat](https://github.com/Clar17y/PocketRealm-Rattle/blob/f9a42df1e3ec0d5e981ef0deac537fb704fd5482/roster/results/repeat.json) |
| [#38](https://github.com/Clar17y/PocketRealm-Rattle/pull/38) | Encounter roles | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/REPORT.md) | [expanded](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/expanded.json) | [numeric](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/numeric.json), [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/0f39cbe73abbd1aa9f7b453a7f8486af74a54180/assignment/results/timing.json) |
| [#37](https://github.com/Clar17y/PocketRealm-Rattle/pull/37) | Ordered healing | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/REPORT.md) | [numeric](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/numeric.json) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/53de7d8971d268fef5994ce60e1cd89bde77a6a1/healing/results/timing.json) |
| [#36](https://github.com/Clar17y/PocketRealm-Rattle/pull/36) | Party actions | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/ed6f199218bf49cf05181e40c238929f51c0d9f1/participants/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/ed6f199218bf49cf05181e40c238929f51c0d9f1/participants/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/ed6f199218bf49cf05181e40c238929f51c0d9f1/participants/results/timing.json) | [contrast](https://github.com/Clar17y/PocketRealm-Rattle/blob/ed6f199218bf49cf05181e40c238929f51c0d9f1/participants/results/contrast.json) |
| [#35](https://github.com/Clar17y/PocketRealm-Rattle/pull/35) | Exploration sequences | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/results/timing.json) | [cost](https://github.com/Clar17y/PocketRealm-Rattle/blob/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad/traversal/results/cost.json) |
| [#34](https://github.com/Clar17y/PocketRealm-Rattle/pull/34) | Crafting and stored bonuses | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/results/timing.json) | [contrast](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/results/contrast.json), [contrast-first](https://github.com/Clar17y/PocketRealm-Rattle/blob/9341cd4215dc284965ad4e14a41dd783ff73a65e/craft/results/contrast-first.json) |
| [#33](https://github.com/Clar17y/PocketRealm-Rattle/pull/33) | Duel transport | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/b23f45e0b12d72db3b7dd8e267d0b735285a0f85/bridge/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/b23f45e0b12d72db3b7dd8e267d0b735285a0f85/bridge/results/REPORT.md) | — | [build](https://github.com/Clar17y/PocketRealm-Rattle/blob/b23f45e0b12d72db3b7dd8e267d0b735285a0f85/bridge/results/build.json), [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/b23f45e0b12d72db3b7dd8e267d0b735285a0f85/bridge/results/timing.json), [repeat](https://github.com/Clar17y/PocketRealm-Rattle/blob/b23f45e0b12d72db3b7dd8e267d0b735285a0f85/bridge/results/repeat.json) |
| [#32](https://github.com/Clar17y/PocketRealm-Rattle/pull/32) | Hit decisions and previews | [Scope](https://github.com/Clar17y/PocketRealm-Rattle/blob/febc2e859a9d7ff3fa621581d0ca622a324a8958/curves/README.md) | [Report](https://github.com/Clar17y/PocketRealm-Rattle/blob/febc2e859a9d7ff3fa621581d0ca622a324a8958/curves/results/REPORT.md) | [timing](https://github.com/Clar17y/PocketRealm-Rattle/blob/febc2e859a9d7ff3fa621581d0ca622a324a8958/curves/results/timing.json) | [repeat](https://github.com/Clar17y/PocketRealm-Rattle/blob/febc2e859a9d7ff3fa621581d0ca622a324a8958/curves/results/repeat.json) |
