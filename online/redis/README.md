# Account lockouts in Redis

The [original sign-in service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/lockoutService.ts)
counts failures under `login:lockout:<accountId>`. Five failures lock an account for
the remainder of a 900-second window starting with the first failure.

The [Rattle adapter](src/lib.rt) takes the authenticated service's account ID.
It never takes a key, player name, email address or password from a form. The
caller decides when to check, record a failure or clear after a successful login.
Each action requests one command. The existing [account rule](../../realm/accounts/src/lib.rt)
decides whether a live counter meets the threshold.

| Action | Redis operation | Result |
| --- | --- | --- |
| Check | `EVAL_RO <read_counter.lua> 1 <key>` | A missing key is open. A positive count with an expiry is open or locked. An invalid value, missing expiry or unavailable store returns `Unavailable`. |
| Record a failure | `EVAL <record_failure.lua> 1 <key> 900` | Return the updated count. An uncertain result must never cause an automatic second increment. |
| Clear | `DEL` | A confirmed deletion or an already empty key returns `Cleared`. |

The [read script](read_counter.lua) checks the value and expiry together to
detect interrupted legacy writes. This adds an expiry check to the original
`GET` in the same round trip. The [write script](record_failure.lua) creates
the first counter and its expiry in one
`SET ... EX` command. Later increments retain the original deadline. It accepts a
positive integer lifetime up to 2,147,483,647 seconds. It rejects wrong types,
noncanonical counters, results beyond the Rattle unsigned 32-bit range and an
existing counter without an expiry. A legacy key without an expiry requires
explicit correction. The script leaves the original value untouched.

The [checks](checks.py) exercise concurrent writers, expiration, validation and
reset on real Redis 7. The [lab](../lab.py) also starts a new native client for
each operation, pauses Redis and checks that an unavailable store cannot be
mistaken for an empty counter. The local game's password and session handling
are unchanged.
