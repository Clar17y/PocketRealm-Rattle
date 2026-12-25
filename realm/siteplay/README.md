# Fight site rooms your way

[Rules](CONTRACT.md) · [Combat templates](../rotations/README.md) · [Rooms before this version](../rooms/README.md)

Find a site while you explore, then open **Sites**. Every room now has two buttons.

- **Auto-fight room** plays the whole room at once with your active template and charges its turns. Without a template you use Light Attack, as before.
- **Fight room by hand** opens **Site fight**. Each click on **Next round** plays the next step of your active template. Before every round you can choose a target and switch to another template.

The game has no list of single actions to click, and neither does the original. A template with one step is the way to choose exactly one action.

## A fight by hand

1. Check the enemies. Elites and mini-bosses have more health and their own moves. A mini-boss announces its strongest move one round ahead.
2. Pick a target or leave **The weakest enemy** selected. Area attacks strike everybody. A missed blow can jump to another enemy.
3. Choose **Next round** and read what happened: your action, hits, enemy moves, potions, effects and the health that is left.
4. Close the browser or restart the game whenever you like. The fight waits at the same round for 84 hours.

You pay 50 turns for each enemy when the fight ends. If you have fewer turns by then, the fight is lost without a cost or a reward. **Abandon site** ends a fight for free and removes the site.

During a fight you cannot travel, hunt, explore, gather, craft, forge or train, and you cannot scout or attack anybody in the [Arena](../pvp/README.md). Others can still attack you, which leaves your room as it is. You can still rest, change equipment, edit templates and read your mail. The fight keeps the equipment, health and potions it started with, so changes count from the next room. Turns spent on rest during a fight are wasted, because its result replaces your health, stamina and mana. It brings potions only if the template that is active at the start uses one.

## Results

Clear a room to earn experience and move on to the next one. The last room opens the chest. Only rooms fought automatically improve the chest.

| End | Automatic | By hand |
| --- | --- | --- |
| You lose | Defeated enemies stay down | The enemies you beat in this fight are back |
| You and the last enemy fall together | Victory with no health left | Reward and knockout |
| Nobody wins | Defeat after 100 rounds | Defeat after 1,000 rounds |

One enemy leaves a site every four hours, also during a fight. An enemy that has left the site by the end gives no reward.

[World events](../worldevents/README.md) make the enemies of a room stronger or weaker. The events at the start count for the whole fight. The fight page and the report name them. An event that begins later waits for your next fight.

Some talents do nothing in rooms, as in the original: Battle Cry, Berserker Rage, Elixir, Suppressed, Frozen, Sniper's Mark, Regeneration, life leech and armour piercing. The original help says that decayed rooms lose the automatic bonus. Its code never does that, so this game doesn't either.

## Try your build for free

Open **Training grounds** in a town. The page lists every creature you have beaten, by zone, with the variants you have met. Choose one and press **Train**.

Your own character fights, with the health, stamina, mana, equipment, talents and active template it has right now. The creature starts with full health. Afterwards you can read every round, until your next training fight.

Training costs no turns and earns nothing. Your health, potions and equipment stay as they are. Wait a minute between two fights.

- Rest first if you want to see your build at full strength. Without any health you cannot train.
- Potions stay in your bag. A template step that asks for one plays its other action or Defend.
- World events do not change the creatures here.

The practice fighter with three opponents is still there, further down on the same page.

## Saves

Older characters open unchanged. Before this version a room was always decided in one step, so no save holds a half-fought room. A partly cleared site continues with its next room, and its finished rooms count as automatic. After your first fight by hand, your first room with a template or your first training fight against a creature, older versions of the game can't open that character. Back up the directory first.

## Reproduce the study

Follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/siteplay_replay.mjs --reference-only
node realm/checks/training_replay.mjs --reference-only
bash scripts/verify-realm.sh
```

The comparison plays every enemy, action, condition and potion through the original services and through the proved rules and compares every round. `siteplay_restart.py` plays real characters over HTTP, restarts the game after every round, repeats old forms and stops the process during a save. `training_replay.mjs` and `training_restart.py` do the same for training.
