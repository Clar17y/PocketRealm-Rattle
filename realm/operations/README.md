# Host a private group

[Start a private group](../friends/README.md) · [Rules](CONTRACT.md) · [Findings and limits](results/REPORT.md)

Whoever starts the game runs it. As the host you have a desk of your own: you can help a member who lost something, start an event, answer reports, pause the game and close an account. No member can reach it, whatever they hold or guess.

## Open the desk

1. The terminal in which you started the game shows a line with `Host` and 64 characters after the invitations. It is new after every start.
2. Open the address that the game printed with `host` at the end, such as `http://127.0.0.1:PORT/host`, and paste the 64 characters.
3. Choose **Leave the desk** when you are done.

Only one browser holds the desk. Entering the code again moves it there. The desk is no character: if you play too, sign in with your name as everybody does, best in another browser profile. Never show the code to anybody. It opens every character of the group.

## Help a member

Choose a name under **Members**. Each form asks for an optional private reason, which only the desk shows.

| Form | What happens |
|---|---|
| Give turns | Up to 1,000,000. The bank takes what fits, and the log says how many |
| Give experience, set the level | Attribute points follow the level. A level goes down only while its points are unspent |
| Set skill levels | Fill in the skills that should change |
| Give an item | Search by a part of the name or by kind. Found equipment comes unidentified |
| Give Champion time | 1 to 3,650 days with a larger turn bank, faster turns and the title Champion |
| Give quest tokens | Once the member has opened the quests |
| Discover all zones, move to a zone | After the first journey. A town becomes the home |

A crafted or awarded piece isn't in the list. The save explains each of them by its craft or its award, so a gift would make it unreadable.

**Take back the last change** works until the member plays on. Only the latest character change across the whole group qualifies. Even a grant that adds zero turns replaces the previous change. The **Log** keeps your newest 1,000 decisions with their numbers. A decision is written there before it happens. If the computer stops in between, the next start finishes it. It never happens twice.

If the desk says that something changed after the page was opened, nothing was done. Look at the log and try again.

## Events, bosses and pauses

The desk names the running season. Bosses, events and the casino payment schedule on the desk belong to Preseason. A member’s page shows which character they play. Turns and items you give always go to their first character.

Under **World events** you start an event for one zone (six hours) or for everybody (four hours), and you can end each early. The zones keep their limits: two events, or a boss with one event, and four in the whole land. An event for everybody, or for one kind of enemy or resource, needs a check more than half an hour after the last one. If no event can start, the page explains why and when to check again. **Call a boss** brings one to its zone when no other is there.

**Pause the game** when you want to repair something in peace. Players can read and sign in. They cannot act or send reports. You can still give grants and decide reports. Shared fights, bosses and events wait. Expired events stay visible until play resumes. Turns and health follow the clock as always. The pause survives a restart. A notice at the top of each page stays until you continue.

**Ban** signs a member out at once and refuses their password and invitation. Their character, letters and place in a shared fight stay, and you can lift the ban at any time.

## Reports

Members choose **Report** at the top of their pages. After trimming spaces, the summary needs at least 5 characters and the description at least 10. They see the state of their own reports, never your notes or the reports of others. Each member can have 20 reports waiting. A new state also appears under **Notices**, where a member reads what happened meanwhile: somebody scouted or challenged them, a boss came or fell, their guild launched an expedition, one they fought in was won or lost, a season ended, or the turn bank is full.

Open **Reports** at the desk, read one and decide: its state, a note for yourself, duplicates and flags. Select the status, an optional inclusive UTC start date and a limit from 1 to 500. The default is 100. The page says how many will be sent and whether more match. **Export this list** gives one line of JSON for each report without a name. Addresses, tokens and passwords are replaced. Of a report that the member didn't call public it holds only the summary and the page, as in the original. Read the file before you pass it on, because no rule finds every private word.

Somebody else, or an assistant, can sort the export. Keep the `id` and `reference` of each report together. A number alone may refer to a different report after a restore. Paste the answer under **Decide several at once**, one line for each report:

```json
{"id": "SUP-00000001", "reference": "fa654401e26a958a012a0111340acb54", "status": "accepted", "note": "Seen in the forest too"}
{"id": "SUP-00000002", "reference": "bb4756a77e3e49e08b47159fdf44b55d", "status": "duplicate", "duplicateTicketIds": ["SUP-00000001"]}
```

All lines are checked first. If one is wrong, the page names it and nothing changes.

## Figures

**Figures** shows everybody in one table: level, turns, what they won, gathered and crafted, where they are and how far they are in the guide. Below it are the skills of the whole group and the size of every save file. A file that is more than nine tenths full stands out.

**Response times** shows how long the game took to answer, over the last hour or up to 30 days. Ten groups of pages and forms are measured. P95 is the time in which 95 of 100 requests were answered. Errors are also the refusals of a rule, such as a journey without enough turns. The game keeps only counts, no names and no addresses. It writes them once a minute, so a crash loses the last minute at most.

## Copies of the save folder

On each day on which the game runs, it copies the whole save folder into `copies`, under the date in UTC. The copy of the day and the six newest others stay. Nobody gets an answer until the copy is done. For a few friends that is a moment, for 64 members it can be several seconds. The desk shows the date of the last one. If a copy fails, the terminal and the desk say why, the game goes on and tries again every hour. A copy on the same disk doesn't help when the disk breaks, so take one elsewhere from time to time.

A copy holds all that the game keeps, so also the members' letters and the salted check values of their passwords. Without them nobody could play on from it. Only your user account can open the files. Keep a copy that you take elsewhere just as private.

Stop the game. Keep the current folder intact and restore **one complete date** to a new, empty directory with private permissions. For example, from the parent of the game folder, run

```sh
cd "$HOME/.local/share" &&
mkdir -m 700 pocketrealm-restored &&
cp -a pocketrealm-friends/copies/2026-12-24/. pocketrealm-restored/ &&
diff -qr pocketrealm-friends/copies/2026-12-24 pocketrealm-restored
```

Check that every command succeeded, the comparison reported no differences, and the copy contains the expected roster, member files, shared files and season folders. Start the game with the restored directory only after these checks. Never fill a gap with a file from another day. A same-party mixture may load even if the files disagree. An older `accounts.save`, for instance, can restore an earlier password while leaving later progress in place.

## For a program that watches the game

`/health/live` answers as long as the game runs. `/health/ready` answers with status 503 when somebody else has changed the save files. `/health` always answers with 200 and says `ok` or `degraded`. None of them needs a session, and none says anything about the group.

## Limits

The desk changes the permanent characters, not those of a season. A season has its own [commands](../seasons/README.md#host-a-season) while the game is stopped. Guild treasuries, waiting times of expeditions and pinned chat messages are not on the desk yet. A boss fight can't be ended, only won. There is no way to read letters or passwords. The desk works on the same computer as the game, without encryption, like the rest of it. Champion time is shared, so an active grant also gives the member's seasonal characters the higher turn rate, turn limit, template limit and reward bonuses.

## Check it yourself

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/operations_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/operations/results
bash scripts/verify-realm.sh
```
