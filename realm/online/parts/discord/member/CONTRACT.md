# Linked Discord characters

After [admission](../CONTRACT.md), character reads take the active player of the
linked account. A missing active player and an absent link are different errors. No read creates a turn bank,
skill or character. Rankings use the all-time score expressions, with no entries for an ended realm.
Skills and turns use the character visible at the start of the read even if a season merge finishes during it.

An eight-character code expires after 15 minutes, including at the exact deadline.
Only its keyed digest goes into storage. One transaction checks and consumes it, inserts the link and
grants the title once. A losing claim rolls back, even if a competing account or user linked with another code.
A local refusal of the announcement returns 500 and leaves the link in place. Connection loss before commit
can undo both. The original announces after committing the link. Unlink clears role sync and keeps the title.
A receipt can be repeated for an active link only. Only the winning unlink reports success.
The role receipt returns the sync time it wrote even if the link disappears before the reply.
A link timestamp before 1970 can fail a whole role batch or roll back an unlink.

Each code draw gets its own 15 minutes. Once a claim commits, a competing claim sees an invalid code
before checking for conflicting links. If a competing link disappears before the insert is rechecked,
this server can retry the claim while its code is valid. The worker dates the link and first title
at the start of the action and announces the title only if it inserted the badge.

Item and mob cards take details from the first match in one season. Drops and mob zones use all its
matches. Items show at most one recipe. Resources can match substrings and choose a tier
independently of their zones. Choose the active realm, then permanent, then the newest remaining realm.
Each card uses one snapshot, so a newly activated season can first appear on the next request.
The JSON limit of 32 nested containers applies even to unused item stats.

A pending duel records both player IDs. The challenger is checked first, so their error takes precedence
if both lookups fail. Only the challenged user can accept in the two minutes after both lookups succeed.
Code claims and duel acceptances check the worker's start time. A first query that waits past expiry can still succeed.
Registering a message confirms the binding written even if the duel is deleted before the reply.
Unlinking does not cancel the challenge. The guarded claim,
fight and completion share a transaction. Failure before completion leaves the challenge pending.
If the final read fails locally or finds no row, the transaction can still commit with a 500 or 404
respectively. The original reads after commit. Here a lost connection during the final read can still undo the fight.
A competing accept gets 409 if it sees the completed duel or 503 if the lock wait times out. The
[fight](../../../shared/arena/CONTRACT.md)
leaves the player, bank, inventory, allocation and rating unchanged.
Challenges use the names from the link lookups. Replay entries keep the names read after acceptance.
The summary uses current names and recognizes a matching winner ID even if it is an empty string.

The pure rules check panic freedom and prove properties of deadlines, page offsets and rank freshness.
Comparisons and trials check database and integration behaviour.
The cache holds up to 256 private ranks by player, category, season and active status. `RANKING_SECONDS`
sets their freshness limit.
Zero disables storage. A refused refresh may use the same position at its old time. On a read the
original can refresh the permanent realm and active seasons together after 15 minutes if it gets the
lock. Here each position has its own refresh time.
Casino rankings sum in 64 bits, so a total above 2,147,483,647 in another realm cannot hide a position here.
A refresh without settled bets clears both casino categories. XP ranks use exact integers even when
displayed totals round to the same number. A season named by the ID `permanent` has its own board,
separate from players without a season. An empty player ID can still have a position.
