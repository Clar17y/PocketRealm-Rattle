# Rules that only a later version has

The original at `49b2bb4e` sells three raid sets and promises bonuses for them, but no code gives any. Whoever wants to change
what an action costs or how much a trip finds has to change its code. It knows six attributes, and the bonuses of its gear often
don't fit the piece. Raids need a guild, no trip ever asks the player for a decision, most monsters strike without a warning, no
dungeon goes on after its last room, and no chest asks which monsters were beaten for it.
Later versions of the TypeScript server changed all of that, by the same rules as our server: [the numbers and the sets](../../../realm/online/NUMBERS.md),
[the bonuses of gear](../../../realm/online/GEAR.md),
[the raids for one player](../../../realm/online/COMPANIONS.md), [the scenes](../../../realm/online/ROADS.md),
[the announced attacks](../../../realm/online/ANNOUNCED.md), [the dungeon](../../../realm/online/parts/battle/CONTRACT.md#the-endless-dungeon)
and [the chests](../../../realm/online/shared/ground/CONTRACT.md#who-fills-a-chest).
So here those later versions are the yardstick. They played eleven cases, and other servers can play them again with the same clock and the same dice.

| Recording | Steps | Version | Play |
| --- | --- | --- | --- |
| [later-costs](later-costs.mjs) | 42 | [`e2cd7987`](https://github.com/Clar17y/PocketRealm/commit/e2cd7987a4bf57dd9d96787b65567ccd16eddcd4) | Everything that costs turns at other prices, two Arena fights with another K-factor, and four trips with other chances |
| [later-raid-sets](later-raid-sets.mjs) | 53 | The same | Four heroes in raid sets conquer the five rooms of a raid: the first in 35 single rounds, the others with Auto-Resolve |
| [later-attributes](later-attributes.mjs) | 115 | [`57454bf0`](https://github.com/Clar17y/PocketRealm/commit/57454bf0dba20f8b2b9f43237ea98d0f1e4be5c4) | Four heroes with nine attributes at work: health and rest, fights, rooms, duels, two world bosses, trips, mining, the workshop and a raid |
| [later-bonuses](later-bonuses.mjs) | 46 | The same | Every way to a piece of gear with bonuses: a monster's loot, caches, the workshop, the forge and a gift from the office |
| [later-companions](later-companions.mjs) | 58 | [`e2bb7535`](https://github.com/Clar17y/PocketRealm/commit/e2bb7535e678e36c16064f05d87127edbab73c94) | An archer begins five raids. Companions help to win two of them, the first round by round and the second room by room, and the third is given up. Alone the archer loses the fourth and gives the fifth up |
| [later-scenes](later-scenes.mjs) | 71 | [`0266d7ee`](https://github.com/Clar17y/PocketRealm/commit/0266d7eeac597dc4926b7c831b6b3e185e3d66c8) | Explorations and journeys meet scenes, one option brings every kind of outcome, and two players fight and mine in the same zone, one of them under the effects of a scene |
| [later-announced](later-announced.mjs) | 144 | [`16803c94`](https://github.com/Clar17y/PocketRealm/commit/16803c940ce66e98469706b6fc670f4d9bcc2714) | Four heroes react to announced attacks, choose whom they hit and pick moves by hand: in camps, against single monsters, on trips, in practice, in duels, in three raids and against a world boss |
| [later-dungeon](later-dungeon.mjs) | 106 | [`4740f56e`](https://github.com/Clar17y/PocketRealm/commit/4740f56ea5c46a5061a6af6985ed3eadaecbc150) | Three heroes in the endless dungeon: one goes down 25 floors with a plan, one fights by hand, and one is too weak |
| [later-dungeon-attributes](later-dungeon-attributes.mjs) | 45 | The same | Two heroes in the dungeon by the numbers of the live game: a mage clears eight floors with a plan, and an archer three by hand |
| [later-jewellery](later-jewellery.mjs) | 68 | [`a3775dd4`](https://github.com/Clar17y/PocketRealm/commit/a3775dd4b2682c8a6976311fc3e47e04290c4401) | Four heroes wear the four jewellery sets: health, fights, duels, a trip, mining, the workshop, the forge, a world boss and a raid |
| [later-chests](later-chests.mjs) | 21 | [`0cd82443`](https://github.com/Clar17y/PocketRealm/commit/0cd8244372168cc8aaf879bf1eb89fe1bc152ed2) | Three heroes open 17 chests in camps of eight families. Who was beaten there differs from chest to chest |

[lab.py](lab.py) is the [reference laboratory](../README.md) with the cases and the recordings of this folder and with the tables that each
version has more: one for the [shared numbers](../../../realm/online/numbers.sql), two for the
[raids](../../../realm/online/companions.sql), three for the [scenes](../../../realm/online/road_scenes.sql),
two for [reactions and targets](../../../realm/online/template_parts.sql) and three for the [dungeon](../../../realm/online/trial/dungeon.sql).
So it compares the same things: answers, live messages and all changed rows. Every case begins with these tables empty. Then the original's
numbers count, nobody can hire a companion and nobody meets a scene, until the case adds them.
[environment.json](environment.json) names the commits and the images that made the recordings.

`57454bf0` and the last five versions work an action out in memory and read the skills of a player before they change one. The original
reads them afterwards. None of them asks the database for an order, so in the cases by those six versions their order does not count.
Neither does the order of a player's gear in the three cases by `57454bf0` and `a3775dd4`. In the one by `a3775dd4` that includes the gear
that wears off in a fight, because there the heroes wear more than one piece.

Every server keeps a fight that is going on in the dungeon in a form of its own. So of that column the laboratory only compares whether
it holds a fight. The cases themselves make sure that later answers show the same rounds as the earlier ones.

## Run

First build the image of the [reference laboratory](../README.md#run-from-the-rattle-repository-root).
Then, from the root of this repository, with `GAME` as a repository that contains the original and for the first and the third
command also the later commits:

```
python -B -m online.reference.later.lab --game GAME replay later-costs later-raid-sets later-attributes later-bonuses later-companions later-scenes later-announced later-dungeon later-dungeon-attributes later-jewellery later-chests
python -B -m online.reference.later.lab --game GAME --server PROGRAM replay later-costs later-raid-sets later-attributes later-bonuses later-companions later-scenes later-announced later-dungeon later-dungeon-attributes later-jewellery later-chests
python -B -m online.reference.later.lab --game GAME record later-costs later-raid-sets later-attributes later-bonuses later-companions later-scenes later-announced later-dungeon later-dungeon-attributes later-jewellery later-chests
python -B -m unittest online.reference.later.test_lab
```

The first command lets the later versions play their own recordings again. The second one compares another program with them.
The third one records the cases anew. The image of `e2cd7987` is built from the image of the original, without a network.
The others have newer packages and get them from the registry, like the original's.
The [complete check of our server](../../server/REPORT.md) plays these recordings too. It accepts two kinds of [named differences](../../server/differences.json):

- In each duel of `later-costs` and `later-attributes` our server and still later versions also say
  [what the opponent wears](../../../realm/online/parts/people/CONTRACT.md#sparring-and-arena).
- `later-costs`, `later-attributes`, `later-scenes` and `later-announced` are older than the [rule for chests](../../../realm/online/shared/ground/CONTRACT.md#who-fills-a-chest).
  So some of their camps end with another chest, and the bag then holds other amounts.

## What the other prices and chances show

All thirteen numbers differ from the original's, and no two of them are equal.

- A fight, a room at once, a duel with a friend, a look at an opponent, a challenge, a revenge and the places at a boss and in a raid
  are each refused with one turn too few. With five turns more than the price, those five are left.
- A room that is fought by hand costs its two monsters at the end.
- Gathering is refused below the price. While an event lowers the yield, each action costs more.
- Two attackers lose their fights. A fight between equals moves 37 points at a K-factor of 75, and the next one moves 45.
- Two fighters sign up for each round of a boss. When the first round is over, only one of them can pay for the second.
- Four trips of a guild member find monsters, encounter sites, resource nodes and hidden caches: one as usual, one on the trail of a family, one
  in search of ore, and one by a Champion while an event brings more monsters. Before each trip the page with the estimate is asked.

One case with one set of dice cannot show every number. [shared_costs.py](../../../realm/online/trial/shared_costs.py) tries the limits of each
number, numbers that change between two actions, and the exact finds of thirteen more trips.

## What the raid shows

- The tank buys a fourth piece of its set and puts it on. One of its other pieces is broken and counts for nothing.
- One hero wears two pieces of one set and two of another one, and gets the small bonus of both.
- The tank takes its helm off after the first round. It keeps its bonuses until this room is won, and has fewer in the next one.
- 8 second hits after all four kinds of attack in the archer's plan. One shot hits 3 enemies twice.
- 20 splashes after both kinds of heals in the healer's plan.
- Counters that taunt, and one that does not, because the tank wears only three pieces.
- A return from a knock-out with 30% of the raised health.
- Drinks that are refused because nobody has any, with an attack, a heal or a counter in their place.

The log takes the names of all actions of a round from the plan of the first member. So that hero's plan names the actions of the whole party.
The monsters of the last three rooms begin with a third of their usual health, because four heroes are too few for them.

One raid with one set of dice cannot show every case. [raid_sets.py](../../../realm/online/trial/raid_sets.py) tries other percentages, half a set,
broken gear and gear that comes off or goes on during a raid. The [tests of the fight](../../../realm/online/shared/hand/raidfight/sets_tests.rt) try
Counter, the second hit and the splash each by itself.

## What the nine attributes show

All fourteen numbers have a value with which every attribute does something, and most are those of PocketRealm.
Only the limit of the finds is lower, because PocketRealm keeps the original's.

- A hero puts one point into each of the nine attributes and gets all nine back for a scroll. The office sets them too.
- Everybody's health, stamina and mana come back with a minute, with a short rest and with a long one. The estimates say the same as the rest.
- An archer, a dodger and a mage fight a beast that bites and a queen who casts spells. The archer falls once and gets up again.
- An elite and a mini-boss have blows that never miss. 6 of them glance off the heroes who dodge well, and do half the damage.
- The Arena, a friend, a training fight, and the look at an opponent. In the room, the duels and the raid some blows hit twice, and others are critical.
- Two world bosses play the four rounds that they repeat. Some of their attacks miss. A spell for everybody never does, but it can glance off.
- Three heroes make the same trip with the same dice. The one with 20 Perception finds four things, the one with 9 three, and the one with none two.
  A journey has nothing but ambushes, so Perception changes nothing there.
- Luck helps at the rock and in the workshop: without the points the same dice would have made a rare sword and three common ones.
- Four heroes conquer the first room of a raid in single rounds and the second one at once.

The trial [attributes.py](../../../realm/online/trial/attributes.py) tries the limits, numbers that change between two actions, and what happens without them.

## What the bonuses of gear show

- A monster leaves twelve pieces: once in a bag with room for them, and once outside of a full one.
- 31 hidden caches hold ten pieces of gear, five of them with bonuses that go by the level and the weight class of the piece.
- Three batches of five pieces from the workshop. All five are different, because nothing else could tell them apart.
- A sword, a satchel, a charm and a helm go through the forge until they are legendary, and then once more to draw all bonuses again.
  Two of them begin with a bonus that their slot no longer offers. They keep it until then.
- The office gives away 53 legendary pieces of 19 kinds. All twelve bonuses come up, and the piece that nobody can wear has none.
- Vex describes his two shields by their rows. The Arena counts only the strongest of the three kinds of power on a piece.

## What the raids for one player show

- Every refusal before a start: an unknown raid, an unknown companion, a level, a knock-out, a purse and a turn bank that are too small, and a raid that is under way.
- An order that arrives again, and orders for another room, another attempt and another raid, change nothing. Nobody gives up a raid that they don't see.
- The archer takes the hood off after two rounds and puts it on again after the room, and both count from the next round on. At the same time the numbers and the plan of a companion change in the table.
- Single rounds name an enemy and somebody to heal. Potions are drunk until the bag is empty.
- A room that is lost and then won, also with its tokens, and a last room with the reward for the whole raid.
- The raid that was won is closed for a week. The one that was lost three times without a won room can begin again at once.
- A raid without companions.
- The raid bestiary counts every monster that fell, also those that a boss called and that fell within the same order. Six of them have fallen often enough to show their strength and their moves.

The monsters of the last two rooms of the first raid have a third of their usual health, because the heroes of the original's world are weak.
[companions.py](../../../realm/online/trial/companions.py) tries what no recording can show, such as two orders in the same moment.

## What the scenes show

Both chances are 0.01 for each turn, so nearly every trip meets a scene.

- A scene that no server understands never comes, and neither do those for other zones, for journeys only, or after another decision.
  A scene that waits is shown again and not replaced.
- Nobody meets a scene after a defeat or in the middle of the tutorial.
- Nine choices are refused and change nothing: another scene, an unknown one, an unknown option, too little skill, gold or turns, a hero who is
  knocked out, the same choice a second time, and one in a scene that the player has left.
- Every kind of outcome: gold, turns, damage that never kills, healing up to the full health, a hidden cache, a camp of a family that lives here, and
  one of a family that does not. Eight tosses of the same coin show all four outcomes of one option.
- A member of a guild pays its tax on top of the price in turns. Loot that finds no room in the bag waits. A cache counts for the day's task.
- What follows from a decision comes first, and only once for it. Then the scenes that the player has met least often have their turn.
- One player's zone has more monsters, stronger vermin and later poorer ore. The same fights, trips and the same work of another player there stay as they were.
  A second effect of the same scene takes the place of the first one.
- A journey meets its scene in the wild zone where it ends, or else where it began. The way back for free meets none.
- A scene waits as long as the player stays where the journey ended, also in a town. The next journey takes it away and can bring another
  one. The way back does not bring it back.

One case with one set of dice cannot show every limit. [scenes.py](../../../realm/online/trial/scenes.py) tries them.

## What the announced attacks show

- A template is created with targets and reactions and then changed: another name, other steps, no reactions, and all as before.
  A reaction without its threshold, with an unknown move and with one that was not learned is refused and changes nothing.
- Each hero plays the three rooms of a camp. They have ordinary monsters with blows and with magic, one with a prefix, an elite and a
  mini-boss. Two heroes leave all of it to Auto-Resolve, one of them after a room that is lost by hand.
- Who watches the template round by round, or lets Auto-Resolve play the rest, keeps the bonus of the room. That holds if the same
  template is saved again in the middle. One move, one target or another template costs the bonus.
- By hand the heroes drink a potion that no step of their template drinks, and another one too early after it. They ward, strike at a monster that
  has fallen already, and sweep until they are too tired and defend. A move that they have not learned is refused.
- After a defeat the monster that has fallen stays down, and the next fight is against the other two.
- A counter or a ward costs a monster its next move 23 times in the camps and 22 times in the fights with one monster.
- One template drinks without having a potion. Its reaction then leaves the step alone, and if that is a potion too, its other move comes.
- Five fights with one monster, two trips with ambushes, two practice fights, a duel with a friend and one in the Arena. Nobody announces
  anything in the duels, but the reactions to health and to the number of enemies count.
- In the raid of one player the log says how hard an announced attack is going to strike. In the one with three, and beside hired companions,
  it leaves that out until only one of them still stands. Beside the companions only the player's template reacts and aims.
- A world boss with three fighters, for four rounds.

The two raids of a guild begin with a round for everybody in the first room and then jump to a room whose monsters announce something. The one
with companions begins there, and then once more with companions who have one health point left. All monsters of a guild's raid begin with
fewer health points, because the parties are small. Its log takes the names of all moves from the plan of the first member, so that
hero's plan names the moves of the whole party.

One case with one set of dice cannot show every limit. [announced.py](../../../realm/online/trial/announced.py) and
[by_hand.py](../../../realm/online/trial/by_hand.py) try them, and the
[worked examples](../../../realm/online/shared/plans/CONTRACT.md#the-worked-examples) have a case for every rule.

## What the dungeon shows

- A hero with a plan clears 25 floors and falls on the next one. On the way the hero takes each of the twelve bonuses at least once, one of
  them seven times, and meets three elites and two mini-bosses. The plan wards and counters hard blows, and hits everybody when there are
  three or more.
- Every floor pays what its own monsters carry: skeletons leave bones and wolves their fangs. That makes five things on the first floor
  and 98 on the last one.
- A second hero has a higher level, so the same monsters are stronger. This one fights two floors by hand: with the plan, with a target, with
  moves and with a potion. In the middle of the first fight the same plan is saved again, which changes nothing. Then it is changed, and that
  counts like a move by hand. Before the first round of the second fight a change is free.
- A third hero is too weak, runs away with a bonus for the bag, comes back and falls. Of seven hides five are left the first time, and four
  the second time.
- A counter or a ward costs a monster its next move 10 times.
- Every request is refused outside of a run. Twelve more refusals come from a request at the wrong moment, an unknown name, a knock-out or
  too few turns.
- The price of a fight comes from the table, a task counts the kills, a guild makes its member learn faster, and an event of the world above
  changes nothing below. Loot without room in the bag waits.
- The ranking with the computer players, and the history of fights.

The TypeScript server saves only sixteen digits of a decimal in a column of JSON. After a round by hand it could go on with 109.2 stamina where
our server still has 109.19999999999999. So the heroes and the dice of this case are chosen in such a way that every number fits.

One visit with one set of dice cannot show every case. [dungeon.py](../../../realm/online/trial/dungeon.py) tries fights through two servers,
requests at the same moment, seasons and the places of the computer players. The [examples](../../../realm/online/parts/battle/src/dungeon/dungeonExamples.json)
have a case for every rule that only counts.

## What the dungeon shows with nine attributes

The numbers for attributes are those with which PocketRealm plays since 1 January 2027.

- A mage has 253 stamina and 245 mana, much of it from Spirit, and both come back faster. Frost Nova strikes every monster, and 17 blows
  are critical. Perception finds nothing down here.
- An archer fights three floors by hand, the 13th and the 14th among them. Eight hits land twice, because of Speed.
- Both are healthier by their level, and less by each point of Vitality, than the original's rule would make them.

What happens when the numbers change during a run is a case of [dungeon.py](../../../realm/online/trial/dungeon.py).

## What the jewellery sets show

All eight numbers have a value, and no two of them are equal. Without them 33 of the 68 steps would end differently.

- Each of the four heroes puts on another set, piece by piece. The second piece of the set for health gives 21 points, and the third one 24 more.
- Everybody looks at the power of another hero, trains, and fights a beast. Two of them fight in the Arena.
- The archer's charm breaks in the fight with the beast. From then on the other two pieces give the small bonus: whoever looks at the archer sees a power
  of 154 instead of 172. So nine ambushes of a trip meet an archer with the small bonus.
- Luck helps at the rock, in the workshop and at the forge. Without the set the same dice would have made two common swords instead of one.
- Two rounds of a world boss, and two rooms of a raid: the first one in seven single rounds and the second one at once.

Three of the pieces are as new as the sets, so the case adds them to the original's world.
The trial [attributes.py](../../../realm/online/trial/attributes.py) tries two and three pieces of each set, a broken one and pieces of several sets.

## What the chests show

If every monster could leave everything, 11 of the 17 chests would hold something else.

- Three beetles were beaten in a nest in Cave Entrance, and two rats had left it. Its chest holds chitin and a potion, and nothing of a rat.
  In the next nest two beetles and two spiders were beaten, and the chest has silk too.
- Coyotes leave no hide of a warg, and two knights no silk of their captain. Who beats the warg or the captain gets it.
- An ooze has nothing of its own in the chest. So it can leave anything.
- No goblin in Crystal Caverns has a crude gemstone, and no treant a maple log. Recipes need both, so they can come from each of them.
- A camp that everybody has left, and a chest without any rows.
- A recipe, four finished pieces in place of one, and a bag with room for one more thing.
- Two camps after fights: three rooms that the template wins alone, and two of which a hero fights the last one by hand.

The original's world has no rows for the vermin of Cave Entrance, so the case adds those of PocketRealm.
One case with one set of dice cannot show every chest. [chests.py](../../../realm/online/trial/chests.py) opens some with so many rolls that
luck cannot hide a mistake.
