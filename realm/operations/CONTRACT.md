# Run the game as its host: desk, reports, notices and figures

Port the operator side of the original to the private group game: the [administrator routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin.ts) with their [services](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/admin) and [guard](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/admin.ts), the [support tickets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/supportTicketService.ts) with their [redaction](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/supportTicketRedaction.ts), the [health pages](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/health.ts), the [latency figures](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/apiLatencyMetricsService.ts), the [notifications](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/playerNotifier.ts), [Champion time](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/premiumService.ts) and the [jobs started with the server](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/index.ts). The game stays one local process for 2 to 64 invited members. It calls no outside service. Where the original calls one, the decision is kept and its result is shown locally.

## Who the administrator is

The original stores a role with each account and reads it again from the database for every administrator request, so that a withdrawn role stops at once. The accounts feature of this edition has no stored role: the group trusts its host, who owns the save directory and reads the terminal. This feature keeps that single idea. **The host is the only administrator.**

- At every start the terminal prints one host code next to the invitations. Entering it on the host page opens a host session with its own random cookie and form token. A new sign-in with the code ends the previous host session. A restart ends it too. Attempts with a wrong code are not limited: nobody can guess 256 random bits, and a limit would let a member lock out the host.
- A host session is no member session and a member session is no host session. Every host page and every host action checks the host cookie against the one session in memory, then the form token, on each request. Nothing a member holds, copies or guesses about addresses and forms passes that check, because the answer never depends on the form or the address.
- A request without a valid host session gets the same refusal for every host address, whether the address exists or not.
- The host has no character. Each action that changes a character names the member it is for. In the original nearly every action changes the administrator's own character. That was a tool for its developers and has no use for a host without a character.

## Order of checks for a host action

1. Host session. Otherwise `HOST_REQUIRED` (the original answers 403 `FORBIDDEN`, "Admin access required").
2. Form token. Otherwise `HOST_REQUIRED`.
3. The form's revision of the desk, which is the serial of the last entry in the audit log. Otherwise `STALE_FORM`. A repeated or old form therefore never acts twice.
4. The fields: every number inside the limits of the original. Otherwise `INVALID_FORM` (original: 400 `VALIDATION_ERROR`).
5. The target: an enrolled member, a known item, zone, skill or event. Otherwise `NOT_FOUND`.
6. The result: the changed character must be a valid save of at most 65,536 bytes. Otherwise the code of the rule that refuses it, and nothing changes.

## Audit

The original writes an activity log row `admin_action` with the action and its details **after** the change, outside its transaction, except for the Champion grant. A failure between the two leaves a change without a record. Here the record comes first:

1. The desk file stores the decision: serial number, time, action, target, details, and the exact bytes of the character before the change.
2. The character file is replaced.
3. The desk file moves the decision into the log.

After an interruption the next start looks at the character file. Equal to the stored bytes: step 2 is repeated. Equal to the result, which the same bytes, time and action always give again: only step 3 remains. Anything else stops the game with `SAVE_CONFLICT`. A decision is therefore applied exactly once, and no character change exists without its record.

A world event changes `events.save` in the same three steps. The decision keeps the exact bytes of that file. A world boss changes `encounters.save`. That file can hold a hundred fights, so the decision keeps its revision, which counts every change: the same revision repeats step 2, the next one with exactly this fight leaves only step 3. Bans and pausing live in the desk file itself, so one write holds the action and its entry. At most one decision of the whole group is open at a time. Letters, fights, journeys and the desk refuse to start one while another is not finished. Serial numbers start at 1 and rise by 1. The log keeps the newest 1,000 entries and the count of all entries ever written. A refused action writes no entry, as in the original. Reading the desk writes nothing. An entry holds the numbers of the action, what it did and an optional private reason, never a text that a page has to trust.

## Inventory and decisions

"Ported" keeps the rule. "Adapted" keeps the decision and changes what a private local game forces. "Left out" names the reason. Slices: **1** host desk, **2** reports and notices, **3** figures. Rules owned by another feature (zone events, world bosses, guilds, expeditions, seasons) stay there. The desk supplies the gate, audit entries and forms for zone events and world bosses in slice 1. The limits on guild, expedition and season administration are listed below.

### Administrator actions

| Original action (audit name) | Rule and checks of the original | Decision |
|---|---|---|
| Grant turns (`grant_turns`) | amount 1 to 1,000,000, added through the refund path of the turn bank | Ported, slice 1, for a named member. The bank holds no more than its cap, so the entry records the turns that were added |
| Set level (`set_level`) | level 1 to 100. Experience becomes the threshold of that level. Attribute points rise by `max(0, level - current)`. Lowering a level takes no points back | Adapted, slice 1. Raising is the original's rule. Lowering takes back the unspent points of the lost levels and is refused when they are spent. A save of this edition holds exactly the points of its level and awards, and every saved fight is checked against them. Finding 5 |
| Grant experience (`grant_xp`) | amount at least 1, no upper limit. New level from the thresholds, points rise by the levels gained | Adapted, slice 1: a total of at most 1,000,000,000, which is what the save format holds, otherwise refused |
| Set one skill level, set several (`set_skill_level`, `set_skill_levels`) | skill from the fifteen, level 1 to 100, experience becomes the threshold | Ported, slice 1. One form with the fifteen skills: at least one is filled in, the others stay |
| Set attributes (`set_attributes`) | unspent points at least 0, each of the six attributes at least 0, named ones replace, others stay. No upper limit and no check against the level | Left out. A save holds exactly 4 points, one for each level and the recorded awards, and every saved fight is checked against them, so a free number would make the character unreadable. The host raises the level and the member spends the points. Finding 1 |
| Grant quest tokens (`grant_tokens`) | amount 1 to 100,000 | Ported, slice 1, for a member who has opened the quest board, because the tokens belong to it (`QUEST_NOT_STARTED`). The desk file keeps the sum of all grants for each member. Without that sum the character could not explain its balance |
| Grant Champion days (`grant_premium`) | any player, days 1 to 3,650, reason up to 500 characters after trimming, optional. Window rule below. Audited inside the transaction. Awards the title Champion | Ported, slice 1. The reason is kept in the audit entry. The desk file keeps the end for each member, and a character with another end is refused at the start. The title needs the achievement record, so a member who starts it later receives the title then |
| List a player's purchases | newest first | Adapted, slice 1: the audit log filtered to Champion grants. There are no purchases |
| List item templates, grant item (`grant_item`) | search by name, 100 rows. Rarity of five, quantity 1 to 1,000. Stackable: one stack. Otherwise one item each with rolled bonus statistics, full durability. No check of free inventory space | Adapted, slice 1: every item of the game except the two boss trophies, chosen from one list. A granted piece of equipment draws nothing now. It gets its bonus when the member identifies it, like every found piece. A result that does not fit the save is refused. Finding 2 |
| List zones, discover all (`discover_all_zones`) | every zone becomes discovered | Ported, slice 1, for a member who has made a journey, because the save explains the exits of Forest Edge with it |
| Teleport (`teleport`) | zone must exist. No cost, no check of an active journey or fight | Adapted, slice 1: to a zone that the member has discovered. Towns become the home, as after a journey on foot. The report of the last travel is cleared, because the save compares it with the place. Refused while the member recovers or is signed up for a shared fight. Finding 3 |
| List mob families, spawn encounter site (`spawn_encounter`) | size small, medium or large. Refuses a family without members (`NO_MEMBERS`) or without site roles (`NO_ENCOUNTER_MEMBERS`) | Left out. The original used it to test fights without exploring. In a save each site belongs to the journey that found it, and that journey is replayed when the save is read, so a placed site would be refused. The host can grant the turns to find one |
| List resource nodes, spawn node (`spawn_resource_node`) | capacity 1 to 10,000, or a draw between the template's limits | Left out for the same reason |
| Event templates, active events, spawn event (`spawn_event`), cancel (`cancel_event`) | template index, zone, duration 0.1 to 168 hours (default 2), target by name without regard to case. `INVALID_TEMPLATE`, `SLOT_CONFLICT`. Cancelling expires the event and its boss fight | Adapted, slice 1: template, zone and target from lists, with the limits of the zone events (`SLOT_CONFLICT`) and their pause after an event with a target or everywhere (`EVENT_PAUSE`). The lifetime is the one of the template, 6 hours in one zone and 4 hours everywhere, because the saved event has a start and no end. Ending an event removes it |
| List mobs, spawn boss (`spawn_boss`) | boss event without end time, fight created, everybody with a subscription is told "Boss Appeared!" | Ported, slice 1: a zone with a boss, no other boss at the same time and room among the events of the zone, otherwise `SLOT_CONFLICT`. The notice is in slice 2 |
| Guild treasury (`grant_treasury`), reset expedition cooldowns (`reset_expedition_cooldowns`) | amount 1 to 10,000,000. `NOT_IN_GUILD` | Missing from the desk. Neither action has a host command or an audit entry |
| Fill expedition with bots (`fill_expedition`) | creates players `ExpBot_…` with accounts that cannot sign in | Left out: the game never invents players, and a group that lacks members can wait for them |
| Seasons: list, create, bootstrap, activate, end, evaluate rewards, merge (seven audit names) | name 1 to 64, start and end time. Rewards only for an ended season (`SEASON_NOT_ENDED`) | Available through the season commands while the game is stopped. No desk forms or desk audit entries |
| Scheduler status | timers in memory against fights and expeditions due in the database, `hasDrift` when the counts differ | Adapted, slice 1: the desk shows each job, when it is next due and when it last ran. Jobs run from the clock on every request, so there is no second list to drift from |
| Balance analytics | report over 1 hour, 24 hours, 7 or 30 days: active players, onboarding, tutorial, retention, friction, skill and turn distributions, experience per turn, progression, zone activity | Adapted, slice 3: the parts a group of at most 64 can use (levels, skills, turns, deaths, zones per member) from the current saves. Rates over cohorts of new accounts are left out: nobody registers here |
| Latency report, latency actions | periods and buckets below | Adapted, slice 3 |

### What only this desk has

| Addition | Rule |
|---|---|
| Ban and unban | A banned member is signed out at once and cannot sign in or use an invitation. Only somebody with the right password or invitation is told why, so nobody else learns about it at the door. Their character, letters and place in a shared fight stay. The original has no ban in its administration |
| Pause and continue | Pages stay readable. Every form of a member is refused with `GAME_PAUSED`, and rounds, new bosses and events wait. Signing in and out works. Turns and health follow the clock as always. The host can still act. The state survives a restart |
| Take back the last change | Restores the character as it was before the last change by the host, only while the member has not played since. It is itself an entry in the log, and it cannot be taken back |
| Reason | Every action has room for a private reason of up to 500 characters. Only the desk shows it |
| Copy of the save folder | At the start and once a day while the game runs, all files of the group are copied into a folder of their own. The newest seven copies stay. The guide says how to go back to one |

### Support tickets

| Original | Rule | Decision |
|---|---|---|
| Create (any signed-in player) | privacy of three, category of seven, area of twelve. After trimming: title 5 to 120, description 10 to 4,000, expected and actual up to 2,000, steps up to 3,000, screen and versions up to 80, browser and device up to 160. Unknown fields refused. Status `new`, an event `created`. Identifier `SUP-` and eight characters | Ported, slice 2. The serial stays visible as `SUP-` and eight digits. Each new report also gets a random reference for decisions after a restore. Attachments, request and error-tracker identifiers, browser and device are left out: there are no uploads and no trackers, and the host knows the devices |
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
| `/health/ready` | 503 `shutting_down` once shutdown has begun. Otherwise 200 `ok` when database and Redis both answer, 503 `error` if not. Each probe has 2 seconds and concurrent callers share one probe | Adapted, slice 1: the two dependencies are the save directory (lock held, every file as this process last wrote it) and the session store in memory. A stopping process ends within the same request and answers nothing, so `shutting_down` is never seen here. The rule is kept for a game that would keep answering |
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
| `pvpAttack`, `pvpScout` | the defender or the scouted player, after the action | Ported, slice 2 |
| `bossAppeared` | everybody with a subscription, when a boss is spawned by the scheduler or an administrator: "Boss Appeared!", name and zone | Ported, slice 2 |
| `bossKilled` | each participant of the fight | Ported, slice 2 |
| `expeditionStarted` | every member of the guild at the launch | Ported. The record of an expedition keeps who that was. An older record lacks it, so only its end can be told |
| `expeditionFinished` | each member of the last attempt, after a victory or the third lost attempt. Not after a recall or when too few signed up | Ported |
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
5. A lowered level keeps the attribute points of the higher one. Raised again, it gives them a second time.
6. The percentile rank uses binary64 arithmetic: `ceil(p / 100 × n)` can be one higher than the exact fraction, for example for p = 7 and n = 100. For the five percentiles the original asks for, the exact fraction gives the same rank, so the port computes it in whole numbers and offers no other percentile.
7. Averages and error rates are rounded in binary64. Some values that lie exactly between two hundredths therefore go down: 0.145 ms is shown as 0.14. The port rounds every half up.

## Saved data

One file of the group, `operations.save`, at most 4,194,304 bytes: serial counter, at most one pending decision, the audit log, whether the game is paused, for each member the ban, the end of Champion time and the granted tokens, the character before the last change, reports with their events, notices and figure buckets. Its reader checks every range and relation and refuses anything else with `INVALID_SAVE`. No character save changes its format. Two of its checks move: an end of Champion time and quest tokens that no quest paid are accepted when the file is read, and the start of a game compares both with the desk file. A character outside a group must have neither. A group that never uses the desk has no such file.

## Evidence

Prove every decision for all inputs: the gate, each limit, the points of a level change in both directions, the Champion window and entitlement, exactly-once resumption, ticket states and closing time, paging, privacy, the redaction matchers with every index in range, percentile ranks and histogram buckets, readiness, the notice gate and the sweep. Compare with the pinned original: limits on both sides through its own schemas, the window and entitlement functions, the closing time, redaction on the original's test texts and on generated texts that mix the four patterns with boundaries, whitespace and non-ASCII letters, percentiles, histograms and merged reports, and the sweep as sequences. Add one fault for each rule. In the running game show that a member cannot reach any host page or action with copied forms and addresses, that each action survives an interruption at each write without acting twice, that an invalid result is refused, that health pages are the same three texts whatever the state of the game, and that no report text appears in any output, log or recorded result. Keep proved decisions, comparisons and observed behaviour apart in the report.

## Additions of 25 December 2026

The text above stays as it was agreed. Where an entry here differs, it replaces that text.

- **Guilds, expeditions and seasons.** The host desk has no forms for guild treasury grants, expedition cooldown resets or season management. There is no host command for either guild action. The seven season actions below are available through `--season` while the game is stopped. These commands do not use the desk gate or add entries to its audit log. The following requirements remain for future desk forms. Each must use the host gate, audit log and interruption rules above.
  - **Treasury** (`grant_treasury`): 1 to 10,000,000 turns for a guild chosen from the list of guilds. The original fills the guild of the administrator's own character and answers `NOT_IN_GUILD` without one. The host has no character here.
  - **Waiting times of expeditions** (`reset_expedition_cooldowns`): for a guild chosen in the same way. Every finished expedition of the guild counts as ended long ago.
  - **Seasons** (seven audit names): list newest first with the original numbers and both preparation labels, create with a name of 1 to 64 characters and both times, prepare, start, end, evaluate the rewards after the end (`SEASON_NOT_ENDED`), merge. The original takes free overrides of rules and a list of features as well. The contract of the seasons decides about them.
- **Search in the list of items.** The original searches by a part of the name without regard to case, filters by the kinds Weapon, Armor, Resource and Consumable and shows kind, slot and tier. Rows are ordered by kind, tier and name. Ported, slice 1. The original stops after 100 rows. Here every match is shown.
- **Several decisions on reports at once.** The original takes a pasted list of decisions, as one JSON array or with one JSON object on each line: `id` or `publicId`, then `status`, `note`, `duplicateTicketIds`, `githubIssueUrl` and `sensitivityFlags`, each optional. An assistant can write it from the export. The browser of the original sends one request for each line and stops at the first that fails, so earlier lines stay applied. Ported, slice 2, with two differences. The whole list is checked first and then applied in one write, or not at all, and the answer names the line that is wrong. The issue link is read and not kept, as in the single form. A list has at most 20 KiB, like every form of the host. Each changed report gets its own entry in the log.
- **Teleport to Crystal Caverns.** The save names the way back from every place in the wilderness, and only Thornwall leads to the caverns. A member with another home gets Thornwall as the home there, as on foot.

### Corrections found while writing the desk

- **Which items.** "Every item of the game except the two boss trophies" was wrong. The list holds what is found or bought: materials, potions, parts, gems and the 36 kinds of equipment that enemies drop, in five rarities. Crafted kinds, starting weapons, family awards and Vex's own pieces are missing, because the save explains each of them by a craft, a choice, an achievement or a purchase, and it would no longer open.
- **Events.** An event with a target or everywhere can start at the first check of the land that comes more than half an hour after the start of the latest event. Every event begins on the minute of the land's last check. No event can start before the land exists, which is five minutes after the first start of the group (`EVENTS_NOT_STARTED`).
- **While the game is paused** events and bosses can neither start nor end (`GAME_PAUSED`), because their clock stands still. Ending or merging a season also waits for the game to resume so that due crowns and fights can settle. Every other host action works. The pause stops all jobs of the clock, also those of later features.
- **Ending a boss fight** is left out. A saved fight is open or beaten, and its rounds and rewards refer to it. The members can beat it.
- **One realm.** The desk changes characters of the permanent realm only. The host manages seasons separately through the stopped-game commands in [the seasons guide](../seasons/README.md).
- **Reports.** Four differences from the original: duplicates name reports that exist, while the original takes any text. The member types the page, so the export redacts it like the other texts. Versions are left out, because a group plays one version. A change is an entry in the log instead of an event of its own. Limits of a private file: 200 reports and 2 MiB of text, the oldest closed ones are forgotten first, and 20 open reports for each member (`REPORT_LIMIT`, `REPORTS_FULL`). The same form sent twice is one report. A list of decisions with more than 32 levels or half of a character pair is refused.
- **Notices.** No job, no outbox and no sweep. Each notice is derived from what the game saves anyway: a boss that the land or the host sent (the original is silent about one met on a journey), a boss that fell to a fight in which the member took part, a changed state of a report, and a turn bank that is full, with the first moment at which it was. So a stop loses and doubles none. The desk keeps the last 50 report changes per member independently of the audit log. Later decisions in a batch come first. A read covers the active realm and what all realms share: the member's reports and the ends of seasons. Older files keep their common read time and recover report changes still in the log. A later event at the exact millisecond of a read can appear already read. Two differences follow: a full bank is told at once and not up to five minutes later, and once turns are spent its notice is gone. The rule of the sweep stays proved and compared, but the game does not call it. The Arena has both of its notices: who challenged the member and who scouted them. The expeditions have both of theirs, with the guild at the launch and the members of the last attempt. The page of settings has the seven switches that silence notices.
- **Copies.** One for each day in UTC, named by its date, made at the first moment of the day at which the game runs. It holds every save file and the folders of the seasons. A failure is shown in the terminal and on the desk, stops nothing and is tried again each hour. Solo games get copies too.
- **Request log.** The terminal gets no line about any request, not even about a failed one. The desk counts failed answers in its figures, and a game that has to stop prints the reason.
- **Granted tokens.** The board explains every token on it and is checked with each use, so a grant cannot lie there. The save of the character keeps the sum of all grants in a field of its own (`PR39`), written only when there is one. The desk file keeps the same number, and the start of a game compares both. A character without an open board or outside a group must have none.

### Desk and recovery

- During one run the game clock keeps the latest valid time seen. After a restart it starts from the computer clock again. Daily copies follow the actual UTC calendar even when it moves back. Retry a failed copy after one elapsed hour or on a change of date. A date already present must be a private directory with a readable, nonempty regular realm.save. Finish rotation on a retry too.
- An End form names the start time of the occurrence as well as its template, zone and target. A different occurrence is stale. A grant that credits no turns preserves the start of a full bank. Teleport and undo follow the same zone read rule as travel.
- Each report remembers the selected realm at submission. Prior records keep Preseason. A form carries the report count at issue. Match the member, realm and contents across intervening submissions. Refuse expired forms if trimming could have removed their submission. Dropping a report also drops links to it. Pasted decisions must return the exported reference as well as the visible number.
- Lists and downloads use the same inclusive starting date and limit independently of the page of HTML. Show the number selected and signal further matches with `X-Truncated: true` on the download.
- Ignore pre-creation timing buckets from old clock errors only after checking row shape, order and counts. Never collect a request before group creation.

### Figures

- **Response times.** The ten groups of routes that the original measures, with its names. Each holds the pages and forms of this edition that do the same work. Not measured are the desk, the health pages, pictures and other files, answers for programs, and requests without a session or with the form of another one. Only the group is kept, so no name or address has to be cut out of a path. A row for each group and minute has the number of requests, the most members online, the refused and failed answers, the sum of all times in microseconds and the histogram.
- **What a row leaves out.** The original also stores the shortest and longest time, the 75th percentile and the exact percentiles of the minute, and shows none of them. The average here comes from the exact sum. The original averages the rounded averages of the minutes, which is at most 0.01 ms apart.
- **Old rows get wider.** One minute in the first hour, then 5, 15 and 60 minutes and 6 hours, which are the steps of the five periods. A period shows what began in it, so the oldest step of a longer one can be missing or incomplete. After 30 days a row goes.
- **When they are written.** Once for each minute that had requests, and with every change at the desk. A killed game loses at most the current minute. During a pause they wait for the next change at the desk. If the clock was set back, rows ahead of it go.
- **Members.** Level, turns in the bank, turns spent, fights won, gathered, crafted, defeats, zone and step of the guide for each member. Average, median and 90th percentile of the level and of each skill, as the database of the original computes them, and how many members have reached 5, 10, 15, 20 and 30. The size of every save file with its limit.
- **Left out of the analytics.** New and activated players, retention and friction, because nobody registers in a private group. Turns and experience for each activity and zone, because a save keeps totals and no history of every action. Open connections, event loop and heap, because this program has none.

## Corrections of 27 December 2026

The text above stays as it was agreed. Where an entry here differs, it replaces that text.

- **Which copies stay.** The copy of the day and the six newest others, seven in all. That differs from "the newest seven" only after the clock was set back. The copy of the day then has an earlier date than others. It stays all the same, and the oldest of the others goes.
- **When an event begins.** Only an event with a target or everywhere begins on the minute of the land's last check, because nothing but the clock brings such an event. Every other event begins at the moment of the host's order, because a journey can find one at any time.
- **Duplicates in a pasted list.** `duplicateTicketIds` must be a list of report ids. The original leaves out anything else without a word and applies the rest of the line. Here the whole list is refused, and the answer names the decision.
- **Moving a member.** Teleport is also refused while the member is on a guild expedition that has begun (`EXPEDITION_LOCKED`), as walking is. Taking a teleport back follows the same rule and the one about a shared fight (`SIGNED_UP`).
