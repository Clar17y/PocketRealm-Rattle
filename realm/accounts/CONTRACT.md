# Come back to your character with a name and a password

Port the account pages and the player settings of the original to the private group game. Today an invitation opens the game for one hour and is worth nothing after a restart. With accounts, a member uses the invitation once to choose a password and signs in with name and password from then on. The rules come from the [account service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts), the [password check](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/passwordValidation.ts), the [lockout](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/lockoutService.ts), the [reset tokens](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authTokenService.ts), the [session limits](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/auth.ts), the [settings route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts) and the [settings screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Settings.tsx).

## The password hash

The original uses bcrypt with cost 10. The pinned Rattle library supplies secure random numbers, but no password hash and no SHA-2 that a program can call. This feature therefore adds one crate, `realm/digest`, with three published functions: SHA-256 (FIPS 180-4), HMAC-SHA-256 (RFC 2104) and PBKDF2-HMAC-SHA-256 (RFC 8018). Its formal rules reuse the SHA-256 round and schedule definitions that the pinned logic already contains. The crate must agree with the published test vectors and with Node's `crypto` for many lengths around every block limit before the game uses it.

Every password gets its own random 16-byte salt from the operating system. The account file holds the salt, the number of rounds and the 32-byte result, never the password itself. A new password uses 1,000,000 rounds. In the finished application one sign-in then took 0.76 to 1.03 seconds of processor time on the development PC, measured while many other programs were running. The number is stored with each password, so a later change leaves older passwords valid. A stored number outside 1 to 1,000,000 refuses the file, so a changed file can't make a sign-in slower than a new password does.

PBKDF2 replaces bcrypt, and the two results are unrelated. Password hashes of the original game cannot be imported. Unlike bcrypt, which ignores everything after 72 bytes, PBKDF2 uses the whole password. The game answers one request at a time, so everybody waits while a password is checked. The limits below bound this time. In each window of 15 minutes, strangers can cause five calculations for each name of the group and ten for all other names together. If the member signs in between their guesses, that clears the count of wrong passwords, and strangers can cause up to nine for this name. After a new password the counting starts again.

## What a member can do

- **Register.** Enter the name from the invitation, the invitation code and a password twice. The host has already chosen the name under the original rule of 3 to 32 ASCII letters, digits or underscores. The code replaces the email address as proof of who is asking. It works once. A member with an account gets no further invitations, and an invitation alone no longer opens the game.
- **Sign in** with the exact name and the password, in more than one browser at a time, and sign out.
- **See their sessions**, with the time since each sign-in and last use, and end one or all of the others. The page tells an ended browser why: the session ran out, a ninth sign-in replaced it, another browser ended it, the password changed or the game restarted.
- **Come back** through the printed address. A browser that is still signed in goes straight to its character. Any other gets the sign-in page.
- **Change the password** by entering the current one. All sessions end, including this one.
- **Get back in** after forgetting it. The page gives the same answer for every name. If the name has an account, a recovery code appears on the host's private terminal, and the host decides whether to pass it on.
- **Change settings** that have an effect in this edition.

**The running game never waits for its terminal.** If the output is closed, full or paused with Ctrl+S, the game goes on without the line. A new code that cannot be shown at once never becomes valid, not even when the terminal continues, and an older one stays as it was. The page answers as always, because any other answer would tell whether the name has an account. Notes about a waiting world boss are dropped in the same way. A start is stricter. A game that cannot show its address and its invitations does not open. Closing the window of the terminal ends the game, like any other program that runs in it. Everything saved is there after the next start.

**Nobody has to be signed in** for what the clock does. Rounds of a world boss and payments of the casino happen on time after the last session has ended, and letters stay where they are.

These rules replace the sign-in part of the [friends contract](../friends/CONTRACT.md), where an invitation opens the session and a new sign-in ends the previous one. Its rules for the random source, the cookie, the form tokens and the checks of every request still apply.

## Roles

This edition stores no role. Two kinds of people exist.

- A **member** is on the list of names that the host gives when creating the group. The invitation for that name, shown only on the host's terminal, turns it into an account. All members have the same rights. Each reaches only their own character and their own sessions.
- The **host** starts the game, reads its terminal and owns the save directory. The host has no account, no password and no page in this feature. With a recovery code the host can take over any account, but not unnoticed, because every session of that member ends.

Nobody can grant, change or withdraw a role in the game, and the list of members is fixed once the group exists. The account file has no field for a role. Whoever changes that file can replace a password but gains no other right.

The application decides who is asking in one place, for every request, before any page or action of a member:

1. `Sessions::caller` compares the cookie with the open sessions in memory. It returns the number of the member and of the session, or the reason for a refusal.
2. The address must lie below `/w/WORLD/c/NAME/` with the name of exactly that member.
3. A form must also carry the token of exactly that session, which `Sessions::submitted` checks.

No name, number or field that a browser sends takes part in the first step. Without a session only the sign-in, registration and recovery pages, the style sheet and the pictures work.

A feature for the host needs its own secret from the terminal, its own session and its own check on every request. It must never derive the host from a member's session, name, number or password, and a member's cookie must not open its pages.

The original stores `player` or `admin` with each account. Its source contains nothing that grants `admin`, so somebody has to set it in the database. Administrator routes read the role again from the database for every request, and the chat does so before it pins a message. The view of a boss fight trusts the role inside the access token, which stays valid for up to 15 minutes after a change.

## Exact rules

**Password.** Count UTF-16 units, as the original does. Fewer than 10 is too short and more than 100 is too long. Otherwise refuse a password that matches one of the original's 838 common passwords after lower-casing. Check in that order and use the messages of the original password check.

**Attempts.** Count all attempts, including successful ones, for each name. A window starts with its first attempt and later attempts never extend it.

| Attempt | Allowed | Window |
|---|---|---|
| Sign in | 10 | 15 minutes |
| Ask for a recovery code | 3 | 1 hour |

Invitations and recovery codes have no such limit. Each is a random number of 256 bits, which nobody can guess, and a limit would let strangers keep the right code out. A wrong code costs a short comparison. The slow calculation follows only after the right code and an acceptable password.

**Lock.** Five wrong passwords lock signing in with a name until 15 minutes after the first of them. That goes for every name of the group, also without an account. A correct password clears the count before that. Wrong current passwords in an open session have their own count and their own lock with the same numbers. They close only the change of the password.

**New password.** It works at once, whether it comes with an invitation, with a recovery code or in an open session. It ends every session of the account and an unused recovery code, and it clears the attempts and both locks of that name. Only the limit on asking for a code goes on.

**Recovery code.** It is valid for one hour, including the last millisecond, and only once. A new code replaces the previous one. A refused password does not use it up.

**Session.** It ends 24 hours after its last use or 30 days after sign-in, whichever comes first. Every sign-in gets a new random cookie and form token. An account can have eight sessions. One more ends the session that has been unused for the longest time. Friends shows a member as online if one of their browsers asked for a page in the last five minutes. The original looks for an open connection instead. Keep the last 64 sign-out explanations per member in memory. Check expiry before recording a password change. A member cookie lasts one extra day to carry the expiry explanation and grants no extra time to play.

**Clock.** All these times stand still while the computer sleeps. A session, a lock or a code can therefore last longer than the clock on the wall says.

**Settings.** The original accepts these values. A character without changes uses the defaults and keeps its save file as it is.

| Setting | Values | Default | Effect here |
|---|---|---|---|
| Default Explore Turns | 100 to 2,500 in steps of 10 | 100 | Fills in the exploration form |
| Quick-Rest Heal Target | 25, 50, 75 or 100% | 100% | Sizes the rest button |
| Default to Max Quantity | on or off | off | Fills in the largest batch for stackable recipes |
| Low HP Warning | on or off | on | Asks before a fight or journey below 25% health |
| Confirm Before Drop / Salvage / Sell | Off, or Common to Legendary | Uncommon | Asks before gear of this rarity or better is discarded or sold, also before anybody has worn it. Other goods have no rarity. Discarding them always asks, and selling them takes a quantity instead |
| Forge Destruction Confirmation | Off, or Common to Legendary | Rare | Asks before the Forge risks gear of this rarity or better |
| Combat Log Speed, Exploration Playback Speed | 100 to 1,000 ms in steps of 100 | 800 ms | None, results appear at once |
| Auto-Skip Known Combat | on or off | off | None, there is no playback to skip |
| Loot Reveal Popup | Off, or Common to Legendary | Uncommon | None, there is no popup |
| NPC Dialogue, Item Flavour Text, Bestiary Lore | on or off | on | None, these texts are not in this edition |
| Seven push notifications | on or off | on | None, the game sends no notifications |

The page offers only the settings with an effect. The rules and the save format cover all twenty, so another feature can add its control without a new format. The quick rest button restores the chosen share of missing health and all missing stamina and mana. It takes the most effective turns any of the three needs, raises them for guild tax like a fixed price, rounds up to tens, asks for at least 10 and never for more than the player has. Only the turns used are charged. The result tells these turns and the HP gained, including zero.

The original also lets a player make the current town their home. Here every arrival in a town already does that, and the save format requires it, so there is nothing left to set.

## Adaptations

- Every visitor reaches the game through the same local address, so attempts are counted for each member name instead of each address. Names outside the group share one set of windows. Anyone who can open the page and knows a name can keep that member from signing in, as in the original with an email address. Open sessions keep working, and the right invitation or recovery code always gets through. The original also allows only five registrations in 15 minutes from each network address.
- A locked account refuses before looking at the password. The original looks first and says "locked" only for the right password, which tells a guesser that the guess was right.
- The answers are the same for every name, but the limits are not. A lock, or the shared windows of unknown names, can show that a name belongs to the group. The original keeps that from strangers.
- After a sign-in the game answers with a redirect, so a reload never sends the password again. The printed address redirects too. It leads to a path that changes with every start and that anybody who can open the game can see. Only the random cookie identifies a member.
- Five wrong current passwords close the change of the password until 15 minutes after the first of them. The original does not limit them.
- A new password lifts a lock and ends an unused recovery code. In the original both stay. The right new password is then refused until the lock ends, and an old reset link can still replace it, even after the address has changed.
- Sessions, recovery codes and attempt counts live only in memory. A restart keeps the accounts and signs everyone out. The original keeps sessions for 30 days after their last renewal and defines the 24-hour limit without using it.
- One cookie replaces the original's pair of access and refresh tokens. An ended session stops at once instead of within 15 minutes.
- Secrets are compared without an early exit. The proof covers the answer and not the time a processor needs.

## Email, for a later deployment

Nothing here sends email, so registration has no address, verification or reward for it. A public deployment should restore the original rules:

- The address must match the pattern of zod 3.25.76 and be unique. Signing in uses the address exactly as stored.
- A verification link is valid for 24 hours, and a new one replaces the old. The first verification grants 3 days of Champion on top of any remaining time. A signed-in player can ask for the message again 3 times an hour.
- Changing the address needs the password, marks the new address as unverified and sends a new link.
- Each network address can register five times in 15 minutes.
- A reset link is valid for one hour and goes only to a verified address, at most 3 times an hour for each address and 5 times an hour for each network address. The page never says whether an address is known.

## Not included

No public registration, email, social sign-in, second factor, administrator pages, account deletion, season characters, Champion purchase or archives. The group trusts its [host](#roles).

## Evidence

Prove the SHA-256 steps, and prove the password order, attempt windows, lock, recovery code, session limits, setting ranges, confirmations and quick rest for all inputs. Check the hash functions against the FIPS and RFC vectors and against Node. Compare them with the pinned original on both sides of each limit, on every common password in several spellings and on whole sequences of attempts. Add faults that break one rule each. In the running game, show registration, several sessions, ending them, a changed password, recovery, a restart, damaged and foreign account files, interrupted writes, stale and repeated forms, and requests for another member's account. Search every page, error, log and save for the secrets used. Keep proved decisions, comparisons and observed behaviour apart in the report.

## Corrections of 25 December 2026

A security review and a play test of the finished feature showed that some of these rules were wrong. The text above is the corrected one. These statements stood here before:

- *Use an invitation or recovery code five times in 15 minutes.* The game refused before it looked at the code. After five wrong codes from anybody who knew the name, the right one was refused too.
- *A wrong current password counts towards the lock.* It shared the count of the sign-in page. By guessing there, a stranger could also keep a signed-in member from changing the password.
- *Five wrong passwords lock the account.* A name without an account never locked, although each guess cost the same calculation.
- *Recovery does not lift a lock.* The page asked for the new password and then refused it. This is what the original does.
- Nothing said that an unused recovery code survives a change of the password. It did, and it could replace the new password.
- *Without a terminal the running game goes on.* That held only for a closed output. A terminal paused with Ctrl+S stopped the game for everybody. Closing the window has always ended it.
- *A stored number of up to 20,000,000 rounds can't stall the game.* By the measurement above, one sign-in would then have taken 15 to 21 seconds.
- The limits of a session were given without saying that their clock stops while the computer sleeps.
- *In each window of 15 minutes, strangers can cause five calculations for each name of the group.* A later review on the same day found that this left out the member's own sign-in, which allows up to nine. The rules for attempts and the lock were right and stay as they are.
- *Goods without a rarity always ask.* That is true only when they are discarded. They have always been sold with a quantity and one click. The rule for gear was right, but the game did not follow it for gear that nobody had worn yet, and asked at every setting. The game is repaired.

## Addition of 25 December 2026

The table of settings says that NPC Dialogue has no effect here. With the [chat](../chat/CONTRACT.md) it has one: it turns off what the townspeople say. So the settings page offers it as a seventh control, on by default. The rules and the save format stay as they are.

## Added on 25 December 2026

Two wishes from a play test. The rules above stay as they are.

- The list of sessions names the browser and the system of each sign-in, as far as the request says so. The game chooses the words from its own short list. The text of the request is never shown, stored or logged. It is no proof either, because a browser can call itself anything.
- The answer to a locked name and to too many attempts says how long this lasts at most: 15 minutes, or an hour for recovery codes. Everybody gets the same number. The exact rest would tell a stranger when somebody else has tried that name.

## Controls added on 26 December 2026

The [original settings page](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Settings.tsx#L752-L797) gives Item Flavour Text and Bestiary Lore separate switches. They control the descriptions in the inventory and the creature entries respectively. NPC Dialogue controls the townspeople as described in the [chat contract](../chat/CONTRACT.md), including their ordinary lines.

The seven Notifications switches, in order, are PvP attacks, PvP scouts, Boss appeared, Boss defeated, Turn bank full, Expedition recruiting and Expedition finished. They apply to the private game's notices when the host's desk is present. There is no subscription or push service. All ten switches start on. Their numbers are 11 through 20 in PR36. The page saves all sixteen controls together and preserves settings without controls. A missing or invalid value refuses the whole form.
