# Character actions

The 25 method and path pairs in `route` use checked API inputs and the authenticated player's ID.
The entry layer checks the host role. The extra spend action exists only for isolated trials.
The worker fixes the time for each run and samples it again on restart. Single statements use
implicit transactions. No action draws for gameplay. The database generates random skill row IDs.
No route of this part sets a header of its own or looks at the state before its fields.

## Reads and writes

- Profile and skill point reads queue behind earlier jobs for the same player. Both start as `View`
  without locking the player row or leaving a receipt. The worker restarts as a write to clear a stale
  encounter pointer or create the first skill point allocation.
- The profile retains raw account flags and dates. Settings patch only supplied fields.
  A home town must be the current zone and a town.
- Claiming a starter weapon creates one item with the template's durability. Owning any starter weapon
  blocks another claim, even if the weapon is in the stash. As in the original, a player can delete
  the weapon and claim another as often as they like.
- At tutorial step 0 or 1 the claim also prepares the first fight and moves on to step 2, which the
  reply names in `tutorialStep`. The weapon goes into an empty main hand. A player without a combat
  template gets the plan `First Strike`, already active. Headgear for the chosen style goes into the bag,
  for the next lesson. A site with two Field Mice and a Forest Rat appears in the current zone if both live there.
  At every other step a claim gives the weapon alone. This is the rule of PocketRealm since its
  [pull request 412](https://github.com/Clar17y/PocketRealm/pull/412). The pinned version only gave the weapon.
- Completing the tutorial increments the statistic and inserts the achievement once.
  On first unlock, queue the personal event. Announce it in the current zone only when the
  shared achievement cooldown allows another message.
- Skills display the stored level and XP. An expired window displays zero without writing the row.
  Attribute allocation uses the named-character rule with the online allowance of up to 56 bonus points.
  Spirit, Speed and Perception take points only while a [number](../../NUMBERS.md#what-attributes-give) gives these a use.
  Otherwise the answer is 400 `ATTRIBUTE_NOT_AVAILABLE`.
  Skill points use the 15 stored levels and the talent catalogue.
  A purchase checks the requested node, duplicate ownership and the saved balance before the
  prerequisites and gate of the new talent. The balance uses the stored prices, also of talents that
  the catalogue no longer names. A talent bought at another price stays learned, as in the original.
  It renamed and repriced talents in March 2026 without changing stored rows and began with an empty
  database in April, so only rows written by hand should need this.
  After a level decrease, keep old purchases and check the budget and gates for the new choice only.
  An empty reset retains the empty allocation. A paid reset clears it in the same transaction as its debit.
- Turn reads project the bank without saving regeneration. An administrator can grant their own
  character between 1 and 1,000,000 turns. The credit stops at the cap. Both the answer and the audit
  retain the requested amount. They share the bank receipt, so an audit failure undoes the credit.
- Rest and recovery use the pool service. Record the gross
  spend in the activity log and return the resulting bank and pool views. The tax of a rest is settled
  after everything else, so the guild is locked last. Recovery pays no tax. Host changes record one
  admin action. Setting a level uses threshold XP. Granting XP awards points only for positive level changes.
- Row, conversion and rule-domain failures abort the transaction. Domain refusals use the API error
  envelope. The worker serializes actions and checks the receipt if the commit reply is lost.
  The app queues events and passes them to the live bridge.

## Recording differences on the integrated server

- Host edits that would exceed one billion character XP or 160 allocated plus unspent attribute
  points return 400 before writing. The original permits these values. They would prevent later
  progression or allocation under the online rule limits. A database of the original can hold such a character.
  `./online check` reports excess XP as
  `players.character_xp` and excess unspent points as `players.attribute_points`. With at least one
  recognized numeric attribute, it also checks the combined total under `players.attribute budget`.
  Zone fights, rooms and duels return 500 above 160 spent points. If only the combined total exceeds
  160, the hero can fight but spending a point returns 500.
  More than 160 points in Vitality alone also prevent the game from loading and the hero from
  resting or travelling. All three need the maximum health of the hero.
- In one process, requests for the same player run in sequence. In recovery the second of
  two simultaneous rests goes on healing where the first one stopped, and the second recovery sees
  `NOT_RECOVERING`. The original answers one of the two with `HP_STATE_CHANGED` or `RECOVERY_STATE_CHANGED`.
- In versions four other sessions keep changing the turn bank. The original gives up after three tries
  with `TURN_STATE_CHANGED`. Here the action holds the row, so the grant, both rests, the recovery and
  the paid reset complete.

HP rest heals two points plus a fifth of the vitality level per turn after tax, up to full health. The gain can
be fractional. The reply shows the fraction in `currentHp`. The row and `stateUpdates` keep the whole points.
The original returns the fraction if the write to its integer column succeeds. No recording tests that write.
This is the rule at the original's numbers. With a [share of the maximum](../../NUMBERS.md#what-attributes-give) for each turn
a rest heals whole points and costs no more turns than they need.

The closed database trial `trial/hero.py` checks bank limits, expiry, concurrent spends, recovery,
taxed rest, announcement cooldown, the first weapon with and without its fight, talent purchases after a
level decrease, a reset, the limits of the host, both views beside a held player, equipment and two XP grants.
Replay checks wire data, changed rows and messages.
These are integration checks. They do not establish a proof of SQL or transport behavior.
