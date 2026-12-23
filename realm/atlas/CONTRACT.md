# World map, discovery and travel

Use the [pinned world seed](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed.ts), [zone discovery](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneDiscoveryService.ts) and [travel routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts). Each location has a permanent index in this order.

| ID | Location | Fare | Exploration to complete | Forward edges and discovery thresholds |
|---:|---|---:|---:|---|
| 0 | Millbrook | 0 | 0 | 1 at 0% |
| 1 | Forest Edge | 50 | 30000 | 2 at 40%, 3 at 60% |
| 2 | Deep Forest | 150 | 45000 | 4 at 50%, 6 at 70% |
| 3 | Cave Entrance | 150 | 45000 | 5 at 60% |
| 4 | Ancient Grove | 300 | 60000 | |
| 5 | Deep Mines | 300 | 60000 | |
| 6 | Whispering Plains | 250 | 60000 | 7 at 50% |
| 7 | Thornwall | 0 | 0 | 8 at 40%, 9 at 60% |
| 8 | Haunted Marsh | 400 | 80000 | 10 at 70% |
| 9 | Crystal Caverns | 400 | 80000 | |
| 10 | Sunken Ruins | 500 | 100000 | |

Every listed edge has a reverse edge with threshold zero. Start in Millbrook with Forest Edge known. Town arrival discovers the town and its neighbors and replaces the home town. In particular, Thornwall grants both forward exits without exploring the town. Preserve existing discoveries and separate exploration history, sites and gathering nodes by zone. Entering a zone alone never repeatedly grants starter items or new starter resources.

Only travel along a known, directed edge from the current zone while able to act. Returning to the immediately previous zone swaps the two positions, costs nothing and draws no encounters, even on repeated shuttles. Charge destination fare from a town, origin fare from the wilderness. Paid wilderness travel pre-rolls a 4% ambush check for each fare turn, in order. Use the origin roster, unlocked tiers, weights, prefix and elite checks. Keep evolving health, pools, loot, XP and wear. Escape stays at origin. A knockout sends the character home in recovery without a return edge. Both stop travel and refund unplayed turns. Keep earlier earned rewards. Use the existing local no-guild, no-tax and automatic-combat profile.

A map should distinguish the current zone, known destinations and undiscovered frontiers. Reject invalid locations, hidden destinations and cross-zone gathering or sites. Keep existing saves readable and refuse stale, unaffordable or invalid attempts without changing anything. Compare tables and transitions to the pinned source, including thresholds, completion, free returns, wilderness departures, town arrival and early termination. Report exactly which zones, enemies, resources and features are playable at each step.
