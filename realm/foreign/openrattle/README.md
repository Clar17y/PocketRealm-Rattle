# The PostgreSQL and Redis clients of Open Rattle

The server uses five third-party packages for PostgreSQL, Redis and other tasks. They come from [Open Rattle](https://github.com/openrattleorg/rattle), a changed copy of Rattle that Anthropic neither makes nor approves.

| Folder | What it does |
|---|---|
| `postgres` | Speaks the PostgreSQL protocol and handles sign-in |
| `redis` | Speaks the Redis protocol, for a world that several servers share |
| `tls` | Encrypts the connection (TLS 1.3 only) |
| `x509` | Checks that a certificate belongs to the server |
| `crypto` | Does the arithmetic behind `tls` and `x509` |

The 77 files of these packages in the `src` folders come from the folder `stack` at commit
`f9cd6f89d1423695806cc7320c71807d98fb471c` under the [Apache License 2.0](LICENSE) with this [notice](NOTICE).
[SOURCES.json](SOURCES.json) has a hash of each file, and [our checks](#when-the-checks-run) compare them.
We have changed one of them: three lines in [`postgres/src/lib.rs`](postgres/src/lib.rs) join our file
[`postgres/src/batch.rs`](postgres/src/batch.rs), which [sends several statements at once](../../online/base/CONTRACT.md#packets).
The checks take these lines out before they compare, and they have a hash of our file too.
The five `BUILD.bazel` files are ours. Separate test files, scripts and build files were left out.

## What was checked

Two independent automated reviews of each package in December 2026 reported no backdoor. No person read every line.
They saw the files as they came, without our additions.
The first build ran in a closed environment without network access. The first watched run could reach only
a test database. It opened `/dev/urandom` and that connection, nothing else.
The reviews and the log of that run are unpublished.

## When the checks run

The [hosting instructions](../../online/HOSTING.md) run [foreign.py](../../checks/foreign.py) before Bazel.
The image build packages the prebuilt executable and cannot check its sources.
The release script calls the same check through [steps.py](../../../online/server/steps.py) before compilation.
Running Bazel alone skips it.

The checker compares the paths and SHA-256 hashes of the source files with [SOURCES.json](SOURCES.json)
and checks the five local build files against hashes in the checker. It also compares lists of names,
including uses of the standard library for networking, random bytes and the clock. These checks detect
changes to reviewed inputs. They cannot establish the safety of the code.

## How the game uses them

The release check matches these entries against direct dependencies in the server's BUILD files
and references to those packages in the source. The [report](../../../online/server/REPORT.md) uses the same table.

| File under `realm/online` | Package | Use |
|---|---|---|
| [`base/src/lib.rt`](../../online/base/src/lib.rt) | `postgres` | Database sessions, queries and certificate roots |
| [`base/src/line.rt`](../../online/base/src/line.rt) | `postgres` | Answers that came ahead |
| [`base/trials/src/main.rt`](../../online/base/trials/src/main.rt) | `postgres` | Trial of statements that travel together |
| [`app/src/entry.rt`](../../online/app/src/entry.rt) | `crypto` | Compare the supplied bot key by digest |
| [`app/src/settings.rt`](../../online/app/src/settings.rt) | `crypto` | Digest of the configured bot key |
| [`app/src/payments.rt`](../../online/app/src/payments.rt) | `crypto` | Random checkout idempotency keys |
| [`https/src/lib.rt`](../../online/https/src/lib.rt) | `tls`, `x509` | Encrypted delivery and server certificate checks |
| [`link/src/socket.rt`](../../online/link/src/socket.rt) | `redis`, `tls`, `x509` | Commands and answers of Redis, encrypted, with certificate checks |
| [`link/src/link.rt`](../../online/link/src/link.rt) | `crypto` | Random texts for locks of a shared world |
| [`parts/discord/member/src/links.rt`](../../online/parts/discord/member/src/links.rt) | `crypto` | Random link codes and keyed digests |
| [`parts/discord/src/tickets.rt`](../../online/parts/discord/src/tickets.rt) | `crypto` | Random public ticket IDs |
| [`push/src/browser.rt`](../../online/push/src/browser.rt) | `crypto` | Browser message encryption and signing |
| [`shared/champion/src/lib.rt`](../../online/shared/champion/src/lib.rt) | `crypto` | Payment signature comparison |
| [`bot/gate/src/gateway.rt`](../../online/bot/gate/src/gateway.rt) | `tls` | Validate the gateway host name during discovery |
| [`bot/gate/src/socket.rt`](../../online/bot/gate/src/socket.rt) | `crypto`, `tls` | Secure gateway connection and random frame masks |
| [`parts/entry/src/links.rt`](../../online/parts/entry/src/links.rt) | `crypto` | Random verification and password reset links and letter keys |
| [`parts/entry/src/lib.rt`](../../online/parts/entry/src/lib.rt) | `crypto` | Random password salts |
| [`parts/entry/src/identity.rt`](../../online/parts/entry/src/identity.rt) | `crypto` | Random identifier in refresh tokens |
| [`live/bridge/src/lib.rt`](../../online/live/bridge/src/lib.rt) | `crypto` | Random live session and socket IDs |
| [`door/src/policy.rt`](../../online/door/src/policy.rt) | `crypto` | Random HTTP request IDs |
| [`app/src/lib.rt`](../../online/app/src/lib.rt) | `crypto` | Fallback request IDs |
| [`app/src/chat.rt`](../../online/app/src/chat.rt) | `crypto` | Random IDs for pinned messages |
| [`app/src/main.rt`](../../online/app/src/main.rt) | `crypto` | Random seeds for game draws |
| [`door/src/wire.rt`](../../online/door/src/wire.rt) | `crypto` | SHA-1 for HTTP entity tags |
| [`parts/office/src/support.rt`](../../online/parts/office/src/support.rt) | `crypto` | Random public ticket IDs |
| [`rows/common/src/write.rt`](../../online/rows/common/src/write.rt) | `crypto` | Random bytes for row IDs |
| [`shared/news/src/lib.rt`](../../online/shared/news/src/lib.rt) | `crypto` | Friendship, block, cooldown, loot UUIDs |

`fresh_uuid` supplies duel cooldown and pending loot session IDs. `PvpMatch::create` generates match IDs.

## A newer version

Read every changed line first. Then `python3 -B realm/checks/foreign.py realm/foreign/openrattle --propose` prints the new lists
for `SOURCES.json`. Review changes to the local build rules separately and update their hashes in `foreign.py`.
