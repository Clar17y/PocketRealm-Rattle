# Linked Discord characters

After [admission](../CONTRACT.md), character reads take the active player of the
linked account. A missing active player and an absent link are different errors. No read creates a turn bank,
skill or character. Rankings use the all-time score expressions, with no entries for an ended realm.

An eight-character code expires after 15 minutes, including at the exact deadline.
Only its keyed digest goes into storage. One transaction checks and consumes it, inserts the link and
grants the title once. A losing claim rolls back, even if a competing account or user linked with another code.
A local refusal of the announcement returns 500 and leaves the link in place. Connection loss before commit
can undo both. The original announces after committing the link. Unlink clears role sync and keeps the title.
A receipt can be repeated for an active link only.

Item and mob matches use all matching IDs of one season. Resources can match substrings and choose a tier
independently of their zones. Choose the active realm, then permanent, then the newest remaining realm.

A pending duel records both player IDs. Only the challenged user can accept before the two-minute deadline.
Unlinking does not cancel the challenge. The guarded claim,
fight and completion share a transaction. Failure before completion leaves the challenge pending.
A local database refusal or missing row on the final read keeps the completed write.
A concurrent accept waits and gets 409 after a successful completion. The [fight](../../../shared/arena/CONTRACT.md)
leaves the player, bank, inventory, allocation and rating unchanged.
Replay entries keep their names. The summary on a page shows current names for the two participants.

The rules in pure have separate proofs. The database and integration behaviour needs comparisons and trials.
Up to 256 private rank answers stay for RANKING_SECONDS, keyed by player, category, season and active status.
Zero disables storage. A refused refresh may use the same position at its old time. The original refreshes
all realms together every 15 minutes. Here each position has its own refresh time.
The original reads after commit. Here a lost connection during the final read can still undo the fight.
