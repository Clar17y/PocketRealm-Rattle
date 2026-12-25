# Bet on a wheel that the whole group shares

Port the casino from the original [routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts), [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts), [wheel rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/casino/roulette.ts), [number sets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/types/casino.types.ts) and [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Casino.tsx) to the private local game. A player turns saved turns into gold, bets that gold on a timed wheel, sees the number, the payment and both histories, and never loses or gains gold through a repeat, an old form, a restart or an interrupted write. This is gold inside the game. It cannot be bought, cashed or sent anywhere.

## Gold for turns

One turn buys one gold at the [original rate](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1533-L1544). There is no way back and no second currency. The chips on the original board are pictures of placed gold, and the tokens in its [rule notes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/docs/business-rules.md#L374-L377) do not exist in the pinned code. Accept any whole number of turns from one up to the full balance. Refuse in this order: no positive whole number, [not in a town](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/routeHelpers.ts#L28-L39), too few turns, more gold than 2,147,483,647. The original has no message for the last case. Its database column cannot hold more. Someone who is recovering may exchange and bet, as in the original.

## Places on the board

Offer all 129 places that the original server accepts: 37 numbers, 60 pairs of neighbours, 22 squares of four numbers, three dozens, three columns, red, black, odd and even. A win returns 36, 18, 9, 3, 3 or 2 times the stake, and that sum includes the stake. Zero wins only for bets that name it. The [original board](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/RouletteBoardCard.tsx) shows no pairs, although its server takes them.

A bet is 1 to 1,000 gold. A player may place twelve in one round, also several on the same place. Refuse in the original order: invalid bet, betting closed, too little gold, too many bets. Reuse the proved [roulette rules](../../roulette/CONTRACT.md) for number sets, payments and admission. A native form sends the number of a place. The game never reads the text that the original accepts, such as `12.9` for 12, so the [text rules](../../bets/CONTRACT.md) are not needed here.

## One clock

Betting closes 50 seconds after a round begins, the wheel stops after 60, and the result stays on display for five more. Then the next round may begin. Refuse every bet from 50 until 65 seconds as closed. The original counts the five seconds from the request that settles the round, and an open casino page [asks every three seconds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/useRouletteRound.ts#L53-L58). The native display always ends at 65.

In the original any look at the table starts a round when none is running. Here reading a page writes nothing, so the first accepted bet starts one. All members of a private group share one table. In a solo campaign every character has its own.

## The number

The original draws `Math.floor(Math.random() * 37)` during the first request after 60 seconds and saves it together with the payments. Before that there is no result. Here a round gets a random 32-bit word from the operating system when it opens. The word is saved before the first bet is accepted, and the number comes from the original formula with the word divided by 2^32 as its draw. The result is therefore fixed before anyone bets. A repeat or a restart finds the same one.

Do not continue the game's own 32-bit generator from round to round. The history is public, and in each of three trials seven results in a row left only one possible state, which gives away every later number.

Before the wheel stops, no page, form, refusal or log may contain the word, the number or anything that depends on them. The save files do contain the word. As with every other private record, somebody who can read them is trusted.

## Payment

A bet and its stake are one write to the player's own file, which also keeps a copy of the round. That file alone is enough to settle the round. Pay all bets of a finished round in one step and once. A private group pays as soon as its clock passes the end, also if nobody asks for anything. A solo campaign pays together with the player's next accepted action. Its pages show the paid balance even before that, because they calculate it from the saved bets. A round that nobody watches is settled late, and nothing is lost. The original forgets a round if nobody asks for it between 60 and 70 seconds after its start. Nothing else settles it, so its stakes are gone.

If the winnings do not fit below the gold limit, the whole payment waits, and the player cannot bet again until there is room. In the original one such payment fails the settlement for the whole table.

Write a new round to the table before the bet that opened it. An interruption in between leaves a round without bets and costs nobody anything. Every form carries the player's revision. Refuse a repeated or outdated one before any rule above.

## What the table shows

Show the state of the round, the seconds until the wheel stops, the result with its color, everyone's bets with name, place and amount, the player's own bets with their outcome, the last twenty numbers and the counts of the last 200. List the ten most and the ten least frequent numbers from 1 to 36. On equal counts the smaller number comes first. The original labels the seconds until the wheel stops "betting open", which is ten seconds too long. Keep that figure and add when betting closes.

The original keeps a player's own bets in the memory of the browser tab, fifty at most. Keep the last fifty in the save. A blocked member's bets stay visible at the table, as in the original.

Count bets placed, gold wagered, gold paid out, turns exchanged and the highest balance after an exchange or a win. Ten achievements, two quest types and two leaderboards of the original need them. Gold from other sources does not raise the highest balance, as in the original.

## Outside this increment

Keep the counts, but leave the achievements, quests and leaderboards that use them to the parts of the game that own them. Their contracts and checks list what is available there today. Leave out live updates, the portrait of the casino's owner, the casino chat room with the dealer's messages, the limit of 30 requests a minute, the check for an active season, weekly crowns and public leaderboards. They belong to chat, accounts and seasons or need an online service. There are no bot players at the table.

## Evidence

Compare all 129 places, every number and all refusals with the pinned original code. The expected values must never come from native code. Run whole rounds with several players through the original service with stand-ins for its database, cache and clock, and the same rounds through the native rules. Show the forgotten round and a late bet that settles an earlier round. Prove the exchange, the clock, admission, silence before the wheel stops, payment and retention. Plant one fault for each important rule and require the proof to refuse it for that reason.

In the application, play real rounds over HTTP. Restart and interrupt at each write, repeat and delay forms, use two players at one table, damage or swap files, and search every page, form and refusal for the word and the number before the wheel stops. State the limits: one process, trusted access to the save folder, and no claim about the quality of the operating system's generator.
