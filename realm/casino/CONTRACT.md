# Bet on a wheel that the whole group shares

Port the casino from the original [routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts), [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts), [wheel rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/casino/roulette.ts), [number sets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/types/casino.types.ts) and [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Casino.tsx) to the private local game. A player turns saved turns into gold, bets that gold on a timed wheel, sees the number, the payment and both histories, and never loses or gains gold through a repeat, an old form, a restart or an interrupted write. This is gold inside the game. It cannot be bought, cashed or sent anywhere.

## Gold for turns

One turn buys one gold at the [original rate](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1533-L1544). There is no way back and no second currency. The chips on the original board are pictures of placed gold, and the tokens in its [rule notes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/docs/business-rules.md#L374-L377) do not exist in the pinned code. Accept any whole number of turns from one up to the full balance. Refuse in this order: no positive whole number, [not in a town](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/routeHelpers.ts#L28-L39), too few turns, more gold than 2,147,483,647. The original has no message for the last case. Its database column cannot hold more. Someone who is recovering may exchange and bet, as in the original.

## Places on the board

Offer all 129 places that the original server accepts: 37 numbers, 60 pairs of neighbours, 22 squares of four numbers, three dozens, three columns, red, black, odd and even. A win returns 36, 18, 9, 3, 3 or 2 times the stake, and that sum includes the stake. Zero wins only for bets that name it. The [original board](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/RouletteBoardCard.tsx) shows no pairs, although its server takes them.

A bet is 1 to 1,000 gold. A player may place twelve in one round, also several on the same place. Refuse in the original order: no positive whole amount, not in a town, no such place or more than 1,000 gold, betting closed, too little gold, too many bets. Reuse the proved [roulette rules](../../roulette/CONTRACT.md) for number sets, payments and admission. A native form sends the number of a place. The game never reads the text that the original accepts, such as `12.9` for 12, so the [text rules](../../bets/CONTRACT.md) are not needed here.

## One clock

Betting closes 50 seconds after a round begins, the wheel stops after 60, and the result stays on display for five more. Then the next round may begin. Refuse every bet from 50 until 65 seconds as closed. The original counts the five seconds from the request that settles the round, and an open casino page [asks every three seconds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/useRouletteRound.ts#L53-L58). The native display always ends at 65.

In the original any look at the table starts a round when none is running. Here reading a page writes nothing, so the first accepted bet starts one. All members of a private group share one table. In a solo campaign every character has its own.

Added on 25 December 2026: the clock of a computer can be set back. The running game never takes a round behind the latest moment at which it has looked at it, and a round that any member's save shows as paid has stopped for good. This decides whether a bet is accepted and what the pages show. Countdowns, payments and the start of the next round follow the game's clock, which since 27 December [never goes back during a run](../operations/CONTRACT.md). Prove this rule. Two cases remain, both only after a restart with an earlier clock. In a group, the number of a round can be known while no save shows a payment, because nobody had bet or every payment was waiting. In a solo campaign, a payment is saved only with the next action. Whoever can set the clock can also read the save files and is trusted.

## The number

The original draws `Math.floor(Math.random() * 37)` during the first request after 60 seconds and saves it together with the payments. Before that there is no result. Here a round gets a random 32-bit word from the operating system when it opens. The word is saved before the first bet is accepted, and the number comes from the original formula with the word divided by 2^32 as its draw. The result is therefore fixed before anyone bets. A repeat or a restart finds the same one.

Do not continue the game's own 32-bit generator from round to round. The history is public, and in each of three trials seven results in a row left only one possible state, which gives away every later number.

Before the wheel stops, no page, form, refusal or log may contain the word, the number or anything that depends on them. This includes the length of a save, because a full one refuses whatever no longer fits. Write every word with ten digits, and refuse any other form when reading. The save files do contain the word. As with every other private record, somebody who can read them is trusted.

## Payment

A bet and its stake are one write to the player's own file, which also keeps a copy of the round. That file alone is enough to settle the round. Pay all bets of a finished round in one step and once. A private group pays as soon as its clock passes the end, also if nobody asks for anything. A solo campaign pays together with the player's next accepted action. Its pages show the paid balance even before that, because they calculate it from the saved bets. A round that nobody watches is settled late, and nothing is lost. The original forgets a round if nobody asks for it between 60 and 70 seconds after its start. Nothing else settles it, so its stakes are gone.

If the winnings do not fit below the gold limit, the whole payment waits, and the player cannot bet again until there is room. The same holds for a save without room for the longer history. Every other action that still fits stays possible in the meantime, and nobody else has to wait. In the original one such payment fails the settlement for the whole table.

Write a new round to the table before the bet that opened it. An interruption in between leaves a round without bets and costs nobody anything. Every form carries the player's revision. Refuse a repeated or outdated one before any rule above. Each bet also names its spin, the upcoming one on an idle table. Refuse a different spin before taking any stake.

## What the table shows

Show the state of the round, the seconds until the wheel stops, the result with its color, everyone's bets with name, place and amount, the player's own bets with their outcome, the last twenty numbers and the counts of the last 200. In a folding panel list the ten most and the ten least frequent numbers from 1 to 36. On equal counts the smaller number comes first. The original labels the seconds until the wheel stops "betting open", which is ten seconds too long. Keep that figure and add when betting closes.

The page has no scripts, so loading it again forgets a choice that was not sent. Let it load again when the wheel stops and when the next round can start, not when betting closes. Offer no choice while betting is closed. Keep the amount of the last bet in the form.

The original keeps a player's own bets in the memory of the browser tab, fifty at most. Keep the last fifty in the save. A blocked member's bets stay visible at the table, as in the original.

Count bets placed, gold wagered, gold paid out, turns exchanged and the highest balance after an exchange or a win. Ten achievements, two quest types and two rankings [need them](#goals-quests-and-rankings). Gold from other sources does not raise the highest balance, as in the original.

## Goals, quests and rankings

Added on 25 December 2026. The original counts casino play in ten [achievements](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/achievementDefinitions.ts#L799-L901), two [quests](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1582-L1584) and two [rankings](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts#L183-L186). Connect all of them to the saved counts. A refused request, a repeated form and a page that is only read count nothing.

An accepted [exchange](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L35-L46) checks the goals for 10,000, 100,000 and 1,000,000 exchanged turns, then those for 100,000 and 1,000,000 gold held at once. An accepted [bet](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L59-L75) checks the first bet and the goals for 10,000 to 10,000,000 gold wagered. The payment of a finished round checks the goals for gold held at once, but only if the wheel [returned something](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.ts#L185-L199). One check unlocks every goal that its totals have reached. Points and titles follow the existing rules for claims, and tracking must be on as for every other goal.

The totals have been saved since the first exchange. Somebody who played before this addition sees them as progress at once. A goal that is already met unlocks with the next action that checks it, which is how the [original check](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/achievementService.ts#L32-L103) treats any saved total.

A payment is no action of the player and has no revision of its own. Write what it unlocks together with the gold. The time of that unlock is the moment when the wheel stopped, or the last saved change if that is later. A group is paid while nobody asks for a page, so the casino page names under My Bets every goal for gold that was unlocked since the wheel stopped in the player's last paid round.

The quest High Roller asks for 100, 500 or 2,000 gold in bets and Gambler for 5, 12 or 25 bets, by level as for the other daily quests. Anybody can get them, also outside a town. The original [asks for the town only when somebody bets](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questService.ts#L37-L38). A bet counts when it is accepted, whatever the wheel does later. An exchange and a payment count nothing. Quests that were drawn before this addition stay as they are. Every later set and replacement comes from the larger pool.

Casino Profit and Total Wagered come last in the list of rankings. Only bets of paid rounds count in both, and a player without one is in neither. Profit is everything the wheel returned minus those stakes, so it can be negative. Order, ties, blocks and the view of friends are those of the [other rankings](../standings/CONTRACT.md). These compare whole numbers from zero, so a profit is ranked as 2^63 more than it is. Prove that this number and the shown profit belong together, and that a larger profit has the larger number. The original adds the bets into 32-bit integers, which fails above 2,147,483,647, and keeps old rows when no paid bet is left. The local page adds up the current saves without that limit and shows exact numbers.

For evidence, run the original achievement, statistics and ranking services on the same accepted and refused requests. Cover each goal one below and at its number, several goals in one check, totals from before the addition, a payment that returned nothing, profits on both sides of zero, ties, open bets and players without a paid bet. The quest rules for all fifteen types are [already compared](../quests/CONTRACT.md). Plant faults in what each step checks, in who is ranked and in the sign of a profit. In the application unlock goals with exchanges, bets and an unattended payment, claim their points and titles, play both quests, and continue saves and quest boards from before the addition.

## Stakes, chips and numbers on the board

Added on 25 December 2026. The [original board](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/RouletteBoardCard.tsx#L89-L269) has buttons for 10, 50 and 100 gold, shows placed gold as chips and lights up the numbers that a bet covers. The local page has only a field for the amount and lists of bets. Add all three without a script, and the original picture of the casino.

An original button fills in its amount, or the whole balance if that is smaller. A page without scripts cannot fill in a field. Here such a button places a bet of that amount at once and says so. Show each amount once, so that somebody with 30 gold gets buttons for 10 and 30. The form of such a button also contains the field beside it, and only the button counts. The bet follows every rule above. Place the button for the typed amount first, because that is the one a browser presses when somebody hits Enter in the field.

[Chips](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/ChipStackIndicator.tsx) are gold for the player's own bets and silver for those of everybody else. Show one for each bet on a place, the player's own first, three at most, and from four bets on also their number. Pairs and squares of four have no button on the board. Lay their chips on the line or corner that the numbers share. Keep all chips until the next round can start. The original draws no chip on zero, although it accepts bets there. Draw it.

Light up the numbers of red, black, odd, even, a dozen or a column while the pointer is on its button, or else while it is [chosen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Casino.tsx#L80-L84). The buttons for two and four numbers already name theirs. While the result is on display, mark its number on the board. The original leaves out zero. Mark it as well.

Chips depend only on the bets, and the lights only on the pointer and the choice. Before the wheel stops, the page stays the same for every possible number.

The original lays a [picture](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/assets.ts#L71-L99) of the casino behind the whole screen. Show it as the head of the page, like those of the training grounds and the workshop.

For evidence, evaluate the rules of the style sheet for all ten buttons and compare the numbers that they light up with the sets of the original code. In the application, bet with each button, with less gold than it says and with another amount in the field beside it. Count the chips of two players on a number, zero, a pair, a square and a color, below, at and above three, in every phase and after the next round has begun. Repeat the search for the hidden number on the new page.

## While the page is open

Added on 25 December 2026 after a play test. An open page of the original [asks for news every three seconds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/casino/useRouletteRound.ts#L53-L58). A page without scripts stands still.

Let the style sheet count the shown seconds down. When betting closes, take the buttons for a bet away and say so, without loading the page, so that nothing chosen or typed is lost. Only the game decides whether a bet is in time, whatever the browser shows.

After a bet, begin the view with its news and the table right below. On a phone, everything before them is longer than the screen. News are the accepted bet, new goals and quests.

An idle page cannot notice that another member starts a round. Offer a group a page that waits. While no round runs, it looks at the table every five seconds and offers no choice. Otherwise it is the ordinary table. The ordinary page never loads again while a place can be chosen.

Give somebody without gold a link to the exchange.

For evidence, check in a browser the running seconds, the end of betting with a chosen place and a typed amount, the start of the view after a bet on a phone, and a waiting page next to a page that bets. Over HTTP, check the reload times of both pages in every phase, that the waiting page has no active button while no round runs, and that a solo campaign does not offer it.

## Corrections of 25 December 2026

The text above is the corrected one. This statement stood here before:

- *The casino page names the new goal next to the result.* When the player comes back, the table can be in a later round, with another result or none. A payment that had to wait for room unlocks a goal later than its round ends, and an exchange can unlock one after any round.

## Outside this increment

Leave out live updates, the portrait of the casino's owner, the casino chat room with the dealer's messages, the limit of 30 requests a minute, the check for an active season, weekly crowns and public leaderboards. They belong to chat, accounts and seasons or need an online service. There are no bot players at the table.

## Evidence

Compare all 129 places, every number and all refusals with the pinned original code. The expected values must never come from native code. Run whole rounds with several players through the original service with stand-ins for its database, cache and clock, and the same rounds through the native rules. Show the forgotten round and a late bet that settles an earlier round. Prove the exchange, the clock, admission, silence before the wheel stops, payment and retention. Plant one fault for each important rule and require the proof to refuse it for that reason.

In the application, play real rounds over HTTP. Restart and interrupt at each write, repeat and delay forms, use two players at one table, damage or swap files, and search every page, form and refusal for the word and the number before the wheel stops. State the limits: one process, trusted access to the save folder, and no claim about the quality of the operating system's generator.
