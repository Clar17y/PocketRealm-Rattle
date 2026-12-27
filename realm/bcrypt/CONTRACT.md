# Check and write the original's password hashes

The original stores passwords with [`bcrypt`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts) at cost 10. A server that takes over its accounts must accept those hashes, and new ones must be accepted by the original. No published package for Rattle offers bcrypt under a license that this project can use.

## Rules

[Provos and Mazières](https://www.usenix.org/legacy/events/usenix99/provos/provos.pdf) define the function. The password ends in a zero byte, and of both together the first 72 bytes count. The state starts as [Blowfish's](https://www.schneier.com/academic/archives/1994/09/description_of_a_new.html): the fraction of pi in binary, as 18 subkeys and four tables of 256 words. It is mixed once with password and salt and then 2^cost times with each of the two alone. At the end the text `OrpheanBeholderScryDoubt` is enciphered 64 times.

The stored text is `$2b$`, two digits of cost, `$`, 22 letters of salt and 31 letters of the digest's first 23 bytes, in bcrypt's own alphabet. The version `2a` means the same and is accepted too. `2x` and `2y` are refused, because the original never wrote them. So are costs outside of 4 to 31, and salts whose last letter has bits that no byte takes.

A password may hold zero bytes. Then more of it counts than in bcrypt's first version, which ended at the first zero. Node's package behaves the same way.

The comparison returns only yes or no. It may stop at the first different byte. The proof makes no claim
about timing or resistance to password guessing.

## Evidence

For every password shorter than 2^50 bytes, every 16-byte salt and every unsigned cost up to 31,
`hash` must write the exact version 2b text in the [rules](specs/Lib.antt). For any stored bytes,
`matches` must return true exactly when those bytes are the version 2a or 2b text for that password,
some 16-byte salt and a cost from 4 to 31. This includes rejecting a hash written with a cost below 4.

The bound of 2^50 bytes keeps every length far below the range of a word. The server refuses a password of
1 MiB or more before it calls this crate. In the [tests](src/tests.rt), `signs_in` and `changed` have the
same guard, and the proof build accepts both calls behind it, also when a new hash follows a check.

The proof checks the 1,042 starting words against the [integer evaluation of Machin's formula](specs/Pi.antt).
It follows all 521 updates to pairs of words in each expansion, both expansions in each cost round,
and all 64 encipherings of each output block. Checking a hash recovers the version, cost and salt of
every valid text and compares the entire recomputed text. This also checks separators and unused bits.
The proof establishes agreement with the integer formula. It does not prove a real-number error bound.

The proof build passed for the library, its tests and the probe. Published hashes and one that the yardstick
recorded are among the tests. The [comparison](../checks/bcrypt_replay.py) with the C library's `crypt` used
300 random passwords of 0 to 119 letters, also outside of ASCII, with random salts and costs from 4 to 6. All
300 hashes were the same texts, and all 1,200 answers about right and changed passwords were right. A zero byte
in a password is covered by the proof and a test, not by this comparison. Higher costs are covered by the proof
and by published and recorded hashes.

The salt must come from the system's random source. One check at cost 10 takes about as long as thousands of other requests, so the server must limit sign-ins before it calls this crate.

The earlier cost-10 measurements on a busy machine ranged from 144 to 351 milliseconds per hash.
Those measurements predate the proofs. No executable hashing steps changed.
