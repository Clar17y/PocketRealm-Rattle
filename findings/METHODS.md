# Appendix C: which method found what

Back to the [overall report](README.md). Each case names the report that describes it. "First" means the first version that was built, before the correction.

## Proofs

- **Missing conditions in new code.** The first integrated build of the first release stopped because a reused buffer had no proved length. Early builds of most areas stopped on test code that read a list without a proved bound. [First campaign](../realm/results/REPORT.md), [Hunts](../realm/wilds/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md).
- **An off-by-one, named with an example.** Changing `<` to `<=` in the very first rule made the compiler name a balance of one and a cost of one as the case that fails. One of the original's own tests fails at the same change. [Root index](../README.md#what-the-proof-caught), [Regeneration](../regen/README.md).
- **A limit that nothing guaranteed.** The build stopped at three calls for the figures on the host's desk, because nothing showed that a percentage, a step in time and two levels stay within their limits. Every value that can occur did, so no test had noticed. [Host's desk](../realm/operations/results/REPORT.md#what-is-proved).
- **A fault that passed all 28<!--=regen_tests--> original tests.** A wrong waiting time in turn regeneration failed its proof. [Regeneration](../regen/README.md).
- **What proofs did not see.** A proved potion rule failed 183<!--=potion_rounds--> rounds against the game. A proved power function changed 24<!--=hit_chances--> hit chances. A first test accepted the wrong sign of zero. [Boss rounds](../boss/results/REPORT.md), [Hit probabilities](../accuracy/results/REPORT.md), [Curves](../curves/results/REPORT.md).
- **A proved rule that the game does not use.** The price of a sign-up for a boss round is proved, but the game charges it through the function that all actions share. Only tests check the amount. [World bosses](../realm/encounters/results/REPORT.md).
- **Proved parts, unproved whole.** For an upgrade at the Forge the conditions, the price, the chances and the order of the random draws are proved. The upgrade as a whole is only tested, and so is writing a piece to the save and reading it back. [Forge](../realm/forge/results/REPORT.md).

## Comparison with the original

- **Abilities chosen by name.** 207<!--=room_fights--> room fights differed until a "Venomous" rat used spider abilities. Then 27<!--=room_order--> more differed because fighters were sent in the wrong order. [Rooms](../realm/rooms/results/REPORT.md).
- **Two rules that our contract had forgotten.** On guild expeditions the game logged a hit score of zero, where the original never goes below one, and it kept the taunt of a member who had already fallen. Every proof had passed. The same comparison had overlooked 225<!--=unseen_log_words--> changed words in fields that a line of the log leaves empty. It now requires them to be zero. [Guild expeditions](../realm/raids/results/REPORT.md#what-was-compared).
- **Rounds that the original drops.** When whole expeditions were played beside the original's own services, the game still kept the rounds of earlier rooms that had been resolved at once. [Guild expeditions](../realm/raids/results/REPORT.md#whole-expeditions-beside-the-original).
- **Three forgotten table rows.** Twenty test games disagreed on the next random number because three gem rows, each needing a roll, were missing. [Hunts](../realm/wilds/results/REPORT.md).
- **A grant that was not a grant.** The comparison counted listed gloves as owned. One item more than the bag has slots exposed the error in the comparison itself. [Storage](../realm/pack/results/REPORT.md).
- **Recovery checked too late.** After a knockout the native game checked the location before recovery, although the knockout itself can move the player home. [Sites](../realm/vault/results/REPORT.md).
- **Errors in the comparison itself.** One first version kept an exhausted deposit visible. Another sorted results back and hid a difference. The second comparison of the world events was wrong three times before it passed, always on our side. [First trip](../realm/field/results/REPORT.md), [Rooms](../realm/rooms/results/REPORT.md), [World events](../realm/worldevents/results/REPORT.md).
- **Wrong expectations in the tests.** One test expected the damage of a broken bow from a working one. Another still expected the old number of unavailable items after the page had been corrected. [Talents](../realm/talents/results/REPORT.md), [Family rewards](../realm/gifts/results/REPORT.md).
- **Sentences that no comparison reads.** For the wiki, numbers, tables, titles and links are compared. Of the other statements 334<!--=wiki_drawn--> were drawn at random and checked by hand against the rules and the running game. Two were wrong. A second reading found three more that were not exact. Asking what each "only", "never" or "every" leaves out found nine. All fourteen are corrected. [Wiki](../realm/wiki/results/REPORT.md#how-we-tested-this).
- **Where nothing differed.** The logs of hunts, ambushes and friendly fights were compared as text, byte for byte. All 561,362<!--=journal_entries--> entries from 214,078<!--=journal_rounds--> rounds matched. [Tactics](../realm/tactics/results/REPORT.md#ordered-combat-journals).

## Recordings of the original server

The comparisons above run single services of the original on data in memory. For the recordings the whole original server ran in an isolated lab with its real database. They ask all 246<!--=online_routes--> [routes in scope](../online/reference/COVERAGE.md), a few of them only in ways that the original refuses.

- **Saved, but answered with an error.** Whoever wins an attack in the Arena or chooses the specialization of a guild gets an error after the change is stored. [Writes despite failure](../online/reference/FINDINGS.md#writes-despite-failure).
- **Answered with success, but not done.** The database refuses to delete a season character with Arena matches or roulette bets. The merge still answers with success, and only a list inside the answer names the errors. [Season archives](../online/reference/FINDINGS.md#season-archives-and-tavern-announcements).
- **A treasury below zero.** Two orders at the same moment spent the same turns of a guild. [Concurrency](../online/reference/FINDINGS.md#concurrency).
- **Answers that depend on timing.** Played again, the original matched the first 55<!--=replay_suites--> suites of its own recordings on 2,648<!--=replay_steps_equal--> of 2,684<!--=replay_steps--> steps. The others came from competing writers, simultaneous requests and what was read after them. A comparison with a new server has to allow for exactly these. [Replay](../online/reference/verification/README.md).

These recordings were then replayed against [the online server](SERVER.md#what-did-each-check-find), and they have grown to 7,118<!--=server_steps--> steps since.

## Deliberate faults

- **Rules without a formal statement.** The tool that plants the faults looks for a package's folder of formal rules. In three areas one or two packages had none at first: for the fare of a trip, for what fits into the storage, and, while exploring, for a choice between two equal chances and for the rarity of a cache. The contracts named the fare and the limits of the storage in words only. All of these rules were then stated formally and proved, and the faults had to break them. [First trip](../realm/field/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md).
- **A fault that missed its branch.** One planted fault did not reach the code it was meant to break. [Equipment](../realm/outfit/results/REPORT.md).
- **Wrong expectations about the proof tool.** In at least six releases a fault was refused without the concrete example the authors expected. The expectation was corrected and the clause kept. [Hunts](../realm/wilds/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md), [Rooms](../realm/rooms/results/REPORT.md), [Gear in combat](../realm/kit/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md), [Equipment](../realm/outfit/results/REPORT.md).

## Test games over HTTP, restarts and damaged files

- **Forms of the real page refused.** The game rejected "Leave the desk", "Mark all as read" and a member's report. Two refusals also had another status than in the original. The application tests had passed. [Host's desk](../realm/operations/results/REPORT.md#compared-with-the-original).
- **A contract that spoiled the save.** A replaced guild contract was paid, but the game could not read its save again, because the price was missing from the sum of all purchases. The action was refused and nothing was lost. [Guilds](../realm/guilds/results/REPORT.md#how-we-tested-this).
- **A season that could never be prepared.** A stop in the very first write of a new season left a temporary file. The game then took the folder for somebody else's and refused it forever. [Seasons](../realm/seasons/results/REPORT.md#every-step-can-stop-after-each-file).
- **A program stopped between two files.** Besides the boss rounds in the overall report, 68<!--=arena_states--> states of an interrupted challenge in the Arena and 49<!--=season_stops--> interrupted steps of a season all ended like an undisturbed game. In 12<!--=season_lost_notices--> of the steps the notice about the week was lost. [Arena](../realm/pvp/results/REPORT.md#one-challenge-changes-three-files), [Seasons](../realm/seasons/results/REPORT.md#every-step-can-stop-after-each-file).
- **A long absence.** A long-idle save showed none of its seven workshop forms, because the page and the action read the clock differently. [Workshop](../realm/workshop/results/REPORT.md).
- **An old number of unread letters.** Rankings refused to show a page after a character file or the group's file had been replaced, but not after the mailbox had. [Rankings](../realm/standings/results/REPORT.md).
- **A point that nobody earned.** A damaged older save with an extra attribute point used to open. [Attribute awards](../realm/rewards/results/REPORT.md).
- **A file near its limit.** A save of 65,516<!--=room_save_bytes--> bytes refused even to abandon a site, and later a discard. [Rooms](../realm/rooms/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md).
- **Bytes checked against themselves.** A sender's file replaced by another valid file of the same length and revision still allowed a paid letter. [Mail](../realm/mail/results/REPORT.md).
- **A role that the zone does not have.** After two areas began to share a battle engine, an earlier restart suite showed that a save could claim a mini-boss where none exists. [Attributes](../realm/attributes/results/REPORT.md).

## Review

- **Two ways to win every round of roulette.** The length of a save gave away the hidden number. A computer clock set back after the wheel had stopped opened the bets again on a number that everybody had seen. The game now closes both, except for somebody who can change that clock and restart the game. [Casino](../realm/casino/results/REPORT.md#two-ways-that-did-give-it-away).
- **A valid win refused.** The first native version answered a win at zero health with an error before saving. [Rooms](../realm/rooms/results/REPORT.md#a-win-at-zero-health).
- **A friendship that moved to another player.** The first version opened a member's file by the name in the group's file. If a damaged file exchanged two names, the wrong player could inherit the friendship. [Friends](../realm/friends/results/REPORT.md).
- **An invitation spent for nothing.** If the new page could not open, the invitation was used up and the working session was already replaced. [Friends](../realm/friends/results/REPORT.md).
- **A save that could never be opened again.** If the clock went back by a millisecond, the game accepted another find during a world event and could then not be started. [World events](../realm/worldevents/results/REPORT.md#one-find-two-files).
- **A failed upgrade that could not be saved.** It takes two special shields at the Forge, and the game refused the result. [Vex exchange](../realm/vex/results/REPORT.md#how-we-tested-this).
- **Mail, after every check had passed.** A letter of 1,000<!--=letter_characters--> characters with one line break was refused. Every form showed a number that changed when others wrote. The unit test for it could not have failed. [Mail](../realm/mail/results/REPORT.md).
- **History that a damaged file could rewrite.** Six altered files were accepted by the earlier program. [Combat styles](../realm/styles/results/REPORT.md).
- **A test too gentle to fail.** Gear started at 0.01<!--=gear_start--> durability, so any wear broke it and a wrong multiplier would pass. [Gear in combat](../realm/kit/results/REPORT.md).
- **A missing direction.** Exploring after a hunt was tested, hunting after a journey was not. [Exploration](../realm/trail/results/REPORT.md).
- **The same item listed twice.** An upgraded piece also stayed in the grouped counts on the page. [Forge](../realm/forge/results/REPORT.md).
- **A session that another member can take.** Browsers send a cookie to every port of the same address. [Friends](../realm/friends/results/REPORT.md).
- **A link to a row that did not exist.** After a protected failure the receipt pointed at a numbered item that the page had grouped under another number. [Token shop](../realm/tokens/results/REPORT.md).
- **A list nobody checks.** Which action checks which achievement was copied from the original routes by hand and compared again in review. No program checks it. [Achievements](../realm/badges/results/REPORT.md).
- **A reward called unavailable.** The catalog of gear said so about every family reward that the player did not own yet, even when it was ready to claim. [Family rewards](../realm/gifts/results/REPORT.md).
- **An error that said too little.** If a write could not be confirmed, the page did not tell the player that the change may have been saved. [New adventurer](../realm/arrival/results/REPORT.md).

## Play through the pages

- **Every form refused.** A no-referrer policy removed the origin that the server requires. No proof or test had exercised a real browser. [First campaign](../realm/results/REPORT.md).
- **A crashing character page.** After an earned point the page used an older limit of 104<!--=old_point_limit--> points and failed, while the action itself was correct. Six of the reads in one sweep failed. [Attribute awards](../realm/rewards/results/REPORT.md).
- **An error page instead of a harvest.** It met characters who follow their achievements while an event lowered the yield. The counter expected the usual price in turns. [World events](../realm/worldevents/results/REPORT.md#how-we-tested-this).
- **A bet that the page forgot.** A prepared bet was gone as soon as betting closed. The gold in the saves still agreed with the players' own count, although they had often stopped the game by force. [Casino](../realm/casino/results/REPORT.md).
- **A wrong explanation.** The guide said that visible health could never rise at once after spending a point. A browser session showed that it does. [Attributes](../realm/attributes/results/REPORT.md).
- **A character stuck with a full save.** An agent that played alone through the pages reached level 18<!--=full_save_level--> and could no longer go back to town. Expired sites filled most of the file. The game now drops them, and the same save went from 65,534<!--=full_save_bytes--> to 12,741<!--=cleared_save_bytes--> bytes. [World bosses](../realm/encounters/results/REPORT.md).
- **A link split in two.** At phone width a result link had two separate click areas. [Forge](../realm/forge/results/REPORT.md).
- **Three resets without an explanation.** Among about 20,000<!--=play_test_requests--> requests to an earlier build three connections were reset. Nobody could repeat it, and we do not know why it happened. [Connections](../realm/connections/results/REPORT.md#three-resets-in-a-play-test).

The [sign-in with passwords](../realm/accounts/results/REPORT.md#how-we-tested-this) was both reviewed and played before its release. The report names three faults without saying which of the two found them. Five wrong recovery codes from anybody kept the right one out, a paused terminal stopped the game for everybody, and older guesses could prevent a new password.

## Where reports and records differ

We compared the test counts, program sizes, build times and memory figures in the text of 41<!--=release_reports--> area reports, from all 34<!--=releases--> releases, with each report's own `build.json` and the other JSON files beside it.

The [test](test_figures.py) repeats the comparison of test counts and program sizes for every release, including new ones. The comparison of build times and memory was done once.

**No count, size or recorded build figure in a report contradicts its record.** What we found is prose without a record:

| Report | Stated in the text | Record |
|---|---|---|
| [First campaign](../realm/results/REPORT.md), [First trip](../realm/field/results/REPORT.md), [Workshop](../realm/workshop/results/REPORT.md), [Hunts](../realm/wilds/results/REPORT.md), [Exploration](../realm/trail/results/REPORT.md), [Rooms](../realm/rooms/results/REPORT.md), [Gear in combat](../realm/kit/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md), [Map](../realm/atlas/results/REPORT.md) | Duration of the full verification script, from 103<!--=early_check_s_low--> to 1,131<!--=early_check_s_high--> seconds | None. Later releases record it |
| [Templates](../realm/rotations/results/REPORT.md), [Tactics](../realm/tactics/results/REPORT.md) | Time and memory of the release rebuild | None |
| Several of the same early reports | Elapsed times of the automated workers | None |
| [World bosses](../realm/encounters/results/REPORT.md) and every release after it | Comparison of the old and the new program, use of the cache, number of parts of the full check that ran at once and the cost of each | Logs that are not published, as the reports say |
| [Achievements](../realm/badges/results/REPORT.md) | 56<!--=altered_diagnostics--> altered diagnostics refused | A log that is not checked in, as the report says |
| [Friends](../realm/friends/results/REPORT.md) | Two access checks by hand over 39<!--=friend_pages--> pages and 93<!--=friend_forms--> forms | None, as the report says |
| [Achievements](../realm/badges/results/REPORT.md), [Attribute awards](../realm/rewards/results/REPORT.md), [Family rewards](../realm/gifts/results/REPORT.md), [Rankings](../realm/standings/results/REPORT.md) | The browser session, and in one case two sweeps of page reads | None, as each report says |
| [Attributes](../realm/attributes/results/REPORT.md), [Combat styles](../realm/styles/results/REPORT.md), [New adventurer](../realm/arrival/results/REPORT.md), [Talents](../realm/talents/results/REPORT.md), [Tactics](../realm/tactics/results/REPORT.md) and many of the earlier reports, such as [Hunts](../realm/wilds/results/REPORT.md), [Storage](../realm/pack/results/REPORT.md) and [Map](../realm/atlas/results/REPORT.md) | The browser session | None |
| [World bosses](../realm/encounters/results/REPORT.md), [World events](../realm/worldevents/results/REPORT.md), [Vex exchange](../realm/vex/results/REPORT.md), [Casino](../realm/casino/results/REPORT.md), [Accounts](../realm/accounts/results/REPORT.md), [Bestiary](../realm/bestiary/results/REPORT.md) | What agents found when they reviewed or played an earlier build | Not among the recorded checks, as the reports say |

Four further points about the records:

- They are not uniform. Six early releases count their deliberate faults under other names, so the totals in the overall report cover 28<!--=releases_with_fault_counts--> of 34<!--=releases--> releases. Three releases record the full check under a different key.
- Areas that were published together share one build and one full check, so the same figures stand in several reports. Eight areas of the last release that added any have a report and no build record of their own. [Appendix A](AREAS.md) names them.
- For two releases the recorded full check is a repeat of one part. The table in Appendix A shows the first complete run.
- Two statements in earlier versions of this report were wrong. The number of releases that count their faults was too high, because areas had been counted instead of releases. And the slowest kind of request is creating an account, not signing up for a boss fight.
