# Linked Discord characters

The application checks the bot key or session and validates the fields. Reads take the active player of the
linked account. A missing active player and an absent link are different errors. No read creates a turn bank,
skill or character. Rankings use the all-time score expressions, with no entries for an ended realm.

Only the keyed digest of a code goes into storage. One transaction checks and consumes it, inserts the link and
grants the title once. A losing claim rolls back, even if a competing account or user linked with another code.
A local refusal of the announcement leaves the link in place. Unlink clears role sync and keeps the title.
A receipt can be repeated for an active link only.

Item and mob matches use all matching IDs of one season. Resources can match substrings and choose a tier
independently of their zones. Choose the active realm, then permanent, then the newest remaining realm.

A pending duel records both player IDs. Only the challenged user can accept before expiry. The guarded claim,
fight, completion and first page read share a transaction. Failure therefore needs no compensating update.
A concurrent accept waits for the result. No player, bank, inventory, allocation or rating changes.
Replay entries keep their names. The summary on a page shows current names for the two participants.

The rules in pure have separate proofs. The database and integration behaviour needs comparisons and trials.
Up to 256 private rank answers stay for RANKING_SECONDS, keyed by player, category, season and active status.
Zero disables storage. A refused refresh may use the same position at its old time. The original refreshes
all realms together every 15 minutes. Here each position has its own refresh time.
The original performs its final duel read after commit, so a failed final read there can leave a completed duel.
