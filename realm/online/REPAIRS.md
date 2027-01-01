# Five repairs that both servers share

This server keeps the rules of the original, also the odd ones. On this page are five gaps that nobody wanted.
A later version of the original closes them, and this server closes them in the same way. Everything else stays as it was.

## Gear from hidden caches has its bonuses

A hidden cache can hold an item of a soulbound recipe. The game draws its rarity, but the original then forgets the
bonuses that every other item of this rarity has. A legendary sword from a cache is an ordinary sword with a golden name.

1. A weapon or a piece of armour gets as many bonus rolls as its rarity says: none for common, then one, two, three, and four for legendary. A roll follows [the rules of every other piece](GEAR.md#the-bonuses).
2. The order of the draws is: the recipe, the rarity, then for each roll the kind of the bonus and its size. The recipes stand in the stored order of their families, and in their own stored order within a family.
3. The bonuses are saved with the item, also if it has to wait for space in the backpack.
4. A cache that would be empty gives a spare item. The answer names it among the new items, like every other one.

An item that somebody found before the repair stays as it is.

## The raid shop sells its fifteen items

In the original every purchase ends with `TEMPLATE_NOT_FOUND`, because no row in `item_templates` has the name of such an item.
Its list also promises bonuses that no worn item counts, such as `defence` and `maxHp`.

1. [raid_shop.sql](raid_shop.sql) adds the fifteen rows. It leaves a row alone that already has the name. The later original has a migration and a seed with the same rows. Update every server before you add them: an older one also saves the bonuses of its list with each bought item. [The page for hosts](HOSTING.md#from-a-version-without-the-shared-numbers) has the whole order.
2. The bonuses are in `base_stats` of the row and nowhere else. The list shows them, and the worn item counts them. Whoever changes the row changes both.
3. A player of a season gets the season's own row, if there is one, and otherwise the permanent one. If two such rows have the same name, the smallest id counts.
4. The list leaves out an item without a row. Buying it still ends with `TEMPLATE_NOT_FOUND`, and nothing is paid.
5. A bought item is epic and bound, has twice the durability of its row, and has no bonuses of its own.
6. The original only shows the bonuses for two and four pieces of a set. [Both servers give them in raids](NUMBERS.md#bonuses-of-a-raid-set).

Prices, names and sets stay in the programs. A piece needs level 10, the level of the first raids in the original.

An item that somebody bought from a row made by hand keeps the bonuses that were saved with it. The two sources add up.

## Beating another player counts

In the original an attacker who beats another player gets an error. The fight and both ratings are saved before it,
but everything that comes after a fight is missing. A win against a bot or as the defender does not have this problem.

1. The attacker gets the answer with the saved fight, as after every other fight.
2. The win counts for achievements, for quests and for the contract of the winner's guild. The damage of each side counts for its quests.
3. The defender gets the notices about the attack.

## The raid bestiary counts its kills

In the original every raid monster stays undiscovered, whoever has defeated it. The kills are saved for the id of a row in
`mob_templates`, but the page looks for the name that the monster has in the code.

1. The page adds up all kills of monsters with the same name. So kills of the permanent realm and of every season count together.
2. Three kills still show the strength of a monster, and five show its moves. The strength is the one that a raid of this player
   finds now in `mob_templates`, while the original shows the one in its code.

Kills from before the repair count, too.

## Friends can spar

A friendship is between two accounts. But the original's spar looks for the ID of the player in it, and no registration gives
an account and its player the same ID. So every spar between two friends ends with 404 `Friendship not found`.

1. The spar finds the accepted friendship by the account of the attacker. The opponent is the character that the friend plays at that moment.
2. If the friend plays no character, the answer is the one for a missing friendship.
3. The order of the checks, their answers, the price, the fight and the letter stay as they were: first the friendship, then the recovery of the attacker, a block by the friend and too few turns.
