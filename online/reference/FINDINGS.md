# What the website actually sees

These observations describe the [pinned server](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src).
They are useful when deciding whether a difference is an intentional fix. The comparator
does not convert failures to successes or assume a refusal rolled back a transaction.
See the [observation limits](README.md#observation-limits) for what replay checks.

## Mail and sparring

The original [web client](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/api/friends.ts#L122)
sends `recipientId`, `subject` and `body`. The [handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts)
passes only those fields to the mail service. The `friend_mails` table has a postage amount
and no gift columns.

In `gifts/attempted-gold-and-item-gifts`, two senders add `giftGold` and `giftItemId`,
respectively. Both get 200. The database delta consists of two mail inserts and two gold
deductions of 25, from 20,000 to 19,975 each. Neither the recipient's gold nor ownership of
the item changes. The next three requests inspect the recipient and both inventories.
In `friends/friends-mail-last-postage` the same sender has exactly 25 gold. One message
succeeds and one returns `INSUFFICIENT_GOLD`.

A registered account and its player have different IDs. The original spar validator
looks for a player ID in columns holding account IDs. The distinct-ID case returns 404
even with an accepted friendship. `spar/fight` uses aligned synthetic IDs to exercise
the successful path. The Rattle server [finds the friend by the account](../../realm/online/REPAIRS.md#friends-can-spar).
The blocked case deliberately retains the friendship after
adding a block. Ordinary blocking deletes it and a later spar cannot find it.

## Writes despite failure

* Both guild specialization mutations return 500 after updating the guild and its log.
  The service returns the full guild including `xp`, a JavaScript BigInt that the original
  Express JSON serializer cannot encode. Each failure is followed by a check of the
  persistent state. Five routes lack a recorded 2xx. The other three are the
  `POST` routes for Discord linking, premium checkout and payment confirmation.
* In `pvp/challenge-revenge-b-vs-a` the match and rating changes commit. An achievement
  update then tries to write `pvpWins`, which the original Prisma model does not accept.
  The client gets `INTERNAL_ERROR`. A normal challenge also has a successful recording.
  On the Rattle server the win [counts](../../realm/online/REPAIRS.md#beating-another-player-counts).
* The recording for unreadable manual combat sessions uses a Redis list where the
  original expects a string. Both start and round return 503 `COMBAT_SESSION_UNAVAILABLE`.
  Removing the bad key lets the next start succeed.
* The seed omits the advertised Vanguard Gauntlets template. The expedition shop returns
  `TEMPLATE_NOT_FOUND`. A separate setup inserts a template for the advertised item, then
  exercises the real purchase and token deduction. The Rattle server
  [sells all fifteen items](../../realm/online/REPAIRS.md) once their rows are there.
* `expedition/expedition-no-room-auto` returns `NO_ROOM` after clearing the next-round
  timestamp. `recovery/decayed` returns `NODE_DEPLETED` after removing the resource node.

## What actions count towards a reward

Source paths below are relative to `apps/api/src/` at the pinned revision.

* **Guild tax.** At 10%, crafting one plank costs 6 turns and reports no tax.
  The first plank leaves the character at 40,002 XP and the skill at 40,008 XP,
  both still at level 20. Crafting three costs 17 and credits 1 turn.
  In `tax/mine-copper` a request for 70 spends 67 and credits 6. The service
  rounds down from the actual debit.
  After moving the member's last activity back a week, the 137-turn exploration
  raises both contribution counters from 12 to 25. The weekly total carries over.
  The mouse fight costs 50 turns and adds guild XP without a treasury credit.
  See `services/guildTaxService.ts:130-148`, `services/gatheringRouteService.ts:337-362`
  and `services/combat/startRouteService.ts:209`.
* **Personal quests.** In `questing`, the same two 500-turn explorations complete
  targets of 800 and 1,000. Progress stops at each target. The chest quest advances
  on explorations 2 and 7. Two batches of swords complete the 24-item daily quest,
  but the weekly quest counts rare or better items and takes four batches. The
  defender earns Arena win and damage credit. A claimed kill quest pays 5 tokens.
  See `services/questService.ts:288-317`, `services/exploration/startRouteService.ts:458-463`,
  `services/crafting/craftRouteService.ts:284-289` and `routes/pvp.ts:113-135`.
* **Shared contracts.** In `contracts`, two members contribute one gathering action
  each. Completion awards 50 guild XP, 125 treasury turns and 7 renown. The third
  action leaves the completed counter at 2 and adds no second reward or log entry.
  Boss signup alone gives credit for a round, before anyone fights.
  Both members can unlock `Contract Worker` at the same time. In the recording at
  `e38dde0c`, one member saw their own unlock before the zone announcement about
  the other member. On replay the same member saw those messages in reverse order.
  See `services/guildContractService.ts:145-189` and `routes/boss.ts:243`.

## Combat and expedition outcomes

* In `combat`, melee, ranged and magic each beat the Field Mouse. The defeat
  leaves a creature at 70 of 72 HP in `persisted_mobs`.
* In `boss`, a real final round sets HP to zero, clears the next round and
  completes the event. The active list is empty. The defeated boss still
  has a detail view and refuses signup with 410 `ENCOUNTER_ENDED`.
* In `bossfall`, both participants receive XP, an Alpha Wolf Fang trophy drop and
  the first boss achievement, even though one dealt zero damage. A bystander sees
  the defeat with `myRewards: null` and no reward map. The kill closes the world
  event and announces it globally and locally. When both fighters fall in the
  second encounter, the event stays active and the wolf waits at 286 HP.
  See `services/bossEncounter/resolution.ts:439-472,474-531`,
  `services/bossLootService.ts:107-147` and `routes/boss.ts:179-194`.
* In `conquest`, the fixture reduces the enemies' HP to exercise every room.
  Five clears award 43 base tokens per member. Completion adds another 43.
  The per-room auto-resolve bonuses add 10 to each player's spendable balance
  only. The shop therefore shows **96** while the membership row records **86**.
  Guild XP reaches 225 and renown stays at 17. See
  `services/expeditionRoundService.ts:684-706` and `services/expeditionLootService.ts:151-164`.
* In `walk-guild-26` a member changes a vest with 20 health for a coat without any after the sign-up. The row
  keeps the old maximum of 224 for every rest, while the fight works out 204. So in `85-sweep` this member
  begins above the maximum, and Regeneration in the first round takes 20 points away. No line of the log tells it, but
  the attempt ends with `totalHealing: -20`. See `services/expeditionTransitionService.ts:85-89`,
  `services/expeditionRoundService.ts:132-149` and `packages/game-engine/src/combat/combatHelpers.ts:143-147`.
* In `brews`, both potion rotations defend in rounds 2 through 5, then attack
  in round 6. With an empty stack the first action falls back to defence and
  the attack comes in round 2. The first successful forge spends luck but keeps
  protection. Failure consumes the remaining luck and protection, saving the
  sword. The next failure destroys it. See `services/combat/startRouteService.ts:210`,
  `services/buffService.ts:50-73` and `routes/crafting/forge.ts:187,228-242,274-275`.
* In `escapes`, the wounded escape leaves 1 HP, the clean escape leaves 15 and
  the knockout costs 104 turns to recover. The first fight leaves the golem at
  102 of 120 HP. The next fight opens at 102. Aging the later wound by two hours
  removes the old row and the next golem starts at full health.
  See `services/persistedMobService.ts:62-81` and `services/combat/startRouteService.ts:184-189,402-408`.

## Season archives and tavern announcements

* **A successful merge response can contain failures.** In `finale`, all three
  ranked entrants receive permanent achievements and hall of fame entries.
  The merge returns HTTP 200 with one merged player and two errors. Foreign keys
  from `pvp_matches.attacker_id` and `roulette_bets.player_id` prevent deletion of
  the fighter and bettor. Each failed transaction rolls back its archive. The
  third character is archived and removed. The season remains `ended`.
  See `services/seasonMergeService.ts:530-617`.
* In `tavern`, the quest board comments on an achievement and the guard on a
  newly discovered zone. Reading a reaction writes a row for that listener,
  NPC and activity. An immediate repeat returns null. After expiry even a new
  listener gets null and leaves no row. See `services/chatActivityService.ts:302-355`.

## Concurrency

In `guild/guild-upgrade-treasury-race` two players reserve distinct 5,000-turn upgrades
against the same 5,000-turn treasury. Both returned 200. The resulting guild row held
**−5,000 turns**. Treat this as an accounting defect when assessing intentional changes.

After disbanding the first guild, the suite uses a new guild for both grant
cases. In `guild/guild-grant-before-upgrade`, the 5,000-turn grant raised the
treasury from 3,000 to 8,000. The client set a 250 ms delay before sending the
`Crafting Fortune` request. The upgrade spent all 8,000 turns. Both requests returned 200.

The setup for `guild/guild-admin-treasury-vs-upgrade-race` deletes that upgrade
and resets the treasury to 3,000. Without the delay, the upgrade found too few
turns and returned 400 `INSUFFICIENT_TREASURY`. The grant left
8,000 turns. If the grant commits first, the upgrade can succeed and leave
zero. This race ends the suite, so neither outcome affects a later step.

In `contention`, three simultaneous exchanges spent 10, 11 and 12 turns.
The balance fell from 10,000 to 9,967.

In `recovery/resolve-twice` one player sends **Auto-Resolve** for the same one-room site twice.
The recorded replies were 500 and 200. The recorder checks that the bank fell
by exactly 50 turns, from 10,000 to 9,950 in this recording.
An earlier replay also saw both requests succeed and spend 100 turns together.
The [transaction](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.ts#L217)
reads the site again, but neither locks it nor checks how many rows its delete removed.
Check the turn bank and the rewards together when comparing a different schedule.

Boss resolution reads signups without an explicit sort and awards the kill
to the player with the greatest cumulative damage
(`services/bossEncounter/resolution.ts:143,271-298`). In an earlier replay,
the two concurrent signups appeared in reverse order before a one-HP kill.
The killer and rewards changed too. In all, **157 fields differed across nine
later steps**, including 109 at resolution. The refreshed `boss` suite signs up the fighters
sequentially for the kill. It races the two signups on the second encounter,
which is cancelled before combat.

The expedition status endpoint orders members by signup time, but force-start
and combat read members without an explicit sort (`services/expeditionService.ts:321,380`,
`services/expeditionHelpers.ts:140-149` and `services/expeditionRoundService.ts:371,521`).
Both fights use sequential signups. After the second party wipes, recruitment
reopens. Two players race to sign up, then the leader abandons the expedition.
Their order can still appear in the abandonment log.

Exact matches vary by run. The [published replay](verification/README.md)
matched 2,648 of 2,684 steps. Earlier controls on the previous cases matched
2,639 and 2,633 of 2,668 steps. In the published replay, the undelayed
grant committed first. Crafting Fortune succeeded and the treasury reached
zero. The delayed case matched in full.

Different schedules can give different replies or committed rows even with the same time
and random draws. Two concurrent Arena challenges against the same defender can leave
different final ratings. A guild project contribution or the final postage charge may go
to either caller. Concurrent roulette bets can appear in different orders. The [matrix](COVERAGE.md#simultaneous-requests)
lists each batch in request order. Inspect every difference, including later reads of
the contested rows.

One reply can vary without a second player. `unseeded/vex-no-catalogue` reads a catalogue
with no items. The original looks up all items at the same time and names whichever lookup
fails first, so the item in its error message differs between runs.

In `rechecks`, the defender's rating moves between the challenge's admission check
and its transactional recheck. The original returns 409 `OUT_OF_BRACKET`, distinct
from 400 for a target already outside the bracket. Advancing an expedition between
reads produces 409 `CONCURRENT_MODIFICATION`. A concurrent abandonment after the
initial site read produced 409 `ENCOUNTER_SITE_UNAVAILABLE`. Failing before the
initial read instead produces 404.

## Interpreting refusals

The [refusal audit](REFUSALS.md) distinguishes observed responses from possible
errors in the source. Check the individual recordings when different messages
share a code. A 409 from one race only establishes the result for that schedule.
