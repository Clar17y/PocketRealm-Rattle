# Host PocketRealm

Use **one API process per world**. It runs timers, queues, limits, presence and Socket.IO locally. A second
one may only overlap for the seconds of [an update](#update-move-or-return). No Redis is needed.
Only servers that [share the world through Redis](#several-servers-for-one-world) may run side by side.
Start with the game alone. Add [payments](#payments), [browser push](#browser-push), the
[Discord interface](#discord-interface) and the [Discord bot](#discord-bot) separately.
Verification and password resets need a mail service or a private handoff.

We followed the steps below with Docker and PostgreSQL 16 on a network without internet, with a stand-in for the mail
service. The comparisons for the optional services also use local stand-ins. No live payment, push or Discord
account was used. We skipped the manual build, `npm ci` and the server without Docker.

Since 31 December 2026 the server also runs on Render, in [one world](#several-servers-for-one-world) with the
original and with the server written in Blood. The database is at Neon, Redis at Upstash, the website on Vercel and the
mail service is Resend. **We tested it there with one character only,** on all three servers in turn. On 1 January 2027
we restored a nightly snapshot of Neon into a separate branch, and one new character played on it on all three servers,
run on a PC with a local Redis. Many players, a backup with `pg_dump` and `pg_restore`, a restore over the database in
use, a database role for the server alone, a letter to a real mailbox, payments, push and Discord are untried there.
The logs are unpublished. The advice below also draws on the providers' documentation and the original's deployment
guide. Check the current
[Render service settings](https://render.com/docs/web-services),
[Neon connection options](https://neon.com/docs/connect/connection-pooling) and
[Vercel monorepo settings](https://vercel.com/docs/monorepos) before deployment.

## Build on x86-64 Linux

You need Bazel 9.3.1, which Bazelisk fetches by itself, and Rattle `3237c149` bootstrapped in `deps/rattle`. The README has
[the list of tools and then steps 1 and 2](../../README.md#reproduce-from-source) for the compiler, which needs several hours
once and about 32 GiB of memory. Build on a machine without your keys and
passwords. From the repository root, check the [third-party code](../foreign/openrattle/README.md) before compiling.
Bazel alone skips that check. Stop on any failure.

```sh
python3 -B realm/checks/foreign.py realm/foreign/openrattle &&
  bazel build //realm/online/app:online &&
  install -m 0555 bazel-bin/realm/online/app/online realm/online/hosting/online
```

`install` also replaces the read-only copy of an earlier build, where `cp` would fail.

For Docker, put two more files beside the program: the CA bundle of the build machine, which Debian and Ubuntu have in
the package `ca-certificates`, and the licences and notices of everything that is compiled into the program. Docker needs
its usual builder, BuildKit.

```sh
install -m 0644 /etc/ssl/certs/ca-certificates.crt realm/online/hosting/ca-certificates.crt &&
  python3 -B realm/online/hosting/notices.py > realm/online/hosting/notices.txt &&
  docker build -t realm-online realm/online/hosting
```

The image starts empty and the build downloads nothing. It contains these three files. The notices are in `/NOTICES`:
the game's licence, Arm's and SecLists' terms, Open Rattle's licence and notice, those of Rattle and its library, and
a word about the CA bundle.
The context is only `realm/online/hosting`, and its `.dockerignore` lets nothing else in. The build of the image cannot
establish which sources produced the program, so use the fresh build above. Git ignores the three files. For each update
repeat all commands, because the CA bundle gets old too.

## Prepare PostgreSQL

Use PostgreSQL 16 with PL/pgSQL, TLS 1.3 and SCRAM-SHA-256 password login. Choose Neon's direct hostname
without `-pooler` for long-lived sessions. The server keeps one connection per worker and one for its health check.
Each password thread opens one more while it reads. That is up to 11 with the defaults.
Allow four more for checkout and eight for push, up to **23 per process** or 46 during an overlapping update.
Each server of a shared world needs its own.
Reserve separate capacity for backups and administration. Timers query even an idle world.
Transaction pooling is unsupported, even with `KEPT_STATEMENTS=0`.
That setting disables statement caching. Each connection sets timeouts and the UTC time zone once per session.

### Certificate of the database

With TLS the server always checks the database certificate and host name. A supported public chain needs no extra
setting if the server loads its root from the installed bundle. For your own database make a CA and sign a
separate certificate with it. The server rejects a certificate that is its own CA. It also rejects Ed25519 keys and certificates signed with RSA-PSS.
RSA with 2048 to 4096 bits and ECDSA with P-256 or P-384 work.

```sh
openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=Realm CA" -keyout ca.key -out ca.pem
openssl req -newkey rsa:3072 -nodes -subj "/CN=db.example.org" -keyout server.key -out server.csr
printf 'subjectAltName=DNS:db.example.org\nbasicConstraints=critical,CA:FALSE\n' > server.ext
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 825 -extfile server.ext -out server.crt
```

PostgreSQL gets `server.crt` as `ssl_cert_file` and `server.key` as `ssl_key_file`. Leave its `ssl_ca_file` empty.
With it PostgreSQL asks for a client certificate, and the game server can't connect. Copy `ca.pem` to
`/etc/realm-ca.pem` on each machine that needs it. Keep `ca.key` offline. For `psql` use
`sslmode=verify-full&sslrootcert=/etc/realm-ca.pem`.

### Roles and tables

Command arguments can expose passwords to other users. On a shared machine put the password in `~/.pgpass` and omit it
from the URLs for `psql`, `pg_dump`, `pg_restore` and `pgbench`. Keep it in the URLs for the server and Prisma.

Give the tables and the server different roles. Run this as the administrator of PostgreSQL. `openssl rand -hex 24`
makes a password that needs no URL-encoding. To create a database for `realm_owner`, a non-superuser needs `CREATEDB`
and permission to `SET ROLE realm_owner`. The first grant supplies that permission. The last grant lets `realm_owner`
back up the server's private tables too.

```sql
CREATE ROLE realm_owner LOGIN PASSWORD 'OWNER_PASS';
CREATE ROLE realm_game LOGIN PASSWORD 'GAME_PASS';
GRANT realm_owner TO CURRENT_USER;
CREATE DATABASE realm OWNER realm_owner;
GRANT realm_game TO realm_owner;
```

In the original PocketRealm checkout at `49b2bb4e` use Node 22.13 or later in the 22.x series, or Node 24.x.
Install dependencies and build `shared` before exporting the owner's database URL. Check the exit status of
`npm` because `.npmrc` sets `loglevel=silent`. Stop on any failure.

```sh
npm ci && npm run build -w packages/shared
```

Set both Prisma addresses to the direct URL of `realm_owner` in a subshell. Keep `sslaccept=strict`. In our test
Prisma accepted a certificate for another host with `sslmode=verify-full` alone. For a private CA append
`&sslcert=/etc/realm-ca.pem`. The migrations create the 87 game tables. **Only on a new database** uncomment
the last command to fill them once with zones, items and bots.

```sh
(
  export DATABASE_URL='postgresql://realm_owner:OWNER_PASS@db.example.org/realm?sslmode=require&sslaccept=strict'
  export DIRECT_DATABASE_URL="$DATABASE_URL"
  npm run db:generate || exit 1
  npm run db:migrate:deploy || exit 1
  # npm run db:seed
)
```

That commit lacks the [shared numbers](NUMBERS.md#the-table), the
[items of the raid shop](REPAIRS.md#the-raid-shop-sells-its-fifteen-items), the [raids for one player](COMPANIONS.md), the
[scenes on the road](ROADS.md#the-tables) and the two tables of the [announced attacks](ANNOUNCED.md#the-two-tables-are-the-switch).
Its later version has migrations for all of them.
The newest ones also change gear, monsters and 17 of the numbers to a
[better balance](../../online/balance/README.md), and that page tells how to bring most of the original's values back.
If you use no later version, add the items, the numbers, the companions and the tables of the scenes and of the announced attacks
once with these five files. A world that is already open needs [another order](#from-a-version-without-the-shared-numbers).

```sh
psql -v ON_ERROR_STOP=1 -f realm/online/raid_shop.sql -f realm/online/numbers.sql -f realm/online/companions.sql \
  -f realm/online/road_scenes.sql -f realm/online/template_parts.sql \
  'postgresql://realm_owner:OWNER_PASS@db.example.org/realm?sslmode=verify-full&sslrootcert=system'
```

The [endless dungeon](parts/battle/CONTRACT.md#the-endless-dungeon) has three tables of its own, which PocketRealm's migration
`20270101190000_add_endless_dungeon` makes. Without that migration run [dungeon.sql](trial/dungeon.sql) once in the same way.
If they are missing, only the requests of the dungeon fail.

Its migration `20270102140000_measure_server_speed` makes two tables for a page that [compares the speed of all
servers](parts/office/CONTRACT.md#the-speed-of-all-servers). Without them this server doesn't save its numbers, and everything else works.

Then run this in the database `realm` as `realm_owner`, and once more after new migrations or after one of these files:

```sql
GRANT CREATE ON DATABASE realm TO realm_game;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO realm_game;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO realm_game;
CREATE INDEX IF NOT EXISTS rattle_encounter_sites_source_log_id ON encounter_sites(source_log_id);
CREATE INDEX IF NOT EXISTS rattle_player_equipment_item_id ON player_equipment(item_id);
```

These grants assume `CONNECT` on `realm` and `USAGE` on `public`. At startup the server installs missing
private tables in its own schema `rattle`.
Season merges need the two indexes. If one is missing, startup builds it. For that the server's role needs the rights
of the table's owner and `CREATE` on its schema. Without the owner's rights startup stops and names the missing indexes.
With them but without `CREATE` the error starts with `Cannot install missing private tables.`
On a large database have a role with both rights build both indexes in advance. Leave them in place when switching back.

### Database distance

Place the database in the **same region** as the server. Aim for a round trip of **2 ms or less**
on an open connection under load. Measure repeated small queries from the server host, and test full rounds
before opening the world. For a private CA use `sslrootcert=/etc/realm-ca.pem` below. The mean estimates the round trip.

```sh
echo 'SELECT 1;' | pgbench -n -T 10 -f - 'postgresql://realm_game:GAME_PASS@db.example.org/realm?sslmode=verify-full&sslrootcert=system'
```

A worker normally refuses a job eight seconds after admission if it is still waiting. The usual work deadline is
15 seconds from admission. The worker reserves 5.5 seconds for each database call,
including COMMIT, so the last call must start within about **9.5 seconds**. The calls run one after the other.
One call can carry [several statements](works/CONTRACT.md#packets-of-an-action), and the worker waits once for all of them.
Together they have the 5.5 seconds of one call, so on a slow database two changes of three seconds each can fail.
These [measurements](trial/STATEMENTS.md) include transaction control. The estimates count only
network time for the whole request at a steady 20 ms per wait.

| Request | Waits | Network time at 20 ms |
|---|---:|---:|
| Boss round, 40 fighters | 261 | 5.22 s |
| Boss round, 64 fighters | 405 | 8.10 s |
| Boss round, 40 fighters who all sign up again | 342 | 6.84 s |
| Boss round, 64 fighters who all sign up again | 534 | 10.68 s |
| Expedition, 64 members clearing room one | 1429 | 28.58 s |
| Season merge, one character | 43 | 0.86 s |
| Season merge, two characters | 64 | 1.28 s |
| Season merge, three characters | 85 | 1.70 s |

For that expedition, even **7 ms** per round trip exceeds the budget before COMMIT.
At 2 ms its network time is about 2.86 seconds, leaving time for queueing, locks, SQL and combat.
The largest boss round with automatic renewals exceeds the budget at 18 ms. On a local SQL refusal the worker
rolls back the batch and retries each renewal separately. A late refusal can add about 50% more statements.
A conflict or timeout affects the whole attempt.
Other fights can cost more. The measured merges added 21 statements per character with an existing
ranking board and no items to move. Each transfer commits separately. After six seconds the merge
stops starting new transfers. Even on HTTP 200 check `categoriesRemaining` and `errors`. Repeat for unfinished
batches. Investigate any failed transfers before retrying them.

### How big a machine

Our [measurements](../../online/reference/measurements/README.md) used `standstill` with a fixed clock, no periodic jobs
and `CONNECTIONS=16384`. Each simulated player had a live connection and clicked about every five seconds.
We chose that pause. We expect twice as many clicks per player to cut capacity roughly in half.
In both runs at least 95% of planned requests had to finish in under 500 ms from their scheduled time.
At least 99.9% had to return HTTP 200. PostgreSQL ran alongside the server without a limit of its own.
We tried no larger crowds then. A [later version](../../online/speed/README.md) bore the same crowds, and 1,400 and
2,800 people were too many. In a [shared world](SHARED.md) it bore 1,200 on half a processor too.
The labels 512 MB and 2 GB below stand for limits of 512 MiB and 2 GiB respectively.

| Server | People at the same time | Memory of the program | Processor time of PostgreSQL |
| --- | ---: | ---: | ---: |
| Half a processor, 512 MB | 1,200 | 18 MiB | 2.4 times the server's |
| One processor, 2 GB | 2,400 | 22 MiB | 1.9 times the server's |

The memory leaves out what the system needs and the files that it keeps. A rented processor can be slower than ours, so plan
with half of these numbers and watch the load. These runs give no memory figure for the optional services.
Their chapters give queue and buffer sizes. They exclude thread stacks, TLS, variable-length fields and database results.
To size an installation, measure the peak with the services off and again with them enabled under the same load.
Include a boss announcement with many subscribed players. Use `docker stats realm` for the container and
`ps -C discordbot -o rss=` for the separate bot (KiB on Linux). Leave room above both peaks.

## Set the server environment

| Variable | Default | Example |
| --- | --- | --- |
| `DATABASE_URL` | required | `postgresql://realm_game:GAME_PASS@db.example.org/realm?sslmode=verify-full` |
| `ALLOW_INSECURE_DATABASE` | 0 | 1 permits plaintext. Use only on a private network with `sslmode=disable` |
| `JWT_SECRET` | required | Generate once with `openssl rand -hex 32`. Minimum 32 characters |
| `NODE_ENV` | required | `production` |
| `APP_VERSION` | program version (`0.1.0`) | Release label for the first log line. Surrounding spaces are removed. |
| `LOG_LEVEL` | `info` in production, otherwise `debug` | `trace`, `debug`, `info`, `warn`, `error`, `fatal` or `silent` |
| `CORS_ORIGINS` | required, falls back to `CORS_ORIGIN` | `https://play.example.org` or comma-separated origins, each as the browser sends it: small letters, no path, no `:443` |
| `TRUST_PROXY` | required | 1, or the number of proxies in a row (up to 8). It confirms the isolation below |
| `HOST` | 127.0.0.1 | `0.0.0.0` on Render or inside a protected container. With the default nobody outside it can connect, and its health check can't notice |
| `PORT` | 4000 | 10000 or the port Render supplies |
| `WORKERS` / `PASSWORD_THREADS` | 8 / 2 | 4 workers (1 to 256) / 1 password thread (1 to 64) |
| `PLACES` / `KEPT_STATEMENTS` | 2048 / 512 | 1024 queued actions / 0 disables statement caching |
| `CONNECTIONS` | 4096 | 8192 connections (8 to 1,000,000). One eighth, rounded down, stays free for ordinary requests |
| `PER_ADDRESS` / `LIVE_OPENINGS` | 256 / 10 | 128 connections / 5 new live sessions per second per address |
| `RANKING_SECONDS` | 60 | Seconds before refresh (0 to 900). If a read fails an older page can still appear with its original time. 0 disables storage |
| `ACCESS_TOKEN_TTL_MINUTES` / `REFRESH_TOKEN_TTL_DAYS` | 15 / 30 | 10 minutes / 7 days |
| `RESEND_API_KEY` | unset, no mail | Set the sending key as a runtime secret to enable Resend |
| `EMAIL_FROM` | `noreply@pocketrealm.gg` | `game@example.org` on a verified domain. The inbox shows the name PocketRealm, or yours with `Name <game@example.org>` |
| `APP_URL` | required for mail, hosted Stripe checkout and `./online link` | `https://play.example.org`, the website's origin without a slash at the end. Not one that redirects, or [the letters](mail/CONTRACT.md#what-the-letters-say) lack their font |
| `RESEND_URL` | `https://api.resend.com/emails` | Keep this endpoint. It receives the key |
| `SSL_CERT_FILE` | `/etc/ssl/certs/ca-certificates.crt` | Trusted PEM roots for mail, Stripe, browser push, triage and Redis. PostgreSQL uses `sslrootcert` separately |
| `STRIPE_SECRET_KEY` | unset, no checkout or confirmation | Secret API key for the selected Stripe environment |
| `STRIPE_WEBHOOK_SECRET` | unset, no signed deliveries | Signing secret of this API's Stripe destination |
| `STRIPE_URL` | `https://api.stripe.com` | Keep the default. This HTTPS base receives the secret key |
| `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` | unset, no browser delivery | Matching P-256 pair from the procedure below |
| `VAPID_SUBJECT` | unset | `mailto:admin@example.org` or your HTTPS contact URL |
| `DISCORD_INTERNAL_API_KEY` | unset, bot routes hidden | Generate with `openssl rand -hex 32` and share only with your bot |
| `DISCORD_LINK_CODE_SECRET` | internal API key | Generate separately with the same command and keep on the API alone |
| `POCKETREALM_WEB_BASE_URL` | `PUBLIC_WEB_URL` | `https://play.example.org` for wiki links |
| `PUBLIC_WEB_URL` | `http://localhost:3002` | Fallback website for the API |
| `DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL` | unset, no webhook | Private HTTPS webhook URL for a staff channel |
| `SHARED_WORLD` | 0 | 1 if [other servers](#several-servers-for-one-world) play in the same world |
| `REDIS_URL` | required in a shared world, otherwise ignored | `rediss://:REDIS_PASS@redis.example.org:6379`, the same Redis as the others |
| `ALLOW_INSECURE_REDIS` | 0 | 1 permits `redis://` without encryption. Use only on a private network |
| `ONLINE_TRIAL` | 0 | Leave off. The disposable database trials use 1 |
| `REFERENCE_DEGRADED` / `REFERENCE_DRAINING` | unset | Replay only. A value of 1 simulates the corresponding health condition |

Write the settings into a file that only you can read, such as `/etc/realm.env`, one `NAME=value` per line and without quotes.

URL-encode credentials. The server takes the options `sslmode`, `sslrootcert` and `channel_binding` and refuses all others,
also those of Prisma. `require`, `verify-ca` and `verify-full` all check the certificate and the name. The default CA file is
`/etc/ssl/certs/ca-certificates.crt`. For a private CA append `&sslrootcert=/etc/realm-ca.pem`. Add `&channel_binding=require` for
SCRAM channel binding.

Startup exits 2 for settings it rejects. Unused settings can go unchecked. A triage certificate
problem may appear only on the first ticket. Startup can spot a name with one
wrong letter too, but not every misspelled name. A blank optional payment, push or Discord value counts as absent.
Use HTTPS for all public addresses. Only website addresses can also use HTTP on localhost or 127.0.0.1.
An invalid service URL can stop startup even when the corresponding key is absent.
The first outgoing HTTPS service loads the trust bundle once. Restart after changing settings or certificates.
The first database connection error gives a hint. For a TLS failure check the host name, chain, expiry and protocol.
The log of PostgreSQL can say more.

A signed-in game tab normally holds one live session. The defaults allow up to 3,584 across players and eight per player.
Each connection takes an open file. A low limit reduces the connection cap and, at `warn` or more verbose levels,
logs `The system allows too few open files.` With fewer than eight places the server reports the shortage and stops.
Allow at least `CONNECTIONS + WORKERS + PASSWORD_THREADS + 32` files, and `WORKERS + PASSWORD_THREADS + 8` more in a
shared world. For the defaults leave extra room with `LimitNOFILE=8192` in a systemd unit, `ulimit -n 8192` in a shell whose hard limit allows it, or
`--ulimit nofile=8192:8192` for Docker where its default is lower. With fewer `CONNECTIONS` lower `PER_ADDRESS` too, or
one address can take most of them.

Keep secrets out of builds. Leave test switches off.

### Weaknesses kept from the original

- A refresh token also works as an access token until it expires, 30 days by default. A rotation, a logout,
  a change of the password or a password reset doesn't stop that. If one is stolen, restart with a
  new `JWT_SECRET`. Old tokens stop working once every process using the old key has stopped.
- An open reset link stays valid for up to an hour, even after a change of the address or the password.
  A newer reset link for the same account replaces it.
- While an account is locked after five wrong passwords, a wrong password gets 401 and the right one 423. Nobody gets in,
  but somebody who goes on guessing learns which password is right and can use it when the lock has ended.

## Start and connect

With Docker write `docker run --rm --env-file /etc/realm.env realm-online` in place of `./online`. For a private CA add
`-v /etc/realm-ca.pem:/etc/realm-ca.pem:ro` before the name of the image. The server runs as user 65532, who has to be able to
read that file. Without Docker install the CA bundle on the host, put the settings into the environment and run
the program unprivileged from `realm/online/hosting`.

1. Run `./online check` with the database settings. It reads one snapshot without installing anything.
   Exit 0 means the stored checks passed, 1 means incompatible rows or schema, 2 means incomplete.
   In a shared world the first line says whether Redis answers. If Redis fails and the database passes, the exit is 2.
   Incompatible rows or schema take precedence and give exit 1 even when Redis also fails.
   Fix reported rows on a copy first. The check covers stored limits and catalogues.
   The check counts all worn items. Broken items add no duel or health bonuses, but a broken main-hand weapon
   can still select the attack skill. For `player_equipment.attack` a duel returns 500 if the bonus from working gear
   exceeds 1,000 after dropping any fraction. Fix fractional stats too.
   For `player_equipment.health` health calculations fail when the health bonus exceeds 65,535.
   A repair can put either bonus over the limit. Run the check again after editing items by hand.
2. Allow **only the HTTPS proxy** to reach the HTTP port. Forward upgrades and long polling. Both can be silent for
   25 seconds, so let the proxy wait longer than that. Set its idle keep-alive below the server's 75 seconds.
   When full the server can close idle connections sooner.
   The proxy has to add the address of the client at the end of `X-Forwarded-For` or to replace the header with it. Limits
   count for this address, or for that of the proxy if there is none. Native IPv6 addresses share a limit per /56.
   IPv4-mapped addresses count as IPv4. Direct access would allow spoofing.
   Behind several proxies in a row each adds one address, and `TRUST_PROXY` is their number. Each of them may take connections
   **only from the one before it**. Whoever reaches a later one directly can make up an address, and the test below doesn't
   notice that.
3. Start the server. Publish no port. With `HOST=0.0.0.0` and the default port, point the proxy on the same Docker
   network at `http://realm:4000`.

   ```sh
   docker network inspect realm > /dev/null 2>&1 || docker network create realm
   docker run -d --name realm --network realm --restart unless-stopped --stop-timeout 30 --env-file /etc/realm.env realm-online
   ```

   On Render run the image as one Web Service. Render can't build it from `realm/online/hosting`, because a checkout
   lacks the three files that it copies. So push the built image to a private registry. Or let Render use
   [the other `Dockerfile`](../../online/hosting/render/Dockerfile), which takes ours from a release of this repository
   and checks them. Then you trust our build instead of your own, and a newer program or CA bundle comes only when
   that file names a newer release. This second way is the only one that we tried there.

   Monitor `/health/live`. Wait for `/health/ready` to return 200 before routing traffic. Count the proxies on the actual
   path. Then check how the server counts addresses. This test alone cannot tell how many proxies there are.

   ```sh
   left() { curl -sS -D - -o /dev/null "$@" https://api.example.org/api/v1/turns | grep -i ratelimit-remaining; }
   for i in 1 2 3 4 5 6 7 8 9 10; do left; done
   left -H 'X-Forwarded-For: 192.0.2.1'
   left -H 'X-Forwarded-For: 192.0.2.2'
   ```

   Start with a fresh 60-second window and no other API traffic from your address. Expect 119 down to 108,
   including the last two requests. If the sequence breaks, check the window, other traffic and whether a low
   `TRUST_PROXY` selects changing proxy addresses. If both final requests start again at 119, check whether a high
   `TRUST_PROXY` lets the supplied addresses through. A proxy that replaces the header can hide a high setting.
   Try another network, such as a phone's. Expect 119 for a fresh counter. A continuing count can mean both
   clients share an address or IPv6 /56. IPv4-mapped addresses count as IPv4. Check `X-Forwarded-For` and
   `TRUST_PROXY`. Repeat surprising results after 60 seconds or a restart. Always check on Render too.
   On 31 December 2026 the right number was 2 on a paid plan there and 3 on the free one. Check again after a change
   of the plan, because with a number that is too high visitors can make up an address.
4. Set **`NEXT_PUBLIC_API_URL=https://api.example.org` before building** the original website for HTTP
   and sockets. Use the website origin for `CORS_ORIGINS`. Rebuild after URL changes.
   On Vercel use `apps/web` with monorepo access. Start the build manually because the pinned
   `vercel.json` sets Git `deploymentEnabled` to false.
   On Linux run `npm run build:web` then `PORT=3002 npm run start -w apps/web` from the original root.

The log includes the selected level and above. Startup errors give a reason. `./online health` fails silently with exit 1.
At `info` the first line reads `PocketRealm 0.1.0` or gives the nonblank `APP_VERSION` in its place.
The server also announces the listener, disabled mail and shutdown at this level.
`Guild disbanded guild=ID leader=ID` appears at `info` once the database confirms the deletion. A reduced connection limit is a warning.
At `warn`, `warning invalid boss JSON COLUMN` names a discarded column without its contents.
At `error`, `optional step refused SQLSTATE FIXED_SQL` reports a rejected step that the transaction can skip.
`ranking read refused SQLSTATE FIXED_SQL` means the server used a saved public page without a personal rank.
The scores can still be fresh.
Both include at most 120 characters of the fixed statement, without parameter values.
A failed scheduled round reports `background KIND/ID STATUS retry=Ns`. A failed page catch-up can log
`background rounds` without a delay. An older weekly job closed without a payout reports
`background weekly-piece/JOB 500 closed`. All three use `error`.
At `error` it reports answers from 500 on, failed background actions and mail failures, including the count at shutdown.
This includes `RESULT_UNKNOWN` when a change may have been saved without an answer from the database.
`TIME REQUEST-ID GET /api/v1/turns 499 CLIENT_LEFT - -` means the peer stopped sending or the server lost
the connection before handing back the reply. This is an error in the log only. The action can still be saved.
Request traces omit player names, message bodies and client addresses. Startup can show the listener and website origin.

For optional services look for these lines as well.

| Line | What to check |
| --- | --- |
| `Push KIND 0` (error) | Check for no connection, no answer in time, an unusable reply, a bad device key, a failed query, a full queue or shutdown. |
| `Push KIND STATUS` (error) | The service returned this HTTP status. A logged 404 or 410 means the subscription cleanup failed. |
| `Push dropped COUNT` (warning on shutdown) | Jobs refused or discarded from the queue. One job can cover many players. |
| `warning support triage delivery failed` (standard error) | Check the webhook, certificates and staff channel. The ticket remains saved. This warning bypasses the log level. |
| `background discord-scan` or `background discord-turns` (error) | Check the database and the next five-minute scan. |
| `discord-turns checked … fired … rearmed … skipped …` (info) | A completed scan fired or rearmed at least one preference. Skips include missing characters and failed checks. |
| `STRIPE_NOT_CONFIGURED` or `STRIPE_WEBHOOK_NOT_CONFIGURED` in a 503 | Check which runtime secret is absent. |
| `500 INTERNAL_ERROR database` at checkout | The server could not read the account email from the database. |
| `500 INTERNAL_ERROR answer` during payment | There was no connection or an unusable reply from Stripe. Other payment errors name `signature`, `timeout` or `refused`. |

The [bot](#discord-bot) writes its own diagnostics. Keep tokens, webhook URLs, request bodies and link codes out of proxy logs.
Read the log with `docker logs realm`. If the website says `Network error` although `/health/ready` answers 200, look for
`door origin` there: the origin of the website is missing in `CORS_ORIGINS`. Without such lines check the API address
that was built into the website and whether the browser can reach it. The website's main API helper reports
`Too many requests` for 429. A background token refresh treats it as a network failure. For widespread 429s
check the connection and route limits too. Players can share the 120 requests per minute behind one public
address or IPv6 /56. Check `X-Forwarded-For` and `TRUST_PROXY`.

Without a sender, set `APP_URL` and run `./online link verify NAME` or `./online link reset NAME`
in a private terminal after startup. Use the exact character name. Verify ownership and the email address first.
The reset command marks the email verified immediately. Give the link only to the owner. Use the newest link
of each kind once, within 24 hours for verification or one hour for reset.
Mail delivery is best effort. `Mail: 403` in the log means that the service refused a letter with this status, `Mail: 0`
that it gave no usable answer. Count `Mail: full` separately. `Mail dropped:` counts discarded letters and those
still being sent at exit. SIGTERM discards queued mail. A service that is
silent can stretch the stop to the full 20 seconds. The first eligible reset request starts a one-hour window
for that email address. The server queues at most three reset letters for it in that window.

## Payments

The website sells 30 days of Champion access. Run a checkout in a separate test world first.
Use [Stripe's keys guide](https://docs.stripe.com/keys) and
[webhook instructions](https://docs.stripe.com/webhooks) for the same environment throughout.

1. Set `APP_URL=https://play.example.org` to your real website origin. Checkout returns to its Settings page.
   Copy the secret API key into `STRIPE_SECRET_KEY` in the API environment. Keep `STRIPE_URL` at its default.
   Blank secrets count as missing. Use visible ASCII without spaces in either secret and no query in `STRIPE_URL`.
   The API key requires a valid `APP_URL` and readable HTTPS roots. Startup does not check the key with Stripe.
2. Register `https://api.example.org/api/v1/premium/webhook/stripe` for `checkout.session.completed` and
   `checkout.session.async_payment_succeeded`. Put that destination's signing secret in `STRIPE_WEBHOOK_SECRET`.
   With just the API key, startup warns at `warn` or more verbose levels. Customers who never return get no
   credit until someone confirms the session.
   Pass POST requests, `Content-Type: application/json`, `Stripe-Signature` and the exact body through the proxy.
   Changing whitespace breaks verification. Keep the clock synchronized. The server rejects signatures older
   than five minutes. This route allows 60 calls per minute per IPv4 address or IPv6 /56 and a 100 KiB body.
3. Restart the API. In the test world sign in, open Settings, complete a
   [test payment](https://docs.stripe.com/testing) and follow the return link. Check for a successful delivery
   at the destination and **one** new entry in `GET /api/v1/premium/purchases` for that character.
   Check that the account expiry moved forward 30 days from the later of now and the old expiry.
   A 200 alone can mean an event was ignored. Repeating the same paid session should leave the expiry unchanged.
   For production use the live account's key and its own destination secret together.

With neither secret, players can read past purchases. Checkout and confirmation return 503 for otherwise
valid requests. The webhook and administrator purchase history are hidden. Either secret exposes those
two routes. The API key alone enables checkout and confirmation. The webhook needs both secrets and
returns 400 for a missing signature before checking configuration.

The pool admits 32 jobs including running ones, two per player with one running. Four workers can each open
one temporary database connection for email, close it and then make an HTTPS call. Each response has a
64 KiB wire budget. All attempts share nine seconds from admission. After Stripe replies, the grant and status read share
eight seconds in the queue. Both must finish within 15 seconds of admission, and as above the last database
call must start within about 9.5 seconds. So a buyer can see 503 although the purchase is saved.
A restart loses queued work and the in-memory retry key.
If a reply is lost, check the provider session and saved purchase before starting a new checkout.
Confirm the same session or redeliver its signed event. A new checkout opens a new session. Paying both can cost twice.

## Browser push

Keep the same signing pair when moving a world. For a new world generate it once on a trusted machine.
For example, in a private, empty directory with Node available, write an environment file without displaying the keys.

```sh
umask 077
node --input-type=module > vapid.env <<'JS'
import {generateKeyPairSync} from 'node:crypto';
const {privateKey} = generateKeyPairSync('ec', {namedCurve: 'prime256v1'});
const {x, y, d} = privateKey.export({format: 'jwk'});
const point = Buffer.concat([Buffer.from([4]), Buffer.from(x, 'base64url'), Buffer.from(y, 'base64url')]);
console.log('VAPID_PUBLIC_KEY=' + point.toString('base64url'));
console.log('VAPID_PRIVATE_KEY=' + d);
JS
```

1. Copy the two lines privately to the API environment. Keep an encrypted backup and remove the temporary copy.
   Set `VAPID_SUBJECT` to a monitored `mailto:` address or an HTTPS contact URL. Restart the API.
   Startup rejects incomplete settings, invalid or mismatched keys and unusable roots. It checks only the basic
   contact format. Verify the mailbox yourself.
   The public point has 65 bytes and the private value 32, both in unpadded base64url.
2. Allow outbound HTTPS to public push endpoints. The production sender rejects a destination if even one
   resolved address fails its public address checks. It follows no redirects.
3. On the HTTPS website sign in, enable notifications, allow the browser prompt and enable scout notices.
   In the browser's Network panel check that the subscription POST succeeded. Reload the page and inspect the new
   `GET /api/v1/notifications/status`. Expect your public key in
   `vapidPublicKey` and `subscribed: true`. This counts any device for the character. Have a second test player
   scout that character and check the receiving browser. A full turn bank sends no browser message.

Leaving all three values unset disables sending. The key in status is null and subscription changes still persist.
After a key change, disable and re-enable notifications on each device. Eight workers share 4,096 waiting
places for recipient lists and individual sends. Each can use one database connection or one HTTPS request
at a time. Delivery skips endpoints above 2,048 bytes and uses the ten newest remaining subscriptions per player.
Status still counts every subscription. Allow up to 500 devices per normal page. Expedition cleanup reads all
departing bots together, up to 640 devices for a party of 64 bots. Allow a 4 KiB encrypted record per send and up to
64 KiB per HTTPS reply. At most one send per player and five per service run at once. Each has ten seconds and no retry.
Three consecutive sends taking over five seconds each pause that subscription for an hour, even on success.
A slow next attempt renews the pause. Restart or eviction from the 4,096-entry history clears it.
Services limited to TLS 1.2 fail with status zero because the sender requires TLS 1.3. On 404 or 410 the sender
tries to delete the subscription by ID. Other failures keep it. A restart discards waiting jobs. A full queue
rejects new work and can cut a recipient list short.

## Export support tickets

Use the same database settings as for `./online check`. Keep the output private.
For example, in a private folder with a new file name, run

```sh
umask 077
./online tickets --status=new,needs_info --limit=200 --createdAfter=2026-01-01T00:00:00Z --format=jsonl > tickets.jsonl
```

The command reads one snapshot, oldest first, and writes one JSON object per line.
With no options it returns up to 100 new and needs_info tickets. The maximum is 500.
With as many lines as the limit there may be more tickets. Run it again with `--createdAfter` at the
`createdAt` of the last line. That time is included, so leave out what you already have.
Other statuses are duplicate, accepted, rejected, security, known_issue and closed.
Use a date or ISO time with Z or a numeric offset.
Private and not_sure reports omit the body. The reporter name is a pseudonym, but
the Discord ID and context may still identify someone. Attachments and staff notes stay out.
On exit 1 read the error on stderr and discard any incomplete file.

## Discord interface

The API stores the links and game data. The next chapter sets up the separate process that talks to Discord.

1. Generate `DISCORD_INTERNAL_API_KEY` and, independently, `DISCORD_LINK_CODE_SECRET`. Use a different
   `openssl rand -hex 32` result for each. Each nonblank secret needs 32 or more characters after trimming.
   A blank link secret uses the internal key.
   If you omit the second, changing the first also invalidates outstanding codes. Existing links survive.
   Set `POCKETREALM_WEB_BASE_URL` to the public website origin. The API checks both this URL and its fallback.
2. Forward `x-pocketrealm-bot-key` through the HTTPS proxy on the bot routes. Treat it as a credential
   with access to player data, support actions and experience awards. Never send it to the website.
   The bot routes share the normal API address limit. After restart, a GET without a key to
   `/api/v1/discord/notifications/pending` should give 401 `BOT_UNAUTHORIZED`. A 404 suggests a disabled
   interface or an incorrect path. Use the bot below to check successful calls.
3. Optionally create a [Discord webhook](https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks)
   for a staff-only channel. Store the full URL as `DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL` and restart.
   A non-HTTPS webhook stops startup. This setting works independently of the bot key.
   Create a test ticket and match its public number to the card. Even private tickets include a redacted title,
   realm and screen. The description stays out of the webhook. The bot can post a separate actionable card.
   Choose different channels or leave the webhook unset if you need only the bot's card.

Without the internal key the 29 bot routes, unlinking, new notices and the five-minute maintenance scan
are off. Players can still read link status. With neither secret a signed-in claim with a well-formed code
returns `DISCORD_LINK_CODE_INVALID`.
With a separate link secret an existing code can still work until its 15 minutes expire.

The API uses its usual database workers. It keeps up to 256 private ranking answers in memory.
`RANKING_SECONDS=0` disables that cache. Each scan first deletes up to 10,000 unlocked notices delivered over
30 days ago. It then schedules separate checks of enabled full-bank preferences. A full queue can defer checks
to the next scan. The optional webhook adds one worker,
256 waiting cards and one HTTPS call at a time with a five-second deadline and 64 KiB response limit.
A restart loses cached rankings and unsent cards. Links, code digests, duels, XP, tickets, preferences
and pending notices remain in PostgreSQL. A notice leaves the list when the API records delivery or the fifth
failure. Rate limits do not count.

## Discord bot

Run one `discordbot` for one guild (Discord server). Use a separate unprivileged account and environment file.
The API image above contains only `online`. On the same Linux build machine after the third-party check, run

```sh
bazel build //realm/online/bot:discordbot &&
  install -m 0555 bazel-bin/realm/online/bot/discordbot ./discordbot
```

1. Create an application and bot in the [Discord Developer Portal](https://discord.com/developers/applications).
   Follow [Discord's installation guide](https://discord.com/developers/docs/quick-start/getting-started).
   Use the application ID and the bot token. Enable **Server Members** and **Message Content** under
   [gateway intents](https://discord.com/developers/docs/events/gateway#gateway-intents).
   Install in your guild with `bot` and `applications.commands`.
2. Run [`./discordbot setup`](bot/README.md#set-up-a-discord-server) in a private folder to create the roles and channels.
   It prints the IDs of the support category, of five channels and of the player, verified and level roles. Copy the
   IDs of the staff roles from Discord. The other settings are in the table below.
   To do this by hand, create a health channel, announcement channel, duel channel,
   private staff triage channel and support category.
   Create player and verified roles. Give the bot permission to view the channels, read history, send messages,
   embed links, create and manage private threads, send in threads and manage roles.
   Put the bot role above every role it assigns. Review [Discord permissions](https://discord.com/developers/docs/topics/permissions).
   Enable Developer Mode and [copy the IDs](https://support.discord.com/hc/en-us/articles/206346498) of the guild,
   channels, category and roles. Use decimal IDs of 17 to 20 digits, without mentions or channel names.
3. Put these values in the bot's environment. All rows above the optional settings are required.
   Do not copy the database, payment, link signing or VAPID secrets to the bot.

| Bot setting | Source or value |
| --- | --- |
| `DISCORD_BOT_TOKEN` / `DISCORD_CLIENT_ID` | Bot token and application ID from the portal |
| `DISCORD_GUILD_ID` | Your Discord server ID |
| `DISCORD_INTERNAL_API_KEY` | Exactly the API's shared key |
| `POCKETREALM_API_BASE_URL` | `https://api.example.org` without a query or `/api/v1`. The bot adds the path |
| `POCKETREALM_WEB_BASE_URL` | `https://play.example.org` for links |
| `REDIS_URL` | `redis://localhost:6379` satisfies the compatibility check. No Redis connection is opened |
| `DISCORD_BOT_HEALTH_CHANNEL_ID` | Health channel |
| `DISCORD_ANNOUNCEMENT_CHANNEL_ID` / `DISCORD_DUELS_CHANNEL_ID` | Announcement and duel channels |
| `DISCORD_SUPPORT_TRIAGE_CHANNEL_ID` / `DISCORD_SUPPORT_CATEGORY_ID` | Staff channel and support category |
| `DISCORD_PLAYER_ROLE_ID` / `DISCORD_VERIFIED_ROLE_ID` | Roles to grant linked members |
| **Optional settings** | **Leave unset for the default** |
| `DISCORD_WELCOME_CHANNEL_ID` | No greeting unless a channel ID is given |
| `DISCORD_SUPPORT_STAFF_ROLE_IDS` | Comma-separated staff role IDs. Without them support buttons still appear, but ticket actions, `/staff` and `/announcement` are unavailable |
| `DISCORD_XP_IGNORED_CHANNEL_IDS` / `DISCORD_XP_ELIGIBLE_CHANNEL_IDS` | Comma-separated channel IDs for exclusions and eligibility, both empty by default |
| `DISCORD_LEVEL_ROLE_MAP` | Comma-separated level and role pairs such as `2:123456789012345678`. Use positive whole levels |
| `DISCORD_EMOJI_MAP` | Comma-separated overrides such as `welcome=<:wave:123456789012345678>`. See [duel images](bot/README.md#upload-duel-images) for `./discordbot emojis FOLDER` |
| `SSL_CERT_FILE` | Public PEM roots, default `/etc/ssl/certs/ca-certificates.crt` |
| `NODE_ENV` | Use `production`. With `test` the bot exits without connecting on a normal start |
| `LOG_LEVEL` | Defaults to `info` in production and `debug` otherwise. Only `silent` hides startup and fatal errors |

Allow outbound HTTPS to Discord and your game API, and a secure WebSocket to the Discord gateway.
Write one unquoted `NAME=value` per line in `/etc/realm-bot.env`, readable only by the bot account.
On Linux, in the directory containing the binary, use the following shell function as that account.
The first command after the function **replaces the application's command list for the guild** and exits.
Run it once and check that it succeeds before starting normal service.

```sh
run_realm_bot() (
  while IFS= read -r setting || [ -n "$setting" ]; do
    [ -z "$setting" ] || export "$setting" || exit 1
  done < /etc/realm-bot.env || exit 1
  exec ./discordbot "$@"
)
run_realm_bot register && run_realm_bot
```

For subsequent starts use only `run_realm_bot`, or configure a service with
`EnvironmentFile=/etc/realm-bot.env` and the absolute path to `discordbot` without arguments.
Check the health card after the first guild snapshot. Run `/link`, enter the private code in PocketRealm
Settings within 15 minutes and try `/profile` and `/turns`. Check both roles after the next minute.
Use `/notify` to opt in. Check the staff channel with a test report. After attempting the health post on the first
guild snapshot, the bot polls tickets and notices every 30 seconds and links every minute. The bot skips a poll
if the queue is full or that poll is already queued or running.

The bot exits with status 1 on startup or fatal gateway errors. The bot prints a JSON `msg` unless `LOG_LEVEL=silent`.
`Invalid or missing bot settings.` covers missing values, short keys, bad IDs, lists, maps and URLs.
Check `SSL_CERT_FILE` on a trust error and the HTTPS origin on an API configuration error.
`Cannot register Discord commands.` calls for checking the token, application, guild and installation.
For `Cannot reach Discord.` check name resolution and outbound access. For an unexpected gateway address check
that discovery returned `wss://gateway.discord.gg` or `wss://gateway-REGION.discord.gg`.
For a refused identity, shard, gateway version or intents, correct the reported problem before restarting.
An ordinary disconnect can reconnect. If commands appear but game calls fail, compare the two internal keys
and check the proxy. A successful registration does not test the game key.

No database connections are added. Budget one gateway socket and up to ten HTTPS calls from eight workers,
health reporting and gateway discovery.
Two queues each hold 256 waiting tasks. The gateway accepts messages up to 8 MiB, HTTPS replies up to 1 MiB.
Allow for decoded objects, up to 8,192 entries per cache kind and 65,536 temporary claims.
Stop with SIGTERM or SIGINT. The bot exits immediately, losing queued work, caches, the 90-second XP
cooldown and delivery claims. A send can succeed before its receipt is stored, so check for duplicate
cards and notices after restarting. Keep the bot stopped on a restored test copy.

## Several servers for one world

Several servers can play in one world at the same time. They have one database and one Redis, and each has its own
website. Each can be this server, the original or another one written for the same rules, such as
[the server written in Blood](https://github.com/Clar17y/pocketrealm-blood). The plays of two servers that this
repository describes had only the first two kinds. [One world, several servers](SHARED.md) has these rules, and says
what stays on one website.

1. Run one Redis, version 6.2 or newer, near the servers. It needs TLS 1.3 and a password. Whoever has the password can
   speak for every server, so let nobody else reach it. For a private CA add its certificate to the file of `SSL_CERT_FILE`.
2. Give each of these servers the same database, the same `REDIS_URL` and `SHARED_WORLD=1`. The port is 6379 if the
   address has none. The user name can be `default` or missing, and the database can be `/0` or missing. Write special
   characters of the password as `%XX`. The original knows no `SHARED_WORLD`, it always shares.
3. Run `./online check` for each. The first line should be `Redis 7.2 answers.` with your version.
   At the start a server waits up to 10 seconds for Redis. Then it stops with exit 2 and the reason.
4. Keep the clocks of all servers within a second of each other.

Use a writable Redis with `maxmemory-policy noeviction` and spare memory. It must allow Lua scripts, pattern
subscriptions and commands on several keys together, including `MGET` on `roulette:current_round`,
`roulette:resolved_round` and `roulette:last_phase`, and `DEL` across players. A service that confines each
command to one hash slot cannot do this. Neither startup nor `online check` tests these permissions or slot restrictions.

Allow Redis connections for every process, including any overlap during an update. An original needs its main
connection, the chat bridge and two for the Socket.IO adapter. For each Rattle server allow for workers asking
at once, the sender, the thread that polls other servers and a separate listener. Leave room for reconnects and
administration. With players on both websites send a guild message each way and check that both hear it.
The database can be ready even when the listener has no slot.

Some services charge for each command or allow only so many. Two Rattle servers without any action of a player send about
eight a minute together while somebody is online, and four while nobody is. Every action adds its own. An older Rattle
server asks the others more often, so update all of them. [How we counted](../../online/together/README.md#how-many-commands-redis-gets)

A server **without** `SHARED_WORLD=1` ignores `REDIS_URL` and knows nothing of the others. Never run one beside them.
Give a test copy of the world an empty Redis of its own, or `SHARED_WORLD=0`. Otherwise it speaks to the players of the real one.

If Redis goes away later, the game goes on. An action waits half a second at most for each answer, and in the second
after a failure not at all. `/health/ready` only says how the database is. Watch these lines, which appear at `warn`:

| Line | What it means |
| --- | --- |
| `Redis is away. …` and `Redis is back.` | The reason follows. The second line comes with the first command that works again. |
| `No messages come from Redis. …` and `Messages come from Redis again.` | The same for what the other servers say. |
| `A command to Redis failed. It refuses with the code CODE.` | Redis is there but refuses, for example `OOM` without free memory, `MISCONF` if it cannot save to its disk or `READONLY` on a copy. Nobody gets a lock, and keys that Redis refuses to delete are tried again. With `OOM` and `MISCONF` live messages go on. On a copy they reach only the servers that listen to this copy. With other codes messages can be lost. At most once a minute. |
| `COUNT live messages may be missing on the other servers.` | The queue filled, a message waited over five seconds or a write went unconfirmed. The count appears after the next successful batch. Chat stays in the history. A sign-out can be among the lost messages. A window elsewhere can then stay connected until its token ends. A listener can miss messages during reconnection without this line. |
| `TIME - background answer 503 BUSY full` | More people are in one place than one answer to another server can name. The last ones miss messages from other websites there. |

After a sign-out or password change Rattle tries both notices before replying. If the link cannot start
a write, the notice can wait up to five seconds in the queue. A delayed order can close a newly opened window.
Once a write starts, Rattle never repeats it, even if the reply is lost.

These lines never show the address, the password, a key or a value.

This server comes back by itself, however long Redis was away. The original does not:

- **One chat message can end it** while Redis is away, for everybody on its website. It asks Redis whether the player may
  write, and nobody catches the failure. The command fails after three retries, which can take less than two seconds. So let
  something start an original again whenever it ends, for example a restart policy of Docker.
- **It gives up** after ten tries, in about 26 seconds, until it is restarted. Nobody can sign in there any more. The wheel,
  boss rounds, weekly crowns and practice fights stop, it hears nothing from the other servers, and its `/health/ready`
  answers 503. The next chat message ends it. So restart every original after Redis was away for more than 20 seconds.
- **It can start without the others.** If Redis did not answer within 2 seconds when it started, its log says
  `Socket.IO Redis adapter unavailable; using local adapter`. Then its notices and sign-outs stay on its own website,
  although `/health/ready` is good. Restart it then too.

This comes from its source and from how its client for Redis is documented. No test waits for it.

Supervise originals even when Redis is healthy. If a server disappears while answering a question about a guild
or place, the original waiting for it can lose the live post. If the adapter rejects the unanswered question,
the original's handler leaves the error uncaught and its Sentry handler can end the process.
Keep a Rattle server running to scan for due rounds. An original already running may have no timer for a boss
or raid started elsewhere. Without a visit it can wait indefinitely. Restart the original to reload the deadlines.

### After a stop or a restore

Let rounds and rewards finish before a planned stop. After an interruption pause play and check where work stopped
before repeating an order. [Concurrent requests on the original](SHARED.md#when-two-requests-meet) can also
spend or pay twice on a single website. PocketRealm's [newer server](SHARED.md#pocketrealms-newer-server) no longer does that.

- **Redis lost keys.** Suspend original draws and boss rounds through any restart. A round ID left without its lock
  lets an original draw again and pay twice. Check stored results, bets and credits, wait for old wheel keys to
  expire and check active bosses' health before resuming. An original can overwrite damage after losing a lock.
  Exclude restored `expedition:RUN:room:ROOM:player:PLAYER:combat` keys before play or an original can fight
  with equipment from an earlier attempt for up to two hours.
- **Wheel.** Check for unpaid bets even on a paid round. If the current key expires during a draw, an original
  can take new stakes on the old result during its five seconds on display. A win can also be paid just before
  the original stops, without recording the player's peak gold or awarding Jackpot.
- **Boss.** If an active boss event has no encounter, confirm the spawn has stopped and have an administrator
  cancel the event. If the boss is waiting with a paid seat for the next round, have that player sign up again.
  This activates the boss without a second charge. After a wipe an original can leave a boss `in_progress`
  with no `next_round_at`. Neither clock can play it and new seats can still cost turns.
  Stop signups, check the charges and have an administrator end the event once the resolver has stopped.
  If a wipe overlapped cancellation, check whether the original reopened the boss and cancel again if necessary.
  A saved defeat can lack damage credit, experience and some or all loot. Have an administrator end any event
  still active and check each fighter's grants before making up any shortfall. Replaying the kill can pay twice.
- **Raids and rooms.** Avoid forcing a round while an original is saving it. Check the party's health, potions
  and room against the last round. Check tier waits after victories and final wipes. Check bonus tokens and guild
  experience after victories. A room fight in the activity log can still be missing its experience or loot.
- **Quest board.** Check the latest daily and weekly resets. An original can record the date and expire the
  old quests before creating their replacements. Both servers then skip that reset.

### Mondays and the end of a season

If an original stops partway through awarding crowns, keep it stopped until after 00:02 UTC on Monday.
Restarting it in the first two minutes can give another player first place too. Keep a shared Rattle server
with the previous scores running through the 15-minute wait and all the jobs that follow it. After the original's
job check the date of `leaderboard:weekly_snapshot:REALM` for the permanent world and each active season.
One missing mark can cost that realm its crowns. If Rattle took over and removed the marks, expect them back
after the original's next job. Check the [two sets of scores](SHARED.md#the-week) before changing servers.

Pause seasonal play before closing a season. After Rattle ends it, restart every original and check the season
there before reopening play. Its old list can still allow trading. Evaluate rewards and retry only on the
server type that closed the season, one request at a time. The two rankings can give different players first
prize and overlapping evaluations on the original can give the same exclusive item twice.

## Update, move or return

`online` drains for up to 20 seconds after SIGTERM. Exit 0 means the main database pool finished. Exit 1 means
a pool worker was still running. Neither confirms all outside work finished. Keep `--stop-timeout 30` to allow
30 seconds before Docker forces a stop.
For an update build the new image, stop the old container, look at its end and start the new one as above:

```sh
docker stop realm
docker inspect -f '{{.State.ExitCode}}' realm
docker logs --tail 5 realm
docker rm realm
```

Finish manual room fights before an update or a return to an earlier version. A fight that an earlier version saved,
or continues, takes equal potions of two templates from the first one only. An earlier version cannot continue a fight
saved here if it does not know the [numbers for attributes](NUMBERS.md#what-attributes-give), or if the hero carries a stamina potion of 30 or 60.
It shows the first rounds of a fight in another form if that began here with the tables of the [announced attacks](ANNOUNCED.md), and the
website does not understand them.

Check whether your host starts the replacement before stopping the old process. Pause player requests and
drain the old process before routing traffic to the new one. Two processes can accept the same automatic room
order and spend turns in two rooms. Presence, live messages and address limits also split between processes.
Never overlap two bots. Stop the bot first and restart it only after the updated API is ready.

**Changing between a shared world and a single Rattle server.** Stop new bets and visits to the wheel on every
website. Keep the old clock running until the last round with bets is paid. When leaving a shared world, keep
Rattle in shared mode for this, including recovery of forgotten rounds. Wait at least 70 seconds after the last
round opened and check that neither `roulette:current_round` nor `roulette:resolved_round` remains in Redis.
A server alone can pay without clearing those keys and an original can draw again on return.
On Monday keep sharing until this week's jobs exist in `rattle.week_jobs` and all have an `earned` value.
A server alone skips the shared check for crowns already given. Drain and stop the old servers before switching.

When you change between this server and the original, **never** let the two overlap unless both
[share the world](#several-servers-for-one-world). Finish fights and collect pending loot first. Redis sessions and
private tables do not transfer between implementations.
On a world already hosted by Rattle the following query counts unexpired private records. Check Redis separately when
leaving the original. Pending loot lasts 10 minutes, cached expedition fighter stats 2 hours and manual room fights
84 hours from the last save. Check `boss_encounters` and `guild_expeditions` separately for open fights.

```sql
WITH clock AS (SELECT extract(epoch FROM now()) * 1000 AS ms)
SELECT (SELECT count(*) FROM rattle.room_fights WHERE expires_ms > ms) AS room_fights,
       (SELECT count(*) FROM rattle.expedition_fights WHERE expires_ms > ms) AS expedition_fights,
       (SELECT count(*) FROM rattle.pending_loot WHERE expires_at > ms) AS pending_loot
FROM clock;
```

Pause new requests at the proxy, wait for outstanding replies, stop the old server and wait for its exit before
starting the other. Check saved state before retrying a lost reply.

Other records exist only in the original's Redis, and this server starts without them:

- **The scores at the start of the week.** Without earlier scores this server saves those of its first minutes.
  Only gains after that count towards the next crowns. For a Monday handover pause play from the original's
  job at 00:00 UTC until both sets of start scores are saved. Gains in between can miss both weeks.
- **The standings of an ended season** whose rewards are not evaluated yet or that is not merged yet. This server
  ranks its characters again.
- Sign-in lockouts and the short waits for training, chat and mail.

Both servers keep roulette rounds in PostgreSQL. The original never pays a round that nobody visits between 60 and
70 seconds after its start. This server pays the newest round, however old it is, if it is alone. With `SHARED_WORLD=1` it pays
every unpaid round of the last day that has bets, also those that an original has forgotten, and none that is older.

When taking over a database, run `./online check` on a copy first. It also names bosses other than Alpha Wolf or
Ancient Spirit, more than 64 signups in a boss round, missing or unknown expedition themes and potions that the fight
rules don't know. With another amount or a share of the health in the bag, a hero whose fight plan drinks potions
cannot fight. A buff or a cleansing potion with other values works like today's.
An unsupported boss or too many signups can stall a fight and block the next boss. Ask an administrator to cancel affected events.
When a round falls due in an active expedition, the run fails if the room or its monster list is missing, or the theme is missing or unknown.
The original can finish with an unknown theme. If a defeat would reopen recruitment, it gives `NO_THEMES` instead.
Ask a leader or officer of the guild to abandon affected expeditions still recruiting or in progress.
Correct the reported rows and rerun the check.

### From a version without the shared numbers

Earlier servers ignore the table of the [shared numbers](NUMBERS.md) and the strength of
[raid monsters](NUMBERS.md#monsters-of-a-raid) in `mob_templates`. This version reads those rows, also without the table.
In a world that is already open:

1. Run [numbers.sql](numbers.sql) and repeat the `GRANT` commands of [Roles and tables](#roles-and-tables).
   The file gives all raid monsters the original's strength, once, also where somebody had changed it.
2. If somebody had changed it, finish every raid that began before.
3. Update every server of the world.
4. Run [raid_shop.sql](raid_shop.sql). An earlier server would save [other bonuses](REPAIRS.md#the-raid-shop-sells-its-fifteen-items)
   with each item that it sells.
5. Run `online check`. It names impossible values, but no missing raid monster. A raid that needs a missing one cannot
   be launched. This query has to find 32:

```sql
SELECT count(DISTINCT name) FROM mob_templates WHERE is_expedition_mob AND season_id IS NULL;
```

### From a version with the shared numbers

Later versions read more numbers, among them the turn costs and the chances of exploring. They give the
[bonuses of the raid sets](NUMBERS.md#bonuses-of-a-raid-set) and let the maximum health of a raid member follow the gear of
each room. That concerns all gear with health, so it matters even if nobody owns a set.

1. Finish open raids first if you can. In a raid that is under way, the next round counts what everybody wears at that moment.
2. Update every server of the world together. An earlier one gives no bonuses, keeps the maximum health of the sign-up and
   ignores the new numbers, so two versions would play one world by two rules.
3. The table of an earlier [numbers.sql](numbers.sql) has no rows for the new numbers. The server then uses the original's.
   But `online check` names them and ends with an error, and an `UPDATE` of such a number changes nothing. This command adds
   the rows that are missing and leaves all others alone. The whole file can't run a second time.
   PocketRealm's own migration adds the same rows.

```sh
sed -n '/^INSERT INTO "game_numbers"/,/;$/p' realm/online/numbers.sql | sed '$ s/;$/ ON CONFLICT DO NOTHING;/' | psql "$DATABASE_URL"
```

4. Run `online check`.
5. Update the website if the server sends mail or if somebody changes a price. The
   [letters](mail/CONTRACT.md#what-the-letters-say) show pictures that a website from before PocketRealm's pull request 396
   does not have, and a website from before its pull request 392 goes on showing the prices that it was built with.

### From a version with six attributes

Later versions roll the [bonuses of gear](GEAR.md) by other rules. No number turns these on, so they count from the first start.
Fourteen new [numbers for attributes](NUMBERS.md#what-attributes-give) make health, dodging, critical hits and Luck count for more or less and open
Spirit, Speed and Perception. They begin with values at which nothing changes.

1. Finish rooms that are fought by hand, and update every server of the world together. An earlier one goes on rolling the old
   bonuses and ignores the new numbers.
2. Add the rows that are missing with the command [above](#from-a-version-with-the-shared-numbers) and run `online check`.
3. Lower the Luck of the gear before Luck counts in a fight. The original's gear can give 34 Luck without any bonus, and that alone would make half of
   all hits critical. PocketRealm's migration
   [`20270101170000_new_item_values`](https://github.com/Clar17y/PocketRealm/blob/main/packages/database/prisma/migrations/20270101170000_new_item_values/migration.sql)
   has new values for 92 pieces. It changes only those that still have the values of the [balanced version](../../online/balance/README.md), so that one comes first.
4. Then set the numbers, all at once. These are the ones that PocketRealm plays with since 1 January 2027. They were chosen together in
   simulated fights, so don't take only some of them:

```sql
UPDATE game_numbers SET value = chosen.value FROM (VALUES
    ('HP_CONSTANTS.HP_PER_VITALITY', 3), ('HP_CONSTANTS.HP_PER_LEVEL', 1), ('HP_CONSTANTS.REST_HEAL_SHARE', 0.024),
    ('CHARACTER_CONSTANTS.CRIT_CHANCE_PER_LUCK', 0.015), ('CHARACTER_CONSTANTS.PROFESSION_LUCK_PER_LUCK', 1),
    ('COMBAT_CONSTANTS.GLANCING_BLOW_DAMAGE', 0.5),
    ('WORLD_EVENT_CONSTANTS.BOSS_ATTACKS_CAN_MISS', 1), ('WORLD_EVENT_CONSTANTS.BOSS_DAMAGE_MULTIPLIER', 1.5),
    ('CHARACTER_CONSTANTS.STAMINA_AND_MANA_PER_SPIRIT', 5), ('CHARACTER_CONSTANTS.REGEN_PER_SPIRIT', 0.3),
    ('CHARACTER_CONSTANTS.DOUBLE_HIT_CHANCE_PER_SPEED', 0.0125), ('CHARACTER_CONSTANTS.INITIATIVE_PER_SPEED', 0.5),
    ('CHARACTER_CONSTANTS.FIND_BONUS_PER_PERCEPTION', 0.03)
) AS chosen(key, value) WHERE game_numbers.key = chosen.key;
```

   It changes 13 rows. `MAX_FIND_BONUS` keeps its 0.6. A database with PocketRealm's newest migrations has all of this already.
5. A point is worth something else then. So give everybody an [Attribute Reset Scroll](NUMBERS.md#gear-that-asks-for-an-attribute) or its price.

Before a return to an earlier version set the numbers back to the originals in [the table](NUMBERS.md#the-table). An earlier server ignores
points in the three new attributes. They stay in the row only if the database has PocketRealm's trigger `keep_other_attributes`.

### From a version without the raids for one player

1. Make the [two tables](COMPANIONS.md#the-two-tables), with the migration of the TypeScript server or else with
   [companions.sql](companions.sql). Servers that are running do not mind new tables.
2. Repeat the `GRANT` commands of [Roles and tables](#roles-and-tables).
3. Update the servers in any order. One that does not know these raids yet answers with 404, and the website then says so.

### From a version without scenes on the road

Without the tables of the [scenes](ROADS.md) this version plays as before, and nobody meets a scene. An earlier server
ignores the effects that a choice has on a zone. So in this order:

1. Make the tables and their trigger with PocketRealm's own migrations. Without them use [road_scenes.sql](road_scenes.sql),
   and the command [above](#from-a-version-with-the-shared-numbers) for the two new numbers. The file makes no scenes. They
   are in the migration `write_road_scenes`, which also runs alone.
2. Repeat the `GRANT` commands of [Roles and tables](#roles-and-tables).
3. Update every server of the world.
4. [Raise the two chances](ROADS.md#switching-it-on). Until then they are 0.

### From a version without announced attacks

This version fights by the original's rules until the two tables of the [announced attacks](ANNOUNCED.md) are there. An earlier
server ignores them. On its website monsters announce nothing, and a template plays only its steps. If a player saves new steps there,
the targets of the old ones are lost. So in this order:

1. Update every server of the world.
2. Make the tables with PocketRealm's own migration, `add_template_reactions_and_aims`. Without it use [template_parts.sql](template_parts.sql).
3. Repeat the `GRANT` commands of [Roles and tables](#roles-and-tables). From then on monsters announce their strong attacks.
   No server needs a restart.
4. Update the website. One from before PocketRealm's pull request 417 offers neither reactions nor targets, and one from before pull
   request 421 no moves by hand.

If the tables are there already, step 1 is enough.

### From a version without jewellery sets

Later versions count [jewellery sets](NUMBERS.md#jewellery-sets). Eight new numbers say what they give, and they begin at 0.

1. Update every server of the world together. An earlier one doesn't count the sets, and its `online check` calls the nine new pieces unknown.
2. PocketRealm's migration
   [`20270101220000_add_jewellery_sets`](https://github.com/Clar17y/PocketRealm/blob/main/packages/database/prisma/migrations/20270101220000_add_jewellery_sets/migration.sql)
   adds nine pieces of gear with their recipes and drops. Three of them are jewellery, and without these nobody can wear three pieces of Stone, Wind or Fortune.
   It also adds the rows of the eight numbers and sets them to what PocketRealm plays with.
3. In a database that no later original migrates, add the rows with the command [above](#from-a-version-with-the-shared-numbers) and set them like this:

```sql
UPDATE game_numbers SET value = chosen.value FROM (VALUES
    ('JEWELLERY_SET_CONSTANTS.MIGHT_SMALL_BONUS', 2), ('JEWELLERY_SET_CONSTANTS.MIGHT_BIG_BONUS', 6),
    ('JEWELLERY_SET_CONSTANTS.STONE_SMALL_BONUS', 6), ('JEWELLERY_SET_CONSTANTS.STONE_BIG_BONUS', 20),
    ('JEWELLERY_SET_CONSTANTS.WIND_SMALL_BONUS', 1), ('JEWELLERY_SET_CONSTANTS.WIND_BIG_BONUS', 4),
    ('JEWELLERY_SET_CONSTANTS.FORTUNE_SMALL_BONUS', 2), ('JEWELLERY_SET_CONSTANTS.FORTUNE_BIG_BONUS', 8)
) AS chosen(key, value) WHERE game_numbers.key = chosen.key;
```

4. Run `online check`.

### From a version without the endless dungeon

An earlier server answers 404 to the requests of the [dungeon](parts/battle/CONTRACT.md#the-endless-dungeon), and the website then
says that it is closed there. It ignores the three new tables. So the order doesn't matter:

1. Make the tables with PocketRealm's own migration, `add_endless_dungeon`. Without it use [dungeon.sql](trial/dungeon.sql).
2. Repeat the `GRANT` commands of [Roles and tables](#roles-and-tables).
3. Update the servers of the world, together or one after the other. All of them share the floors, the runs and the ranking. A
   TypeScript server needs PocketRealm's pull request 424. An older one pays other loot and counts a repeated bonus in full.
4. Update the website. One from before PocketRealm's pull request 414 has no way into the dungeon.

There is no switch. With this version and the tables the dungeon is open.

### From a version with the original's chests

Later versions fill the chest of an encounter site by [the monsters that were beaten](shared/ground/CONTRACT.md#who-fills-a-chest).
An earlier one still pays what the whole family has there, so beside it the loot depends on the server that opens the chest.
The database needs no change for that, and the order doesn't matter.

PocketRealm's migration
[`20270102140000_give_three_sites_their_own_chests`](https://github.com/Clar17y/PocketRealm/blob/main/packages/database/prisma/migrations/20270102140000_give_three_sites_their_own_chests/migration.sql)
gives Vermin in Cave Entrance, Goblins in Deep Mines and Treants in Ancient Grove rows of their own in `chest_drop_tables`.
Every version reads them at once. Without them these three camps pay with the materials of another zone, and a beaten
Cavern Beetle still leaves the pelt of a rat.

### Take over a world with outside services

1. Apply the original migrations through the pinned version and repeat the grants above. Include all 87 game
   tables, including the nine Discord tables and `push_subscriptions`. Keep account expiry, achievements,
   `premium_purchases` with provider identifiers, ticket history and Discord message and thread IDs together.
   A passing `online check` cannot confirm external settings or reconcile a provider account.
2. On a test copy block outgoing traffic, leave the optional keys, the webhook and `SHARED_WORLD` unset and keep both
   bots off. A restored subscription or pending notice can still point to a real player. Test delivery in a clean world
   with only test accounts, test tickets and a private guild.
3. Before the switch pause checkout, finish or reconcile outstanding sessions and record any undelivered events.
   Stop the old bot and API. Back up the final database and the runtime secrets separately.
   Keep the same Stripe account and point the destination at the new API. Check its signing secret.
   Preserve the VAPID pair, link secret, guild, role and channel IDs. Keep the bot and API internal keys equal.
   Restarting drops in-memory rate limits, cooldowns and claims. Old codes work only while unexpired
   and with the same link secret.
4. Start the new API alone, check login, purchase history, push status and an existing link.
   Compare any missed payments with saved sessions before redelivery. Inspect pending notices and unposted
   tickets before starting the bot. A restored copy can send them again. With a newly linked test member,
   check both roles and one opted-in notice before reopening traffic. On a return, switch the webhook back too.

### Back up and restore

Use `realm_owner` to back up the game tables and `rattle` together while the server runs.
Use matching PostgreSQL 16 `pg_dump` and `pg_restore` tools for this setup. For a private CA replace `system` with
`/etc/realm-ca.pem`. The dump contains players' email addresses and password hashes. Keep it as secret as the database.
Work in a new private directory. `umask 077` restricts permissions on new files only.

```sh
umask 077
pg_dump -Fc -f realm.dump 'postgresql://realm_owner:OWNER_PASS@db.example.org/realm?sslmode=verify-full&sslrootcert=system'
```

**Test a backup before you need it.** As the administrator make a second database:

```sql
CREATE DATABASE realm_copy OWNER realm_owner;
```

Restore the backup into `realm_copy`. Check that `DATABASE_URL` in `/etc/realm.env` points to `realm` on the same
host and port. The commands change only the database name in the copy of the settings. For a private CA add `-v`
to `docker run` as above. Both the restore and the read-only check must run and exit with 0.

```sh
umask 077
pg_restore --exit-on-error -d 'postgresql://realm_owner:OWNER_PASS@db.example.org/realm_copy?sslmode=verify-full&sslrootcert=system' realm.dump &&
sed -E 's|^(DATABASE_URL=[^?]*)/realm(\?.*)?$|\1/realm_copy\2|' /etc/realm.env > realm_copy.env &&
  test "$(grep -c '^DATABASE_URL=' realm_copy.env)" = 1 &&
  grep -Eq '^DATABASE_URL=postgres(ql)?://[^/?]+/realm_copy(\?|$)' realm_copy.env &&
  docker run --rm --env-file realm_copy.env realm-online check
```

If the restore failed, retry in an empty database. If it succeeded but the settings check failed, set a single
`DATABASE_URL` for `realm_copy` in `realm_copy.env` and repeat from `test`. Compare the player count, action count
and latest action time with the same backup snapshot. For a direct comparison pause writes before the dump
and keep them paused through the comparison.

```sql
SELECT (SELECT count(*) FROM players) AS players, count(*) AS actions, max(created_at) AS newest FROM activity_logs;
```

After a test, connect to another database as the administrator and run `DROP DATABASE realm_copy;`. Delete `realm_copy.env` too because it holds all the secrets.

To move play to a copy, stop the old bot and API first. Take a final dump, restore it into an empty database
and repeat the checks above. Review the service settings before starting timers and senders with the API.
As administrator grant `realm_game` permission to create schemas in `realm_copy`, then start the API
with `realm_copy.env`.

```sql
GRANT CREATE ON DATABASE realm_copy TO realm_game;
```

On another PostgreSQL create the roles first. Keep the signing key, or everybody has to log in again. Before you reopen
traffic, verify readiness, login and chat.

### Return to the original

Follow the [change of servers](#update-move-or-return) above, including the wait for the wheel and the Monday jobs.
Drain again and restart the original API with its own settings, Redis and the current game tables.
Use Prisma's TLS options above, `realm_game` for the running API and `realm_owner` for migrations. Set
`RESEND_API_KEY` before starting. Leave `rattle` alone. Restoring an older backup loses later writes.

Test the return on `realm_copy` with a separate empty Redis. Keep player traffic out of the test.
Block outgoing mail, payments, push and Discord traffic so the copy cannot contact real players or providers.
