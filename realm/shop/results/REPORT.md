# Token shop checks

Draft. [Player guide](../README.md) · [Rules and sources](../CONTRACT.md) · [Purchases](../src/lib.rt) · [Saved record](../../app/src/wares.rt)

## Behaviour inherited from the original

The [purchase service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L255-L271) refuses Efficiency Reset while a skill window is active. Once the purchase succeeds the next grant would start a fresh window anyway. The native game keeps the old window for the saved history.

Combat Power raises damage before the [chosen action supplies its own values](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateActions/offensive.ts#L55-L63). The charge still goes away. Crafting Fortune also spends a charge on materials and potions even though only equipment gets a quality roll. The shop warns about these costs before confirmation.

## Native controls and travel

The [original screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Quests.tsx#L168-L444) offers only creatures already defeated. A direct request can name any creature in the catalogue. The native shop keeps that distinction. A confirmation shows the remaining balance before payment, and a refusal leaves the revision unchanged.

The world map keeps the real way back. A scroll to the present zone, or to a place with no road back, leaves no free return. The older two-zone record still needs a town as the previous location in the wild, so only the world map decides the next fare. Characters from very early saves must first hunt and explore to open that map.

## Saving and replay

The debit and its effect share a single revision and file replacement. PR52 holds the remaining uses and the number of fights and grants covered at the start of each retained report. A report uses the guild bonus it recorded at the time. A tome raises the base kill count separately from individual variants. This matters when a seasonal character returns home.

The [comparison](../../checks/shop_replay.mjs) uses the original services with an in-memory database and supplied clocks and draws. The [HTTP campaign](../../checks/shop_restart.py) uses private save folders and supplied quest histories. Its interruption is between completed character writes. It does not simulate physical disk failure.

## Evidence still open

Proved builds, the pinned comparison, deliberate faults, repeated campaign and earlier campaigns remain open until their records are available.
