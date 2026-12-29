# Take your guild on an expedition

[Start a private party](../friends/README.md) · [Found a guild](../guilds/README.md) · [Expedition rules](CONTRACT.md)

An expedition leads members of one guild through four rooms of enemies to a final boss. **Signing up costs 300 turns, again for every attempt.** The game plays the rounds for you, so nobody has to be online when one starts.

1. An officer or the guild leader opens **Guild**, then **Expeditions**. The page offers **Launch** from character level 10. Your confirmation works only for the guild that showed it. A launch costs the guild treasury 50,000 turns, whatever happens next. The game picks one of four dungeons.
2. Members of character level 10 or higher choose **Sign Up (300 turns)** within ten minutes. You join with full health, stamina and mana. You cannot take it back.
3. With five members or more the expedition starts by itself after ten minutes. An officer can start it earlier with at least one. If the time runs out with fewer than five, it ends and no turns are returned.
4. A round follows every two minutes, against the final boss every three. Choose an enemy with **Target** and somebody for your heals with **Heal Target**, or leave both to the game. These buttons work across rounds of the same room and attempt. After you clear a room, the game forgets your enemy and keeps your choice of ally.
5. An officer can play the next round at once with **Force Next Round**. Before the first round of a room, **Auto-Resolve** plays the whole room at once. An officer’s orders expire when the round, room, attempt or status changes.

Leave the page open and it shows by itself what happens. It loads again every 30 seconds and right after each round. While you can still sign up it stands still, so that it does not interrupt you.

The game uses your equipment, skills and guild bonuses as they are when a room starts, and your active [template](../rotations/README.md) and potions as they are in each round. A template with a taunt keeps enemies away from the others. If somebody has nothing to attack with, they defend.

While your attempt is running you cannot fight elsewhere, explore, gather, craft, forge, take gear apart, train, travel, or challenge and scout anybody in the [Arena](../pvp/README.md). The Teleport Scroll and the Hearthstone count as travel. If you still have a [fight by hand](../siteplay/README.md) open in a site, you can finish it first. You can still change equipment and templates, rest, trade, write mail, buy other scrolls, spar with a friend and sign up for a [world boss](../encounters/README.md). A line above your character's pages reminds you. Others can still attack you in the Arena. During the sign-up nothing is locked.

## Win, wipe or stop

Clearing a room pays everyone who signed up, even those who fell, and gives the guild 25 experience. After five minutes the next room starts. Until then everybody stands up again and regains part of their health, stamina and mana. Your expedition token balance can reach 4,294,967,295. You lose any excess, including bonuses, and everyone else still gets their share.

If **nobody** is left standing, the attempt is over. The first two times the expedition opens for ten more minutes with new rooms, and everybody has to sign up and pay again. The third time it ends.

The final boss ends the expedition. Everybody then receives the tokens of all rooms once more, and the guild another 100 experience.

After the end everyone who was signed up waits seven days before they can launch another expedition. They can still join one that somebody else launches. The guild waits eighteen hours. An officer can stop an expedition at any time with **Abandon**, with the same waits. If too few signed up in time, only the guild waits.

If your save file is full, you can't launch an expedition or sign up for one. It never stops the expedition for the others. The guild gets no experience for a step only if none of its members has a save that the game can read and that has room left.

If you leave the guild on the way, you fight on and are paid, but you no longer see the expedition. While standing, you can still use the two target buttons on a page you kept open. You lose the right to give officer orders. If the guild is disbanded, its expedition is gone at once. Then nobody gets tokens and nobody has to wait.

Home and the guild overview show the deadline, whether you have signed up and how many people are missing. The expedition page puts you first in the participant list. After the end it shows the last result and your completion bonus if you won. The weekly launch lock is yours. Another eligible officer can launch once the guild pause ends.

**History** keeps the guild's expeditions and explains how each ended. If an empty retry was called back, **View expedition** opens the previous fight when there was one. Each attempt shows the room it reached, everybody's damage and healing, and its rounds in detail. **Auto-Resolve** drops the rounds of earlier rooms from that log, as in the original.

## Tokens

| Room | Tokens |
|---|---:|
| Trash | 5 |
| Elite | 8 |
| Final boss | 20 |

A room played with **Auto-Resolve** adds a quarter, rounded down. The tokens belong to you and stay yours if you leave the guild. The **Expedition Shop** shows three sets of equipment. As in the original, the game has no such items yet, so it refuses every purchase and you keep your tokens.

Expeditions of the second and third tier have no dungeons yet either.

## Backups

After the first expedition, back up the entire stopped party directory. It then also holds `expeditions.save`. Older versions of the game can't open a character who has signed up. If the game stopped during a round, start the same version once more before you update, so it can finish the round. Never remove `expeditions.save` to get past a refusal at startup. The game keeps the 200 expeditions that finished most recently and the details of the latest rounds. An interrupted launch or sign-up must still satisfy the rules at the time of the order.

If the game was stopped when a step was due, it takes that one step at the next start, and the following ones count from then.

## Reproduce the study

For enemy attacks, the proofs cover each member’s score and which score wins. The comparison checks that the scores follow the party order and the right member receives the attack.

Follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/raid_replay.mjs --reference-only
node realm/checks/raidfight_replay.mjs --reference-only
bash scripts/verify-realm.sh
```
