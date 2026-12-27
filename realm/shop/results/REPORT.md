# Token shop checks

[Player guide](../README.md) · [Rules and sources](../CONTRACT.md) · [Purchases](../src/lib.rt) · [Saved record](../../app/src/wares.rt)

## Behaviour inherited from the original

The [purchase service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L255-L271) refuses Efficiency Reset while a skill window is active. Once the purchase succeeds the next grant would start a fresh window anyway. The native game keeps the old window for the saved history.

Combat Power raises damage before the [chosen action supplies its own values](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateActions/offensive.ts#L55-L63). The charge still goes away. Crafting Fortune also spends a charge on materials and potions even though only equipment gets a quality roll. The shop warns about these costs before confirmation.

## Native controls and travel

The [original screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Quests.tsx#L168-L444) offers only creatures already defeated. A direct request can name any creature in the catalogue. The native shop keeps that distinction. A confirmation shows the remaining balance before payment, and a refusal leaves the revision unchanged.

The world map keeps the real way back. A scroll to the present zone, or to a place with no road back, leaves no free return. The original notes the zone you left in every case, but it looks for a road before it looks at that note. So the comparison changes the noted zone to “no way back” in these cases before it compares. The older two-zone record still needs a town as the previous location in the wild, so only the world map decides the next fare. Characters from very early saves must first hunt and explore to open that map.

Every native character begins with a home town, so the Hearthstone always has a destination. The catalogue ships with the game and the server renders the whole page at once. There is no separate wait for the list of products or for the list of active effects. The guild page handles contract selection and rerolls.

After the last shield charge, the [original ambush report](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts#L261-L268) can still name the shield on a later ambush that caused no wear. The native journey report counts only fights that spent a charge.

## Saving and replay

The debit and its effect share a single revision and file replacement. PR52 holds the remaining uses and the number of fights and grants covered at the start of each retained report. A report uses the guild bonus it recorded at the time. A tome raises the base kill count separately from individual variants. This matters when a seasonal character returns home.

The [comparison](../../checks/shop_replay.mjs) uses the original services with an in-memory database and supplied clocks and draws. It repeats each fight without scrolls, then with Combat Power alone and with both Combat Power and Iron Skin. It compares the latter two runs with the native combat program. Changing a reply must fail both the shop and combat comparisons.

The [HTTP campaign](../../checks/shop_restart.py) uses private save folders and supplied quest histories. It compares the bytes saved after a normal purchase with those left by two simultaneous submissions and by a purchase whose reply the client never reads. It stops the server between purchases and on either side of the file replacement. Before replacement the old save must survive and the temporary file must contain the full purchase. After replacement the repeated form must be stale. Both paths must end with exactly one debit and one effect. This does not simulate physical disk failure.

## Recorded checks

| Recorded check | Coverage |
|---|---|
| [Original services](shop_replay.json) | 1,377 cases including 91 purchases and refusals, 672 uses and 240 grants |
| Grants under XP Boost alone | 10,000,001, each found again from what it paid |
| Combat | 48 fights with 1,940 draws, 6 fights changed by Iron Skin |
| Altered replies | 2 rejected by the comparison |
| [Private games](shop_restart.json) | 28 purchases, 5 interruptions and 2 members buying concurrently |
| Last shield charge | 1 of 3 ambushes covered on one journey |

Combat Power alone left every fight unchanged. Adding Iron Skin changed some fight records. The checker refused all 18 [deliberate faults](../../checks/controls.py) in the rules of the shop, 11 of them with a printed counterexample. The application and its tests passed with proofs. Repeating the HTTP campaign with the proved program gave the same record byte for byte.

All earlier campaigns matched their stored records with the same proved program. The [earlier token campaign](../../checks/token_restart.py) now checks the original offers within the larger catalogue. For products that were previously unavailable it checks short balances and missing or unexpected targets. The [new campaign](../../checks/shop_restart.py) exercises successful purchases as well.

## Build and full check

The token shop was released together with ten other areas. The [report on the seasons](../../seasons/results/REPORT.md#measured-cost) describes their common build, its tests and the full check. We did not time these pages.
