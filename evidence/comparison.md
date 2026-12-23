# Matched numerical measurements

Each of the 28 workloads appears once. Paired cells show **original / shuffled** order. Times are medians per batch. Rows have different units across studies. A ratio above one means Rattle used less time or memory. A value of 0.70 means the other worker used 70% of Rattle’s time or memory. Counts use unrounded measurements.

## Warm computation

* Rattle finished faster than numeric Node in **56 of 56** workload and order combinations. Ratios ranged from 1.016 to 3.793.
* Against Rust, **Rattle was faster in 17** and **Rust in 39**. The larger median was within 5% of the smaller one in 12 cases.
* In 14 cases Rattle was faster in every process group. Rust was faster in every group in 36. The other 6 cases included a tie or a change of leader across groups.
* The primary series had different native leaders across input orders in 5 studies. These were Turn regeneration, Inventory, Encounter chests, Hit decisions and Group healing.
* We have a second series for 6 studies. The native leader changed between series in 2 of 12 comparisons, covering Spell templates (ordered) and Group healing (shuffled).

| Study | Rows | Rattle ms | Numeric Node / Rattle | Rust / Rattle |
|---|---:|---:|---:|---:|
| [Turn regeneration](../regen/results/REPORT.md) | 1,000,000 | 3.176 / 9.040 | 2.552 / 2.451 | 0.975 / 1.129 |
| [Recorded raid](../raid/results/REPORT.md) | 100,000 | 1.759 / 1.835 | 2.185 / 2.227 | 0.854 / 0.868 |
| [Inventory](../inventory/results/REPORT.md) | 356,294 | 2.466 / 5.488 | 3.793 / 2.297 | 1.207 / 0.873 |
| [Sale quotes](../sales/results/REPORT.md) | 181,926 | 1.105 / 2.004 | 2.989 / 2.027 | 0.886 / 0.665 |
| [Turn bank](../bank/results/REPORT.md) | 313,584 | 2.615 / 4.929 | 3.552 / 2.723 | 0.972 / 0.718 |
| [Resource recovery](../resources/results/REPORT.md) | 362,994 | 1.395 / 3.405 | 1.629 / 1.516 | 0.933 / 0.876 |
| [Skill XP](../progression/results/REPORT.md) | 200,000 | 16.625 / 20.254 | 1.324 / 1.292 | 0.559 / 0.509 |
| [Crafting rolls](../rolls/results/REPORT.md) | 240,000 | 4.545 / 7.283 | 1.432 / 1.322 | 0.367 / 0.344 |
| [Drop and forge](../rarity/results/REPORT.md) | 200,000 | 4.247 / 4.717 | 1.453 / 1.414 | 0.796 / 0.807 |
| [Equipment bonuses](../bonuses/results/REPORT.md) | 100,000 | 6.283 / 7.150 | 1.471 / 1.430 | 0.463 / 0.475 |
| [After combat](../escape/results/REPORT.md) | 200,000 | 2.082 / 3.836 | 1.432 / 1.339 | 0.812 / 0.852 |
| [World events](../events/results/REPORT.md) | 160,000 | 1.361 / 1.736 | 2.044 / 2.203 | 1.636 / 1.857 |
| [Encounter chests](../chests/results/REPORT.md) | 120,000 | 1.471 / 1.786 | 2.091 / 2.073 | 0.910 / 1.026 |
| [Encounter roles](../roles/results/REPORT.md) | 50,000 | 0.878 / 0.884 | 1.320 / 1.325 | 0.627 / 0.620 |
| [Threat and taunts](../threat/results/REPORT.md) | 100,000 | 4.253 / 4.645 | 1.725 / 1.901 | 1.035 / 1.150 |
| [Combat actions](../actions/results/REPORT.md) | 160,000 | 2.122 / 2.200 | 2.019 / 1.977 | 1.044 / 1.036 |
| [Damage rolls](../damage/results/REPORT.md) | 200,000 | 2.321 / 2.550 | 1.756 / 1.814 | 0.902 / 0.885 |
| [Hit decisions](../accuracy/results/REPORT.md) | 200,000 | 3.114 / 5.201 | 2.283 / 1.684 | 1.101 / 0.650 |
| [Exploration tapes](../exploration/results/REPORT.md) | 4,096 | 0.812 / 0.844 | 1.444 / 1.521 | 0.800 / 0.803 |
| [Spawn selection](../spawns/results/REPORT.md) | 100,000 | 3.365 / 3.355 | 1.668 / 1.704 | 0.708 / 0.705 |
| [Monster prefixes](../prefixes/results/REPORT.md) | 100,000 | 2.417 / 2.444 | 1.254 / 1.263 | 0.583 / 0.579 |
| [Spell templates](../templates/results/REPORT.md) | 60,000 | 0.497 / 0.586 | 2.726 / 2.664 | 1.015 / 1.035 |
| [Group healing](../support/results/REPORT.md) | 30,000 | 2.011 / 2.118 | 2.363 / 2.294 | 1.003 / 0.989 |
| [Wheel settlement](../roulette/results/REPORT.md) | 120,000 | 1.655 / 1.825 | 1.556 / 1.720 | 0.836 / 0.929 |
| [Signed time](../accrual/results/REPORT.md) | 200,000 | 1.095 / 1.117 | 2.391 / 3.244 | 1.099 / 1.196 |
| [Expedition layouts](../expedition/results/REPORT.md) | 24,000 | 2.556 / 2.719 | 1.016 / 1.095 | 0.752 / 0.871 |
| [World boss rounds](../boss/results/REPORT.md) | 24,000 | 4.076 / 4.361 | 3.084 / 2.948 | 1.028 / 1.020 |
| [Complete duels](../duel/results/REPORT.md) | 2,048 | 3.244 / 3.357 | 2.067 / 1.873 | 0.704 / 0.702 |

## Fresh process through output

Rattle had lower total time than Rust in **42 of 56** cases and lower median worker peak memory in **50 of 56**. Both native programs were already compiled. Starting the worker, parsing, buffer setup, first calculation, formatting, output and shutdown all contribute. Worker peak is Linux VmHWM. These measurements cannot predict API response times.

| Study | Rattle ms | Rust / Rattle time | Rattle MiB | Rust / Rattle peak |
|---|---:|---:|---:|---:|
| [Turn regeneration](../regen/results/REPORT.md) | 201.89 / 226.95 | 0.925 / 0.951 | 53.70 / 53.70 | 1.374 / 1.374 |
| [Recorded raid](../raid/results/REPORT.md) | 56.30 / 56.16 | 1.080 / 1.106 | 12.15 / 12.15 | 1.175 / 1.172 |
| [Inventory](../inventory/results/REPORT.md) | 129.88 / 135.29 | 1.471 / 1.431 | 49.91 / 46.08 | 1.015 / 1.100 |
| [Sale quotes](../sales/results/REPORT.md) | 61.80 / 64.01 | 0.979 / 0.991 | 17.44 / 17.44 | 1.171 / 1.171 |
| [Turn bank](../bank/results/REPORT.md) | 130.75 / 135.21 | 0.925 / 0.927 | 48.64 / 48.64 | 1.264 / 1.265 |
| [Resource recovery](../resources/results/REPORT.md) | 73.37 / 77.35 | 0.934 / 0.929 | 15.89 / 15.89 | 1.103 / 1.101 |
| [Skill XP](../progression/results/REPORT.md) | 116.30 / 123.72 | 1.191 / 1.196 | 29.32 / 29.32 | 1.059 / 1.059 |
| [Crafting rolls](../rolls/results/REPORT.md) | 115.30 / 118.06 | 1.054 / 1.073 | 25.95 / 25.95 | 1.068 / 1.068 |
| [Drop and forge](../rarity/results/REPORT.md) | 82.16 / 84.34 | 1.180 / 1.153 | 20.16 / 20.16 | 1.087 / 1.087 |
| [Equipment bonuses](../bonuses/results/REPORT.md) | 101.12 / 104.09 | 1.469 / 1.449 | 28.65 / 28.65 | 1.149 / 1.149 |
| [After combat](../escape/results/REPORT.md) | 54.79 / 60.58 | 1.083 / 1.069 | 10.99 / 10.99 | 1.285 / 1.287 |
| [World events](../events/results/REPORT.md) | 50.14 / 53.58 | 1.239 / 1.242 | 11.32 / 11.32 | 1.271 / 1.275 |
| [Encounter chests](../chests/results/REPORT.md) | 66.22 / 66.70 | 1.274 / 1.258 | 15.92 / 15.91 | 1.282 / 1.281 |
| [Encounter roles](../roles/results/REPORT.md) | 12.78 / 12.99 | 1.145 / 1.165 | 2.60 / 2.59 | 2.030 / 2.047 |
| [Threat and taunts](../threat/results/REPORT.md) | 63.77 / 66.75 | 1.053 / 1.020 | 27.67 / 27.73 | 0.723 / 0.721 |
| [Combat actions](../actions/results/REPORT.md) | 51.51 / 53.01 | 0.941 / 0.959 | 13.14 / 13.14 | 1.361 / 1.364 |
| [Damage rolls](../damage/results/REPORT.md) | 108.20 / 109.91 | 1.414 / 1.415 | 26.32 / 26.33 | 1.826 / 1.824 |
| [Hit decisions](../accuracy/results/REPORT.md) | 59.66 / 59.92 | 1.134 / 1.123 | 12.55 / 12.55 | 1.714 / 1.713 |
| [Exploration tapes](../exploration/results/REPORT.md) | 44.39 / 44.83 | 1.368 / 1.382 | 15.36 / 15.35 | 2.402 / 2.407 |
| [Spawn selection](../spawns/results/REPORT.md) | 41.47 / 41.83 | 1.056 / 1.036 | 10.44 / 10.43 | 2.566 / 2.565 |
| [Monster prefixes](../prefixes/results/REPORT.md) | 54.56 / 54.82 | 1.310 / 1.302 | 11.02 / 11.02 | 1.311 / 1.310 |
| [Spell templates](../templates/results/REPORT.md) | 24.13 / 25.02 | 1.291 / 1.266 | 5.82 / 5.82 | 1.301 / 1.301 |
| [Group healing](../support/results/REPORT.md) | 37.44 / 37.69 | 1.175 / 1.163 | 12.43 / 12.43 | 0.947 / 0.948 |
| [Wheel settlement](../roulette/results/REPORT.md) | 28.09 / 28.67 | 0.985 / 0.972 | 6.26 / 6.26 | 1.526 / 1.527 |
| [Signed time](../accrual/results/REPORT.md) | 42.14 / 42.69 | 0.988 / 0.980 | 9.46 / 9.46 | 1.520 / 1.520 |
| [Expedition layouts](../expedition/results/REPORT.md) | 47.13 / 48.11 | 1.554 / 1.531 | 14.88 / 14.88 | 1.667 / 1.664 |
| [World boss rounds](../boss/results/REPORT.md) | 57.72 / 58.97 | 1.489 / 1.478 | 15.91 / 15.92 | 1.108 / 1.108 |
| [Complete duels](../duel/results/REPORT.md) | 40.38 / 39.68 | 1.294 / 1.298 | 24.02 / 24.19 | 0.677 / 0.672 |

## Recorded engineering time

Across the 11 main studies that record all three commands in the same format, the median library command took 20.86 seconds, tests 19.86 seconds and optimized link 17.90 seconds. These are separate command durations with cached dependencies. They exclude earlier attempts and setup.

Across 25 main studies recording the initial worker duration, the median was 429.7 seconds, from 274.5 to 1079.8. It includes waiting and tool calls. Other generation tasks, setup, design, repairs, reviews and reporting have separate or missing timings. No cost per feature or labor saving follows from these records.

See the [study design and interpretation](README.md) and [pinned series](series.json).
