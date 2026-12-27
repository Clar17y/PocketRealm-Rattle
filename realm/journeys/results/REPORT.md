# Journeys and exploration focus

Journeys were released together with ten other areas. The [report on the seasons](../../seasons/results/REPORT.md#measured-cost) describes their common build, its tests and the full check. That check refused all 23 [deliberate faults](../../checks/controls.py) in these rules, 7 of them with a printed counterexample, and repeated the comparison and the played games of the table with the released program. We did not time these pages.

The [comparison](../../checks/focus_replay.mjs) runs the [pinned sources](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) through [the reference driver](../../checks/focus-reference.mjs) before asking the native probe. Both receive the same discoveries, kills, skill levels, turn offers, event weights and random words. The driver checks changed answers and a missing line. Its model supplies the database and time.

| Recorded check | Coverage |
|---|---|
| [Pinned comparison](focus_replay.json) | 42,675 rows and 12 altered answers |
| Focus | 4,320 choices, including 2,982 unknown families, 800 resources elsewhere, 18 dropped targets and 42 lower tiers |
| Estimates | 7,503 explorations, 6,000 harvests and 6,000 rests |
| Routes | 121 ordered pairs of zones checked against 33 possible maps |
| Lists | 300 lists, including 146 with tied times and 247 requests beyond the end |
| Draws | 738 journeys, 3,760 ambushes, 3,760 sites and 3,078 gathering places |
| [HTTP journeys](focus_restart.json) | 2 tracked and 2 prospected solo, 2 simultaneous members and 1 seasonal character |
| Travel | 1 complete solo, 1 complete in a group, 1 short of turns, 1 escape and 2 knockouts |
| Lists over HTTP | 24 site pages and 12 gathering pages |
| Recovery | 19 stale forms, 12 damaged saves, 2 interrupted event writes and 4 interrupted trips |

The HTTP rows describe the campaign cases. The proved application repeated them with the same record. A discovery writes the event and the member before the World announcement. A restart between those writes finishes the discovery without inventing an announcement.

## What the original does

The [exploration preview](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Exploration.tsx#L151-L178) takes focus into account but ignores the current events and a Champion's cache bonus. The screen rounds the time left after guild tax down. The [journey](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L228-L266) rounds the guild's share down instead. The journey can therefore last one turn longer than the preview.

The [gathering estimate](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Gathering.tsx#L181-L206) rounds each action's yield down before adding. The actual harvest rounds after adding. The estimate can be low. Both roundings are preserved.

Tracking a family absent at the chosen tier can pause exploration. Below the family's first tier the server silently drops tracking. An expedition victory can unlock a family that never occurs in Forest Edge in the original. Here the family must belong to the zone. A [Bestiary Tome](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L347-L370) counts as a discovery for tracking because it raises the kill count to at least one.

## What a player will notice

The [rules](../CONTRACT.md) describe the differences. Server-rendered forms use an Estimate button and keep the most recent effective focus for its zone. The lists omit empty finds without deleting them on a page read. Use skill and zone to select a resource. The original resource-name filter rejects names with spaces and misses the others.

Auto-travel checks each fare and saves completed hops together. The original browser sends a request per hop. A free return stays available even with an empty turn bank. Earlier reports give way to usable items when a save is full. A save keeps a journeys record only for earlier hops, the latest focus or a tracked family still needed to replay template fights. Forest Edge and the rest of the map have separate reports. Each uses its own family when replaying ambushes and sites between fights.

The [HTTP campaign](../../checks/focus_restart.py) compares a whole trip with its separate hops and interrupts the replacement of both complete and partial trips. When a shared discovery is interrupted, it also checks that the character and the event come back as they were decided. The notice in the World chat is a later write and is not repeated. It uses temporary folders, a fixed clock and synthetic characters.
