# Run the game as its host: desk, reports, notices and figures

Port the operator side of the original to the private group game: the [administrator routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin.ts) with their [services](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/admin) and [guard](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/admin.ts), the [support tickets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/supportTicketService.ts) with their [redaction](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/supportTicketRedaction.ts), the [health pages](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/health.ts), the [latency figures](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/apiLatencyMetricsService.ts), the [notifications](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/playerNotifier.ts), [Champion time](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/premiumService.ts) and the [jobs started with the server](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/index.ts). The game stays one local process for 2 to 64 invited members. It calls no outside service. Where the original calls one, the decision is kept and its result is shown locally.

## Who the administrator is

The original stores a role with each account and reads it again from the database for every administrator request, so that a withdrawn role stops at once. The accounts feature of this edition has no stored role: the group trusts its host, who owns the save directory and reads the terminal. This feature keeps that single idea. **The host is the only administrator.**

- At every start the terminal prints one host code next to the invitations. Entering it on the host page opens a host session with its own random cookie and form token. A new sign-in with the code ends the previous host session. A restart ends it too.
- A host session is no member session and a member session is no host session. Every host page and every host action checks the host cookie against the one session in memory, then the form token, on each request. Nothing a member holds, copies or guesses about addresses and forms passes that check, because the answer never depends on the form or the address.
- A request without a valid host session gets the same refusal for every host address, whether the address exists or not.
- The host has no character. Each action that changes a character names the member it is for. In the original nearly every action changes the administrator's own character. That was a tool for its developers and has no use for a host without a character.

## Order of checks for a host action

1. Host session. Otherwise `HOST_REQUIRED` (the original answers 403 `FORBIDDEN`, "Admin access required").
2. Form token. Otherwise `HOST_REQUIRED`.
3. The form's revision of the desk. Otherwise `STALE_FORM`. A repeated or old form therefore never acts twice.
4. The fields: every number inside the limits of the original. Otherwise `INVALID_FORM` (original: 400 `VALIDATION_ERROR`).
5. The target: an enrolled member, a known item, zone, skill. Otherwise `NOT_FOUND`.
6. The result: the changed character must be a valid save of at most 65,536 bytes. Otherwise the code of the rule that refuses it, and nothing changes.

## Audit

The original writes an activity log row `admin_action` with the action and its details **after** the change, outside its transaction, except for the Champion grant. A failure between the two leaves a change without a record. Here the record comes first:

1. The desk file stores the decision: serial number, time, action, target, details, and the exact bytes of the character before the change.
2. The character file is replaced.
3. The desk file moves the decision into the log.

After an interruption the next start looks at the character file. Equal to the stored bytes: step 2 is repeated. Equal to the stored result: only step 3 remains. Anything else stops the game with `SAVE_CONFLICT`. A decision is therefore applied exactly once, and no character change exists without its record. Serial numbers start at 1 and rise by 1. The log keeps the newest 1,000 entries and the count of all entries ever written. A refused action writes no entry, as in the original. Reading the desk writes nothing.

## Inventory and decisions

"Ported" keeps the rule. "Adapted" keeps the decision and changes what a private local game forces. "Left out" names the reason. Slices: **1** host desk, **2** reports and notices, **3** figures. Rules owned by another feature (zone events, world bosses, guilds, expeditions, seasons) stay there. This feature supplies the gate and the audit entry for them and adds the forms when that feature is in the game.

### Administrator actions

| Original action (audit name) | Rule and checks of the original | Decision |
|---|---|---|
| Grant turns (`grant_turns`) | amount 1 to 1,000,000, added through the refund path of the turn bank | Ported, slice 1, for a named member |
| Set level (`set_level`) | level 1 to 100. Experience becomes the threshold of that level. Attribute points rise by `max(0, level - current)`. Lowering a level takes no points back | Ported, slice 1 |
| Grant experience (`grant_xp`) | amount at least 1, no upper limit. New level from the thresholds, points rise by the levels gained | Adapted, slice 1: at most what the save format holds, otherwise refused |
| Set one skill level, set several (`set_skill_level`, `set_skill_levels`) | skill from the fifteen, level 1 to 100, experience becomes the threshold | Ported, slice 1. Several: at least one skill, each named once |
| Set attributes (`set_attributes`) | unspent points at least 0, each of the six attributes at least 0, named ones replace, others stay. No upper limit and no check against the level | Adapted, slice 1: limits of the save format. Finding 1 |
| Grant quest tokens (`grant_tokens`) | amount 1 to 100,000 | Ported, slice 1 |
| Grant Champion days (`grant_premium`) | any player, days 1 to 3,650, reason up to 500 characters after trimming, optional. Window rule below. Audited inside the transaction. Awards the title Champion | Ported, slice 1. The reason is kept in the audit entry |
| List a player's purchases | newest first | Adapted, slice 1: the audit log filtered to Champion grants. There are no purchases |
| List item templates, grant item (`grant_item`) | search by name, 100 rows. Rarity of five, quantity 1 to 1,000. Stackable: one stack. Otherwise one item each with rolled bonus statistics, full durability. No check of free inventory space | Adapted, slice 1: draws come from the character's generator in the original order, and a result that does not fit the save is refused. Finding 2 |
| List zones, discover all (`discover_all_zones`) | every zone becomes discovered | Ported, slice 1 |
| Teleport (`teleport`) | zone must exist. No cost, no check of an active journey or fight | Adapted, slice 1: refused while the member is on a journey, in a site or in a shared fight, because the save would be invalid. Finding 3 |
| List mob families, spawn encounter site (`spawn_encounter`) | size small, medium or large. Refuses a family without members (`NO_MEMBERS`) or without site roles (`NO_ENCOUNTER_MEMBERS`) | Ported, slice 1, with the existing site rules |
| List resource nodes, spawn node (`spawn_resource_node`) | capacity 1 to 10,000, or a draw between the template's limits | Ported, slice 1 |
| Event templates, active events, spawn event (`spawn_event`), cancel (`cancel_event`) | template index, zone, duration 0.1 to 168 hours (default 2), target by name without regard to case. `INVALID_TEMPLATE`, `SLOT_CONFLICT`. Cancelling expires the event and its boss fight | Gate and audit here. Forms with the zone events feature |
| List mobs, spawn boss (`spawn_boss`) | boss event without end time, fight created, everybody with a subscription is told "Boss Appeared!" | Gate and audit here. Form with world bosses. The notice is in slice 2 |
| Guild treasury (`grant_treasury`), reset expedition cooldowns (`reset_expedition_cooldowns`) | amount 1 to 10,000,000. `NOT_IN_GUILD` | Gate and audit here. Forms with guilds and expeditions |
| Fill expedition with bots (`fill_expedition`) | creates players `ExpBot_…` with accounts that cannot sign in | Left out: the game never invents players, and a group that lacks members can wait for them |
| Seasons: list, create, bootstrap, activate, end, evaluate rewards, merge (seven audit names) | name 1 to 64, start and end time. Rewards only for an ended season (`SEASON_NOT_ENDED`) | Gate and audit here. Forms and rules with seasons |
| Scheduler status | timers in memory against fights and expeditions due in the database, `hasDrift` when the counts differ | Adapted, slice 1: the desk shows each job, when it is next due and when it last ran. Jobs run from the clock on every request, so there is no second list to drift from |
| Balance analytics | report over 1 hour, 24 hours, 7 or 30 days: active players, onboarding, tutorial, retention, friction, skill and turn distributions, experience per turn, progression, zone activity | Adapted, slice 3: the parts a group of at most 64 can use (levels, skills, turns, deaths, zones per member) from the current saves. Rates over cohorts of new accounts are left out: nobody registers here |
| Latency report, latency actions | periods and buckets below | Adapted, slice 3 |

### Support tickets

| Original | Rule | Decision |
|---|---|---|
| Create (any signed-in player) | privacy of three, category of seven, area of twelve. After trimming: title 5 to 120, description 10 to 4,000, expected and actual up to 2,000, steps up to 3,000, screen and versions up to 80, browser and device up to 160. Unknown fields refused. Status `new`, an event `created`. Identifier `SUP-` and eight characters | Ported, slice 2. Identifier `SUP-` and the serial in eight digits: no random source is needed and a host can sort them. Attachments, request and error-tracker identifiers, browser and device are left out: there are no uploads and no trackers, and the host knows the devices |
| States | `new`, `needs_info`, `duplicate`, `accepted`, `rejected`, `security`, `known_issue`, `closed`. Every state can follow every state | Ported |
| Update (administrator) | at least one field. Status counts as changed only when it differs. Closed states are `closed`, `rejected`, `duplicate`: entering one sets the closing time unless one is kept from before, leaving them clears it. A note of up to 2,000 replaces the staff notes. Duplicates: up to 20 identifiers. Flags: up to 8 of six. Issue link up to 500. Event `status_changed` with the previous state, or `updated`. Unknown ticket: 404 | Ported, slice 2. The issue link is left out |
| List and export (administrator) | default states `new` and `needs_info`, oldest first, limit 1 to 500 and 100 by default, one more row read to report `hasMore`, optional "created after". Unknown query fields and states refused | Ported, slice 2 |
| Administrator view | full text, real reporter name, staff notes | Ported: only the host session sees it |
| JSONL export | title and body redacted, body replaced by "Private report body withheld. Review in staff support tools." for privacy `private` and `not_sure`, reporter shown as "Reporter" and the identifier, no staff notes | Ported, slice 2: a download for the host, meant for passing a report on to people outside the group |
| Reporter sees own tickets | not in the original: a player gets only the identifier | Adapted: a member sees identifier, state and title of their own reports, so "needs info" reaches them without Discord |
| Discord triage threads and cards | external | Left out. Their decision, who is told about a new report, becomes a notice for the host on the desk |

**Redaction**, in this order, each over the whole text from left to right, the longest match the original's patterns allow:

1. An email address becomes `[redacted-email]`: letters, digits and `._%+-`, then `@`, then letters, digits, dots and hyphens, then a dot and at least two letters, between word boundaries.
2. `Bearer`, whitespace and a token of letters, digits and `._~+/=-` up to a word boundary becomes `Bearer [redacted-token]`.
3. `refreshToken=`, `accessToken=`, `sessionId=` or `password=` in any case, with everything up to the next whitespace, keeps the name as written and becomes `=[redacted]`.
4. An identifier of 8, 4, 4, 4 and 12 hexadecimal digits with hyphens becomes `[redacted-id]`.

An empty or missing text gives no text. Word characters are ASCII letters, digits and the underscore. Letters outside ASCII never match a letter of a pattern. Whitespace is the set of the original language, including the no-break space and the other Unicode spaces.

**Privacy.** Report texts, notes and reasons are private data. They never appear on the terminal, in a log line, in a refusal, in a recorded result or in the address of a page. Checks search for them.

### Health and readiness

| Original | Rule | Decision |
|---|---|---|
| `/health/live` | always 200 `{"status":"ok"}`, touches nothing | Ported, slice 1 |
| `/health/ready` | 503 `shutting_down` once shutdown has begun. Otherwise 200 `ok` when database and Redis both answer, 503 `error` if not. Each probe has 2 seconds and concurrent callers share one probe | Adapted, slice 1: the two dependencies are the save directory (lock held, every file as this process last wrote it) and the session store in memory. A stopped game answers nothing at all, so `shutting_down` covers the time between a fatal save error and the end of the process |
| `/health` | always 200, `ok` or `degraded` | Ported, slice 1 |
| What they reveal | only the coarse status | Ported. No names, counts, paths, versions or times. They need no session and are not counted in the figures or the request log, as in the original |

### Metrics, latency and logs

| Original | Rule | Decision |
|---|---|---|
| Metrics snapshot, every 60 s to the log | open connections, distinct connected players, heap in MB and event loop lag, both rounded to two places | Adapted, slice 3: members with a page request in the last five minutes and the size of each save file, on the desk. No heap or event loop exists here |
| Latency sample | only ten named groups of routes are recorded. Never `OPTIONS`, health or the latency report itself. A path segment that is a number, a UUID or six or more of `a-z0-9_-` with a digit becomes `:id` | Adapted, slice 3: the groups are the native actions. Path segments with a member name are replaced the same way, so no name enters the figures |
| Status classes | 500 and above server error, 400 and above client error, otherwise success | Ported |
| Per bucket of 60 s | count, average rounded to two places, minimum and maximum rounded, percentiles 50, 75, 90, 95 and 99: rank `ceil(p / 100 × n)` clamped to 1 and n, value rounded. Histogram with upper limits 25, 50, 100, 200, 400, 800, 1,600, 3,200, 6,400, 12,800 ms and one open bucket, a duration belongs to the first limit it does not exceed after rounding | Ported, slice 3, kept in memory and in the desk file |
| Report | periods 1 h, 6 h, 24 h, 7 d, 30 d with series buckets of 60, 300, 900, 3,600 and 21,600 s. Average weighted by count. Percentiles of merged buckets come from the merged histogram: the upper limit of the bucket that holds the rank, for the open bucket the last finite limit. Error rate to four places | Ported, slice 3 |
| Retention | 30 days, cleaned at most once a day | Ported |
| Request log | method, path without query, status, duration, player. Level by status. Health is skipped | Adapted, slice 3: the terminal gets no request lines. Refusals with status 500 or more print the code only |

### Notifications

No push service and no Discord here. A notification becomes a **notice**: a line the member finds in the game, with the same title and text.

| Original event | Who is told, when | Decision |
|---|---|---|
| `pvpAttack`, `pvpScout` | the defender or the scouted player, after the action | Rule ported in slice 2. Sent when the arena is in the game |
| `bossAppeared` | everybody with a subscription, when a boss is spawned by the scheduler or an administrator: "Boss Appeared!", name and zone | Ported, slice 2 |
| `bossKilled` | each participant of the fight | Ported, slice 2 |
| `expeditionStarted`, `expeditionFinished` | each member of the expedition | Rule ported in slice 2. Sent when expeditions are in the game |
| `turnBankFull` | no caller in the original's server. The Discord sweep covers it: every 5 minutes, for each opted-in player, at the cap and armed: tell once and disarm. Below the cap and disarmed: arm again. Uses the Champion cap | Ported, slice 2, as a job on the clock |
| Gate | the player's setting for that type must be on (default on) and a subscription must exist | Ported: the seven settings of the accounts feature decide. Every member counts as subscribed |
| Subscribe, unsubscribe, status | per browser | Left out: nothing is delivered to a browser |
| Outbox | pending until delivered, failed after 5 attempts, delivered rows removed after the retention time | Adapted: a notice is delivered when the member opens the list. The newest 50 for each member are kept |
| Discord link, lookup, profiles, duels, experience for messages, announcement cards | external | Left out |

### Champion time

| Original | Rule | Decision |
|---|---|---|
| Entitlement | active when the flag is set and the end time is later than now. The end itself is not active | Ported. The save has the end time only, and 0 means never granted |
| Grant window | days must be a positive whole number (`INVALID_DAYS`). Start is the current end if that is later than now, otherwise now. End is start plus days × 86,400,000 ms. First grant awards the title | Ported, slice 1 |
| Hourly reconciliation | clears the flag where the end is now or earlier. History stays | Ported as a rule: without a stored flag, the comparison with the clock is the reconciliation. Shown on the desk as a job that needs no run |
| Checkout, confirmation, webhook, price | payment provider | Left out. Their decision, 30 days for one paid purchase, exactly once for each payment, is what the host's grant with its serial number does |
| What Champion changes | turn rate 1.1 and bank cap 95,040, 20 fight templates instead of 5, bonus 1.1 on several rewards | Owned by the features that hold those rules |

### Jobs started with the server

| Original job | Decision |
|---|---|
| Season cache at start | With seasons |
| Round timers re-created at start | With world bosses and expeditions, already through the job hook of the group |
| Champion reconciliation, hourly | See above |
| Weekly ranking crowns, Monday 00:00 UTC | With rankings. Not in this feature |
| Turns-capped sweep, every 5 minutes | Slice 2 |
| Metrics line, every 60 s | Slice 3 |
| Latency snapshot, every 60 s | Slice 3 |
| Event scheduler | With zone events |
| Activity worker pool | Left out: one process answers one request at a time |
| Shutdown on SIGTERM: readiness off, timers stopped, snapshot written | Adapted: figures are written with the next desk change. A stopped process loses at most the current minute |

## Findings about the original

1. Set attributes accepts any non-negative numbers without regard to level or points earned.
2. Granting equipment ignores the inventory limit that every other source of items observes.
3. Teleport moves a character without ending a journey or a fight in progress.
4. The audit entry follows the change and is not in its transaction, except for Champion days. Set level, skill and attribute actions pass the player as "administrator", which is the same person there.
5. A lowered level keeps the attribute points of the higher one.
6. The percentile rank uses binary64 arithmetic: `ceil(p / 100 × n)` can be one higher than the exact fraction, for example for p = 7 and n = 100. For the five percentiles the original asks for, the exact fraction gives the same rank, so the port computes it in whole numbers and offers no other percentile.

## Saved data

One file of the group, `operations.save`, at most 4,194,304 bytes: revision, serial counter, at most one pending decision, the audit log, reports with their events, notices and figure buckets. Its reader checks every range and relation and refuses anything else with `INVALID_SAVE`. No character save changes its format. A group that never uses the desk has no such file.

## Evidence

Prove every decision for all inputs: the gate, each limit, the points of a level change, the Champion window and entitlement, exactly-once resumption, ticket states and closing time, paging, privacy, the redaction matchers with every index in range, percentile ranks and histogram buckets, readiness, the notice gate and the sweep. Compare with the pinned original: limits on both sides through its own schemas, the window and entitlement functions, the closing time, redaction on the original's test texts and on generated texts that mix the four patterns with boundaries, whitespace and non-ASCII letters, percentiles, histograms and merged reports, and the sweep as sequences. Add one fault for each rule. In the running game show that a member cannot reach any host page or action with copied forms and addresses, that each action survives an interruption at each write without acting twice, that an invalid result is refused, that health pages are the same three texts whatever the state of the game, and that no report text appears in any output, log or recorded result. Keep proved decisions, comparisons and observed behaviour apart in the report.
