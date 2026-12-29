# Found a guild with your private group

[Start a private party](../friends/README.md) · [Go on an expedition](../raids/README.md) · [Guild rules](CONTRACT.md)

Join the same private game in separate browser profiles and open **Guild** in the bar at the top. A game for one person has no guilds.

1. **Found it.** Reach level 20 and save 50,000 turns. Choose **Create Guild** and enter a name of 3 to 32 characters, a tag of 2 to 4 and, if you like, a description. You are its leader.
2. **Let others in.** From level 10 a player without a guild can find yours and choose **Request**. Leaders and officers answer under **Settings**. There you can also open the guild to everybody, close it, or ask for a minimum level.
3. **Share the work.** Under **Members** the leader promotes officers, removes people or hands over the leadership. A leader has to hand over before leaving.

## What your guild takes

Guild tax starts at 5%. Leaders and officers set it between 0 and 20%. Project gifts go straight to the project. When you explore, gather or rest, you get a little less for the turns you offer. With 5% tax, 100 turns explore for 95. When you gather, rounding can cost one turn more than you enter. Travel, crafting, gear upgrades and rerolls, and salvage cost a little more instead, and the price on the page already includes the tax. Hunts, sites, repairs and recovery are free of it.

The tax also keeps you active. **Only members who joined or paid tax into the treasury in the last 48 hours get any guild bonus.** If the tax is 0% or the treasury is full, nobody stays active, and all bonuses end after two days. The overview warns you when the treasury is full. You still pay the whole tax, but it is lost until there is room again. Officers and the leader can also see pending join requests on the overview.

## What your guild gives

- **Upgrades** cost turns from the treasury and last two hours. Every active member adds a tenth of their strength, so ten active members get all of it.
- **Contracts** change every Monday at 00:00 UTC. Somebody has to choose **Open this week’s board** first. Only what you do after that counts. The leader and each officer can replace one open contract a week for 20 quest tokens. Changing guilds does not reset that limit. The new one brings no renown. An old confirmation can still replace last week’s contract until someone opens the new board. That uses this week’s replacement. Refresh the confirmation if any guild has drawn or replaced a contract since you opened it. Progress alone leaves the confirmation valid. **Arena Champion** counts only the fights that your members win as defenders.
- **Projects** need turns and materials from everybody, at most 50,000 turns and 200 pieces per material category from one member. The Guild Forge needs at least five ore contributors. Their bonuses last. A guild builds one at a time and cannot stop it. Any member can spend the treasury on the War Room. If you change guilds, reopen the project page before giving turns or materials.
- **Expeditions** lead members through five rooms of enemies while nobody has to be online. The treasury pays for the launch. Each cleared room pays tokens to [everyone signed up for that attempt](../raids/README.md). Signing up alone earns no tokens. If a member's expedition token balance reaches 4,294,967,295, extra tokens are lost. Other members still get their shares.
- **Specialization** starts at guild level 10. The first choice is free. Changing it costs 500,000 turns from the treasury, and tax alone can fill it that far only from guild level 20.

Victories in fights, crafted items, boss rounds, contracts, projects and new members bring your guild experience. Each two levels make room for one more member.

If you gain a guild achievement because somebody else did something, it appears with your own next action.

## Compare the guilds of your group

Open **Rankings** and choose **Guild Level**, **Renown** or **Member Count** in the list of categories. Every guild of your group is there, whoever looks. Renown comes only from contracts. Of two equal guilds, the one that was founded later stands first.

## Backups

The guilds of a group live in `guilds.save`, but the newest events are in the files of the members who caused them. Always back up the whole folder of a stopped game, and restore it as a whole. The game refuses to start if it finds that one file is older than another one knows. Never remove `guilds.save` to get past that. Older versions of the game can't open a character who has done something for a guild.

## Repeat the checks

Follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/guild_replay.mjs --reference-only
node realm/checks/guildworks_replay.mjs --reference-only
node realm/checks/guildhall_replay.mjs --reference-only
bash scripts/verify-realm.sh
```
