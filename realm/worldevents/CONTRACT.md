# Events that change a zone, or the whole land, for a few hours

Port the ordinary events of the [scheduler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/eventSchedulerService.ts), the [event service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/worldEventService.ts) and the [World Events screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/WorldEvents.tsx). A player sees what is happening in the land, where, what it changes and how long it lasts. Events start on the clock or are found while exploring. Until they end they change exploration, fights and gathering exactly as in the original. Today an explored event is only a note. World bosses keep their own contract. Starting or ending an event by hand belongs to the admin tools, and ending all of them with a season belongs to the seasons.

## The events

Keep the [68 templates](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/worldEventTemplates.ts) in their original order with title, description, effect, percentage and weight. The first fifteen belong to one zone and last six hours. The other 53 are everywhere and last four. An effect raises or lowers enemy damage, enemy health, the number of enemies, drops or the yield of gathering. It concerns everything in its area, one enemy family or one resource. Some templates name their target and others draw it. An event is over at the exact millisecond of its end.

At most four events are active, at most one of them everywhere and at most two in one zone, following the [limits](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L742-L780). A zone never has two events with the same effect. An open boss fight takes one of the two places in its zone and counts there as raised damage, but it is not one of the four. A boss that the clock brings needs a place in its zone by the same rule. A boss that a player meets does not.

## The clock

In the original no timer starts events. The events page, a login, a session refresh and the start of an exploration each run the scheduler, at most once a minute, and the time of the last run is only kept in memory. Here the land behaves as if such a request arrived all the time. One check runs at every full minute after the events were started, and it does what the original does at that moment:

1. Events that are over are gone.
2. Nothing starts until more than thirty minutes have passed since the start of the latest event or boss, or while four events are active.
3. A draw below one half asks for an event everywhere. If there already is one, the check ends with the draw spent. Any other draw asks for a zone event.
4. An event everywhere is drawn by weight from the templates without a fixed target and from those whose family or resource exists in a wild zone where a character stands. While everybody is in town all 53 are possible. A template without a fixed target then draws one of the 27 zone families or 24 resources, even one that nobody can reach.
5. A zone event first draws one of the wild zones that have neither an event nor a boss, then a template by weight, then for a targeted template one family or resource of that zone. There are nine wild zones and at this point at most four are taken, so the original's rule for a full map never applies.

What is active at any moment therefore follows from the saved record, the time, the record's own random stream and where the characters stand. A page can work out the checks since the last saved one without writing anything, and the next stored change works out the same checks. A replay or a repeated visit cannot create a second event, and cutting the same time into more visits changes nothing. Time while the game is closed counts too. The random stream belongs to the events alone, so an event never rerolls the next enemy. A clock that runs backwards is refused as for every other action. A solo save that drops an event between checks remembers its expiry until the next check without moving the minute grid.

One check per accepted action would be closer to the letter of the original. Then a page could show an event that the next action moves to another time, and a player who acts more often would see more events.

## Finding an event

An exploration finds one event at most. Its first draw decides whether it would be a boss. The second picks evenly among the ten zone templates without a target and ignores their weights. The limits above apply at that moment, the thirty minutes do not. As in the original a refused find leaves no trace in the journey. An accepted one starts at the time of the journey, delays the next event of the clock and changes nothing on the journey that found it.

## One record for a character or for a group

A solo character that never started the events keeps its bytes and plays exactly as before, including the notes on explored events. The World Events page offers to start them, like the quest board. That is one ordinary action with the form's revision. It costs no turns, sets the clock and the random stream and runs the first check at once, which always brings an event. Only its own actions change a solo character, so events that began by themselves would have to change what some other action writes.

A solo character keeps the record in its own save, because nobody else shares its world. The record changes together with the action that changed it, in one replacement. There are no bosses in a solo campaign.

A private group shares one record in the party folder, because its members share the land. They all see the same events with the same end. As in the original nobody has to ask for them. The party's timed work, which already runs boss rounds and brings bosses, runs the first check when the game has been running for five minutes. A shorter look into an older campaign leaves its files as they were. World Events shows an open boss even during this first five minutes. The first check brings an event unless a boss appeared within the last thirty minutes. As in the original every member's position counts, also of those who are away. The timed work follows the original's order: rounds, a boss, then an event. After a pause it first works out the missed checks. Positions and boss fights only change after the checks up to that moment are stored, so an interruption after that write loses nothing. A journey that finds an event changes two files. The shared record first keeps the decision with the member's previous bytes and then the result. A restart finishes exactly that decision or refuses unrelated bytes. It cannot spend the turns twice or start a second event.

## What an event changes

Factors multiply, those of the zone before the one that is everywhere. An increase multiplies by one plus its share, a decrease by one minus its share but at least a tenth. The order of the binary64 operations is the original's.

- **[Exploration](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L205-L270).** The chances of an ambush and of an encounter site are multiplied by the mean enemy number of the zone's families, weighted by how often each is discovered. Caches, resources, paths and further events keep their chances. The guided first exploration ignores events.
- **[Ambushes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts).** Each possible enemy's weight is multiplied by the factor for everything times the factor of its family, after the doubled weight of the highest tier. The enemy gets the event first, then its prefix, then its elite role.
- **[Encounter sites](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcomeService.ts).** The family's weight is multiplied by its own factor and then by the factor for everything. The enemies are stored without the event. [Every room fight](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatCore.ts#L472-L529) uses the events of its own moment, in the order prefix, event, role.
- **[Hunts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts).** The enemy gets the event, then its prefix. A wounded enemy keeps the health it was left with.
- **Enemy numbers.** Health and both damage limits are multiplied, rounded half up and at least one. Without an effective factor they stay untouched.
- **[Gathering](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L296-L406).** A factor above one multiplies the gathered amount, rounded down and at least one. The result can exceed what the node still held. A factor below one leaves the amount and raises the cost of each gathering action to thirty turns divided by the factor, rounded up. Experience and gem rolls follow the actions as before.
- **No effect.** Enemies met while travelling show the event and are not changed by it. No event changes experience. The original computes a drop factor and never uses it, so the four kinds of drop events only appear on the pages. Keep this and say so in the guide.

The events at the moment of the action count for the whole action. In the original an event that was over still worked until somebody ran the scheduler. Here it stops on time.

## Pages and reports

Show active events in the original's three groups: everywhere, in the character's zone and in other zones. Each has its title, kind, zone, description, effect with sign and percentage, and the hours and minutes left. Encounter sites, resources and fights show the events that concern them, and gathering shows the extra yield or the higher cost before a player commits turns. After gathering, show how many units remain or that the spot is depleted, and the extra units an active yield boost added. Reading a page writes nothing.

Fights, journeys and rooms that a save keeps are checked by replaying them. Each of these reports therefore keeps the events that applied to it and stays exact after they have ended.

## Evidence

Compare the [formal rules](specs/Lib.antt) with the implementation and the original services. Run the original scheduler once a minute over long simulated periods with the same draws, positions and bosses, and compare every event with its template, zone, target, start and end. Compare the limits, the discoveries, every factor for every template and target, the changed enemies in all three orders, the encounter weights, the gathering plans, the badges and the shown time. Cover the exact end, the thirtieth minute, a second in the same zone, four active events, a full catch-up after months, any split of the same time, an unstarted character, a group's own start, a refused form, a restart, a clock that is set back, damaged records and interrupted group writes. Use deliberate faults and a preserving control. Report what stays unproved and every difference that a player would notice. Chat announcements, push messages and admin tools are separate work.

## Additions

**25 December 2026**

- The guided first exploration of the [tutorial](../tutorial/CONTRACT.md) reads no events when it starts, so its chances and enemies stay as they are without any.
- A journey can find an event up to a minute after the last check. A character or a party is refused until the clock has reached both. Otherwise a clock that was set back a little could put a second find before the first, and no later start would accept that order.
- The report of a journey between two zones names the events of the zone where it began if there was an ambush. A quiet journey names none.
- A party is refused if its shared record is missing while the file of a member still shows an event.
- Correction: the second point says too much about a game that is already running. Its [clock never goes back](../operations/CONTRACT.md) during a run, so pages and actions go on with the time of the find. A start is refused until the computer's clock has caught up.
