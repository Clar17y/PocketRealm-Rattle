# Character actions

The 25 method and path pairs in `route` use checked API inputs and the authenticated player's ID.
The entry layer checks the host role. The extra spend action exists only for isolated trials.
Every action uses the worker transaction and its fixed clock. None draws random numbers.
No route of this part sets a header of its own or looks at the state before its fields.

## Reads and writes

- The profile and the skill points run as `View`, so they normally neither wait for the player nor leave
  a receipt. They write in two cases only: a stale encounter pointer is cleared, and the first look at
  the skill points creates the allocation.
- The profile retains raw account flags and dates. Settings patch only supplied fields.
  A home town must be the current zone and a town.
- The first starter weapon creates one item with the template's durability. Refuse a second starter
  of any kind. Completing the tutorial increments the statistic and inserts the achievement once.
  On first unlock, queue the personal event. Announce it in the current zone only when the
  shared achievement cooldown allows another message.
- Skills display the stored level and XP. An expired window displays zero without writing the row.
  Attribute allocation uses the named-character rule with the online allowance of up to 56 bonus points.
  Skill points use the 15 stored levels and the talent catalogue.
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
  envelope. The worker owns serialization, receipt lookup after a lost commit and delivery of queued events.

## Recording differences on the integrated server

- Host edits that would exceed one billion character XP or 160 allocated plus unspent attribute
  points return 400 before writing. The original permits these values. They would prevent later
  progression or allocation under the online rule limits.
- In recovery, the second rest spends on the remaining deficit and the second recovery sees
  `NOT_RECOVERING`. In versions, the grant, two rests, recovery and respec complete. These requests
  serialize on the player in place of the original's optimistic conflict responses.
- The player tutorial now matches the recording, including the personal event and zone messages.
  The remaining player difference is the equipment list, owned by goods.
- In contention the three casino exchanges return 404. The subsequent bank and profile therefore
  show 33 more turns and 33 less gold than the recording.
- In journey the first profile matches. Exploration returns 404, so the ambush supplies neither its
  four melee XP nor its one character XP. The fight adds one character XP to zero and the final
  profile reports one instead of two. Mining, training and the other host routes have separate owners.

The closed database trial `trial/hero.py` checks bank limits, expiry, concurrent spends, recovery,
taxed rest, announcement cooldown, talent purchases after a level decrease, a reset, the limits of the
host, both views beside a held player, equipment and two XP grants.
Replay checks wire data, changed rows and messages.
These are integration checks. They do not establish a proof of SQL or transport behavior.
