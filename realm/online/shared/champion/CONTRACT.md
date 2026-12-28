# Champion access

All three callers use grant inside a player write. The account row serializes extensions by siblings.
The intent precedes the session. Existing rows belong to their original player even after expiry.
A conflict leaves the transaction usable for a fresh lookup. Only a new purchase extends the
later of the current expiry and the transaction clock and unlocks the title. An administrator
keeps the audit in this transaction. Empty IDs are stored but do not identify retries. A malformed
session without either identifier has no deduplication key, as in the original.

A signature authenticates the decimal timestamp, a period and the unchanged body with HMAC-SHA-256.
Compare all version-one tags in constant time for equal lengths. The last timestamp wins. Only past
timestamps older than five minutes fail the age check. Parse JSON only after verification.
Confirmation checks ownership before payment. A webhook checks event and payment before ownership.
Confirmation reads status in a separate action after commit.

The pure rules cover day conversion, the later start, signature age and the retry ceiling.
Database isolation, uniqueness, timing, provider responses and byte comparisons need runtime checks.
