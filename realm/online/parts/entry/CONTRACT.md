# Accounts and first page

The application answers three health requests. This crate handles fourteen auth routes, game bootstrap,
premium and notification requests. It accepts checked fields and claims. It uses the server clock for
lifetimes, a fresh random salt for each password, and independent randomness for each refresh ID
and mail link. Only digests of links and refresh tokens are persisted. The comparison program routes mail to a closed loopback port.

## State transitions

- Preparation loads the credential and drops the connection before bcrypt. The write rechecks
  the stored hash under an account lock. A stale check cannot overwrite a concurrent change.
- Registration and joining a season share character creation. The turn bank, fifteen skills,
  twelve equipment slots, shield, discoveries, starting nodes and encounter site are created in
  the character transaction when the corresponding templates exist. An unseeded world refuses
  registration. Switching characters or joining a season blocks renewal with old refresh
  tokens. They still authorize access until signed expiry.
- A session can outlive its account. If the account lookup fails, joining still checks the season
  and switching still checks the character. Email and password changes return 404 `NOT_FOUND`.
- A wrong password at login raises the account's private failure count up to six. Five failures
  block a correct login for the rest of the fifteen-minute window. A successful login clears the count.
- Access defaults to fifteen minutes and refresh to thirty days. At startup the application reads
  `ACCESS_TOKEN_TTL_MINUTES` and `REFRESH_TOKEN_TTL_DAYS`. Hosted servers require digits only
  and durations above zero and below 100 million days. The lab reads a positive decimal prefix
  and uses defaults for invalid or out-of-range values.
  Failure to sign either token rolls back the whole action, including rotation.
  The signed refresh and the stored expiry use the same lifetime. Only the
  stored time includes fractional seconds. A refresh deletes a live digest and
  inserts its successor together. Reuse before signed expiry returns 401 and leaves the
  successor usable. Expired refresh JWTs give 500.
  Malformed refresh JWTs return the recorded 500. Logout is idempotent. It revokes the player's live
  sessions only if the JWT verifies and logout deletes its row. Password changes and resets remove all refresh
  tokens for the account and revoke its live sessions. Revocation reaches sockets connected
  to the process that committed the change. A reset link works once. Verification consumes
  the link and grants at most one trial.
- Bootstrap starts in a read-only snapshot. `View` restarts it as a write to create missing slots,
  skill allocations or discoveries, or clear a stale encounter. If the current zone is missing,
  it also tries to set both the current zone and home town.
  The response includes the player, bank, skills, map, inventory, equipment, HP,
  resources, talents, buffs, cooldowns, zone events, crafting, combat templates and guild.
  Gear creates missing slots in the original order. Bag supplies the inventory counts and
  material totals. Events reads active events for the current zone only. Bootstrap returns
  full item and template fields, including stash and soulbound flags. Profile, talents,
  recipes, zone map, guild, cooldown and combat views await shared projections.
- Successful login and refresh schedule best-effort catch-up.
  The job checks for expired premium subscriptions at startup and hourly.
  It expires stale events and announces their end. It checks for boss and ambient spawns at most once a minute.
  During that minute the job stays read-only if no event needs expiring and the premium sweep is not due.
  The rounds service resolves due bosses separately and keeps the cooldowns across restarts.
  None of this work belongs to the account transaction.

## Counts in a shared world

With `SHARED_WORLD=1` failed sign-ins and reset letters count on all servers together, in the keys of the original
`login:lockout:ACCOUNT` (15 minutes) and `password-reset:email:ADDRESS` (one hour, only for confirmed addresses).
They are asked before the transaction. A wrong password then needs no transaction at all. A successful sign-in removes an
existing count after its commit.
If Redis does not answer, the own table counts as before. `trial/shared_world.py signing` checks both with two servers.

## Checks

Journey compares the registration response and 38 rows in 11 public tables. The off-hand
slot is updated last when the shield is equipped. At `d5ff6c61`, all 15 steps matched through travel,
exploration and combat, including the stored fight log. At that revision, `unseeded` matched both no-zone
responses and both Vex configuration errors. Auth covers account responses and refusals.
The bootstrap trial restores the state before the first page and before both
premium status requests in admin. It compares each response and checks that all 87 public
tables stay unchanged. The session and presence trials check that a refusal leaves chat
usable and a friend stays online until the last device leaves. Rotation, stale_password
and lockout cover competing refreshes, lost commit replies, stale comparisons and expiry
of the failure window.
The lifetimes trial checks signed and persisted expiration on registration and rotation.
The entry trial cuts the registration connection on either side of COMMIT and races two
processes with one reset link. It checks the winning password and the winning process's sockets.
The proof clauses cover the defaults. Settings, database behavior and HTTP parity are trial claims.

As in the original, the access path checks the signature and the expiry of a token but not its kind. So
a refresh token also authorizes requests until its signed expiry, 30 days by default, even after a
rotation, a logout, a change of the password or a password reset. This is a risk for public deployment.
It stays because both versions have to give the same answers. Changing `JWT_SECRET` invalidates
old tokens only on processes using the new key. Restart every server with it. The mail trial
checks `GET /api/v1/turns` with four old refresh tokens. The issuing server accepts all four.
A second server with a different key rejects them.

## Outside services without keys

Push status checks whether the signed-in player has any subscription. It returns the public VAPID key, or null when sending is disabled.
Players can still add, update and remove subscriptions by endpoint while sending is disabled.
Purchases appear newest first for that player.
Without a Stripe key, checkout looks up the player and confirm validates the session ID before the configuration error.
With a key the [application](../../app/CONTRACT.md) handles both provider calls.
When payments are enabled an administrator can read the same history for a named character.
The [Discord part](../discord/CONTRACT.md) handles link status and claims.

## Email links

Registration and address changes can create 24-hour verification links even without mail. Delivery
and resend require `RESEND_API_KEY`. Resend replaces the link only for unverified accounts.
`forgot-password` issues up to three reset links per address in the hour from the first exact match
for a verified account. It counts addresses in lowercase. Its reply is the same for every address.
Each reset link replaces its predecessor and lasts an hour. The database stores only the SHA-256 digest of
the 32 random bytes encoded as hexadecimal text. The [sender](../../mail/CONTRACT.md) receives
the matching plaintext only once the transaction is known to have committed.
During registration a permanent database refusal of the verification link leaves the account, character
and session intact. No letter is queued for that link. Resends and address changes still require the link.

A change of the address or of the password leaves an open reset link valid until it expires. This
weakness of the original stays for the comparison. A newer reset link for the account replaces the old one.

Without a key, registration and changing the address still work. After guards and validation,
`POST /api/v1/auth/resend-verification` and `POST /api/v1/auth/forgot-password` return 503
`EMAIL_NOT_CONFIGURED` ("This server sends no mail.") before any account lookup or visit.
The answer cannot reveal whether an address exists or is verified.

On the host, run `online link verify NAME` or `online link reset NAME` with the same DATABASE_URL,
database TLS settings and APP_URL as the server. Without a valid APP_URL they change nothing. These
commands need the private receipt table installed at server startup. A successful command prints the
link once. Treat it as a secret. Reset confirms the address in that transaction without granting a
trial. A missing player, a bot, a name shared by different accounts or a database failure gives one
diagnostic and exit status 1.
