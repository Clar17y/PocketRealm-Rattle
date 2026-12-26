# Check and write the original's password hashes

The original stores passwords with [`bcrypt`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts) at cost 10. A server that takes over its accounts must accept those hashes, and new ones must be accepted by the original. No published package for Rattle offers bcrypt under a license that this project can use.

## Rules

[Provos and Mazières](https://www.usenix.org/legacy/events/usenix99/provos/provos.pdf) define the function. The password ends in a zero byte, and of both together the first 72 bytes count. The state starts as [Blowfish's](https://www.schneier.com/academic/archives/1994/09/description_of_a_new.html): the fraction of pi in binary, as 18 subkeys and four tables of 256 words. It is mixed once with password and salt and then 2^cost times with each of the two alone. At the end the text `OrpheanBeholderScryDoubt` is enciphered 64 times.

The stored text is `$2b$`, two digits of cost, `$`, 22 letters of salt and 31 letters of the digest's first 23 bytes, in bcrypt's own alphabet. The version `2a` means the same and is accepted too. `2x` and `2y` are refused, because the original never wrote them. So are costs outside of 4 to 31, and salts whose last letter has bits that no byte takes.

A password may hold zero bytes. Then more of it counts than in bcrypt's first version, which ended at the first zero. Node's package behaves the same way.

The comparison returns only yes or no. It may stop at the first different byte. That tells an attacker nothing he can use, because he can't choose the digest of his guess.

## Evidence

Prove the result equal to the rules for every password of fewer than 2^50 bytes, every salt and every cost from 4 to 31, and the table equal to pi as Machin's formula gives it. Check published hashes and those that the yardstick recorded. Compare with another implementation on random passwords and salts, among them empty ones, those of 71 to 73 bytes and letters outside of ASCII. Measure the time at cost 10.

The salt must come from the system's random source. One check at cost 10 takes about as long as thousands of other requests, so the server must limit sign-ins before it calls this crate.
