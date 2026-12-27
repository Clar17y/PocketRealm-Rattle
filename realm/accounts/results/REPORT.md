# The right password no longer tells a guesser that it is right

After five wrong passwords the original locks an account until 15 minutes after the first of them. Whoever keeps guessing gets "Invalid credentials" for every wrong password. Only the right one is answered with "Account temporarily locked". The lock keeps the guesser out and confirms the password at the same time. In 400 generated sign-in histories, 3,904 wrong guesses fell into a lock and got the answer that gives this away. The private game looks at the lock first and answers every password in the same way.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Rule library](../src/lib.rt) · [Hash functions](../../digest/src/lib.rt) · [Sign-in](../../app/src/sign_in.rt) · [Sessions](../../app/src/session.rt) · [Account file](../../app/src/account_store.rt)

## Another way to store a password

The original stores passwords with bcrypt at cost 10. The pinned Rattle library has neither bcrypt nor another function that is made for passwords. We therefore added SHA-256, HMAC and PBKDF2, proved them against their formal rules, and give every new password its own random salt and 1,000,000 rounds. The two methods have nothing in common, so passwords of the original game can't be taken over.

`accounts.save` holds the salt, the number of rounds and the result for each member. The password itself is never written, and neither are invitations, recovery codes and cookies. Sessions exist only in memory. A new password counts once it is on disk.

## Differences on purpose

- The name and an invitation from the host replace the email address. The game sends no email. A recovery code appears on the host's terminal, and the host passes it on. The [contract](../CONTRACT.md#email-for-a-later-deployment) keeps the original's email rules for a later deployment.
- A restart signs everybody out and forgets locks, attempts and codes. The original keeps sessions for 30 days after their last renewal.
- A session ends after 24 hours without use. The original defines this limit and never applies it.
- A member can have eight sessions, sees them in a list and can end each one. The original has no such limit and no such list.
- An ended session stops at once. In the original an access token stays valid for up to 15 minutes after signing out or changing the password.
- Attempts are counted for each name, because everybody comes from the same local address. Anyone who can open the page and knows a name can lock that member out of signing in, as in the original with an email address. Open sessions go on, and the right invitation or recovery code always gets through.
- Wrong invitations and codes are not limited, because nobody can guess 256 random bits. The original allows five registrations in 15 minutes from each network address.
- Five wrong current passwords close the change of the password for up to 15 minutes. The original doesn't limit them.
- A new password works at once. It lifts a lock and ends an unused recovery code. The original does neither.
- Sixteen of the twenty original settings have an effect here. The save format has room for all of them.

## Proof coverage

The compiler checks the [named rules](../specs/Lib.antt) for every input. They decide how the length of a password counts and which refusal comes first, whether an attempt still fits into its window, when a name is locked, whether a recovery code still works, when a session ends, which settings are valid and how many turns the rest button offers. SHA-256, HMAC and PBKDF2 are proved against [rules](../../digest/specs/Lib.antt) that use the round and schedule definitions of the pinned logic.

The search in the list of common passwords is not proved. We tried every word of the list in several spellings against the original. The proof of the hash functions covers the returned bytes. It says nothing about the time that a comparison takes, and it doesn't show that PBKDF2 is hard to guess. That the application applies these rules in the right place is not proved either. It rests on the tests below, like saving, restarting and the pages.

All 35 new deliberate faults were refused, 20 of them with a printed counterexample. For the other 15 the checker names the broken rule. The functions for padding, long keys and repeated rounds have proofs written by hand. A change there breaks the text of the proof first, so we don't count such faults and rely on the comparison with OpenSSL.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Passwords](account_replay.json) | 5,928, among them all 838 common ones in several spellings and both limits of the length |
| [Attempt windows](account_replay.json) | 120 sequences, 60 of them through the original's own counter |
| [Sign-ins](account_replay.json) | 400 histories of 30 attempts and all 8 combinations of account, lock and password |
| [Recovery codes](account_replay.json) | 200 histories through the original's token code, with the last valid millisecond |
| [Sessions](account_replay.json) | 144 ages and pauses on both sides of the two limits |
| [Settings](account_replay.json) | 6,168 values through the original's settings route, and its database defaults |
| [Warnings](account_replay.json) | All 30 pairs of rarity and threshold, and 5,950 pairs of current and maximum health up to 1,037 |
| [Quick rest](account_replay.json) | 74,470 calls of the original's button, 13,359 of them with a guild tax of up to 20 percent |
| [Hash functions](digest_replay.json) | 2,327 rows against OpenSSL, among them 6 published vectors and one password with a million rounds |
| [Private games](account_restart.json) | At least 316 replies and 288 copies of save files searched for every password, code and cookie |
| [Damaged files](account_restart.json) | 12 altered account files, all refused |
| [Interrupted writes](account_restart.json) | 2 moments, before and after the new account file replaced the old one |

The [account rules](../../checks/account_replay.mjs) are compared with the [original's own code](../../checks/account-reference.mjs) on data in memory. No database, Redis or bcrypt ran. The original's package for limiting requests was not available, so a plain window with the original's options stands in for it. The comparisons also refused 14 altered answers to the account rules and 5 to the hash functions.

In the [private games](../../checks/account_restart.py) three players register, guess, sign in with up to nine browsers, change and recover passwords and restart the real server. Twenty wrong codes in a row don't keep the right one out, and together they take less than a second of processor time. In one game the terminal disappears, and the older recovery code still works. In another the terminal is paused, and the others play on. Closing its window ends the game, and the accounts are there after the restart. In a third the casino's wheel stops after the last session has ended, and both bets are settled within ten seconds. We also killed the game while it replaced the account file. The account then opened with either the old or the new password. All passwords and codes are random and belong to games that are deleted after the test. These tests stop the game, not the computer. We did not test a power failure.

Agents also reviewed the security of an earlier build and played through its pages. Neither is among the recorded checks. They found three faults. Five wrong codes from anybody kept the right one out, a terminal paused with Ctrl+S stopped the game for everybody, and a new password could be refused because of older guesses. The tests above now cover all three.

## What a slow hash costs

The game answers one request at a time, so everybody waits while a password is checked. In each window of 15 minutes a name takes at most five wrong passwords, with or without an account, and all names outside the group together take ten. Strangers can therefore cause 25 slow calculations in a group of three and 330 in a group of 64. The right password clears the count of wrong ones. If a member signs in between the guesses, nine of them fit into one window. If that happens to every member, strangers can cause 37 calculations in a group of three and 586 in a group of 64. After a new password the counting starts again. A window begins with the first attempt and does not slide, so nine wrong passwords can also come close together around its end. A wrong invitation or recovery code causes none. The [table below](#measured-cost) shows how long a sign-in and an ordinary page take.

## What else we found in the original

- The page for a forgotten password doesn't tell whether an address is known. Registration does, because it refuses an address that is taken.
- Signing in with an unknown address skips the slow password check, so the answer comes sooner. Here an unknown name costs the same calculation.
- Changing the password or the address has no limit on wrong passwords, and the reset form has no limit at all.
- An unused reset link still works after the password or the address has changed, and can replace the new password.
- A reset doesn't lift a lock, so the right new password is refused until the lock ends.
- Addresses are compared exactly at sign-in, but in lower case for the reset limit.
- The clean-up of old tokens is defined but never used.
- The quick rest target applies to health only, and rounding can ask for ten turns more than needed. We kept both.

These are readings of the pinned source. The table above lists what we also ran.

## Measured cost

We measured this area again when [eleven others](../../seasons/results/REPORT.md#measured-cost) were released, because its contract and two of its records had changed. The [first measurement](https://github.com/Clar17y/PocketRealm-Rattle/tree/8b707e3d99868806cb949c8be4d37c0feb2f9a63/realm/accounts/results/REPORT.md#measured-cost) belongs to an earlier program.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/2f9708266b5e7b236d260957f03269ed55730c9c) and its tests took 1,374.41 seconds with the existing compiler and cache and reached 27,985,560 KiB. That covers the game with the tests of the application and of the wiki, and 729 steps came from the cache. Other work may have shared the machine at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/7cd8d2b5ba4aa90f2d8775b553954e4f18158d92) took 9.57 seconds, with every test program from the cache, and gave the same binary. Between the two, only documents, records and their tests and checks changed. All 1666 tests across 78 targets passed, including 848 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 7,115,240-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1427 inputs and the three records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 67 parts and ran up to 4 at once. They finished in 9,145.29 seconds. Added together, the parts ran for 32,811.55 seconds. The largest process reached 2,557,732 KiB. Together they rejected all 1101 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The part with everything except the deliberate faults stopped in its first run, because a request of one comparison got no answer within five seconds on the busy machine. It passed when we ran it again with the same executable. The times include both runs. The comparison of the binaries, the use of the cache, the conditions of the timings, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/account_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Create an account (ms) | 20 | 358.8370 | 370.5713 | 355.7446 | 368.6030 |
| Sign in (ms) | 20 | 349.2759 | 357.8805 | 351.1170 | 359.7240 |
| Wrong password (ms) | 20 | 350.5720 | 358.8920 | 353.2718 | 364.9675 |
| Unknown name (ms) | 20 | 350.4073 | 359.4806 | 351.7008 | 367.3055 |
| Page of a signed-in player (ms) | 200 | 0.4319 | 0.5771 | 0.4307 | 0.5274 |

We took these times with the second of the two builds. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. In each run, five new groups of four members create their accounts. For each member somebody also tries an unknown name and a wrong password. Then the member signs in and opens the first page of the game ten times. These are local requests, one after another. They say nothing about a public server.

## Limits

Everything runs on one computer over an unencrypted local connection. Another program there can collect the cookie of a player who opens its page in the same browser. The clock of sessions and locks stands still while the computer sleeps. The host can read and replace every file, and whoever can restart the game can also reset the limits. A stolen `accounts.save` lets its finder try passwords at their own speed. Only the slow hash and a good password stand against that, and PBKDF2 needs so little memory that special hardware can test many passwords at once. The password rule is the original's, a length and a list of common passwords. A hundred times the letter a passes. Passwords are compared byte by byte. Some systems store an accented letter as one character and others as two, and the two do not match.
