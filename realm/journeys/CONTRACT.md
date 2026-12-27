# Look for something, know what to expect, and see every place

Port the Exploration Focus, the estimates before exploring, gathering and resting, travel through several zones, and the lists of sites and gathering places of all zones from [PocketRealm at the pinned revision](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31). A player can look for one family of creatures or one resource, read what a number of turns will probably bring, walk to any discovered zone with one press and find a site that was discovered days ago. Without a focus every draw, weight, journey and save stays exactly as it is today.

## Focus

A journey has at most one focus. Zero is none, 1 to 19 track family 0 to 18, and 32 to 56 prospect for resource 0 to 24. So both kinds together, which the original [refuses in its schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/helpers.ts#L39-L47), cannot even be asked for.

A family can be tracked in a zone once the bestiary [counts a kill for one of its creatures there](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationTrackingService.ts#L37-L104). The [Bestiary Tome](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L347-L370) raises that count to at least one. Knowledge brought home from a season also counts. Without a matching entry the journey is refused with `INVALID_TRACKING_FAMILY`. The [tier of the journey](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L62-L76) becomes the highest tier up to the chosen one in which that family lives. Only the highest unlocked tier earns progress, so a lower one [pauses it](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L145-L172) and the report says so. If the family has no creature up to the chosen tier, tracking is dropped without a word and the journey runs as if nothing had been chosen. The screen offers only families whose [lowest tier](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Exploration.tsx#L133-L135) is unlocked.

Any resource of the zone can be prospected, even above the player's skill. One from another zone is refused with `INVALID_PROSPECTING_RESOURCE`. Both checks come after the turns and the tier and [before the payment](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L145-L233).

The [constants](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L177-L191) act on the draws like this:

- Tracking multiplies the ambush and the site chance by 0.75, after the effect of [events](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L238-L266). Prospecting multiplies the site chance by a third and the chance of a gathering place by 3.
- When a creature or a site is picked, the tracked family counts four times and every other one 0.35 times, [unless the family is not among the candidates](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationTrackingService.ts#L15-L35). These factors come after those of the events.
- When a gathering place is picked, the prospected resource gets [a fixed share](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/resourceProspectingService.ts#L25-L71) and the others divide the rest evenly. The share is 0.5 at the required level and rises to 0.8 ten levels later. With only two resources in the zone it is 0.65 and 0.85. A level below the requirement counts like the requirement.
- Hidden caches, hidden paths, local events and bosses ignore the focus. So do ambushes on the road.

A focus changes chances and weights only. Each decision still takes the same number of draws in the same order. The pages preselect the focus of the last journey while it is still possible in the current zone. The original keeps it while its screen stays open.

The original also has a second pick of a family for a tracked site [without creatures](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcomeService.ts#L134-L204). It cannot happen: the family has a creature in the tier of the journey, or tracking was dropped.

## What to expect

Estimates draw nothing, save nothing and use the state of the moment. A form with an outdated revision gets `STALE_FORM`, as everywhere else.

**Exploring.** Show the four numbers of the [original panel](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Exploration.tsx#L151-L178): expected ambushes, sites and resources, and the chance of at least one cache in whole percent, at most 99. [Below one](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Exploration.tsx#L588-L615) an expectation has one decimal for ambushes and two for the others. From one on it is a rounded number behind a tilde. Rounding works on the exact binary value, half up, as `toFixed` and `Math.round` do. The panel knows the focus but neither events nor the better cache chance of a Champion, although the real draws use both. Keep that and say so on the page.

**Gathering.** Port the [numbers of the original screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Gathering.tsx#L131-L231): yield per action, actions, total yield, the event bonus or its higher cost, the warning when the place will be exhausted, the turns that exhaust it, the default turns and the presets. This estimate rounds the yield of each action down, while the real harvest rounds only the total. With a level bonus it is therefore often too low. That is kept, and the page calls it an estimate.

**Resting.** Port [the estimate for health](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/hp.ts#L99-L146) and [the one for stamina and mana](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/resources.ts#L67-L104): what comes back, the resulting value and the turns that are really needed. The [default and the presets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Rest.tsx#L83-L96) are rounded up to tens. With full health the screen says that resting still restores stamina and mana.

## Several zones in one step

The map offers every discovered zone. It takes [the shortest way](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/zoneRoutes.ts#L29-L70) through discovered zones. The eleven zones form a tree, so there is exactly one. It has at most seven hops.

[One press](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/hooks/useTravelActions.ts#L102-L251) walks the whole way. Every hop is a complete journey under the existing rules with its own fare, ambushes, refund, free return, quest and achievement progress. A free return and an arrival go on. An escape or a knockout ends the way. If a hop is refused, for example for missing turns, the way ends there, the hops before it stay and the page says why. If the first hop is refused, nothing changes at all.

The original sends one request per hop from the browser. Here the ordinary form for a journey takes any discovered zone, carries out all hops and writes one save. A neighbour is a single journey as before, with the same refusals. The revision still rises by one for each completed hop. An interruption leaves either all of them or none.

The [map](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/ZoneMap.tsx#L247-L277) shows and demands only the fare of the first hop. In the original it does so even where the return is free. This port keeps the existing sign for a free return and does not lock the button for a fare that nobody has to pay.

## Sites and gathering places of all zones

**Sites.** List every site with [living creatures](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L78-L321), eight per page. The list starts with the current zone, all families and the most dangerous first, which means the most living creatures and then the newest. The other order is the newest first. The filters offer the zones and families that have such a site, by name, and the current zone while it is chosen. Show the size, the rooms, living and total creatures, the cost of 50 turns for each living one, who is next, what has decayed and when the site was found.

**Gathering places.** List the [places with something left](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L69-L199) for one skill, newest first, eight per page, starting with the current zone. Show the name with its [size](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L55-L62), the required level, what is left, weathering, the yield per action and events. A place in another zone says that the player has to travel there first. The zones on offer come from the filtered list, so another zone is reached through all zones, as in the original.

A page number beyond the end shows the last page. Finds of one journey carry the same time in this port, so the later find counts as the newer one. Looking at a list never writes. The original deletes empty sites and places while listing them. Here they only stay out of the list and leave the save by the existing rules.

## What stays out

- The filter by type of resource. The original compares [a lower-case word](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L29-L86) with delivered names such as `Copper Ore`. A choice with a blank is refused and one without finds nothing. Each zone has at most one resource per skill, so zone and skill already select every type.
- The [estimate route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/exploration/estimate.ts#L18-L71) of the server. No screen of the original asks it.
- Guild tax and cheaper travel through guild upgrades, the lock during an expedition, the guided first journey and the scrolls of the shop. They belong to other areas. All estimates take the effective turns, so a tax can be put in front of them. Every hop asks for its own fare. The guided journey [ignores a focus](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L99-L101).
- Expedition creatures. In the original they all belong to Forest Edge and to tier 1. A victory over one offers its family for tracking there, for example Wolves, although no such creature can be met in that zone. The tracking is then dropped. This port does not count such victories here.
- Live clocks, sliders and polling. Pages are rendered by the server and hold no scripts. A button shows the estimate for other values.

## What a save keeps

A save gets one new record, `PR53`, outside lower numbers and inside higher ones, only when there is something to say. Saves without it stay byte for byte as they are, and older programs refuse the new record instead of misreading it. It holds

- the focus and the chosen tier of the most recent journey, if that journey had an effective focus,
- the tracked family of the other exploration report if it still has template fights to replay,
- the earlier hops of the last way through several zones, at most six, each with its zones, turns, experience, won fights and loot. The last hop is the ordinary travel report.

The first word after the tag holds the chosen tier plus 256 times the effective focus, or zero. Its upper sixteen bits hold the older tracking code. Forest Edge and the other zones keep separate combat reports. When replaying one of them, use its own family weights for ambushes and for the sites between them. A different family can have a different number of rooms, changing the draws before the next fight. Prospecting always uses two draws for a place, so no older prospecting choice is needed. Replacing a report removes its old tracking code. Only the latest focus is offered again.

Each earlier fare uses the low sixteen bits of its word. The upper sixteen count the rewards covered by XP Boost on that hop. A hop without the bonus keeps its old bytes. Each count is checked against its own fights and all retained reports together against the charges spent. A scroll can leave a player in a town away from home. Only arriving on foot sets home. A host move discards the whole travel report and keeps the exploration focus.

Reading refuses everything that could not have been written: a family without a recorded kill in that zone, a tier above the unlocked one or one that does not lead to the tier of the report, a resource of another zone, hops that do not follow each other over discovered neighbours at the time of the last trip, wrong fares, fights that were lost, out of turn, in a town or against creatures of other zones, more experience or loot than the fights give, and health that does not lead from one hop to the next. An empty record is refused too. If a save becomes too long, emptied sites and places go first, as today, and then the earlier hops.

In a party a journey that finds an event or a boss is kept with its inputs until both files are written. The focus is one of these inputs. Such a record without a focus keeps its old form.

## Invariants

1. Without a focus every probability, weight, draw, report and save is the same as before.
2. The tier of a tracked journey is never above the chosen one and never zero. Progress grows only at the highest unlocked tier.
3. Tracking and prospecting never both act.
4. A refused form changes nothing. Estimates and lists never write.
5. The turns paid on a way are the sum of what each hop would have cost alone, and the revision rises by the number of completed hops.
6. Every listed site or place is shown exactly once over all pages, in a strict order.
7. The focus of a shared journey gives the same result after an interruption.

## Evidence

Prove the pure rules: the codes of a focus, the tier, all factors, weights and shares, the expectations with their rounding, the estimates, the next hop, the order, the pages and the sizes. Run the pinned original against them: its tracking and prospecting services, its outcome service with recorded draws, the formulas of the three screens for every number of turns, the breadth-first search for all pairs and all possible maps, and its two list routes. Run every older comparison again to show that nothing changed without a focus. Break the rules on purpose, one at a time, and name the clause that has to notice.

Then play it over HTTP: outdated forms, refusals, estimates that change nothing, a focus of each kind in both parts of the map and in a party, a way with an arrival, an escape, a knockout and a refusal in the middle, all filters and pages, restarts and `kill -9`. Finally run all older campaigns with the same program.
