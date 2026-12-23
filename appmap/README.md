# What remains beyond the engine?

**The original game exposes 27 game-screen choices and 278 HTTP handlers.** A checked combat calculation is one dependency of a fight. A player also needs to start it, pay the turn cost, see the log, receive the rewards and find the same state on return. This map separates that work from the numerical evidence.

[HTTP source index](HANDLERS.md) · [Feature groups](#curated-feature-groups) · [Engine rules](../migration/README.md) · [Machine-readable inventory](appmap.json)

This directory records an auditable inventory of the pinned [PocketRealm monorepo](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31) at revision `49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31`. It complements the [game-engine migration ledger](../migration/README.md) by mapping the full application surface across API routes, services, sockets, background jobs, web pages, screen modules, shared code and database models.

The pinned application uses TypeScript. This is a baseline for the Rattle migration. Each feature needs evidence of what runs, where the state lives, what happens on failure and which original cases agree. The files and mounts vary too much in size and importance to convert their counts into a migration percentage.

## Automatic inventory summary

[The inventory](appmap.json) partitions all **1,777** tracked paths under `apps/` and `packages/` into **757** non-test TypeScript/TSX files and **1,020** excluded files. [The checker](check.py) reads Git objects at the pinned commit, so a developer’s local edits do not change the results.

| Surface bucket | Non-test TS/TSX | Included paths |
|---|---:|---|
| API services | 165 | `apps/api/src/services/**/*.ts` |
| API routes | 56 | `apps/api/src/routes/**/*.ts` |
| API socket | 3 | `apps/api/src/socket/**/*.ts` |
| Web app entry files | 48 | `apps/web/src/app/**/{page.tsx,layout.tsx,route.ts,global-error.tsx,sw.ts}` |
| Screen modules | 57 | `apps/web/src/components/screens/**/*.{ts,tsx}` and `apps/web/src/app/game/screens/*.tsx` |
| Shared | 44 | `packages/shared/src/**/*.{ts,tsx}` |
| Database | 15 | `packages/database/src/**/*.ts` and `packages/database/prisma/**/*.ts` |
| Engine | 47 | `packages/game-engine/src/**/*.ts` |
| Unassigned | 322 | Remaining non-test TS/TSX under `apps/` and `packages/` |

Excluded files comprise **370** test, mock and test-helper files (`*.test.ts`, `*.test.tsx`, `*.spec.ts`, `*.spec.tsx`, `*/__tests__/*`, `*/__mocks__/*`, `*/__test__/*`, `apps/discord-bot/src/test/*`), **3** ambient/generated files (`packages/database/prisma/seed.d.ts`, `seed.d.ts.map`, `seed.js`) and **647** non-TypeScript assets (images, SQL migrations, JSON, CSS and config).

The automatic extractors also record **38** mounted route families in [app.ts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/app.ts), **87** Prisma models and **2** enums in [schema.prisma](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma), and **27** screen dispatch cases in [GameScreenRenderer.tsx](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/GameScreenRenderer.tsx).

## Mounted route families and ambiguities

[The source index](HANDLERS.md) links **278** method and path pairs to their original registrations. The 123 GET, 139 POST, eight DELETE, seven PATCH and one PUT declarations include child routers. These counts describe registered source forms. They do not establish runtime access or permission to call the endpoints.

The unprefixed health routes and the Stripe webhook sit outside the standard versioned JSON pipeline. The webhook reads raw bytes before `express.json`.

| Kind | Count | Mounts |
|---|---:|---|
| Unprefixed | 1 | `/` (`healthRouter` from `apps/api/src/routes/health.ts`) |
| Webhook | 1 | `/api/v1/premium/webhook` (`premiumWebhookRouter` from `apps/api/src/routes/premiumWebhook.ts`) |
| Versioned API | 36 | `/api/v1/{auth,game,turns,player,exploration,zones,combat,inventory,equipment,gathering,crafting,bestiary,hp,resources,chat,pvp,events,boss,achievements,leaderboard,seasons,guild,admin,templates,skillpoints,casino,training,quests,expedition,shop,vex,friends,notifications,premium,support,discord}` |

Two imports have both a direct file and a same-name directory. Each appears twice in the inventory, once for the choice of file and once for the index that the app does not mount directly.

1. The [exploration shim](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/exploration.ts) forwards to [exploration/index.ts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/exploration/index.ts). Both participate in the same route.
2. `/api/v1/crafting` imports `./routes/crafting`, which resolves to [crafting.ts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting.ts) while [crafting/index.ts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/index.ts) is an unmounted barrel file.

`/api/v1/combat` explicitly imports `./routes/combat/index` and `/api/v1/admin` delegates from `admin.ts` to seven files under `apps/api/src/routes/admin/`.

## Curated feature groups

The [group definitions](check.py) cover all 38 mounts and 27 screen cases. They name 50 of 165 service files and 70 of 87 models. The [inventory](appmap.json) includes the rest. These groupings are starting points for the port. The checker validates the definitions and each row’s research links. The table abbreviates the service and model lists.

| Feature group | Screens / pages | Mounted routes | Key services & models | Existing research |
|---|---|---|---|---|
| Auth, Account & Session | `settings`, `/login`, `/register`, `/forgot-password`, `/reset-password`, `/verify-email` | `/api/v1/auth` | `authRouteService`, `authService` / `Account`, `RefreshToken`, `EmailVerificationToken`, `PasswordResetToken` | — |
| Turns, Player State & Resources | `home`, `rest`, `/game` | `/api/v1/game`, `/api/v1/turns`, `/api/v1/player`, `/api/v1/hp`, `/api/v1/resources` | `gameBootstrapService`, `turnBankService`, `attributesService`, `buffService`, `hpService`, `resourceService` / `Player`, `TurnBank`, `PlayerBuff`, `ActivityLog` | [bank](../bank/README.md), [accrual](../accrual/README.md), [regen](../regen/README.md), [resources](../resources/README.md), [escape](../escape/README.md) |
| Exploration, Zones & Travel | `explore`, `zones`, `worldEvents` | `/api/v1/exploration`, `/api/v1/zones`, `/api/v1/events` | `activityWorkerClient`, `zoneRoutesService`, `zoneExplorationService`, `worldEventService`, `eventSchedulerService` / `Zone`, `ZoneConnection`, `PlayerZoneDiscovery`, `PlayerZoneExploration`, `WorldEvent`, `EncounterSite` | [exploration](../exploration/README.md), [traversal](../traversal/README.md), [roles](../roles/README.md), [assignment](../assignment/README.md), [chests](../chests/README.md), [roster](../roster/README.md), [spawns](../spawns/README.md), [events](../events/README.md) |
| Combat, Bestiary & Templates | `combat`, `bestiary`, `templates` | `/api/v1/combat`, `/api/v1/bestiary`, `/api/v1/templates` | `combat/startRouteService`, `combatLogMapper`, `encounterSiteCombatService`, `bestiaryService`, `combatTemplateService` / `MobTemplate`, `PersistedMob`, `PlayerBestiary`, `PlayerBestiaryPrefix`, `CombatTemplate`, `CombatTemplateSlot` | [damage](../damage/README.md), [accuracy](../accuracy/README.md), [power](../power/README.md), [curves](../curves/README.md), [actions](../actions/README.md), [participants](../participants/README.md), [healing](../healing/README.md), [battle](../battle/README.md), [duel transport](../bridge/README.md), [group healing](../support/README.md), [prefixes](../prefixes/README.md), [spellbook](../spellbook/README.md), [rotation](../rotation/README.md), [templates](../templates/README.md) |
| Boss Encounters & Guild Expeditions | `guild`, `worldEvents` | `/api/v1/boss`, `/api/v1/expedition` | `bossEncounterService`, `expeditionService`, `expeditionShopService`, `expeditionLockoutService` / `BossEncounter`, `BossParticipant`, `PlayerBossRotation`, `GuildExpedition`, `GuildExpeditionMember`, `ExpeditionCooldown` | [boss](../boss/README.md), [bossround](../bossround/README.md), [raid](../raid/README.md), [raidround](../raidround/README.md), [threat](../threat/README.md), [rooms](../rooms/README.md), [expedition](../expedition/README.md) |
| Inventory, Equipment, Shop & Vex | `inventory`, `equipment`, `vex` | `/api/v1/inventory`, `/api/v1/equipment`, `/api/v1/shop`, `/api/v1/vex` | `inventoryService`, `equipmentService`, `stashService`, `sellService`, `questShopService`, `vexExchangeService` / `Item`, `ItemTemplate`, `ItemAugment`, `PlayerEquipment`, `ShopItem`, `PlayerShopPurchase` | [inventory](../inventory/README.md), [sales](../sales/README.md) |
| Gathering, Crafting, Forge & Skills | `gathering`, `crafting`, `forge`, `skills`, `talentTree`, `training` | `/api/v1/gathering`, `/api/v1/crafting`, `/api/v1/skillpoints`, `/api/v1/training` | `gatheringRouteService`, `crafting/craftRouteService`, `skillPointService`, `trainingService` / `ResourceNode`, `PlayerResourceNode`, `CraftingRecipe`, `PlayerRecipe`, `PlayerSkill`, `SkillPointAllocation` | [craft](../craft/README.md), [bonuses](../bonuses/README.md), [rolls](../rolls/README.md), [rarity](../rarity/README.md), [progression](../progression/README.md), [windows](../windows/README.md) |
| PvP Arena & Casino | `arena`, `casino` | `/api/v1/pvp`, `/api/v1/casino` | `pvpService`, `casinoService`, `roundTimerRegistry` / `PvpRating`, `PvpMatch`, `PvpCooldown`, `PvpScoutLog`, `RouletteRound`, `RouletteBet` | [roulette](../roulette/README.md), [bets](../bets/README.md), [duel](../duel/README.md) |
| Guilds, Social, Quests & Rankings | `guild`, `friends`, `mail`, `quests`, `achievements`, `leaderboard`, `/rankings` | `/api/v1/guild`, `/api/v1/chat`, `/api/v1/friends`, `/api/v1/quests`, `/api/v1/achievements`, `/api/v1/leaderboard`, `/api/v1/seasons`, `/api/v1/notifications` | `guildService`, `chatService`, `friendService`, `friendMailService`, `questService`, `achievementService`, `leaderboardService`, `seasonPublicService`, `pushNotificationService` / `Guild`, `GuildMember`, `ChatMessage`, `Friendship`, `FriendMail`, `PlayerQuest`, `PlayerAchievement`, `Season`, `PushSubscription` | [Guild tax arithmetic](../resources/README.md) |
| Premium, Support, Discord & Admin | `admin`, `settings`, `/`, `/wiki` | `/`, `/api/v1/premium/webhook`, `/api/v1/premium`, `/api/v1/support`, `/api/v1/discord`, `/api/v1/admin` | `premiumService`, `stripeService`, `supportTicketService`, `discordAccountLinkService`, `healthChecks`, `admin/diagnosticsAdminService` / `PremiumPurchase`, `SupportTicket`, `DiscordAccountLink`, `DiscordDuel`, `ApiLatencySnapshot` | — |

## Real-time, worker and job boundaries

Process startup in [apps/api/src/index.ts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/index.ts) wires three runtime boundaries outside standard HTTP request handlers.

- **Socket.IO server** in `apps/api/src/socket/` authenticates JWT handshakes (`socketAuth.ts`), joins `accountId` and `playerId` rooms, registers chat handlers (`chatHandlers.ts`), uses an optional Redis adapter and subscribes to `pocketrealm:realtime:chat-message` via `realtimeBridge.ts`.
- **Activity worker pool** (`activityWorkerClient.ts` and `apps/api/src/workers/activityWorker.ts`) runs exploration and zone activity jobs in Node `worker_threads` for `/api/v1/exploration` and `/api/v1/zones`.
- **Scheduled jobs and timers** rehydrate roulette/round timers (`roundTimerRegistry.rehydrate`), warm `seasonCacheService`, run hourly `reconcileExpiredPremium`, schedule `weeklyLeaderboardJob`, run periodic `runDiscordTurnsCappedSweep` and emit metrics via `metricsLogger` and `apiLatencyMetricsService`.

## Explicit treatment of remaining surfaces

- **Subdirectories** belong to their parent group. The 57 screen modules include sub-tabs, history views, exports and helpers. A case in the game screen switch can render several components.
- **External integrations** include the standalone `apps/discord-bot/` workspace (38 non-test files, classified under `unassigned`), Stripe billing and webhook verification, Redis pub/sub and rate-limiting, Sentry instrumentation and web push notifications.
- **Wiki** files account for 36 of the 48 web app entry files. Across the app, 44 of the 48 files are named `page.tsx`. The remaining four include layout and other infrastructure.
- **Client state** lives outside `screen_modules` in `apps/web/src/app/game/useGameController.ts`, `applyStateUpdates.ts`, `apps/web/src/app/game/hooks/*`, `apps/web/src/app/game/renderers/*`, `apps/web/src/hooks/*` and `apps/web/src/lib/*` (all tracked under `unassigned` in [appmap.json](appmap.json)).

## Reproduce and verify

Run the offline consistency check without a game checkout.

```powershell
python -B appmap/check.py
```

Run the full Git-object verification against a separate PocketRealm checkout at the pinned commit without executing any game code or scripts.

```powershell
python -B appmap/check.py --game PATH_TO_POCKETREALM
```

Run the unit tests covering drift, omission, changed mounts and false-positive guards.

```powershell
python -B -m unittest discover -s appmap
```

## Extractor bounds and limitations

The [checker](check.py) recognizes the named route imports and single-line mounts in this snapshot, top-level Prisma declarations and the literal cases in the game renderer. The [HTTP reader](handlers.py) matches literal method registrations, including the multiline Stripe webhook. It uses the inspected parent routers for admin, combat and exploration and takes the crafting prefixes from the four subrouter mounts. It strips trailing slashes for the index. Future syntax or router nesting can require a new reader. An offline run checks internal consistency and links. Only the command with `--game` compares the inventory with the original Git objects.
