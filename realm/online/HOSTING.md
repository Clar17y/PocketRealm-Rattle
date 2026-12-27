# Host PocketRealm

Use **one API process per world**. It runs timers, queues, limits, presence and Socket.IO locally. A second
one may only overlap for the seconds of [an update](#update-move-or-return). No Redis is needed.
Discord, payments and push are unavailable. Verification and password resets need a mail service or a private handoff.

## Build on x86-64 Linux

You need Bazel 9.3.1 and Rattle `3237c149` bootstrapped in `deps/rattle`. [Steps 1 and 2 of the README](../../README.md#reproduce-from-source)
prepare both. The compiler needs several hours once and about 32 GiB of memory. Build on a machine without your keys and
passwords. From the repository root, check the [third-party code](../foreign/openrattle/README.md) before compiling.
Bazel alone skips that check. Stop on any failure.

```sh
python3 -B realm/checks/foreign.py realm/foreign/openrattle &&
  bazel build //realm/online/app:online &&
  install -m 0555 bazel-bin/realm/online/app/online realm/online/hosting/online
```

`install` also replaces the read-only copy of an earlier build, where `cp` would fail.

For Docker, put the CA bundle of the build machine beside the program. Debian and Ubuntu have it in the package
`ca-certificates`. Use BuildKit, the default since version 23.

```sh
install -m 0644 /etc/ssl/certs/ca-certificates.crt realm/online/hosting/ca-certificates.crt
docker build --build-context realm=realm -t realm-online realm/online/hosting
```

The image starts empty and the build downloads nothing. It contains the executable, the public CA bundle, the Apache
licence and the notice. The context is only `realm/online/hosting`, and its `.dockerignore` lets nothing but the program
and the CA bundle in. The named context `realm` has the licence and the notice. The build of the image cannot establish
which sources produced the program, so use the fresh build above. Git ignores both files. For each update repeat all commands,
because the CA bundle gets old too.

## Prepare PostgreSQL

Use PostgreSQL 16 with PL/pgSQL enabled, TLS 1.3, password login and a trusted certificate. Choose Neon's direct hostname
without `-pooler` for long-lived sessions. Allow connections for workers, password threads and maintenance.
Timers query even an idle world. Transaction pooling is unsupported, even with `KEPT_STATEMENTS=0`.
That setting disables statement caching. Each connection sets timeouts and the UTC time zone once per session.

In the original PocketRealm checkout at `49b2bb4e` with Node 22+, set Prisma's `DATABASE_URL` and
`DIRECT_DATABASE_URL` to the direct URL. Run `npm ci`, `npm run db:generate`, then
`npm run db:migrate:deploy` for the 87 game tables. **Only on a new database** run `npm run db:seed` once.

### Database distance

Place the database in the **same region** as the server. Aim for a round trip of **2 ms or less**
on an open connection under load. Check from the server host. Measure repeated small queries
and test full rounds before opening the world.

The worker normally allows 15 seconds from arrival. It reserves 5.5 seconds for each database call,
including COMMIT, so the last call must start within about **9.5 seconds**. Queries run in sequence.
These [measurements](trial/STATEMENTS.md) include transaction control. The estimates count only
network time for the whole request at a steady 20 ms per statement.

| Request | Statements | Network time at 20 ms |
|---|---:|---:|
| Boss round, 40 fighters | 300 | 6.00 s |
| Boss round, 64 fighters | 468 | 9.36 s |
| Expedition, 64 members clearing room one | 1428 | 28.56 s |
| Season merge, one character | 43 | 0.86 s |
| Season merge, two characters | 64 | 1.28 s |
| Season merge, three characters | 85 | 1.70 s |

For that expedition, even **7 ms** per round trip exceeds the budget before COMMIT.
At 2 ms the network takes about 2.86 seconds, leaving time for queueing, locks, SQL and combat.
Other fights can cost more. The measured merges added 21 statements per character with an existing
ranking board and no items to move. Each transfer commits separately. After six seconds the merge
stops starting new transfers. Repeat the request if characters remain.

## Set the server environment

| Variable | Default | Example |
| --- | --- | --- |
| `DATABASE_URL` | required | `postgresql://game:PASS@db.example.org/realm?sslmode=verify-full` |
| `ALLOW_INSECURE_DATABASE` | 0 | 1 permits plaintext. Use only on a private network with `sslmode=disable` |
| `JWT_SECRET` | required | Generate once with `openssl rand -hex 32`. Minimum 32 characters |
| `NODE_ENV` | required | `production` |
| `CORS_ORIGINS` | required, falls back to `CORS_ORIGIN` | `https://play.example.org` or comma-separated origins, each as the browser sends it: small letters, no path, no `:443` |
| `TRUST_PROXY` | required | 1 confirms the isolation below |
| `HOST` | 127.0.0.1 | `0.0.0.0` on Render or inside a protected container |
| `PORT` | 4000 | 10000 or the port Render supplies |
| `WORKERS` / `PASSWORD_THREADS` | 8 / 2 | 4 workers (1 to 256) / 1 password thread (1 to 64) |
| `PLACES` / `KEPT_STATEMENTS` | 2048 / 512 | 1024 queued actions / 0 disables statement caching |
| `PER_ADDRESS` / `LIVE_OPENINGS` | 256 / 10 | 128 connections / 5 new live sessions per second per address |
| `RANKING_SECONDS` | 60 | 300 keeps rankings for five minutes (0 to 900). 0 calculates each one, for the comparison with the original |
| `ACCESS_TOKEN_TTL_MINUTES` / `REFRESH_TOKEN_TTL_DAYS` | 15 / 30 | 10 minutes / 7 days |
| `RESEND_API_KEY` | unset, no mail | Set the sending key as a runtime secret to enable Resend |
| `EMAIL_FROM` | `noreply@pocketrealm.gg` | `game@example.org` on a verified domain |
| `APP_URL` | required for mail and `./online link` | `https://play.example.org`, the website's origin without a slash at the end |
| `RESEND_URL` | `https://api.resend.com/emails` | Keep this endpoint. It receives the key |
| `SSL_CERT_FILE` | `/etc/ssl/certs/ca-certificates.crt` | `/run/mail-ca.pem` for mail only |

URL-encode credentials. Omit Prisma pool options. The default CA file is `/etc/ssl/certs/ca-certificates.crt`. For a private CA
append `&sslrootcert=/run/ca.pem`. Add `&channel_binding=require` for SCRAM channel binding.
Keep secrets out of builds. Leave test switches off. `ONLINE_TRIAL` defaults to `0`. Only the replay program reads
`REFERENCE_DEGRADED` and `REFERENCE_DRAINING` (unset by default, `1` simulates each condition).

### Weaknesses kept from the original

- A refresh token also works as an access token until it expires, 30 days by default. A rotation, a logout,
  a change of the password or a password reset doesn't stop that. If one is stolen, restart with a
  new `JWT_SECRET`. This ends all sessions of everybody at once.
- An open reset link stays valid for up to an hour, even after a change of the address or the password.
  A newer reset link for the same account replaces it.

## Start and connect

1. Run `./online check` with the database settings. It reads one snapshot without installing anything.
   Exit 0 means the stored checks passed, 1 means incompatible rows or schema, 2 means incomplete.
   Fix reported rows on a copy first. The check covers stored limits and catalogues.
2. Allow **only the HTTPS proxy** to reach the HTTP port. Forward upgrades and long polling.
   Replace incoming `X-Forwarded-For` with the client IP. Limits use the last address or the socket peer
   if missing or invalid. IPv6 shares a /56. Direct access would allow spoofing.
3. Run `./online` unprivileged or run the image as one Render Web Service. Its database role needs
   `SELECT`, `INSERT`, `UPDATE` and `DELETE` on the game tables, `USAGE` on their sequences and `CREATE` on
   the database. It owns the private `rattle` schema, where startup installs missing tables.
   Season merges need two indexes on the original tables. Startup builds a missing one if the role owns
   the table. Otherwise it stops and names the index, and the owner of the tables has to run these two
   statements first. For a large database do that in any case. Both can stay when switching back.

   ```sql
   CREATE INDEX IF NOT EXISTS rattle_encounter_sites_source_log_id ON encounter_sites(source_log_id);
   CREATE INDEX IF NOT EXISTS rattle_player_equipment_item_id ON player_equipment(item_id);
   ```

   Monitor `/health/live`. Wait for `/health/ready` to return 200 before routing traffic.
4. Set **`NEXT_PUBLIC_API_URL=https://api.example.org` before building** the original website for HTTP
   and sockets. Use the website origin for `CORS_ORIGINS`. Rebuild after URL changes.
   On Vercel use `apps/web` with monorepo access. Start the build manually because the pinned
   `vercel.json` sets Git `deploymentEnabled` to false.
   On Linux run `npm run build:web` then `PORT=3002 npm run start -w apps/web` from the original root.

Without a sender, set `APP_URL` and run `./online link verify NAME` or `./online link reset NAME`
in a private terminal after startup. Use the exact character name. Verify ownership and the email address first.
The reset command marks the email verified immediately. Give the link only to the owner.
Mail delivery is best effort. SIGTERM discards queued mail. Check the dropped count on shutdown.

## Update, move or return

`online` drains for up to 20 seconds after SIGTERM. Give it longer before a forced stop.
For an update, a host such as Render starts the new process before it stops the old one. The rows stay
right, because every action locks what it changes. For those seconds presence, live messages and the
limits per address are split between the two. That is no danger. To avoid it, stop the old process
and wait for its exit before starting the new one.

When you change between this server and the original, **never** let the two overlap. Finish fights and collect
pending loot first. Redis sessions and private tables do not transfer between implementations. Pause new requests at the
proxy, wait for outstanding replies, stop the old server and wait for its exit before starting the other.
Check saved state before retrying a lost reply.

When taking over a database, run `./online check` on a copy first. Look for bosses other than Alpha Wolf or
Ancient Spirit, more than 64 signups in a boss round and missing or unknown expedition themes.
These can stall a fight and an open boss can block the next one. Have an administrator cancel affected
events or abandon affected expeditions, correct the reported rows and rerun the check.

Back up the database. Reuse it or restore into an empty database. Keep the signing key. Run the check,
start the replacement and verify readiness, login and chat before reopening traffic. To switch back, drain again and restart
the original API with its own settings, Redis and the current game tables. Leave `rattle` alone.
Restoring an older backup loses later writes.
