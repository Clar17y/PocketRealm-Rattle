# Browser messages

Six of the seven preferences select browser messages. The full turn bank flag is stored but unused by this sender.
Boss defeat and expedition failure use different tags. Failed and victorious expeditions
share a tag and a preference. The data holds the screen type and the applicable match, encounter or expedition ID.

The record size is 4096. The last byte of plaintext is 2 and the authentication tag costs 16 bytes.
The size clauses cover both sides of the resulting 4079-byte limit. Only 404 and 410 mean expired.
Proofs cover those limits, expiry decisions, the final marker, record layout and absence of panic. The message strings, JSON, flag mapping,
origin and twelve-hour expiry are checked by examples and replay.
