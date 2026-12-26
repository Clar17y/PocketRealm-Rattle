# A room fight that can stop after any round

This is a draft. It describes a local build that has not been released or measured.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Rules](../src/lib.rt) · [One round](../src/round.rt) · [Saved record](../../app/src/site_log.rt) · [Actions](../../app/src/site_fight.rt)

## The save holds decisions, not results

The original keeps a fight by hand in Redis: health, pools, effects, enemies and logs after every round. The native save keeps what the character brought into the room and, for each round, the template step and the chosen target. Loading the game plays these decisions again with the same random words, so no saved result can disagree with its fight.

A damaged save is refused wherever a number contradicts the rest: the enemies of the room, the state of the site, the size of the chest bonus, the experience, the times and the number of revisions. Some numbers have nothing to contradict them, such as the health, the potions and the targets a fight began with. Changing one of those describes another fight that was possible, and the game opens it. Once a site is gone, its last report can only be checked against itself.

World events are a decision of the game, so they are saved too. A fight keeps the events of its first moment, at most three, and a loaded save builds its enemies from them again. The game accepts only events that can exist together in that zone.

The random words of a fight by hand are set aside when it starts. Other actions in between, such as a new quest, draw from later words. Abandoning a fight does not bring the same luck back.

Everything behind the new record is a complete save in the older format, with the older state of each site. The older checks still run on it unchanged. Then the new record replaces the state of the sites it has changed.

## Long fights

An automatic room stops after 100 rounds, a fight by hand after 1,000. The shared wear rules are proved for up to 500 hits at once, which five enemies land in about 120 rounds. An early version of this area refused the last round of such a fight, every time. Wear is now charged in portions of at most 500 hits. Each hit costs 0.03 durability, so the sum is the same as the original's single charge. A test plays a fight to round 1,000 while the player throws away the equipment and the potions it started with.

Each request loads the save, and that plays the open fight and the last reported one again from their first round, also for a page that shows neither. The fight and its report also list every round, so these two pages grow with the fight. The [benchmark](../../checks/siteplay_bench.py) for fights of up to 1,000 rounds is ready, but its timings have not been recorded.

## A world boss in the middle of a room

A character who has signed up for a world boss can be knocked out while a room is open. The original asks about recovery only when a room starts. The comparison ran its next round with such a character, and it was played as usual. Here the room waits at its round, its page shows the way to camp, and abandoning it stays possible. The [campaign of the Arena](../../checks/pvp_restart.py) plays this with a real boss and goes on with the same room after the recovery.

## What "by hand" means in the original

The button promises control over each round, but the route accepts only the action `template`. A click plays the next step of the active template. The player's choices are the target and the template. The native game keeps that.

## Compared with the original

The [comparison](../../checks/siteplay_replay.mjs) runs the pinned round resolver, both room services and their progress and lockout code with recording stand-ins for the database, Redis and the clock. It feeds the same draws to the native rules. For ten more requests, five about the 84 hours and five about the reserved random words, the driver itself states the expected answer.

| Recorded check | Coverage |
|---|---|
| [Equal answers](siteplay_replay.json) | 9,851, and 12 malformed requests that the native rules refuse |
| Rounds | 43,201, each with action, target, hits, damage, effects, potions, exact pools and draws |
| Enemies | 3,531 combinations of creature, trait and role |
| World events | 642 rooms, 229 of them with enemies that an event changes |
| Actions and enemy moves | all 50 actions, 53 enemy move labels, every condition met and unmet |
| Settled rooms | 4,795, with 71 in which enemies left during the fight |
| Altered copies | 21, all noticed by the comparison itself |
| [Played over HTTP](siteplay_restart.json) | 16 fights by hand with 121 rounds, each of these rounds in a new process, and 534 starts of the game besides those around a kill |
| Killed during a round | At least once while the new file was written and at least once after it had replaced the old one |
| Damaged saves | 1,131 cut or changed saves refused, 59 changes that describe another possible fight opened and played on |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

Automatic rooms without a template also agree with the older native room rules.

The exact clauses cover the refusal order, price, lock, expiry, slot choice, target choice, hit chance, damage steps, defence, life leech, costs, refill, wear, the enemy pattern, the choice and the power of every enemy move, the end of a room and the reserved words. How these steps are put together into a round, the potion table and the names of effects are established by the comparison and tests, not by proof.

All 33 new deliberate faults were refused, 19 of them with a printed counterexample. For the other 14 the checker names the broken rule. Each was refused for the rule named beforehand, and a rewrite with the same meaning passed.

## Played over HTTP

The [campaign](../../checks/siteplay_restart.py) uses the forms a browser would send. Each round counted above runs in a new process, and page, file and turns have to agree before and after. Every third answer is lost on the way, and each round's old form is sent a second time.

In further trials the process is killed while the new file is being written, or right after it has replaced the old one. The next start uses the folder exactly as it was left. It finds the old or the new state, and a lost round played again gives the same file as an undisturbed one.

The random words are fixed, so every run plays the same fights. In the first 5 fights the character cleared 4 sites and was knocked out in 1.

Sites with two rooms are played by hand, automatically and in both mixtures. Only the automatic rooms count for the chest. A save from before this version with one of two rooms cleared opens unchanged and goes on with its second room.

A fight that starts under two world events keeps its stronger enemies after both events are over, also after a restart. Events that begin during a fight leave its enemies alone.

In the middle of a second room the campaign damages the save. It cuts the new record at each number and writes up to six wrong values in its place.

## Surprises in the original, kept

- A potion that cannot help is replaced by the step's other action. The round then pays twice and regenerates twice. If the replacement is Defend, it does not protect.
- Losing an automatic room keeps the enemies already beaten. Losing by hand brings back the ones beaten in that fight.
- The last enemy and the player can fall in the same round. By hand that pays the reward and also counts as a knockout. An automatic room is a plain victory.
- A shortage of turns is noticed only when a fight by hand ends.
- Resolving automatically or abandoning in the middle of a losing fight is a free way out.
- Potions are counted once, when the fight starts. Switching to a template with potions later brings none.
- Several talent effects do nothing in rooms. The guide names them.
- The screen says that decayed rooms lose the automatic bonus. The code never reads that flag.

## Different here, on purpose

- One fight by hand per character. The original route can hold several.
- A fight by hand ends as a defeat after 1,000 rounds and can use 255 different template steps. The original has no such limits.
- A refused start and a fight lost for missing turns leave no lock behind. The original can leave the player locked.
- After a knockout by a world boss the next round has to wait for the recovery. The original plays it.

## Limits

The comparison calls the original services with stand-ins. It does not run their database, Redis or web page. Two recovery checks run side by side in the original, so which refusal wins there is a race. The native order is fixed. The deliberate faults change one rule at a time and do not cover mistakes in several places at once.
