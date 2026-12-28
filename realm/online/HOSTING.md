# Host PocketRealm

Use **one API process per world**. It runs timers, queues, limits, presence and Socket.IO locally. A second
one may only overlap for the seconds of [an update](#update-move-or-return). No Redis is needed.
Players can read existing Discord links and purchases and change push subscriptions. They cannot link Discord accounts,
make payments or receive push notifications. Verification and password resets need a mail service or a private handoff.

We followed the steps below with Docker and PostgreSQL 16 on a network without internet, with a stand-in for the mail
service. We skipped the manual build, `npm ci`, the server without Docker and the website on Vercel.
**We have not tested this server on Render, Neon or Vercel.** The original ran there. The advice below draws on the
providers' documentation and the original's deployment guide.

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

For Docker, put the CA bundle of the build machine beside the program. Debian and Ubuntu have it in the package
`ca-certificates`. The named build context needs BuildKit, the default since Docker 23.

```sh
install -m 0644 /etc/ssl/certs/ca-certificates.crt realm/online/hosting/ca-certificates.crt
docker build --build-context realm=realm -t realm-online realm/online/hosting
```

The image starts empty and the build downloads nothing. It contains the executable, the public CA bundle, the Apache
licence and the notice. The context is only `realm/online/hosting`, and its `.dockerignore` lets nothing but the program
and the CA bundle in. The named context `realm` has the licence and the notice. The build of the image cannot establish
which sources produced the program, so use the fresh build above. Git ignores both files. For each update repeat all
commands, because the CA bundle gets old too.

## Prepare PostgreSQL

Use PostgreSQL 16 with PL/pgSQL enabled, TLS 1.3 and password login. Choose Neon's direct hostname
without `-pooler` for long-lived sessions. The server keeps one connection per worker and one for its health check.
Each password thread opens one more while it reads. That is up to 11 with the defaults and twice as many during
an update. Timers query even an idle world. Transaction pooling is unsupported, even with `KEPT_STATEMENTS=0`.
That setting disables statement caching. Each connection sets timeouts and the UTC time zone once per session.

### Certificate of the database

With TLS the server always checks the certificate of the database and the host name in it. A public certificate of a
hosting service needs no further setting if its CA is in the installed bundle. For your own database make a CA and sign a
separate certificate with it. The server rejects a certificate that is its own CA. It also rejects Ed25519 keys.
RSA with 2048 to 4096 bits and ECDSA with P-256 or P-384 work.

```sh
openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=Realm CA" -keyout ca.key -out ca.pem
openssl req -newkey rsa:3072 -nodes -subj "/CN=db.example.org" -keyout server.key -out server.csr
printf 'subjectAltName=DNS:db.example.org\nbasicConstraints=critical,CA:FALSE\n' > server.ext
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 825 -extfile server.ext -out server.crt
```

PostgreSQL gets `server.crt` as `ssl_cert_file` and `server.key` as `ssl_key_file`. Leave its `ssl_ca_file` empty.
With it PostgreSQL asks for a client certificate, and the game server can't connect. The server, Prisma and `psql` get
`ca.pem`. Copy it to `/etc/realm-ca.pem` on each machine that needs it. Keep `ca.key` offline.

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

In the original PocketRealm checkout at `49b2bb4e` with Node 22+, set Prisma's two addresses to the direct URL of
`realm_owner`. Prisma has its own TLS options. Without `sslaccept=strict` it takes any certificate, even with
`sslmode=verify-full`. For a private CA append `&sslcert=/etc/realm-ca.pem`. Check the exit status of `npm` because `.npmrc` sets
`loglevel=silent`. The result is the 87 game tables.

```sh
export DATABASE_URL='postgresql://realm_owner:OWNER_PASS@db.example.org/realm?sslmode=require&sslaccept=strict'
export DIRECT_DATABASE_URL="$DATABASE_URL"
npm ci && npm run db:generate && npm run db:migrate:deploy
```

**Only on a new database** fill them once with zones, items and bots:

```sh
npm run build -w packages/shared && npm run db:seed
```

Then run this in the database `realm` as `realm_owner`, and once more after new migrations:

```sql
GRANT CREATE ON DATABASE realm TO realm_game;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO realm_game;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO realm_game;
CREATE INDEX IF NOT EXISTS rattle_encounter_sites_source_log_id ON encounter_sites(source_log_id);
CREATE INDEX IF NOT EXISTS rattle_player_equipment_item_id ON player_equipment(item_id);
```

The server needs no other rights. Startup installs missing private tables in the schema `rattle`, which it owns.
Season merges need the two indexes. If one is missing, startup builds it. For that the server's role needs the rights
of the table's owner and `CREATE` on its schema. Without the owner's rights startup stops and names the missing indexes.
With them but without `CREATE` it stops with `Cannot install missing private tables.`
Build both indexes in advance on a large database. Both can stay when switching back.

### Database distance

Place the database in the **same region** as the server. Aim for a round trip of **2 ms or less**
on an open connection under load. Measure repeated small queries from the server host, and test full rounds
before opening the world. The average latency that this prints is about the round trip:

```sh
echo 'SELECT 1;' | pgbench -n -T 10 -f - 'postgresql://realm_game:GAME_PASS@db.example.org/realm?sslmode=verify-full&sslrootcert=system'
```

The worker normally allows 15 seconds from arrival. It reserves 5.5 seconds for each database call,
including COMMIT, so the last call must start within about **9.5 seconds**. Queries run in sequence.
These [measurements](trial/STATEMENTS.md) include transaction control. The estimates count only
network time for the whole request at a steady 20 ms per statement.

| Request | Statements | Network time at 20 ms |
|---|---:|---:|
| Boss round, 40 fighters | 302 | 6.04 s |
| Boss round, 64 fighters | 470 | 9.40 s |
| Boss round, 40 fighters who all sign up again | 424 | 8.48 s |
| Boss round, 64 fighters who all sign up again | 664 | 13.28 s |
| Expedition, 64 members clearing room one | 1428 | 28.56 s |
| Season merge, one character | 43 | 0.86 s |
| Season merge, two characters | 64 | 1.28 s |
| Season merge, three characters | 85 | 1.70 s |

For that expedition, even **7 ms** per round trip exceeds the budget before COMMIT.
At 2 ms its network time is about 2.86 seconds, leaving time for queueing, locks, SQL and combat.
The largest boss round with automatic renewals exceeds the budget at 15 ms. If the database refuses one
of these renewals, the round repeats them one by one and takes about half as many statements again.
Other fights can cost more. The measured merges added 21 statements per character with an existing
ranking board and no items to move. Each transfer commits separately. After six seconds the merge
stops starting new transfers. Repeat the request if characters remain.

### How big a machine

Our [measurements](../../online/reference/measurements/README.md) used `standstill` with a fixed clock, no periodic jobs
and `CONNECTIONS=16384`. Each simulated player had a live connection and clicked about every five seconds.
We chose that pause. We expect twice as many clicks per player to cut capacity roughly in half.
In both runs at least 95% of planned requests had to finish in under 500 ms from their scheduled time.
At least 99.9% had to return HTTP 200. PostgreSQL ran alongside the server without a limit of its own.
We tried no larger crowds. The labels 512 MB and 2 GB below stand for limits of 512 MiB and 2 GiB respectively.

| Server | People at the same time | Memory of the program | Processor time of PostgreSQL |
| --- | ---: | ---: | ---: |
| Half a processor, 512 MB | 1,200 | 18 MiB | 2.4 times the server's |
| One processor, 2 GB | 2,400 | 22 MiB | 1.9 times the server's |

The memory leaves out what the system needs and the files that it keeps. A rented processor can be slower than ours, so plan
with half of these numbers and watch the load.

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
| `EMAIL_FROM` | `noreply@pocketrealm.gg` | `game@example.org` on a verified domain |
| `APP_URL` | required for mail and `./online link` | `https://play.example.org`, the website's origin without a slash at the end |
| `RESEND_URL` | `https://api.resend.com/emails` | Keep this endpoint. It receives the key |
| `SSL_CERT_FILE` | `/etc/ssl/certs/ca-certificates.crt` | `/run/mail-ca.pem` for mail only |

Write the settings into a file that only you can read, such as `/etc/realm.env`, one `NAME=value` per line and without quotes.

URL-encode credentials. The server takes the options `sslmode`, `sslrootcert` and `channel_binding` and refuses all others,
also those of Prisma. `require`, `verify-ca` and `verify-full` all check the certificate and the name. The default CA file is
`/etc/ssl/certs/ca-certificates.crt`. For a private CA append `&sslrootcert=/etc/realm-ca.pem`. Add `&channel_binding=require` for
SCRAM channel binding.

A wrong setting stops the start with exit 2, and the message says what the setting needs. Startup finds a name with one
wrong letter too, but not every misspelled name. Without a mail key it doesn't check the other mail settings.
If the first connection to the database fails, the message has the reason, such as a wrong password or a certificate
that does not fit. The log of PostgreSQL can say more.

An open page of the website holds one live connection, so the default allows up to 3,584 open pages. Each connection
is an open file for the system. If the limit for those is too low, startup says `The system allows too few open files.` and
takes fewer connections, or stops if fewer than eight are left. Raise the limit to twice `CONNECTIONS`. For the default
that is `LimitNOFILE=8192` in a systemd unit, `ulimit -n 8192` in a shell whose hard limit allows it, or
`--ulimit nofile=8192:8192` for Docker where its default is lower. With fewer `CONNECTIONS` lower `PER_ADDRESS` too, or
one address can take most of them.

Keep secrets out of builds. Leave test switches off. `ONLINE_TRIAL` defaults to `0`. Only the replay program reads
`REFERENCE_DEGRADED` and `REFERENCE_DRAINING` (unset by default, `1` simulates each condition).

### Weaknesses kept from the original

- A refresh token also works as an access token until it expires, 30 days by default. A rotation, a logout,
  a change of the password or a password reset doesn't stop that. If one is stolen, restart with a
  new `JWT_SECRET`. This ends all sessions of everybody at once.
- An open reset link stays valid for up to an hour, even after a change of the address or the password.
  A newer reset link for the same account replaces it.

## Start and connect

With Docker write `docker run --rm --env-file /etc/realm.env realm-online` in place of `./online`. For a private CA add
`-v /etc/realm-ca.pem:/etc/realm-ca.pem:ro` before the name of the image. The server runs as user 65532, who has to be able to
read that file. Without Docker install the CA bundle on the host, put the settings into the environment and run
the program unprivileged from `realm/online/hosting`.

1. Run `./online check` with the database settings. It reads one snapshot without installing anything.
   Exit 0 means the stored checks passed, 1 means incompatible rows or schema, 2 means incomplete.
   Fix reported rows on a copy first. The check covers stored limits and catalogues.
   The check counts all worn items, including broken ones. Duels and health calculations skip broken items.
   For `player_equipment.attack` a duel returns 500 when the attack bonus exceeds 1,000.
   For `player_equipment.health` health calculations fail when the health bonus exceeds 65,535.
   A repair can put either bonus over the limit. Run the check again after editing items by hand.
2. Allow **only the HTTPS proxy** to reach the HTTP port. Forward upgrades and long polling. Both can be silent for
   25 seconds, so let the proxy wait longer than that. The server closes an idle connection after 75 seconds, so let the
   proxy give it up earlier.
   The proxy has to add the address of the client at the end of `X-Forwarded-For` or to replace the header with it. Limits
   count for this address, or for that of the proxy if there is none. IPv6 shares a /56. Direct access would allow spoofing.
   Behind several proxies in a row each adds one address, and `TRUST_PROXY` is their number. Each of them may take connections
   **only from the one before it**. Whoever reaches a later one directly can make up an address, and the test below doesn't
   notice that.
3. Start the server. Publish no port. With `HOST=0.0.0.0` and the default port, point the proxy on the same Docker
   network at `http://realm:4000`.

   ```sh
   docker network inspect realm > /dev/null 2>&1 || docker network create realm
   docker run -d --name realm --network realm --restart unless-stopped --stop-timeout 30 --env-file /etc/realm.env realm-online
   ```

   On Render run the image as one Web Service. Render can't build it from Git, because a checkout lacks the program and
   the CA bundle that the `Dockerfile` copies. So push the built image to a private registry.

   Monitor `/health/live`. Wait for `/health/ready` to return 200 before routing traffic. Then test the number of proxies:

   ```sh
   left() { curl -sS -D - -o /dev/null "$@" https://api.example.org/api/v1/turns | grep -i ratelimit-remaining; }
   for i in 1 2 3 4 5 6 7 8 9 10; do left; done
   left -H 'X-Forwarded-For: 192.0.2.1'
   left -H 'X-Forwarded-For: 192.0.2.2'
   ```

   Each number has to be lower than the one before, down from 119, also the last two. If one of the first ten isn't,
   `TRUST_PROXY` is too low: the server counts for a proxy with several addresses. If only the last two are 119 again, it is
   too high: the server believes made-up addresses. Then run it from another network, such as a phone's. The count has to
   start again at 119. If it goes on, `TRUST_PROXY` is too low or the proxy adds no `X-Forwarded-For`, and all players share
   one limit. After 60 seconds or a restart of the server the count starts again too, so repeat a result that surprises
   you. IPv6 addresses count together if their first 56 bits are the same. Do this on Render in any case: we don't know
   how many addresses it adds.
4. Set **`NEXT_PUBLIC_API_URL=https://api.example.org` before building** the original website for HTTP
   and sockets. Use the website origin for `CORS_ORIGINS`. Rebuild after URL changes.
   On Vercel use `apps/web` with monorepo access. Start the build manually because the pinned
   `vercel.json` sets Git `deploymentEnabled` to false.
   On Linux run `npm run build:web` then `PORT=3002 npm run start -w apps/web` from the original root.

The log includes the selected level and higher levels. A failed start and command diagnostics always give a reason.
At `info` the first line reads `PocketRealm 0.1.0` or gives the nonblank `APP_VERSION` in its place.
The server also announces the listener, disabled mail and shutdown at this level.
`Guild disbanded guild=ID leader=ID` appears at `info` once the database confirms the deletion. A reduced connection limit is a warning.
At `warn`, `warning invalid boss JSON COLUMN` names a discarded column without its contents.
At `error`, `optional step refused SQLSTATE FIXED_SQL` reports a rejected step that the transaction can skip.
`ranking read refused SQLSTATE FIXED_SQL` means that visitors see an older page of a ranking.
Both include at most 120 characters of the fixed statement, without parameter values.
A failed round reports `background KIND/ID STATUS retry=Ns`. An older weekly job closed without a payout
reports `background weekly-piece/JOB 500 closed`. Both use `error`.
At `error` it reports answers from 500 on, failed background actions, mail failures and the final mail drop count.
This includes `RESULT_UNKNOWN` when a change may have been saved without an answer from the database.
A line such as `TIME REQUEST-ID GET /api/v1/turns 499 CLIENT_LEFT - -` means the peer closed its sending side
before the server had a reply. This is an error in the log only. The action can still be saved.
The server omits player names, messages and addresses.
Read the log with `docker logs realm`. If the website says `Network error` although `/health/ready` answers 200, look for
`door origin` there: the origin of the website is missing in `CORS_ORIGINS`. Without such lines check the API address
that was built into the website and whether the browser can reach it. The website says `Too many requests` for every
answer 429. If many players get it at the same time, the proxy doesn't add their addresses or `TRUST_PROXY` is too low,
and all share the 120 requests per minute of one address.

Without a sender, set `APP_URL` and run `./online link verify NAME` or `./online link reset NAME`
in a private terminal after startup. Use the exact character name. Verify ownership and the email address first.
The reset command marks the email verified immediately. Give the link only to the owner. A verification link
is valid for 24 hours, a reset link for one.
Mail delivery is best effort. `Mail: 403` in the log means that the service refused a letter with this status, `Mail: 0`
that it gave no usable answer. SIGTERM discards queued mail, and `Mail dropped:` at the end counts it. A service that is
silent can stretch the stop to the full 20 seconds. The first eligible reset request starts a one-hour window
for that email address. The server queues at most three reset letters for it in that window.

## Update, move or return

`online` drains for up to 20 seconds after SIGTERM. Exit 0 means that all database workers
stopped, exit 1 that at least one was still running. Give it 30 seconds before a forced stop. Docker alone gives it
10 seconds or less, so keep `--stop-timeout 30`.
For an update build the new image, stop the old container, look at its end and start the new one as above:

```sh
docker stop realm
docker inspect -f '{{.State.ExitCode}}' realm
docker logs --tail 5 realm
docker rm realm
```

A host such as Render starts the new process before it stops the old one. The rows stay
right, because every action locks what it changes. For those seconds presence, live messages and the
limits per address are split between the two. That is no danger. To avoid it, stop the old process
and wait for its exit before starting the new one.

When you change between this server and the original, **never** let the two overlap. Finish fights and collect
pending loot first. Redis sessions and private tables do not transfer between implementations.
This query counts unexpired private records. Pending loot expires after 10 minutes, cached expedition fighter
stats after 2 hours and room fights after 84 hours. Check `boss_encounters` and `guild_expeditions` separately
for open fights.

```sql
WITH clock AS (SELECT extract(epoch FROM now()) * 1000 AS ms)
SELECT (SELECT count(*) FROM rattle.room_fights WHERE expires_ms > ms) AS room_fights,
       (SELECT count(*) FROM rattle.expedition_fights WHERE expires_ms > ms) AS expedition_fights,
       (SELECT count(*) FROM rattle.pending_loot WHERE expires_at > ms) AS pending_loot
FROM clock;
```

Pause new requests at the proxy, wait for outstanding replies, stop the old server and wait for its exit before
starting the other. Check saved state before retrying a lost reply.

When taking over a database, run `./online check` on a copy first. It also names bosses other than Alpha Wolf or
Ancient Spirit, more than 64 signups in a boss round and missing or unknown expedition themes.
An unsupported boss or too many signups can stall a fight and block the next boss. Ask an administrator to cancel affected events.
An expedition with a missing room or an unknown theme ends as failed when the next step is due.
The original plays on with an unknown theme until the group loses.
Ask a leader or officer of the guild to abandon affected expeditions still recruiting or in progress.
Correct the reported rows and rerun the check.

### Back up and restore

Use `realm_owner` to back up the game tables and `rattle` together while the server runs.
Use `pg_dump` from the same PostgreSQL major version or a newer one. For a private CA replace `system` with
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
pg_restore --exit-on-error -d 'postgresql://realm_owner:OWNER_PASS@db.example.org/realm_copy?sslmode=verify-full&sslrootcert=system' realm.dump
sed -E 's|^(DATABASE_URL=[^?]*)/realm(\?.*)?$|\1/realm_copy\2|' /etc/realm.env > realm_copy.env &&
  test "$(grep -c '^DATABASE_URL=' realm_copy.env)" = 1 &&
  grep -Eq '^DATABASE_URL=postgres(ql)?://[^/?]+/realm_copy(\?|$)' realm_copy.env &&
  docker run --rm --env-file realm_copy.env realm-online check
```

If the check did not run, set a single `DATABASE_URL` for `realm_copy` in `realm_copy.env` and repeat from `test`.
Compare the player count, number of logged actions and time of the latest logged action in both databases.

```sql
SELECT (SELECT count(*) FROM players) AS players, count(*) AS actions, max(created_at) AS newest FROM activity_logs;
```

`DROP DATABASE realm_copy;` removes the copy again. Delete `realm_copy.env` too, because it has all secrets of the server.
To play on with the copy instead, grant `realm_game` the right to create schemas in the new database.
Startup runs `CREATE SCHEMA IF NOT EXISTS rattle`. Run this as the administrator, then start with `realm_copy.env`.

```sql
GRANT CREATE ON DATABASE realm_copy TO realm_game;
```

On another PostgreSQL create the roles first. Keep the signing key, or everybody has to log in again. Before you reopen
traffic, verify readiness, login and chat.

### Return to the original

Drain again and restart the original API with its own settings, Redis and the current game tables.
Its database address needs Prisma's options from above, the role `realm_game` is enough, and it doesn't start without a
`RESEND_API_KEY`. Leave `rattle` alone. Restoring an older backup loses later writes.

Test the return on `realm_copy` with a separate empty Redis. Keep player traffic out of the test.
Block outgoing mail and push notifications so the copy cannot contact real players.
