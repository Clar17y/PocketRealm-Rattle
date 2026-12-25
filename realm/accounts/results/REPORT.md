# The right password no longer tells a guesser that it is right

After five wrong passwords the original locks an account for the rest of 15 minutes. Whoever keeps guessing gets "Invalid credentials" for every wrong password. Only the right one is answered with "Account temporarily locked". The lock keeps the guesser out and confirms the password at the same time. In 400 generated sign-in histories, 3,957 wrong guesses fell into a lock and got the answer that gives this away. The private game checks the lock first and answers every password in the same way.

[Guide](../README.md) · [Rules](../CONTRACT.md) · [Rule library](../src/lib.rt) · [Hash functions](../../digest/src/lib.rt) · [Sessions](../../app/src/session.rt) · [Account file](../../app/src/account_store.rt)

*Draft. The study of a finished release is still missing.*

## What is proved

The kernel decides whether a password is acceptable, whether an attempt still fits into its window, when an account is locked, whether a recovery code opens it, when a session ends, which settings are valid and how many turns the rest button offers. For each of these functions the compiler has checked a proof that the result follows the written rule for every input.

SHA-256, HMAC and PBKDF2 are proved against rules built on the round and schedule definitions of the pinned logic. The proof covers the returned bytes. It says nothing about the time a comparison or a hash takes, and it doesn't show that PBKDF2 is hard to guess. That is an assumption about SHA-256, as everywhere.

Whether the application calls these rules in the right place is not proved. The tests below observe it.

To see whether the written rules are strict enough, we changed 35 single places in the program, 25 in the account rules and 10 in the hash functions. The compiler refused every one at the rule we had named for it. The functions for padding, long keys and repetition have proofs written by hand. A change there breaks the text of the proof first, so we don't count it, and rely on the comparison with OpenSSL.

## What was compared

| Recorded check | Coverage |
|---|---|
| [Passwords](account_replay.json) | 5,928, among them all 838 common ones in several spellings and every length limit |
| [Attempt windows](account_replay.json) | 180 sequences, 60 of them through the original's own counter |
| [Sign-ins](account_replay.json) | 400 histories of 30 attempts and all 8 combinations of account, lock and password |
| [Recovery codes](account_replay.json) | 200 histories through the original's token code, with the last valid millisecond |
| [Settings](account_replay.json) | 6,168 values through the original's settings route and its database defaults |
| [Quick rest](account_replay.json) | 61,591 calls of the original's button |
| [Hash functions](../../digest/results/digest_replay.json) | 2,327 rows against OpenSSL, 6 published vectors and one password with a million rounds |
| [Private game over HTTP](account_restart.json) | Registration, guessing, sessions, a changed password, recovery, a closed terminal, damaged files, crashes while writing, settings and casino payments after everyone signed out |
| [Older character path](arrival_compare.json) | 2 games and 4 restarts with the new pages |

The [comparison](../../checks/account_replay.mjs) runs the [pinned services](../../checks/account-reference.mjs) on data held in memory. No database, Redis or bcrypt ran. The limiter package of the original is not available here, so the plain window that its options describe is our model. A small stand-in replaces zod. The original's own version of zod gives the same rows.

## What a slow hash costs

A new password gets 1,000,000 rounds. In the finished application one sign-in used 0.76 to 1.03 seconds of processor time on the development PC while many other programs were running, and the answer took 1.5 to 5.5 seconds. An idle PC should answer sooner, but we have not timed the finished application on one. The game serves one request at a time, so everybody waits for a sign-in. A name takes at most five wrong passwords in 15 minutes, and all unknown names together ten. In a group of three that is 25 calculations. In a group of 64 somebody who tries every name could keep the game busy for about a third of the time.

## Findings in the original

- The lock confirms a right guess, as described above.
- The 24-hour limit for unused sessions and the clean-up of old tokens are defined but never used.
- Changing the password or the address has no limit on wrong passwords, and the reset form has no limiter at all.
- Signing in with an unknown address skips the slow password check, so the answer comes sooner.
- Addresses are compared exactly at sign-in, but in lower case for the reset limit.
- The quick rest target applies to health only. Rounding can ask for ten turns more than needed.

These are readings of the pinned source, confirmed by the comparison only where a table row above covers them.

## Limits

Everything runs on one computer over an unencrypted local connection. The host can read and replace every file. Sessions, locks and codes are forgotten at a restart, so somebody who can restart the game can also reset the limits. A stolen `accounts.save` lets its finder try passwords at their own speed, and only the slow hash and a good password stand against that. PBKDF2 needs little memory, so special hardware can test many passwords at once.
