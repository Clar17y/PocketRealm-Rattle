# Live with world events

[Rules](CONTRACT.md) · [What we tested](results/REPORT.md) · [Play alone](../arrival/README.md) · [Start a private party](../friends/README.md)

For a few hours an event makes one zone, or every zone, easier, harder or richer. Events come on their own, also while the game is closed. You can also find one while exploring.

1. Open **World Events** from the Location page of a named character.
2. If you play alone, choose **Start world events**. This costs no turns and cannot be undone. The first event starts at once. In a private party nobody has to do this. The events begin on their own when the game has been running for five minutes.
3. Look at the page before you spend turns. It shows events everywhere, events in your zone and events in other zones, each with what it changes and how long it still lasts.

Up to four events run at the same time, at most one of them everywhere and at most two in one zone. An event in one zone lasts six hours, one that is everywhere four. More than half an hour passes between two events that come on their own.

## What events change

| Event | Effect |
| --- | --- |
| Mob damage or health | Enemies you hunt, enemies that ambush you while exploring and enemies in encounter sites are stronger or weaker. |
| Mob spawns | You meet more or fewer ambushes and encounter sites while exploring. If the event names a family, that family comes more often. |
| Yield up | You gather more for the same turns, sometimes even more than the place still held. |
| Yield down | You gather the same amount, but every action costs more turns. |
| Drop rate | Nothing. The original shows these events and never uses them, and so does this version. |

A badge marks the enemies, encounter sites and resources that an event concerns. Green helps you, red does not. Check the turns per action before you gather. Enemies on the road between two zones are never changed. No event changes experience.

The events at the moment of your action count for the whole action. A wounded enemy that got away keeps its health, so it can still be stronger than usual after the event is over. Reports of fights, journeys and rooms keep the events of their time.

## Finding an event

A journey can trigger one of ten events in its zone. It needs a free place there. If there is none, the journey says nothing about it. The event starts when you return and does not change the journey that found it. Before world events begin, a journey only notes what it saw.

## Backups

Alone, the events are part of the character's own save. In a party they are in `events.save` next to `realm.save`. Back up the whole folder of a stopped party and never remove one file to get past a refusal at startup. If the game stopped during a journey that found an event, start the same version once more before you update, so it can finish the journey. Older versions of the game cannot open a character whom an event has touched. If you set the computer's clock back to before the last change, the game refuses to open the character or the party until that time has passed again. If the party is already running, its characters wait as well. Friends and rankings stay open for whoever is signed in, but a new sign-in is refused until then.

Check the computer's date before you start a party. If it is far ahead, the game writes the events and bosses of that day, and the party stays closed until the day comes. Only a backup of the whole folder helps then. The game notices that `events.save` is missing only while the file of a member still shows an event. Otherwise the events simply begin again.

## Reproduce the comparison

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/event_data.mjs
node realm/checks/event_replay.mjs --reference-only
node realm/checks/event_effects.mjs --reference-only
python3 -B -m unittest discover -s realm/worldevents/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/worldevents/results/check.py --timings ordered/realm/worldevents
```
