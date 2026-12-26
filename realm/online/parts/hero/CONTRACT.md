# Character actions

The 25 method and path pairs in `route` use checked API inputs and the authenticated player's ID.
The entry layer checks the host role. The extra spend action exists only for isolated trials.
Every action uses the worker transaction and its fixed clock. None draws random numbers.

## Reads and writes

- The profile retains raw account flags and dates. It clears a stale encounter pointer if the site is
  missing, belongs to another player or is in another zone. Settings patch only supplied fields.
  A home town must be the current zone and a town.
- The first starter weapon creates one item with the template's durability. Refuse a second starter
  of any kind. Completing the tutorial increments the statistic and inserts the achievement once.
  On first unlock, queue the personal event. Announce it in the current zone only when the
  shared achievement cooldown allows another message.
- Skills display the stored level and XP. An expired window displays zero without writing the row.
  Attribute allocation uses the named-character rule with the online allowance of up to 56 bonus points.
  Skill points use the 15 stored levels and the talent catalogue. Reading may create the allocation.
  After a level decrease, keep old purchases and check the budget and gates for the new choice only.
  An empty reset retains the empty allocation. A paid reset clears it in the same transaction as its debit.
- Turn reads project the bank without saving regeneration. An administrator can grant their own
  character between 1 and 1,000,000 turns. The credit stops at the cap. Both the answer and the audit
  retain the requested amount. They share the bank receipt, so an audit failure undoes the credit.
- Rest and recovery use the pool service. Record the gross
  spend in the activity log and return the resulting bank and pool views. Host changes record one
  admin action. Setting a level uses threshold XP. Granting XP awards points only for positive level changes.
- Row, conversion and rule-domain failures abort the transaction. Domain refusals use the API error
  envelope. The worker owns serialization, receipt lookup after a lost commit and delivery of queued events.

## Recording differences on the first integrated routes

- In recovery, the second rest spends on the remaining deficit and the second recovery sees
  `NOT_RECOVERING`. In versions, the grant, two rests, recovery and respec complete. These requests
  serialize on the player in place of the original's optimistic conflict responses.
- The player tutorial records the unlock and chat rows. Socket delivery, including the opening presence
  events, requires the live transport. Equipment and game bootstrap are separate routes.
- The contention replay requires casino exchange to subtract 33 turns and add 33 gold before the reads.
  Journey requires registration and login before the two profile reads. Missing actions in other parts
  also affect inventory, combat, mining, training, travel, and the other host routes.

The closed database trial `trial/hero.py` checks bank limits, expiry, concurrent spends, recovery,
equipment and the two XP grants in `trials`. Replay checks wire data, changed rows and messages.
These are integration checks. They do not establish a proof of SQL or transport behavior.
