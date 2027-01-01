# How fast are today's servers?

PocketRealm's own server has changed since we [measured it first](../reference/measurements/README.md).
It now [speaks to its database without Prisma's engine](https://github.com/Clar17y/PocketRealm/pull/387) and
[runs many explorations at once](https://github.com/Clar17y/PocketRealm/pull/393). So that comparison says little about
today. On 1 January 2027 we measured the newest versions with the same laboratory on the same computer.

| Name on this page | Program |
| --- | --- |
| PocketRealm | The TypeScript server at [`ea843a74`](https://github.com/Clar17y/PocketRealm/commit/ea843a74794829a9a2fb65efd00d895ce25c5300), which is online since that day. We measured it shortly before the merge, as a commit `760b0c8f` of our own that is not public. Before we published this we compared the two: both have the Git tree `7f9d2690ecd960f08ff993e311f3ab0a8810cc9f`, so all their files are the same |
| PocketRealm before | The same server at [`bd047778`](https://github.com/Clar17y/PocketRealm/commit/bd04777838e85ff7c49ba561c8c9a0d5d66e0bf8), without the last two changes: [explorations that are worked out in memory](https://github.com/Clar17y/PocketRealm/pull/398) and [one action at a time for each player](https://github.com/Clar17y/PocketRealm/pull/399) |
| Rattle | `standstill`, the laboratory's version of the Rattle server, from [pull request 102](https://github.com/Clar17y/PocketRealm-Rattle/pull/102). That server was online on the same day. All runs used the program that the [complete check](https://github.com/Clar17y/PocketRealm-Rattle/blob/f3fdef57b2cd807f0ca058267e6ec182b2dea493/online/server/results/prove.json) had proved. Its SHA-256 is `954684385265aa9144094812127bcc0dbb44591958bfb4eafaa582ccb6769d58` |

[tables.py](tables.py) computes the tables below from the [published runs](#files).

## How many people a server can bear

Everybody clicks every five seconds on average, [like in the first measurement](../reference/measurements/README.md#what-the-people-do).
The table shows the largest crowd for which a server answered at least 99.9% of the requests, and 95% of them in less
than 500 ms, in both of two runs. "Or more" means that nobody tried a larger one.

<!-- table limits -->
| The server gets | PocketRealm before | PocketRealm | Rattle |
| --- | ---: | ---: | ---: |
| 0.5 processors and 512 MiB | 600 | 650 | 1,200 |
| 1 processor and 2,048 MiB | 1,600 | 1,600 | 2,400 |
| the whole machine | 3,000 or more | 3,000 | 4,000 or more |
<!-- end -->

In the [first measurement](../reference/measurements/README.md#how-many-people-a-server-can-bear) the original bore 100,
400 and 1,500 people.

### One step too many

The next larger crowd was too much. A dash means that fewer than 95% of the requests were answered.

<!-- table above -->
| The server gets | Server | People | Answered | 95% of the answers |
| --- | --- | ---: | ---: | ---: |
| 0.5 processors and 512 MiB | PocketRealm before | 650 | 42.1% and 43.5% | – |
| 0.5 processors and 512 MiB | PocketRealm | 700 | 51.3% and 48.7% | – |
| 0.5 processors and 512 MiB | Rattle | 1,400 | 100.0% | 764 and 525 ms |
| 1 processor and 2,048 MiB | PocketRealm before | 2,000 | 43.9% and 42.8% | – |
| 1 processor and 2,048 MiB | PocketRealm | 2,000 | 52.0% and 54.3% | – |
| 1 processor and 2,048 MiB | Rattle | 2,800 | 98.9% and 99.8% | 2,910 and 2,578 ms |
| the whole machine | PocketRealm | 4,000 | 45.6% and 46.9% | – |
<!-- end -->

PocketRealm's server answered only about half of the requests of such a crowd. The others got no answer within ten seconds
or an error 500, or they were never sent because the person was still waiting. The Rattle server answered nearly all of
them, but late. It refused most of the others with 503, and a few were never sent.

### What the same crowd costs

Here are the largest crowds that all three bore. Two values belong to the first and the second run, one value to both.
CPU and memory include the server's Redis, and 100% is one processor.

<!-- table costs -->
| People | Server | Half of the answers | 95% of the answers | CPU | CPU of PostgreSQL | Memory |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 600 | PocketRealm before | 16.6 and 33.6 ms | 199 and 356 ms | 48% and 49% | 31% and 33% | 176 and 180 MiB |
| 600 | PocketRealm | 6.1 and 5.5 ms | 105 and 90 ms | 43% | 23% | 171 and 178 MiB |
| 600 | Rattle | 3.3 ms | 17 ms | 18% | 37% | 15 MiB |
| 1,600 | PocketRealm before | 23.8 and 27.4 ms | 323 and 380 ms | 102% | 97% and 96% | 370 and 371 MiB |
| 1,600 | PocketRealm | 4.9 and 5.0 ms | 52 and 51 ms | 92% and 93% | 68% | 361 and 365 MiB |
| 1,600 | Rattle | 3.0 ms | 17 ms | 49% | 87% | 20 MiB |
| 3,000 | PocketRealm before | 11.9 and 10.2 ms | 132 and 98 ms | 216% and 209% | 250% and 233% | 1,293 and 1,215 MiB |
| 3,000 | PocketRealm | 8.3 and 8.1 ms | 74 and 72 ms | 170% and 171% | 159% | 1,163 and 1,123 MiB |
| 3,000 | Rattle | 3.1 and 3.2 ms | 18 ms | 100% and 101% | 179% and 182% | 27 and 25 MiB |
<!-- end -->

The Rattle server needed the least in every crowd. But its PostgreSQL worked more than the one of PocketRealm's newest server.

### As it is online

Online the Rattle server shares its players and a Redis with the other websites. In the tables above it was alone and
used no Redis. So we measured it once more with `SHARED_WORLD=1` on half a processor.

<!-- table shared -->
| People | Server | Half of the answers | 95% of the answers | CPU | CPU of PostgreSQL | Memory |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1,200 | Rattle alone | 3.7 and 3.6 ms | 19 ms | 37% | 84% and 83% | 21 MiB |
| 1,200 | Rattle in a shared world | 3.8 and 3.7 ms | 24 and 22 ms | 39% | 85% and 84% | 24 and 22 MiB |
<!-- end -->

It bore the same crowd as alone. 1,400 people were too many again: 95% of the answers took up to 1,106 and 1,159 ms, where
it had been 764 and 525 ms alone.

## How much work a server gets done

Here nobody pauses. Everybody sends the next request as soon as the answer is there,
[like in the first measurement](../reference/measurements/README.md#how-much-work-a-server-gets-done). Each server had the whole machine.

With the data on disk:

<!-- table work disk -->
| Players | Server | Good answers per second | Failed | Half of the answers | 95% of the answers |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | PocketRealm before | 157 | 0 | 2.7 ms | 24 ms |
| 1 | PocketRealm | 191 | 0 | 2.5 ms | 24 ms |
| 1 | Rattle | 226 | 0 | 1.7 ms | 15 ms |
| 10 | PocketRealm before | 568 | 0 | 8.2 ms | 66 ms |
| 10 | PocketRealm | 642 | 0 | 8.9 ms | 78 ms |
| 10 | Rattle | 1,236 | 0 | 4.3 ms | 24 ms |
| 100 | PocketRealm before | 732 | 0 | 62.5 ms | 599 ms |
| 100 | PocketRealm | 744 | 0 | 51.1 ms | 693 ms |
| 100 | Rattle | 1,336 | 0 | 47.3 ms | 230 ms |
| 1,000 | PocketRealm before | 818 | 334 | 149.0 ms | 6,476 ms |
| 1,000 | PocketRealm | 841 | 0 | 43.3 ms | 6,758 ms |
| 1,000 | Rattle | 1,142 | 0 | 567.1 ms | 2,558 ms |
<!-- end -->

With the data in memory:

<!-- table work memory -->
| Players | Server | Good answers per second | Failed | Half of the answers | 95% of the answers |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | PocketRealm before | 184 | 0 | 2.5 ms | 20 ms |
| 1 | PocketRealm | 209 | 0 | 2.5 ms | 20 ms |
| 1 | Rattle | 241 | 0 | 1.8 ms | 15 ms |
| 10 | PocketRealm before | 626 | 0 | 8.3 ms | 67 ms |
| 10 | PocketRealm | 636 | 0 | 9.4 ms | 75 ms |
| 10 | Rattle | 1,383 | 0 | 3.4 ms | 22 ms |
| 100 | PocketRealm before | 775 | 0 | 67.7 ms | 557 ms |
| 100 | PocketRealm | 835 | 0 | 44.6 ms | 608 ms |
| 100 | Rattle | 1,368 | 0 | 51.2 ms | 222 ms |
| 1,000 | PocketRealm before | 844 | 147 | 168.2 ms | 6,629 ms |
| 1,000 | PocketRealm | 857 | 0 | 49.1 ms | 6,587 ms |
| 1,000 | Rattle | 1,166 | 0 | 541.1 ms | 2,500 ms |
<!-- end -->

The Rattle server got the most done with every number of players. Failed are the requests without a 200. Only PocketRealm's
earlier version had any.

### Where PocketRealm's server is quicker

* **Explorations.** PocketRealm's server loads one once, works it out in memory and saves it once. This Rattle server
  sends [90 commands](https://github.com/Clar17y/PocketRealm-Rattle/blob/d85e9e5014a3d02cba13b70ca720daf719ffb547/realm/online/trial/STATEMENTS.md)
  to the database for the exploration that we counted, one after the other. The version after it does the same as
  PocketRealm's. It sends [71](../../realm/online/trial/STATEMENTS.md) and waits four times. We have not measured it here yet.
  With 100 players and the data on disk, 95% of the explorations took up to 119 ms on PocketRealm's server and
  231 ms on the Rattle server. Before, PocketRealm's server needed 462 ms. The farther the database is away, the more this counts.
  When people pause, it depends on how full the server is. For 1,200 people on one processor, 95% of the explorations took
  up to 18 ms on PocketRealm's server and 26 ms on the Rattle server. 600 people on half a processor are close to the limit of
  PocketRealm's server. Half of their explorations took up to 12 ms there and 14 ms on the Rattle server, but 95% of them
  up to 124 ms there and 25 ms on the Rattle server.
* **Short requests in a large crowd that never pauses.** With 1,000 players half of the answers came much sooner from
  PocketRealm's server. Its longest ones took much longer. The
  [first measurement](../reference/measurements/README.md#where-the-rattle-server-is-slower) says what we think about the reason.

## What differs from the first measurement

* **The programs.** The first measurement compared the original of `49b2bb4e` with the first release of the Rattle server.
* **One more table.** Both servers read the [shared numbers](../../realm/online/NUMBERS.md) now. [lab.py](lab.py) adds their
  table to the laboratory's database, where it stays empty. So both count with the original's numbers.
* **PocketRealm's packages.** We did not download the newer packages of its lock file. The server was compiled and ran with
  those of the first measurement, for example Express 4.22.1 instead of 4.22.3. Only `pg` 8.23.1, its client for PostgreSQL,
  was added, in the version of the lock file. Zod's version 4 came from the folder `v4` of the older package 3.25.76.
  Nobody has measured whether the newer packages are quicker or slower.
* **The crowds.** We chose other steps, close to the limits of the newer versions.

Everything else is the same: the computer, the system under both servers, PostgreSQL, Redis, the data, the plan of the
simulated people and their random numbers.

## What it does not tell

* The database ran on the same computer and was never short of processors. Over a network each database command takes
  longer, and a small database can be the limit long before the server is. The [hosting guide](../../realm/online/HOSTING.md#database-distance)
  says how many commands some actions of the Rattle server need.
* Each server was alone. Nobody played on another website at the same time.
* PocketRealm before ran by itself, while the other two took turns. So a small difference between the two versions of
  PocketRealm's server says little.
* [What differed in the first measurement](../reference/measurements/README.md#what-still-differs) still does. Above all
  `standstill` runs no periodic jobs, while PocketRealm's server runs its own.
* A rented processor can be slower than ours.

## Repeat it

Build the [images](../reference/README.md) first. An image of a later version needs the code of its commit in place of
the original's. Then, from the repository root and while the machine does nothing else:

```sh
python -B -m online.speed.lab --game /path/to/PocketRealm --original-image pocketrealm-hosted:COMMIT \
  --original-env RESEND_API_KEY=re_local_fixture --server ./standstill --server-env CONNECTIONS=16384 \
  --storage disk --cpus 0.5 --memory 512 --output half-1 bench --people 400,600,800,1000,1200,1400
python -B -m online.reference.timings half-1
```

`re_local_fixture` is no real key. PocketRealm's server wants one at its start, and the laboratory has no way to the internet.
The second run gets `--reverse` at the end, so that the other server goes first in each step. Without `--server`
PocketRealm's server runs alone. `COMMIT` is a commit of its repository, and its image can have any name.

| Folders | Servers | Machine | Steps |
| --- | --- | --- | --- |
| `half-now` | PocketRealm, Rattle | `--cpus 0.5 --memory 512` | 400, 600, 800, 1,000, 1,200, 1,400 |
| `half-shared` | PocketRealm, and Rattle with two more options: `--server-env SHARED_WORLD=1 --server-env ALLOW_INSECURE_REDIS=1` | the same | 400, 600, 1,000, 1,200, 1,400 |
| `half-before` | PocketRealm before | the same | 200, 400, 600, 800, 1,000 |
| `edge-now`, `edge-before` | PocketRealm, and PocketRealm before | the same | 650, 700, 750 |
| `one-now` | PocketRealm, Rattle | `--cpus 1 --memory 2048` | 1,200, 1,600, 2,000, 2,400, 2,800 |
| `one-before` | PocketRealm before | the same | 1,200, 1,600, 2,000, 2,400 |
| `whole-now` | PocketRealm, Rattle | the whole machine | 2,000, 3,000, 4,000 |
| `whole-before` | PocketRealm before | the same | 2,000, 3,000 |
| `work-now`, `work-before` | PocketRealm and Rattle, and PocketRealm before | the same | `bench 1 10 100 1000`, with `--storage disk` and with `--storage memory` |

## Files

[runs](runs) holds a folder for each run, in [the format of the first measurement](../reference/measurements/README.md#files).
`original` is always PocketRealm's server there, and `candidate` the Rattle server.

```sh
python -B -m online.reference.timings online/speed/runs/half-now-1 online/speed/runs/half-now-2
python -B -m online.speed.tables --check
python -B -m online.speed.tables --write
python -B -m unittest online.speed.test_tables
```

The first command prints all steps of some runs, with everything that the client wrote down. The second one compares the
tables of this page with the samples of the clients, and the third one writes them again. The last one tests the text too.
