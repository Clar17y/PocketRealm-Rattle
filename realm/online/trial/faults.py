"""Check deliberate faults in the disposable binary.

Use scripts/verify-server.sh faults on Linux. Its controls.py runtime RUN_DIRECTORY
builds the copy with every caller linked to the same modified worker.
Run python3 -B faults.py check in the trial database with the copies in bin/standstill and bin/faulty, and
those of single crates in bin/faulty_link, bin/faulty_exercise and bin/faulty_packets.
"""
import os
import re
import subprocess
import sys

# By script the trial that sees each fault, and the words of its failure. Any other failure shows nothing about the fault.
# The trials of rounds.py come last, because they load another starting state.
CASES = {
    "check.py": {
        "release": ("release", r"AssertionError\('wrong release'\)"),
        "disband": ("disband_log", r"AssertionError\(\('disband count', .*\)\)"),
        "unlocked": ("alone", r"AssertionError\(\[200, 200\]\)"),
        "bank": ("mixed", r"AssertionError\(\{'previousTurns': 1000, .*\}\)"),
        "repeat": ("lost", r"AssertionError\(\('after', 99\d, 2\)\)"),
        "assume": ("lost", r"AssertionError\(\('before', 1000, 0\)\)"),
        "early": ("lost", r"AssertionError\(\('late', 99\d, 2\)\)"),
        "busy": ("strangers", r"AssertionError\([1-9]\d*\.\d+\)"),
        "deadlock": ("circle", r"AssertionError\(\(500, \{.*'INTERNAL_ERROR'.*\}, \d+\.\d+\)\)"),
        # If the last worker is late, it still calls one other. The first server ends then, the second has more sleepers.
        "wake": ("farewell", r"TimeoutExpired\(\['\./bin/faulty'\], (10|5)\)"),
        "stop": ("farewell", r"(RemoteDisconnected|ConnectionResetError)\(.*\)"),
        "left_behind": ("farewell", r"AssertionError\('what waited for the database is lost'\)"),
        "visit": ("traces", r"AssertionError\(\[\['f'\]\]\)"),
        # A name that the record has closed, and answers behind a failure.
        "kept_names": ("packets", r"AssertionError\(\[.*'assertion `left == right` failed: [13] \d+'\]\)"),
        "one_part": ("packets", r"AssertionError\(\['panicked at .*', 'called `Result::unwrap\(\)` on an `Err` value: Timeout'\]\)"),
        "later_answers": ("packets", r"AssertionError\(\[.*'assertion `left == right` failed: 0 \d+'\]\)"),
        "kept_answer": ("packed", r"AssertionError\(\('packet', .*left: 0.*right: 5.*\)\)"),
        "first_question": ("packed", r"AssertionError\(\['run packet .*'error Broken unsent WITH hit AS .*'\]\)"),
        "missed_refusal": ("packed", r"AssertionError\(\[.*'error Broken 22012 WITH hit AS .*'\]\)"),
        "kept_question": ("packed", r"AssertionError\(\('random', .*\)\)"),
        "kept_lock": ("packed", r"AssertionError\(\('random', .*\)\)"),
        "late_failure": ("packed", r"AssertionError\(\('random', .*\)\)"),
        "kept_draws": ("packed", r"AssertionError\(\('random', .*\)\)"),
        "late_page": ("view", r"AssertionError\(\[.*'error Busy 55P03 SELECT pg_advisory_xact_lock\(.*'\]\)"),
        "refused_times": ("latency", r"AssertionError\(\[\[.*'DELETE /inventory/:id', '1', '0', '79'\].*\]\)"),
    },
    "faults.py": {
        "unarmed": ("unarmed", r"AssertionError\(\('ranged', 'damageByScalingStat', .*\)\)"),
        "tick": ("tick_sources", r"AssertionError\(\('first tick skill', .*\)\)"),
        "reward": ("negative_xp", r"AssertionError\('ambush XP'\)"),
        "balance": ("saved_balance", r"AssertionError\(\('INSUFFICIENT_POINTS', 200, .*'availablePoints': -4, .*\)\)"),
        "expired": ("fallback", r"AssertionError\(\('character_level', 500, .*'INTERNAL_ERROR'.*\)\)"),
        "link": ("registration", r"AssertionError\(500\)"),
        "unpaid_win": ("guild_credit", r"AssertionError\(\[\['0'\], \['1'\]\]\)"),
        "idle_quests": ("guild_credit", r"AssertionError\(\('quests', 2, .*\)\)"),
        "player_friend": ("duel_partners", r"AssertionError\(\('recovering', \(404, 'NOT_FOUND', 'Friendship not found'\)\)\)"),
        "bare_gear": ("duel_partners", r"AssertionError\(\('a broken item', \('Trial144', \{\}\)\)\)"),
        "unplanned_friend": ("duel_partners", r"AssertionError\(\[\['0'\]\]\)"),
        "stored_order": ("ranks", r"AssertionError\(\('the list', \[0, 1, 2\]\)\)"),
        "own_target": ("ranks", r"AssertionError\(\('the jump', 'encounter-mob-1'\)\)"),
    },
    "payments.py": {
        "lost_grant": ("farewell", r"AssertionError\('lost grant during shutdown'\)"),
        "siblings": ("concurrent", r"AssertionError\('overlapping grants'\)"),
        "double_grant": ("ownership", r"AssertionError\('second grant'\)"),
        "wrong_owner": ("ownership", r"AssertionError\('wrong owner'\)"),
        "changed_bytes": ("ownership", r"AssertionError\('valid signature rejected'\)"),
        "bot_key": ("guards", r"AssertionError\('bot key ignored'\)"),
    },
    "discord_links.py": {
        "season_rank": ("ranking", r"AssertionError\('missing season rank'\)"),
        "reuse_code": ("code_lifetime", r"AssertionError\('used code accepted'\)"),
        "late_code": ("code_lifetime", r"AssertionError\('expired code accepted'\)"),
        "repeat_duel": ("duels", r"AssertionError\('duel resolved twice'\)"),
    },
    "push.py": {
        "push_player": ("bound", r"AssertionError\('parallel sends for one player'\)"),
        "push_service": ("services", r"AssertionError\('sixth send started'\)"),
        "push_rest": ("rest", r"AssertionError\('device did not rest'\)"),
        "push_limit": ("limits", r"AssertionError\('wrong devices'\)"),
        "push_page": ("pages", r"AssertionError\('lost later page'\)"),
        "empty_page": ("pages", r"AssertionError\('lost guild continuation'\)"),
        "bot_device": ("pages", r"AssertionError\('bot lookup undid wipe'\)"),
        "push_early": ("commits", r"AssertionError\('uncommitted push'\)"),
        "private_push": ("local", r"AssertionError\('private address reached'\)"),
        "gone_push": ("outcomes", r"AssertionError\('subscription kept after 410'\)"),
    },
    "discord_desk.py": {
        "pending": ("clocks", r"AssertionError\('pending notice deleted'\)"),
        "twice_scout": ("scout", r"AssertionError\('scout notice count'\)"),
        "unheard_loser": ("scout", r"AssertionError\('no word to the beaten player'\)"),
        "lost_notice": ("delivery", r"AssertionError\('lost notice after commit'\)"),
        "twice_ticket": ("delivery", r"AssertionError\('ticket posted twice'\)"),
        "over_cap": ("messages", r"AssertionError\('daily limit'\)"),
        "unlinked": ("notices", r"AssertionError\('unlinked preferences'\)"),
    },
    "rounds.py": {
        "solo_bindings": ("solo_round", r"AssertionError\('solo round changed its five bindings'\)"),
        "solo_expiry": ("standalone", r"AssertionError\(\('chat rolled back expiry', 200, \[\['active'\]\]\)\)"),
        "warning": ("boss_columns", r"AssertionError\('boss warning at error'\)"),
        "optional": ("refused_event", r"AssertionError\('silent'\)"),
        "deadline": ("broken_run", r"AssertionError\(\('broken run', 200, .*'status': 'in_progress'.*\)\)"),
        "status": ("expedition_status", r"AssertionError\(\('saved status', 200, .*'status': ''.*\)\)"),
        "gone_fighter": ("signup_kicked", r"AssertionError\(\('points', \[\['0'\], \['0'\]\]\)\)"),
        "signup": ("refused_renewal", r"AssertionError\(\(500, .*'INTERNAL_ERROR'.*\)\)"),
        "undone": ("undone_auto", r"AssertionError\(\(409, \{.*'CONCURRENT_MODIFICATION'.*\}\)\)"),
    },
    "shared_world.py": {
        "rewind": ("rewind", r"AssertionError\(\('bank went back', '990', -\d+\)\)"),
        "fourth_daily": ("daily", r"AssertionError\(\('replaced twice', 'player_quests', 200, \{'quest': .*\}\)\)"),
        "fourth_contract": ("contract", r"AssertionError\(\('replaced twice', 'guild_contracts', 200, \{'success': True, 'newBalance': 20, .*\}\)\)"),
        "two_seasons": ("activation", r"AssertionError\(\('competing activations', \[(?:\['spring'\], \['summer'\]|\['summer'\], \['spring'\])\], \['00000'\]\)\)"),
        "one_realm": ("seasonal", r"AssertionError\(\('crowns by realm', \[\['permanent', 'character_level', '49b2bb4e-beef-4000-8000-000000000001'\]\]\)\)"),
        "late_bet": ("late", r"AssertionError\(\('late bet saved', 200, \{'roundId': .*\}\)\)"),
        "slow_page": ("overtaken", r"AssertionError\('slow page reversed the phase'\)"),
        "second_round": ("openers", r"AssertionError\('more than one round'\)"),
        "any_draw": ("stuck", r"AssertionError\('drawn without the lock'\)"),
        "second_crowns": ("crowns", r"AssertionError\(\[\['character_level', '1', .*\], \['character_level', .*\]\)"),
        "own_count": ("signing", r"AssertionError\(0\)"),
        "no_marks": ("mondays", r"AssertionError\(\('not once in each week', .*\)\)"),
        "ten_minutes": ("absent", r"AssertionError\('an old round stays unpaid'\)"),
        "endless_look": ("endless", r"AssertionError\(\('no end after', 423\)\)"),
        "endless_count": ("endless", r"AssertionError\(\('no end after', 401\)\)"),
        "double_credit": ("absent", r"AssertionError\(\[\[.*'f'\].*\]\)"),
        "phase_back": ("ahead", r"AssertionError\(\('the phase went back', 'betting', 'betting'\)\)"),
        "repeat_phase": ("ahead", r"AssertionError\('repeated phase announcement'\)"),
        "frozen_bank": ("fast_clock", r"AssertionError\('bank still hours ahead'\)"),
    },
    "shared_numbers.py": {
        "wide_numbers": ("page", r"AssertionError\(\('EXPLORATION_CONSTANTS\.TRAVEL_AMBUSH_CHANCE_PER_TURN', -1e-09\)\)"),
        "silent_check": ("checked", r"AssertionError\(\(0, \[\]\)\)"),
        "fixed_road": ("journeys", r"AssertionError\(\(\d+, 0\.03\)\)"),
        "first_level": ("levels", r"AssertionError\(\('sign-up at level', 14, 200\)\)"),
        "first_bots": ("levels", r"AssertionError\('bots of another level'\)"),
        "any_season": ("monsters", r"AssertionError\('NULL'\)"),
        "no_season": ("monsters", r"""AssertionError\("'frost'"\)"""),
        "program_foes": ("blows", r"""AssertionError\("not the room's numbers"\)"""),
        "program_guards": ("called", r"AssertionError\(\[\{.*'mob-summon-.*\}\]\)"),
        "second_look": ("midway", r"AssertionError\(\[\(500, None, 110\), \(500, None, 110\)\]\)"),
        "free_gear": ("gear", r"AssertionError\(\('axe', 200\)\)"),
        "other_share": ("gear", r"AssertionError\(\('axe', \(400, 'INSUFFICIENT_ATTRIBUTE', '.*\(requires 18\)'\)\)\)"),
        "kept_gear": ("scroll", r"AssertionError\(\('after the scroll', \{.*'plate'.*\}\)\)"),
        "bare_reset": ("scroll", r"AssertionError\(\('after the scroll', set\(\)\)\)"),
    },
    "shared_costs.py": {
        "fixed_fight": ("fights", r"AssertionError\(\('too few turns', 70, 200, 19\)\)"),
        "fixed_list": ("rooms", r"AssertionError\(\('the list', 300\)\)"),
        "fixed_room": ("rooms", r"AssertionError\(\('too few turns', 210, 200, 59\)\)"),
        "late_price": ("rooms", r"AssertionError\(\('by hand', 70, \[180\]\)\)"),
        "older_price": ("rooms", r"AssertionError\(\('by hand', 50, \[180\]\)\)"),
        "fixed_gathering": ("gathering", r"AssertionError\(\('an offer below', 40\)\)"),
        "base_price": ("gathering", r"AssertionError\(\('gathering', 40, \(4, 30, 120\)\)\)"),
        "fixed_spar": ("duels", r"AssertionError\(\('too few turns', 210, 200, 9\)\)"),
        "fixed_scout": ("duels", r"AssertionError\(\('too few turns', 120, 200, 19\)\)"),
        "fixed_challenge": ("duels", r"AssertionError\(\('too few turns', 620, 200, 119\)\)"),
        "same_price": ("duels", r"AssertionError\(\('enough turns', 310, 400, 315\)\)"),
        "match_price": ("duels", r"AssertionError\(\('the matches', \[\['500', 'f'\], \['500', 't'\]\]\)\)"),
        "fixed_factor": ("ratings", r"AssertionError\(\('points', 100, 36, 12\)\)"),
        "fixed_boss": ("bosses", r"AssertionError\(\('too few turns', 350, 200, 149\)\)"),
        "old_note": ("bosses", r"AssertionError\(\('the place', \[\['1', '200'\]\]\)\)"),
        "fixed_stay": ("bosses", r"AssertionError\(\('the next round', \[\[.*, '200'\], \[.*, '200'\]\], 255, 249\)\)"),
        "fixed_raid": ("raids", r"AssertionError\(\('too few turns', 620, 200, 319\)\)"),
        "fixed_finds": ("finds", r"AssertionError\(\('other finds', \(0\.02, 0, 0, 0\)\)\)"),
        "plain_choice": ("finds", r"AssertionError\(\('other finds', \(0\.007, 0\.003, 0\.002, 0\.001\)\)\)"),
        "fixed_estimate": ("finds", r"AssertionError\(\('the estimate', \(0\.02, 0, 0, 0\)\)\)"),
    },
    "raid_sets.py": {
        "plain_texts": ("texts", r"AssertionError\('other percentages'\)"),
        "bare_signup": ("health", r"AssertionError\(\('sign-up', \{.*: \(580, 580\).*\}\)\)"),
        "broken_sets": ("health", r"AssertionError\(\('sign-up', \{.*: \(675, 675\).*\}\)\)"),
        "old_health": ("health", r"AssertionError\(\('a round', \{.*: \(7\d\d, 725\).*\}\)\)"),
        "full_return": ("health", r"AssertionError\(\('the return', \(174, 580\)\)\)"),
        "new_sets": ("kept", r"AssertionError\(\('the same room', \d+, 0\)\)"),
        "carried_sets": ("kept", r"AssertionError\(\('the next room', (\d+), \1\)\)"),
        "program_sets": ("fights", r"AssertionError\(\('heals', 100, \[.*, 45\)\]\)\)"),
        "no_mana": ("fights", r"AssertionError\(\('mana', 100, 33\)\)"),
        "no_crit": ("fights", r"AssertionError\(\('critical', \d+, \d+, \d+\)\)"),
        "idle_counter": ("taunts", r"AssertionError\(\('threat', 140, \d+\.\d+\)\)"),
    },
    "companions.py": {
        "no_companions": ("absent", r"AssertionError\(\('without the tables', ''\)\)"),
        "free_companions": ("twice", r"AssertionError\(\('the price', \(30000, 0\)\)\)"),
        "blind_order": ("twice", r"AssertionError\('fought twice'\)"),
        "full_pay": ("twice", r"AssertionError\(\('the pay', 6, \(20000, 6\)\)\)"),
        "any_raid": ("outdated", r"AssertionError\('fought in a newer raid'\)"),
        "open_raid": ("twice", r"AssertionError\(\('open again', 201\)\)"),
        "blind_save": ("overtaken", r"AssertionError\(\('paid for a raid that was over', \(20000, 2\)\)\)"),
        "ghost_guard": ("dismissed", r"AssertionError\(\('who has gone holds the room', 200, 'undecided'\)\)"),
    },
    "repairs.py": {
        "plain_gear": ("caches", r"AssertionError\(\('(uncommon|rare|epic|legendary)', None, False\)\)"),
        "epic_rolls": ("caches", r"AssertionError\(\('common', \(\(.*\)\), False\)\)"),
        "level_one": ("caches", r"AssertionError\('not from these dice( after the wait)?'\)"),
        "twice_rolled": ("caches", r"AssertionError\('not from these dice( after the wait)?'\)"),
        "last_recipe": ("caches", r"AssertionError\('not from these dice( after the wait)?'\)"),
        "first_recipe": ("caches", r"AssertionError\('not from these dice( after the wait)?'\)"),
        "bare_waiting": ("caches", r"AssertionError\(\('(uncommon|rare|epic|legendary)', None, True\)\)"),
        "lost_cache": ("caches", r"AssertionError\('other finds'\)"),
        "untold_spare": ("caches", r"AssertionError\('a spare item without its name'\)"),
        "unlisted": ("shop", r"AssertionError\('an item without a row'\)"),
        "foreign_row": ("shop", r"AssertionError\(\('another row', \['Vanguard Helm', 'Arcanist Robes'\]\)\)"),
        "permanent_first": ("shop", r"AssertionError\(\('another row', \['Vanguard Helm'\]\)\)"),
        "other_twin": ("shop", r"AssertionError\(\('another row', \['Arcanist Wraps'\]\)\)"),
        "twice_counted": ("shop", r"AssertionError\('bonuses beside those of the row'\)"),
        "unknown_gear": ("known", r"AssertionError\('15 unknown items'\)"),
        "unknown_jewels": ("known", r"AssertionError\('9 unknown pieces'\)"),
    },
    "dungeon.py": {
        "any_bonus": ("descends", r"AssertionError\('a bonus that is not on offer'\)"),
        "flat_loot": ("spoils", r"AssertionError\(\(6, \[\('tail', 4\), \('tooth', 2\)\]\)\)"),
        "foreign_loot": ("spoils", r"AssertionError\(\(1, \[\('tail', 8\), \('tooth', 1\)\]\)\)"),
        "cheap_start": ("by_hand", r"AssertionError\(\{.*'spent': 1,.*\}\)"),
        "quiet_hand": ("by_hand", r"AssertionError\(\{'outcome': 'ongoing', .*'byHand': False, 'found': .*\}\)"),
        "quiet_monsters": ("announces", r"AssertionError\(\('announced before the first round', \{'telegraphs': \[\], .*\}\)\)"),
        "blind_view": ("announces", r"AssertionError\(\('the next move', \{'actionId': 'normal_attack', 'intendedActionId': 'normal_attack'\}\)\)"),
        "stubborn_plan": ("announces", r"AssertionError\(\('a move by hand', \{'action': 'light_attack'\}\)\)"),
        "unseen_plan": ("announces", r"AssertionError\(\('another template', \[(\(False, False\)(, )?){4}\]\)\)"),
        "early_plan": ("announces", r"AssertionError\(\('another template', \[(\(True, True\)(, )?){4}\]\)\)"),
        "fixed_floor": ("prices", r"AssertionError\(\('the next floor', \{'floor': 1, .*'turnCost': 100\}\)\)"),
        "fixed_run": ("strengths", r"AssertionError\(\('the table', \[170, \d+, \d+\]\)\)"),
        "bare_hero": ("strengths", r"AssertionError\(\('start', None, 500, 'INTERNAL_ERROR'\)\)"),
        "endless_potions": ("potions", r"AssertionError\(\('bottles', 1\)\)"),
        "drunk_twice": ("potions", r"AssertionError\(\{'outcome': 'ongoing', .*'inventoryRemoved': \['bottles'\]\}\}\)"),
        "whole_flight": ("leaves", r"AssertionError\(\('fighting', \{'payout': \{'loot': \[\{.*'quantity': 9\}\], .*\}\)\)"),
        "spared_gear": ("flees", r"AssertionError\(\(False, 50\.0, 50\.0\)\)"),
        "lost_rest": ("full", r"AssertionError\(\{'payout': \{.*'pendingLootSessionId': None\}, 'stateUpdates': \{\}\}\)"),
        "whole_defeat": ("defeats", r"AssertionError\(\{'loot': \[\{.*'quantity': 9\}\], 'pendingLootSessionId': None\}\)"),
        "full_repeats": ("defeats", r"AssertionError\(\{'loot': \[\{.*'quantity': 8\}\], 'pendingLootSessionId': None\}\)"),
        "second_answer": ("twice", r"AssertionError\(\('round', \{.*\}, \(200, \{.*\}\)\)\)"),
        "foreign_fight": ("elsewhere", r"AssertionError\(\('', None, 500, 'INTERNAL_ERROR'\)\)"),
        "lost_leader": ("floors", r"AssertionError\(\('the leader', 10, \[\]\)\)"),
        "own_floors": ("floors", r"AssertionError\(\((\{'floor': 2, .*\}), (?!\1)\{'floor': 2, .*\}\)\)"),
        "weary_hero": ("refused", r"AssertionError\(\('enter', \(409, 'DUNGEON_RUN_EXISTS'\)\)\)"),
        "unpaid_kills": ("earns", r"""AssertionError\("the guild's contract"\)"""),
        "last_floor": ("ranking", r"AssertionError\(\[\(1, '[0-9a-f-]+3', False, 99\), \(2, '[0-9a-f-]+', True, \d+\)\]\)"),
        "plain_loot": ("seasons", r"AssertionError\('white'\)"),
    },
    "chests.py": {
        "any_monster": ("beaten", r"AssertionError\(\('spiders', \['coin', 'fur', 'potion', 'sac', 'shell', 'silk'\]\)\)"),
        "gone_monsters": ("beaten", r"AssertionError\(\('spiders', \['coin', 'fur', 'potion', 'sac', 'shell', 'silk'\]\)\)"),
        "foreign_zone": ("beaten", r"AssertionError\(\('spiders', \['fur', 'potion', 'sac', 'silk'\]\)\)"),
        "foreign_family": ("beaten", r"AssertionError\(\('spiders', \['coin', 'potion', 'sac', 'silk'\]\)\)"),
        "first_monster": ("beaten", r"AssertionError\(\('both', \['coin', 'fur', 'potion', 'sac', 'silk'\]\)\)"),
        "bare_monster": ("beaten", r"AssertionError\(\('oozes', \['potion'\]\)\)"),
        "any_guarantee": ("known", r"AssertionError\(\('silk', \d+\)\)"),
    },
    "scenes.py": {
        "blind_tables": ("without", r"AssertionError\('a scene from nowhere'\)"),
        "blind_effects": ("without", r"AssertionError\(\(500, \{.*'INTERNAL_ERROR'.*\}\)\)"),
        "one_right": ("rights", r"AssertionError\(\(500, \{.*'INTERNAL_ERROR'.*\}\)\)"),
        "second_scene": ("meets", r"AssertionError\('a second scene'\)"),
        "tutorial_scene": ("meets", r"AssertionError\('a scene in the tutorial'\)"),
        "town_scene": ("roads", r"AssertionError\('a scene in the town'\)"),
        "flat_chance": ("roads", r"AssertionError\(\('the scene of a journey', \d+, '\w+'\)\)"),
        "unpaid_gold": ("refusals", r"AssertionError\(\('rich', \(409, 'SCENE_IS_OVER'\)\)\)"),
        "early_gold": ("refusals", r"AssertionError\(\('a refusal changed something', 'slow', \['50', .*\]\)\)"),
        "even_odds": ("outcomes", r"AssertionError\(\('the coin', \d+\)\)"),
        "deadly_scene": ("outcomes", r"AssertionError\(\(600, \[-300, -300, 0\]\)\)"),
        "shared_effect": ("alone", r"AssertionError\(\((\[\('Drums', True\), \('Fog', None\)\]), \1\)\)"),
        "endless_effect": ("alone", r"AssertionError\('an effect after its end'\)"),
        "endless_story": ("stories", r"AssertionError\(\('revenge', 'rob'\)\)"),
        "silent_scene": ("newer", r"AssertionError\('left out in silence'\)"),
    },
    "attributes.py": {
        "open_attributes": ("names", r"AssertionError\('a closed attribute took points'\)"),
        "hidden_points": ("names", r"AssertionError\(\('the names', .*\)\)"),
        "fixed_health": ("health", r"AssertionError\(\('the recovery', \{.*\}\)\)"),
        "old_rest": ("health", r"AssertionError\(\('the health', 240, \d+, \{.*\}\)\)"),
        "fixed_wells": ("wells", r"AssertionError\(\('the wells', 5, 0\.3, .*\)\)"),
        "blind_finds": ("finds", r"AssertionError\(\('the finds', 1\.3\)\)"),
        "blind_estimate": ("finds", r"AssertionError\(\('the estimate', 1\.3\)\)"),
        "gear_luck": ("work", r"AssertionError\(\('the workshop', 0\.51, \['common'\]\)\)"),
        "gear_gems": ("work", r"AssertionError\(\('the rock', 0\.49, \{.*\}\)\)"),
        "small_sets": ("jewellery", r"AssertionError\(\('a set', \(.*'Spectral Lantern'\), \(30, 0, 0, 0\)\)\)"),
        "one_set": ("jewellery", r"AssertionError\(\('a set', \('Golem Band', .*\), \(30, 0, 0, 0\)\)\)"),
        "broken_jewels": ("jewellery", r"AssertionError\(\('a broken piece', \(.*\), \(70, 0, 0, 0\)\)\)"),
        "plain_health": ("jewellery", r"AssertionError\(\('the health in a fight', \('Golem Band', .*\), 100, 111, 100\)\)"),
        "plain_opponent": ("jewellery", r"AssertionError\(\('the blows', \(.*'Wolf Fang Necklace'\), 30, \[\d.*\]\)\)"),
        "plain_rock": ("jewellery", r"AssertionError\(\('Luck', \('Pixie Dust Ring', .*\), 0, 4, 'uncommon'\)\)"),
        "plain_forge": ("jewellery", r"AssertionError\(\('Luck', \('Pixie Dust Ring', .*\), 4, 0, 'uncommon'\)\)"),
        "plain_workshop": ("jewellery", r"AssertionError\(\('Luck', \('Pixie Dust Ring', .*\), 4, 4, 'common'\)\)"),
        "gear_crit": ("blows", r"AssertionError\(\('a fight', \d+, \d+, \d+\)\)"),
        "plain_training": ("blows", r"AssertionError\(\('training', \d+, 0, \d+\)\)"),
        "plain_room": ("blows", r"AssertionError\(\('a room', \d+, 0, \d+\)\)"),
        "one_sided": ("blows", r"AssertionError\(\('a friend', \d+, \d+, \d+\)\)"),
        "plain_duel": ("blows", r"AssertionError\(\('Discord', \d+, 0, \d+\)\)"),
        "sure_room": ("glancing", r"AssertionError\(\('the numbers of its start', \[.*\], \[\], \d+\)\)"),
        "dry_signup": ("raids", r"AssertionError\(\('sign-up', \[\[340, \d+, \d+\]\]\)\)"),
        "old_helpers": ("raids", r"AssertionError\(\('the helpers', \[\[200, 130, 80\]\]\)\)"),
        "plain_raid": ("raids", r"AssertionError\(\('the first room', 0\.05, \d+, 0, \d+\)\)"),
        "sure_raid": ("raids", r"AssertionError\(\('the spray', 0\.5, \d+, \{\(False, \d+\)\}\)\)"),
        "plain_boss": ("bosses", r"AssertionError\(\('second hits', .*\)\)"),
        "calm_boss": ("bosses", r"AssertionError\(\('its strength', .*\)\)"),
        "sure_boss": ("bosses", r"AssertionError\('no blow missed'\)"),
    },
    # What a trip keeps in memory, as if no fight before had changed it.
    "trips.py": {
        "old_places": ("fights", r"AssertionError\('other rows in .*\bitems\b.*'\)"),
        "second_stack": ("fights", r"AssertionError\('other rows in .*\bitems\b.*'\)"),
        "first_drop": ("fights", r"AssertionError\('other rows in .*\bitems\b.*'\)"),
        "last_drop": ("fights", r"AssertionError\('other rows in .*\bitems\b.*'\)"),
        "last_wear": ("fights", r"AssertionError\('other rows in .*\bitems\b.*'\)"),
        "last_xp": ("fights", r"AssertionError\('other rows in .*\bplayer_skills\b.*'\)"),
        "endless_scroll": ("fights", r"AssertionError\('other rows in .*\bplayer_skills\b.*'\)"),
        "one_charge": ("fights", r"AssertionError\('other rows in .*\bplayer_buffs\b.*'\)"),
        "last_kill": ("fights", r"AssertionError\('other rows in .*\bplayer_bestiary\b.*'\)"),
        "last_step": ("fights", r"AssertionError\('other rows in .*\bplayer_quests\b.*'\)"),
        "done_quest": ("fights", r"AssertionError\('other answers in .*\bquestProgress\b.*'\)"),
    },
    "announced.py": {
        "blind_parts": ("update", r"AssertionError\(\(500, \{.*'INTERNAL_ERROR'.*\}\)\)"),
        "silent_loss": ("update", r"AssertionError\(\('lost in silence', 500, .*\)\)"),
        "late_rules": ("update", r"AssertionError\(\('a room changed its rules', .*\)\)"),
        "one_part_right": ("rights", r"AssertionError\(\(500, \{.*'INTERNAL_ERROR'.*\}\)\)"),
        "lost_reactions": ("saved", r"AssertionError\(\('reactions after a new name', \[\]\)\)"),
        "high_threshold": ("rooms", r"AssertionError\(\('no reaction at its threshold', .*\)\)"),
        "deaf_hand": ("rooms", r"AssertionError\(\('the strongest, the chosen one, the weakest', \['0', '0', '1'\]\)\)"),
        "old_hunt": ("single", r"AssertionError\('an enemy that announces nothing'\)"),
    },
    "by_hand.py": {
        "free_hand": ("decisions", r"AssertionError\(\('the move of the template', False\)\)"),
        "free_target": ("decisions", r"AssertionError\(\('a target', False\)\)"),
        "free_switch": ("decisions", r"AssertionError\(\('another template', False\)\)"),
        "early_switch": ("decisions", r"AssertionError\(\('another template in time', True\)\)"),
        "tired_promise": ("promises", r"AssertionError\(\('the next move', \{'actionId': 'heavy_attack', .*\}, \{'actionId': 'defend', .*\}\)\)"),
        "deaf_promise": ("promises", r"AssertionError\(\('the next move', \{.*'intendedActionId': 'heavy_attack'\}, \{'actionId': 'counter', .*\}\)\)"),
        "bare_hand": ("bottles", r"AssertionError\('no potion for the hand'\)"),
        "full_bag": ("bottles", r"AssertionError\(\('potions left', \{'hp': 3\}\)\)"),
        "fresh_start": ("remainder", r"AssertionError\('the fight began again'\)"),
        "short_story": ("remainder", r"AssertionError\(\('all rounds', \[3\b.*\]\)\)"),
        "risen": ("fallen", r"AssertionError\(\('the monsters after a defeat', \[\['alive'\], \['alive'\]\]\)\)"),
        "late_hand": ("refused", r"AssertionError\(\('picked', 'normal_attack', 200, .*\)\)"),
        "any_move": ("refused", r"AssertionError\(\('picked', 'power_strike', 200, .*\)\)"),
        "blind_auto": ("elsewhere", r"AssertionError\(\('a room that has ended elsewhere', 409\)\)"),
    },
    "beside.py": {
        "unchecked_seat": ("unanswered", r"AssertionError\(\('unchecked seat', 200, 800\)\)"),
        "wait_expiry": ("expiry", r"AssertionError\('kill waits behind expiry'\)"),
        "old_room": ("old_room", r"AssertionError\(\('old room', 200, 950\)\)"),
        "displaced": ("displaced", r"AssertionError\(\('displaced', 'round', 200\)\)"),
        "blind_delete": ("replacement", r"AssertionError\('deleted a replacement fight'\)"),
        "whole_fight": ("long_fight", r"AssertionError\('long fight left in Redis'\)"),
        "unlock_other": ("stray_site", r"AssertionError\(\('lost fight', 'round'\)\)"),
        "abandon_other": ("stray_site", r"AssertionError\(\('lost fight', 'abandon'\)\)"),
        "switch_site": ("stray_site", r"AssertionError\(\('changed sites', 'start-room'\)\)"),
        "open_deadline": ("next_room", r"AssertionError\('forced from the temporary number'\)"),
        "no_resume": ("resting", r"AssertionError\(\('no first fight in the new room', \[\['0', '[1-9]\d*'\]\]\)\)"),
        "stale_membership": ("membership", r"AssertionError\(\('stale after write', 'guild/[0-9a-f-]+/join', \{'guild:member:[0-9a-f-]+': 'old', 'player:zone:[0-9a-f-]+': 'old'\}\)\)"),
        "any_round": ("boss", r"AssertionError\(\(200, \{.*'roundNumber': 1,.*\}\)\)"),
        "two_fights": ("rooms", r"AssertionError\(\(200, \{.*\}\)\)"),
        "old_values": ("caches", r"AssertionError\('old values stayed'\)"),
        "old_bonus": ("level", r"AssertionError\(\(\[2, 0.*\], \{.*'guild:modifiers:.*\}\)\)"),
        "early_room": ("next_room", r"AssertionError\(\('auto-resolve', 200, \{.*\}, \[\['1'\]\]\)\)"),
        "old_clothes": ("attempts", r"AssertionError\(\('old clothes', (\d+), \1\)\)"),
        "kept_clothes": ("attempts", r"AssertionError\(\('an original keeps old clothes', \[.*\]\)\)"),
        "stray_round": ("rooms", r"AssertionError\(\('stray round', 400, \{.*'NO_COMBAT_SESSION'.*\}\)\)"),
        "earlier_clothes": ("attempts", r"AssertionError\(\('old clothes from an earlier attempt', \[.*\]\)\)"),
        "blind_round": ("unknown", r"AssertionError\(\('round without Redis', 400, \{.*'NO_COMBAT_SESSION'.*\}\)\)"),
        "seen_number": ("next_room", r"AssertionError\('reused an old round number'\)"),
    },
    "link.py": {
        "surplus_auth": ("greeting", r"AssertionError\('a surplus OK granted a lock'\)"),
        "late_join": ("joining", r"AssertionError\('still listening during stop'\)"),
        "solo_setting": ("alone", r"IndexError\('list index out of range'\)"),
        "closed_board": ("last_chat", r"AssertionError\('last chat lost during shutdown'\)"),
        "early_logout": ("logout", r"AssertionError\('early logout reply'\)"),
        "lost_logout": ("stalled_logout", r"AssertionError\('lost logout during Redis rest'\)"),
        "replay_logout": ("stalled_logout", r"AssertionError\('repeated logout after lost reply'\)"),
        "rejoin": ("rejoining", r"AssertionError\('subscribed after stop'\)"),
        "held_messages": ("unsaved", r"AssertionError\('a message waits for refused keys', \[.*\]\)"),
        "resting_farewell": ("farewell", r"AssertionError\(\('no last try during the rest', \d+, \[.*\]\)\)"),
        "last_before_stop": ("farewell", r"AssertionError\(\('no try after the stop', \d+, \[.*\]\)\)"),
        "short_question": ("late", r"AssertionError\('a short question sent everybody to rest: away'\)"),
        "stray_ear": ("hearing", r"AssertionError\('a connection that was given up still listens'\)"),
        "refused_ping": ("alive", r"AssertionError\(\('the listener gave up a living connection', \['joined', 'chat first', 'joined'\], \[.*\]\)\)"),
    },
}


def switch(name):
    return f'std::env::var("TRIAL_FAULT").ok().as_deref() == Some("{name}")'


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"fault site changed: {old}")
    return text.replace(old, new)


def either(text, fault, old, new):
    """The new expression while the fault is on, and otherwise the old one."""
    return replace(text, old, f'(if {switch(fault)} {{ {new} }} else {{ {old} }})')


def ahead(text, fault, line, old, new):
    """Like `either`, with the expression in a line of its own before the one that uses it."""
    return replace(text, line, f'let value = if {switch(fault)} {{ {new} }} else {{ {old} }};\n    {replace(line, old, "value")}')


def literal(text, start):
    """The string of the source that begins like this, with its quotation marks."""
    return f'"{start}' + text.split(f'"{start}', 1)[1].split('"', 1)[0] + '"'


def raw(text, start):
    """The same for a string with quotation marks of its own."""
    return f'r#"{start}' + text.split(f'r#"{start}', 1)[1].split('"#', 1)[0] + '"#'


# The numbers of the shared table, and in their place the ones of the original.
READ, ORIGINAL = "onlinenumbers::read(tx)?", "onlinenumbers::Numbers::default()"

# Default expression changes in the disposable copy. Some faults need coordinated changes below.
REPAIRS = {
    "parts/entry/src/links.rt": ("second_reward", "!a.premium_trial_claimed", "true"),
    "link/src/socket.rt": ("surplus_auth", 'word == b"OK" && socket.quiet()', 'word == b"OK"'),
    "turns/src/lib.rt": ("rewind", "now.max(last)", "now"),
    "parts/awards/src/quests.rt": ("fourth_daily", "gone.rows_affected() != Some(1)", "false"),
    "parts/awards/src/shop.rt": ("fourth_contract", "gone.rows_affected() != Some(1)", "false"),
    "parts/office/src/season.rt": ("two_seasons", "tx.strict()?", "()"),
    "shared/events/src/manage.rt": ("solo_expiry", '!tx.shared() && onlineworks::Failure::of(&error, "").state == "25001"', "false"),
    "app/src/settings.rt": ("release", "VERSION.to_string()", '"old".to_string()'),
    "parts/hall/src/core.rt": ("disband", "onlineworks::log::enabled(onlineworks::log::INFO)", "false"),
    "parts/world/src/explore.rt": ("lost_cache", "mask & 8 != 0", "mask & 8 != 0 && turn % 2 == 0"),
    "parts/people/src/duel.rt": ("unarmed", "styles::scaling(3, left.melee, left.form.ranged, left.form.magic, false)", "0"),
    "parts/battle/src/rounds.rt": ("tick", "source(t.skill)", "None"),
    "shared/foes/src/lib.rt": ("reward", "row.xp_reward.max(0)", "row.xp_reward.max(10)"),
    "parts/hero/src/skill.rt": ("balance", "points.available < i64::from(node.cost)", "false"),
    "parts/awards/src/kept.rt": ("expired", "shelf().last(board).filter(|kept| kept.serves(week)).map(|kept| kept.page.clone())", "None"),
    "parts/rounds/src/boss_json.rt": ("warning", "onlineworks::log::enabled(onlineworks::log::WARN)", "true"),
    "parts/rounds/src/raid.rt": ("deadline", "play == Play::Due && (room.is_none() || theme.is_none())", "false"),
    "parts/rounds/src/expedition.rt": ("status", '"failed"', 'e.status.as_str()'),
    "parts/awards/src/weekly.rt": ("second_crowns", "Ok(!rows.is_empty())", "Ok(true)"),
    "parts/entry/src/waits.rt": ("own_count", "failures >= 5", "false"),
    "parts/rounds/src/turn.rt": ("any_round", "lock.is_some()", "true"),
    "parts/battle/src/rooms.rt": ("two_fights", "self.elsewhere.get() == Ok(true)", "false"),
    "shared/settle/src/lib.rt": ("old_bonus", "book.risen && tx.shared()", "false"),
    "parts/rounds/src/rest.rt": ("early_room", "self.fallen.take()", "None"),
    "parts/office/src/casino.rt": ("double_credit", "amount.to_string()", "(2 * amount).to_string()"),
    "parts/office/src/speed.rt": ("refused_times", "(400..500).contains(&status)", "false"),
    "parts/battle/src/start.rt": ("fixed_fight", READ, ORIGINAL),
    "parts/world/src/estimate.rt": ("fixed_estimate", READ, ORIGINAL),
    "parts/world/src/mine.rt": ("fixed_gathering", READ, ORIGINAL),
    "parts/rounds/src/boss.rt": ("fixed_boss", READ, ORIGINAL),
    "parts/battle/src/dungeon.rt": ("any_bonus", "offer.into_iter().find(|b| b.id == id)", "numbers::bonus(id)"),
    "parts/battle/src/dungeon/fight.rt": ("quiet_hand", "action.is_some() || target.is_some()", "false"),
    "parts/battle/src/dungeon/floors.rt": ("fixed_floor", "shared.cost(onlinenumbers::Cost::Fight)", "Numbers::default().cost(onlinenumbers::Cost::Fight)"),
    "parts/battle/src/dungeon/loot.rt": ("lost_rest", "overflow.is_empty()", "true"),
    "parts/battle/src/dungeon/run.rt": ("second_answer", "act.order.as_ref().is_some_and(|order| order.overlaps())", "false"),
}

# Each of these forgets one point, one number or one step of the rules for attributes, for the bonuses of gear and for the dungeon.
BARE = "&onlinenumbers::Numbers::default()"
RULES = {
    "parts/hero/src/profile.rt": [("open_attributes", "!rules.offers(name)", "false")],
    "shared/growth/src/lib.rt": [("hidden_points", "points > 0 || rules.offers(name)", "rules.offers(name)")],
    "shared/ground/src/rewards.rt": [
        ("foreign_loot", "carrier == mob", "true"), ("any_monster", "mobs.contains(mob)", "true"),
        ("first_monster", "beaten.one(&mut tx.rng)", "beaten.mobs.first()"), ("bare_monster", 'own.iter().any(|d| d.kind == "resource")', "true"),
        ("any_guarantee", "signature && own.iter().any(|d| d.preferred())", "false")],
    "shared/pools/src/lib.rt": [
        ("fixed_health", "rules.maximum(level, vitality, gear)", "100 + 5 * vitality + gear"), ("old_rest", "rules.healing(maximum)", "None"),
        ("fixed_wells", "numbers.rules().edge(stats.evasion, &extra)", "onlinegrowth::Rules::default().edge(stats.evasion, &extra)"),
        ("plain_health", "onlinegear::stats(tx, &p.id, numbers)?", f"onlinegear::stats(tx, &p.id, {BARE})?")],
    "shared/fighters/src/load.rt": [("gear_crit", "rules.critical(e.crit_chance, p.attributes.luck, e.luck)", "rules.critical(e.crit_chance, 0, e.luck)")],
    "shared/bag/src/bonus.rt": [("level_one", "t.required_level", "1"), ("twice_rolled", "left.is_empty()", "true")],
    "parts/world/src/explore.rt": [("blind_finds", "prepared.progression.extra.perception", "0")],
    "parts/world/src/estimate.rt": [("blind_estimate", "p.extra.perception", "0")],
    "parts/world/src/mine.rt": [
        ("gear_gems", "onlinegrowth::progression(tx, player)?.ok_or(Fault::BadRow)?.attributes.luck", "0"),
        ("plain_rock", "onlinegear::stats(tx, player, numbers)?", f"onlinegear::stats(tx, player, {BARE})?")],
    "parts/goods/src/make.rt": [
        ("gear_luck", "growth::progression(tx, p)?.ok_or(Fault::BadRow)?.attributes.luck", "0"),
        ("plain_workshop", "gear::stats(tx, p, &numbers)?", f"gear::stats(tx, p, {BARE})?")],
    "parts/goods/src/temper.rt": [("plain_forge", "gear::stats(tx, p, &numbers)?", f"gear::stats(tx, p, {BARE})?")],
    "parts/battle/src/training.rt": [("plain_training", READ, ORIGINAL)],
    "parts/battle/src/session.rt": [
        ("plain_room", "gifted(&base)?", "(onlinestats::plain(), MaybeNan::new(1.0))"), ("sure_room", "prep.rules.glancing", "1.0")],
    "parts/battle/src/dungeon/fight.rt": [("bare_hero", "session::gifts(&prep)", "Json::Null")],
    "parts/battle/src/dungeon/floors.rt": [("lost_leader", '(own == "boss" && role == "mini_boss")', "false")],
    "parts/battle/src/dungeon/loot.rt": [("flat_loot", "run.floor", "1")],
    "parts/battle/src/dungeon/numbers.rt": [("full_repeats", "share * 0.5", "share")],
    "parts/battle/src/dungeon/run.rt": [
        ("fixed_run", "onlinepools::resources_from(tx, &p, None, shared)?", "onlinepools::resources_from(tx, &p, None, &Numbers::default())?")],
    "parts/people/src/duel.rt": [
        ("one_sided", "[a.edge(), b.edge()]", "[a.edge(), onlinestats::plain()]"),
        ("plain_opponent", "onlinegear::stats(tx, target, numbers)?", f"onlinegear::stats(tx, target, {BARE})?")],
    "parts/discord/member/src/duels.rt": [("plain_duel", READ, ORIGINAL)],
    "parts/rounds/src/expedition.rt": [("dry_signup", "numbers.rules().edge(p.attributes.evasion, &p.extra).pool", "0")],
    "parts/rounds/src/admin.rt": [("old_helpers", "numbers.rules().maximum(bot_level as u32, 20, 0)", "200")],
    "parts/rounds/src/raid_stats.rt": [
        ("plain_raid", "MaybeNan::new(f64::from(sets.double) / 100.0) + p.edge().double", "MaybeNan::new(f64::from(sets.double) / 100.0)")],
    "parts/rounds/src/raid.rt": [("sure_raid", "numbers.rules().glancing", "1.0")],
    "parts/rounds/src/boss_resolve.rt": [
        ("plain_boss", "fighter.gifted(rules.edge(pools.evasion, &profile.extra))", "fighter"), ("calm_boss", "rules.bossed(foe.low)", "foe.low"),
        ("sure_boss", "rules.boss_misses", "false")],
}


def change(path, text):
    if path in REPAIRS:
        fault, old, new = REPAIRS[path]
        text = either(text, fault, old, new)
    for fault, old, new in RULES.get(path, ()):
        text = either(text, fault, old, new)
    if path == "app/src/settings.rt":
        return either(text, "solo_setting", '(sharing || *key != "REDIS_URL") && close(&upper, key)', "close(&upper, key)")
    if path == "shared/numbers/src/table.rt":
        text = either(text, "small_sets", "usize::from(pieces > 2)", "0")
        return either(text, "wide_numbers", "bar(value)", "Some(bar(value).unwrap_or(u32::MAX))")
    if path == "shared/fighters/src/lib.rt":
        start = "    let hand = main_hand(tx, player)?;\n    let attack_skill"
        return replace(text, start, f'    let equipment = if {switch("second_look")} {{ onlinegear::stats(tx, player, numbers)? }} else {{ equipment }};\n{start}')
    if path == "shared/settle/src/lib.rt":
        text = either(text, "gone_fighter", "dues.guild.is_some() && dues.guild.as_ref() != guild", "false")
        return either(text, "other_guild", "!books.iter().map(|(book, _)| &book.id).eq(ids.iter())", "false")
    if path == "shared/fighters/src/hunt.rt":
        text = either(text, "old_places", "self.free = Some(free)", "self.free = Some(room)")
        text = either(text, "second_stack", "stacks.insert(item.template_id.clone(), id.clone())", "None")
        return either(text, "last_kill", "before.saturating_add(1)", "1")
    if path == "shared/bag/src/lib.rt":
        text = either(text, "first_drop", "item.quantity.checked_add(more)", "Some(item.quantity)")
        return either(text, "last_drop", "sum.checked_add(more)", "Some(more)")
    if path == "shared/gear/src/lib.rt":
        query = literal(text, "SELECT t.base_stats::text, i.bonus_stats::text, t.name")
        text = either(text, "broken_jewels", query, replace(query, ",1)>0", ",1)>=0"))
        text = either(text, "one_set", "sets::set(&name)", "sets::set(&name).map(|_| 0)")
        return either(text, "last_wear", "self.current.unwrap_or(f64::from(max_dur))", "self.saved.0.unwrap_or(f64::from(max_dur))")
    if path == "shared/ground/src/rewards.rt":
        query = literal(text, "SELECT d.item_template_id,d.mob_template_id")
        return replace(text, query, f'(if {switch("foreign_zone")} {{ {replace(query, "m.zone_id=$2::text", "true")} }} '
                                    f'else if {switch("foreign_family")} {{ {replace(query, "f.mob_family_id=$1::text", "$1::text IS NOT NULL")} }} '
                                    f'else {{ {query} }})')
    if path == "shared/growth/src/lib.rt":
        known = "let (saved, before) = (known.saved, known.now);"
        text = replace(text, known, f'{known}\n        let before = if {switch("last_xp")} {{ saved.clone() }} else {{ before }};')
        text = either(text, "endless_scroll", "b.uses > 1", "true")
        return either(text, "one_charge", "old.uses.saturating_sub(new.uses)", "old.uses.saturating_sub(new.uses).min(1)")
    if path == "shared/progress/src/lib.rt":
        text = either(text, "last_step", "quest.current.checked_add(delta)", "quest.saved.checked_add(delta)")
        return replace(text, "quest.completed ||", f'(quest.completed && !({switch("done_quest")})) ||')
    if path == "shared/numbers/src/gear.rt":
        return either(text, "other_share", "if weapon { self.weapon } else { self.armor }", "if weapon { self.armor } else { self.weapon }")
    if path == "parts/goods/src/inventory.rt":
        return either(text, "free_gear", "spent < points", "false")
    if path == "parts/awards/src/shop.rt":
        asks = "numbers.asks(&read_joined(row, 1)?.1).is_some()"
        return replace(text, asks, f'({switch("bare_reset")} || !({switch("kept_gear")}) && {asks})')
    if path == "app/src/check.rt":
        text = either(text, "unknown_gear", "onlinerounds::sold(name, &slot)", "false")
        text = either(text, "unknown_jewels", "newer(name).is_some_and(|(place, _)| slot.as_deref() == Some(place))", "false")
        return either(text, "silent_check", "onlinenumbers::numbers(&base.ask(onlinenumbers::ROWS, &[])?)?.1", "Vec::new()")
    if path == "parts/world/src/travel.rt":
        text = replace(text, '|zone| zone.zone_type == "wild"', f'|zone| {switch("town_scene")} || zone.zone_type == "wild"')
        return either(text, "fixed_road", READ, ORIGINAL)
    if path == "parts/world/src/scenes.rt":
        rights = literal(text, "SELECT 1 FROM unnest(")
        some = replace(rights, "count(*)=4", "count(*)>0")
        text = replace(text, rights, f'(if {switch("blind_tables")} {{ "SELECT 1" }} else if {switch("one_right")} {{ {some} }} else {{ {rights} }})')
        text = replace(text, "self.waiting(tx, None)? { return", f'self.waiting(tx, None)?.filter(|_| !({switch("second_scene")})) {{ return')
        text = either(text, "tutorial_scene", "(0..12)", "(99..100)")
        text = either(text, "flat_chance", "chance(each, turns)", "chance(each, 1)")
        text = either(text, "unpaid_gold", "choice.gold > 0", "false")
        paid = "let paid = match onlinetax::spend("
        taken = 'tx.ask("UPDATE players SET gold=gold-$2::integer WHERE id=$1::text", &[&player, &choice.gold])?;'
        text = replace(text, paid, f'if {switch("early_gold")} {{ {taken} }}\n        {paid}')
        text = either(text, "even_odds", "f64::from(outcome.chance)", "1.0")
        text = replace(text, ".max(1.0).round()", f'.max(if {switch("deadly_scene")} {{ 0.0 }} else {{ 1.0 }}).round()')
        text = either(text, "endless_story", "last.at < chosen", "true")
        return either(text, "silent_scene", "onlineworks::log::enabled(onlineworks::log::WARN)", "false")
    if path == "shared/events/src/personal.rt":
        query = literal(text, "SELECT e.zone_id")
        alive = "e.expires_at>TIMESTAMP 'epoch'+$3::bigint*INTERVAL '1 ms'"
        text = replace(text, query, f'(if {switch("shared_effect")} {{ {replace(query, "e.player_id=$1::text", "$1::text IS NOT NULL")} }} '
                                    f'else if {switch("endless_effect")} {{ {replace(query, alive, "$3::bigint>0")} }} else {{ {query} }})')
        return replace(text, "if has { events", f'if has || {switch("blind_effects")} {{ events')
    if path == "parts/rounds/src/admin.rt":
        return either(text, "first_bots", READ, ORIGINAL)
    if path == "parts/world/src/explore.rt":
        text = either(text, "fixed_finds", READ, ORIGINAL)
        return either(text, "plain_choice", "target.is_some()", "false")
    if path == "parts/world/src/mine.rt":
        return replace(text, "onlinenumbers::gather(cost,", f'onlinenumbers::gather(if {switch("base_price")} {{ 30 }} else {{ cost }},')
    if path == "parts/battle/src/clear.rt":
        now = f"{READ}.cost(onlinenumbers::Cost::Fight)"
        text = either(text, "late_price", 'uint(base, "turnCost")?', now)
        defeated = "mobs.iter().filter(|m| m.status == Status::Defeated).map("
        text = replace(text, defeated, replace(defeated, "m.status", f'{switch("gone_monsters")} || m.status'))
        text = either(text, "risen", "f.by_hand && !won", "!won")
        return replace(text, "else { 50 }", f'else if {switch("older_price")} {{ {now} }} else {{ 50 }}')
    if path == "parts/rounds/src/boss.rt":
        return either(text, "old_note", "cost as i32", "200")
    if path == "parts/rounds/src/expedition.rt":
        for fault, place in (("bare_signup", "let most = "), ("full_return", "m.max_hp = ")):
            most = "raid_stats::worn(tx, &self.player, &numbers, hp.max)?.1 as i32"
            text = replace(text, place + most, f'{place}if {switch(fault)} {{ hp.max as i32 }} else {{ {most} }}')
        text = either(text, "fixed_raid", "numbers.cost(onlinenumbers::Cost::Raid)", f"{ORIGINAL}.cost(onlinenumbers::Cost::Raid)")
        return either(text, "first_level", "numbers.least_level(e.tier as u32)", f"{ORIGINAL}.least_level(e.tier as u32)")
    if path == "parts/people/src/friends.rt":
        # Before the repair a spar looked for the player's own ID among the accounts of the friendship.
        ask = "let rows = tx.ask(SELECT_FRIEND,"
        text = replace(text, ask, f'let actor_acc = if {switch("player_friend")} {{ actor_id.to_string() }} else {{ actor_acc }};\n    {ask}')
        query = text.split("const SELECT_PLAYER_EQUIPMENT: &str = ", 1)[1].split(";", 1)[0]
        whole = replace(query, "i.id = pe.item_id", "i.id = pe.item_id AND i.current_durability > 0")
        return replace(text, "tx.ask(SELECT_PLAYER_EQUIPMENT,", f'tx.ask(if {switch("bare_gear")} {{ {whole} }} else {{ SELECT_PLAYER_EQUIPMENT }},')
    if path == "parts/people/src/duel.rt":
        text = either(text, "unplanned_friend", "!tx.players.contains(&friend.id)", "false")
        for fault, deed in (("fixed_spar", "Spar"), ("fixed_scout", "Scout")):
            text = either(text, fault, f"numbers.cost(Cost::{deed})", f"{ORIGINAL}.cost(Cost::{deed})")
        text = either(text, "fixed_challenge", "price(&numbers, revenge)", f"price(&{ORIGINAL}, revenge)")
        text = replace(text, "if revenge { Cost::Revenge }", f'if revenge && !({switch("same_price")}) {{ Cost::Revenge }}')
        text = either(text, "match_price", "price as i32", "500")
        text = either(text, "fixed_factor", "points(numbers, fight.outcome, x, y)", f"points(&{ORIGINAL}, fight.outcome, x, y)")
        beaten = "!other.bot && !pvp::credited(fight.outcome)"
        text = replace(text, "let [dealt, received] = fight.damage;",
                       f'if {switch("unpaid_win")} && {beaten} {{ return Ok(done); }}\n    let [dealt, received] = fight.damage;')
        for quest in ('onlineprogress::track(tx, id, "pvp_wins", 1, &onlineprogress::Metadata::default())?;',
                      'onlineprogress::track(tx, id, "pvp_damage", amount, &onlineprogress::Metadata::default())?;'):
            text = replace(text, quest, f'if !({switch("idle_quests")} && {beaten}) {{ {quest} }}')
        notice = "onlinenews::notify_player(tx, target, onlinenews::Notice::Attack(bout.name))?;"
        return replace(text, notice, f'if !({switch("unheard_loser")} && {beaten}) {{ {notice} }}')
    if path == "parts/world/src/cache.rt":
        text = replace(text, "&t, picks,", f'&t, if {switch("plain_gear")} {{ 0 }} else if {switch("epic_rolls")} {{ 3 }} else {{ picks }},')
        text = replace(text, "tx.ask(&sql,", f'tx.ask(&(if {switch("last_recipe")} {{ sql.replace("r.ctid", "r.ctid DESC") }} '
                                             f'else if {switch("first_recipe")} {{ sql.replace("f.ctid,", "") }} else {{ sql }}),')
        text = either(text, "bare_waiting", "self.overflow.push(item)", "self.overflow.push(Pending { bonus_stats: None, ..item })")
        named = "self.granted.new_item_ids.push(self.haul.keep(self.player, &item)?)"
        return either(text, "untold_spare", named, f"if family.is_some() {{ {named} }} else {{ self.haul.keep(self.player, &item)?; }}")
    if path == "parts/rounds/src/shop.rt":
        query = literal(text, "SELECT DISTINCT ON")
        text = replace(text, query, f'(if {switch("foreign_row")} {{ {replace(query, "season_id=$2::text", "$2::text IS NULL OR true")} }} '
                                    f'else if {switch("permanent_first")} {{ {replace(query, "BY name,season_id", "BY name,season_id NULLS FIRST")} }} '
                                    f'else if {switch("other_twin")} {{ {replace(query, "season_id,id", "season_id,id DESC")} }} '
                                    f'else {{ {query} }})')
        text = either(text, "plain_texts", READ, ORIGINAL)
        found = "found.remove(piece.name)"
        text = replace(text, found, f'{found}.or_else(|| ({switch("unlisted")}).then(|| Template {{ id: String::new(), wear: 0, stats: object! {{}} }}))')
        return replace(text, "is_soulbound: true, ..Default::default()", "is_soulbound: true, "
                       f'bonus_stats: ({switch("twice_counted")}).then(|| onlineparts::encode(&template.stats)), ..Default::default()')
    if path == "parts/rounds/src/layout.rt":
        season = """(season_id IS NULL OR season_id=(SELECT season_id FROM guilds WHERE id=$1::text
            UNION ALL SELECT season_id FROM players WHERE id=$1::text))"""
        query = literal(text, " WHERE is_expedition_mob")
        text = replace(text, query, f'(if {switch("any_season")} {{ {replace(query, season, "$1::text IS NOT NULL")} }} '
                                    f'else if {switch("no_season")} {{ {replace(query, season, "season_id IS NULL AND $1::text IS NOT NULL")} }} '
                                    f'else {{ {query} }})')
        return text
    if path == "parts/rounds/src/solo.rt":
        text = either(text, "no_companions", "tx.ask(THERE, &[])?.is_empty()", "false")
        text = either(text, "free_companions", "hired.iter().map(|c| c.price).sum()", "0")
        text = either(text, "open_raid", "opens_at(&past, theme, tx.now).is_some()", "false")
        text = either(text, "blind_order", "orders.seen != seen.map(f64::from)", "false")
        text = either(text, "full_pay", "(normal + bonus + completion + SHARE / 2) / SHARE", "normal + bonus + completion")
        text = either(text, "any_raid", "orders.raid != raid.id", "false")
        text = either(text, "ghost_guard", "party.fighters.iter().all(|m| m.hp == 0)", "!raid.party.iter().any(stands)")
        return either(text, "blind_save", "saved.rows_affected() != Some(1)", "false")
    if path == "parts/rounds/src/raid_party.rt":
        worn = "crate::raid_stats::fighter(tx, &m.player_id, e, first, numbers)?"
        text = either(text, "program_sets", worn, worn.replace("numbers", f"&{ORIGINAL}"))
        # The number stays in the statement, which has a place for it.
        text = replace(text, "&(m.threat as f64 / 2.0),&most]", f'&(m.threat as f64 / 2.0),&if {switch("old_health")} {{ None }} else {{ Some(most) }}]')
        text = replace(text, "max_hp=$11::integer", "max_hp=COALESCE($11::integer,max_hp)")
        text = either(text, "program_foes", "own(mob, theme, id)?", "raid::enemy(theme, id).ok_or(Fault::BadRow)?")
        return either(text, "program_guards", "own(mob, theme, code)?", "raid::enemy(theme, code).ok_or(Fault::BadRow)?")
    if path == "turns/src/lib.rt":
        return either(text, "frozen_bank", "now.saturating_add(1_000)", "u64::MAX")
    if path == "parts/rounds/src/turn.rt":
        seat = "onlinelink::exists(store, &key(id)).unwrap_or(true)"
        return either(text, "unchecked_seat", seat, seat.replace("true", "false"))
    if path == "parts/rounds/src/boss_resolve.rt":
        text = either(text, "fixed_stay", READ, ORIGINAL)
        kill = 'tx.shared() && tx.ask("SELECT id FROM world_events'
        return replace(text, kill, f'!({switch("wait_expiry")}) && {kill}')
    if path == "parts/rounds/src/raid.rt":
        return replace(text, "if tx.shared() {", f'if {switch("solo_bindings")} || tx.shared() {{')
    if path == "parts/awards/src/weekly.rt":
        text = either(text, "one_realm", "given(&mut desk, self.start, &known)",
                      'given(&mut desk, self.start, &Known { realms: vec!["permanent".to_string()], ..known })')
        return replace(text, "if given {", f'if given || {switch("no_marks")} {{')
    if path == "parts/battle/src/lib.rt":
        return either(text, "whole_fight", "onlinelink::sample(store, &key)",
                      'store.ask(&[b"GET", key.as_bytes()], onlinelink::PATIENCE)')
    if path == "parts/battle/src/rounds.rt":
        text = either(text, "deaf_hand", 'target.is_some() && session::number(m, "slot").ok() == target', "false")
        text = either(text, "tired_promise", "siteplay::made(f, intended)", "intended")
        text = either(text, "full_bag", "held.saturating_sub(*drunk)", "*held")
        # The dungeon plays its rounds with the same code, so its trial has to notice these mistakes too.
        for fault in "deaf_promise", "blind_view":
            text = either(text, fault, "template.wits().unwrap_or_else(onlineplans::simple)", "onlineplans::simple()")
        return either(text, "own_target", 'text(target, "mobId")?', 'text(m, "mobId")?')
    if path == "parts/battle/src/session.rt":
        for fault in "free_switch", "unseen_plan":
            text = either(text, fault, "course.template != content", "false")
        for fault in "early_switch", "early_plan":
            text = either(text, fault, "self.fight.rounds > 0", "true")
        return text
    if path == "parts/battle/src/load.rt":
        return replace(text, "&plan, wits.as_ref(),", f'&plan, wits.as_ref().filter(|_| !({switch("old_hunt")})),')
    if path == "parts/battle/src/templates.rt":
        text = either(text, "silent_loss", "more && !has_parts", "false")
        return either(text, "lost_reactions", "reactions.is_some() && has_parts", "has_parts")
    if path == "shared/fighters/src/template.rt":
        text = either(text, "blind_parts", "found.is_empty()", "false")
        rights = literal(text, "SELECT 1 FROM unnest(")
        text = replace(text, rights, f'(if {switch("one_part_right")} {{ {replace(rights, "'SELECT','INSERT','DELETE'", "'INSERT'")} }} else {{ {rights} }})')
        return either(text, "high_threshold", "*n as u32", "(*n as u32).saturating_add(1)")
    if path == "parts/battle/src/sites.rt":
        text = either(text, "fixed_list", READ, ORIGINAL)
        text = either(text, "stored_order", "onlineground::living(&state.mobs, row.current_room)",
                      "state.mobs.iter().filter(|m| m.room == row.current_room && m.status == Status::Alive).collect::<Vec<_>>()")
        return either(text, "abandon_other", "release(tx, player, id)?", "lockout(tx, player, None)?")
    if path == "parts/battle/src/rooms.rt":
        text = either(text, "fixed_room", "numbers.cost(onlinenumbers::Cost::Fight)", f"{ORIGINAL}.cost(onlinenumbers::Cost::Fight)")
        text = either(text, "unlock_other", "sites::release(tx, player, id)?", "sites::lockout(tx, player, None)?")
        text = either(text, "switch_site", "!busy.is_empty()", "false")
        text = either(text, "old_room", "!manual && tx.shared()", "false")
        query = '"' + text.split('let dropped = tx.ask("', 1)[1].split('"', 1)[0] + '"'
        text = either(text, "displaced", query, replace(query, "p.gone OR", "false OR"))
        text = either(text, "blind_delete", "onlinelink::delete_if(store, &key, &value)",
                      '{ let _ = store.ask(&[b"DEL", key.as_bytes()], onlinelink::PATIENCE); }')
        text = either(text, "blind_round", "self.elsewhere.get().is_err()", "false")
        text = either(text, "free_hand", "action.is_some()", "false")
        text = either(text, "free_target", "target.is_some()", "false")
        text = either(text, "late_hand", "room.course.is_none()", "false")
        text = either(text, "any_move", "fresh.actions.get(name).is_none()", "false")
        text = replace(text, "else { taken }", f'else if {switch("fresh_start")} {{ None }} else {{ taken }}')
        query = '"' + text.split('let ended = tx.ask("', 1)[1].split('"', 1)[0] + '"'
        text = either(text, "blind_auto", query, replace(query, "$4::boolean", "false AND $4::boolean"))
        text = either(text, "bare_hand", "manual && picks_moves", "false")
        text = replace(text, "rounds = room.logs.clone();", f'if !({switch("short_story")}) {{ rounds = room.logs.clone(); }}')
        text = replace(text, "let fresh = fighters::fresh(", f'if {switch("late_rules")} {{ for foe in &mut room.fight.foes {{ foe.start = Some(0); }} }}\n'
                       "        let fresh = fighters::fresh(")
        return replace(text, "self.occupied() { return Ok(refusal); }",
                       f'self.occupied().filter(|_| !({switch("stray_round")})) {{ return Ok(refusal); }}')
    if path == "parts/battle/src/dungeon.rt":
        text = either(text, "weary_hero", "hp.recovering", "false")
        text = either(text, "spared_gear", "fight::wear(tx, player, &room.fight)?", "Vec::new()")
        return either(text, "whole_flight", 'run.state == "fighting"', "false")
    if path == "parts/battle/src/dungeon/fight.rt":
        text = either(text, "foreign_fight", "Ok(None)", "Err(Fault::BadRow)")
        text = either(text, "quiet_monsters", 'siteplay::first(uint(monster, "rank")?, MaybeNan::new(tx.rng.unit()))', "0")
        own = "(vec![rotations::plain(rotations::lookup(id))], {})"
        text = either(text, "stubborn_plan", own.format("onlineplans::simple()"), own.format("wits(&fight.template)"))
        packs = "fight.pack(tx, player)?;"
        text = replace(text, packs + "\n        Ok(Some", f'if !({switch("drunk_twice")}) {{ {packs} }}\n        Ok(Some')
        text = ahead(text, "cheap_start", 'let turns = pay(act, tx, fight.cost()?)?;\n    run.state', "fight.cost()?", "1")
        text = ahead(text, "whole_defeat", "(payout, granted) = loot::pay(tx, player, &loot::kept(&run), slots)?;", "loot::kept(&run)", "run.loot.clone()")
        text = either(text, "endless_potions", "onlinebag::deduct_potions(tx, player, consumed)?", "onlinebag::deduct_potions(tx, player, &[])?")
        found = "let found = if cleared {"
        text = replace(text, found, f'let season = season.filter(|_| !({switch("plain_loot")}));\n    {found}')
        credit = 'dues.contracts.extend([("kill_count", killed), ("kill_family", killed)]);'
        return replace(text, credit, f'if !({switch("unpaid_kills")}) {{ {credit} }}')
    if path == "parts/battle/src/dungeon/floors.rt":
        query = literal(text, "INSERT INTO dungeon_floors")
        rolled = ",".join(f"{column}=EXCLUDED.{column}" for column in ("mob_family_id", "mobs", "bonus_offer"))
        text = ahead(text, "own_floors", f"tx.ask({query},", query, replace(query, "DO NOTHING", f"(week,floor) DO UPDATE SET {rolled}"))
        return replace(text, "= find(tx, week, number)? {", f'= find(tx, week, number)?.filter(|_| !({switch("own_floors")})) {{')
    if path == "parts/battle/src/dungeon/ranking.rt":
        query = raw(text, 'INSERT INTO "dungeon_records"')
        return ahead(text, "last_floor", f"tx.ask({query},", query, replace(query, 'WHERE "dungeon_records"."depth" < EXCLUDED."depth"', ""))
    if path == "parts/rounds/src/rest.rt":
        text = either(text, "no_resume", "!tx.shared()", "tx.shared()")
        # Keep the deadline live through rest and let the matching reopen succeed.
        for name, old, new in (("SHUT", "next_round_at=NULL", "next_round_at=next_round_at"),
                               ("OPEN", "next_round_at IS NULL", "next_round_at IS NOT NULL")):
            sql = text.split(f"const {name}: &str = ", 1)[1].split(";", 1)[0]
            changed = f'if {switch("open_deadline")} {{ {replace(sql, old, new)} }} else {{ {name} }}'
            text = replace(text, f"tx.ask({name},", f"tx.ask({changed},")
            if name == "OPEN":
                text = replace(text, "base.ask(OPEN,", f"base.ask({changed},")
        return either(text, "seen_number", "last.saturating_add(1)", "if last == 1 { 2 } else { 1 }")
    if path == "parts/rounds/src/raid_stats.rt":
        attempt = 'data.get("attempt") != attempt'
        text = replace(text, attempt, f'!({switch("old_clothes")}) && {attempt}')
        # The stats of the first room stay and count for all others.
        carried, state = switch("carried_sets"), literal(text, "SELECT state::text")
        text = replace(text, "if !first {", f'if ({carried}) || !({switch("new_sets")}) && !first {{')
        text = replace(text, state, f'(if {carried} {{ {replace(state, "room=$3::integer", "$3::integer>=0")} }} else {{ {state} }})')
        end = 'tx.ask("DELETE FROM rattle.expedition_fights WHERE expedition_id=$1::text", &[&e.id])?;'
        text = replace(text, end, f'if !({carried}) {{ {end} }}')
        text = either(text, "no_crit", "f64::from(sets.critical) / 100.0", "0.0")
        text = either(text, "no_mana", "mana * f64::from(sets.mana) / 100.0", "0.0")
        text = either(text, "idle_counter", "sets.taunts", "false")
        query = literal(text, "SELECT t.set_id")
        text = either(text, "broken_sets", query, replace(query, ",1)>0", ",1)>=0"))
        first = "tx.forget(abroad(e, id));"
        text = replace(text, first, f'if !({switch("earlier_clothes")}) {{ {first} }}')
        return replace(text, "abroad(e, id)).collect()", f'abroad(e, id)).filter(|_| !({switch("kept_clothes")})).collect()')
    if path == "limits/waits/src/lib.rt":
        # Before the repairs a script gave a life only to a count that it began itself.
        text = either(text, "endless_count", "tries(store, COUNT, key, seconds)",
                      """tries(store, b"local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n", key, seconds)""")
        return either(text, "endless_look", "tries(store, COUNTED, key, seconds)",
                      """tries(store, b"local n=redis.call('GET',KEYS[1]); return n", key, seconds)""")
    if path == "link/src/link.rt":
        text = either(text, "lost_logout", "!started", "false")
        text = either(text, "replay_logout", "!started", "sent.is_err()")
        text = replace(text, "if ear.over { return false; }", f'if ear.over && !({switch("rejoin")}) {{ return false; }}')
        text = replace(text, "matches!(trouble, Trouble::Refused(_)) && batch", f'!({switch("held_messages")}) && matches!(trouble, Trouble::Refused(_)) && batch')
        text = replace(text, "!last && pool.rest", f'({switch("resting_farewell")} || !last) && pool.rest')
        text = replace(text, "if last { break; }", f'if last || {switch("last_before_stop")} && queue.stopping {{ break; }}')
        return replace(text, "Trouble::Late if short =>", f'Trouble::Late if short && !({switch("short_question")}) =>')
    if path == "link/src/listen.rt":
        text = either(text, "late_join", "!self.hears(&socket)", "false")
        text = replace(text, "while !self.deaf() {", f'while {switch("rejoin")} || !self.deaf() {{')
        text = replace(text, "self.part();", f'if !({switch("stray_ear")}) {{ self.part(); }}')
        return replace(text, "Err(Trouble::Refused(_)) => asked = false,", f'Err(Trouble::Refused(_)) if asked || !({switch("refused_ping")}) => asked = false,')
    if path == "parts/entry/src/starter.rt":
        link = "tx.aside(|tx| self.confirmation(tx, a, &a.email, name))?;"
        return replace(text, link, "if " + switch("link") + " { self.confirmation(tx, a, &a.email, name)?; } else { " + link + " }")
    if path == "parts/office/src/wheel.rt":
        text = either(text, "late_bet", "self.age(now) >= LAST_SAVE_MS", "self.age(now) >= 55_000")
        text = either(text, "slow_page", "last.unwrap_or_default()", '&b"spinning"[..]')
        first = "onlinewaits::claim(store, CURRENT, text.as_bytes(), 70).map_err(away)?"
        text = replace(text, first, f'({first} || {switch("second_round")})')
        text = either(text, "ten_minutes", "now.saturating_sub(MS_PER_DAY)", "now.saturating_sub(600_000)")
        text = either(text, "phase_back", "round.is_ahead(now, last.as_deref())", "false")
        text = either(text, "repeat_phase", "last == Some(phase.as_bytes())", "false")
        lock = "take(store, &round.id)? { Seat::Ours"
        return replace(text, lock, f'{switch("any_draw")} || {lock}')
    if path == "../foreign/openrattle/postgres/src/batch.rs":
        text = replace(text, "parsed.clear();", "if !(" + switch("kept_names") + ") { parsed.clear(); }")
        text = either(text, "one_part", "filled + takes(long) > FITS", "false")
        last = "if answers.failed.is_some()"
        return replace(text, last, f'{last} && !({switch("later_answers")})')
    if path == "base/src/line.rt":
        text = either(text, "kept_answer", "!answer.statement.contains(table)", "true")
        text = either(text, "kept_question", "one.role != Role::Question || !one.statement.contains(table)", "true")
        return replace(text, 'Effect::Anything => ""', "Effect::Anything => if " + switch("kept_lock") + ' { return } else { "" }')
    if path == "base/src/lib.rt":
        text = either(text, "missed_refusal", 'error.sqlstate == "22012"', "false")
        question = "asked.map(|(sql, values)| Order { sql, values, short: false })"
        last = f"orders.extend({question});"
        first = f"if let Some(question) = {question} {{ orders.insert(0, question); }}"
        return replace(text, last, f'if {switch("first_question")} {{ {first} }} else {{ {last} }}')
    if path == "works/src/act.rt":
        text = either(text, "late_failure", "step(self).and_then(|value| { self.base.send()?; Ok(value) })", "step(self)")
        text = replace(text, "self.rng = Draw { x, count };", "if !(" + switch("kept_draws") + ") { self.rng = Draw { x, count }; }")
        text = replace(text, "if saves && act.mode() == Mode::View", "if saves && act.mode() == Mode::View && !(" + switch("late_page") + ")")
        text = either(text, "stale_membership", "COPIES.iter()", '["equipment:stats", "guild:modifiers"].iter()')
        text = replace(text, "if keys.is_empty() { return; }", "if " + switch("old_values") + " || keys.is_empty() { return; }")
        text = replace(text, "if local_refusal(&error) =>", "if local_refusal(&error) && !(" + switch("signup") + ") =>")
        text = replace(text, "if crate::log::enabled(crate::log::ERROR)", "if " + switch("optional") +
                       " || crate::log::enabled(crate::log::ERROR)")
        hold = text.split("const HOLD: &str = ", 1)[1].split(";", 1)[0]
        unlocked = hold.replace(" FOR NO KEY UPDATE", "")
        bank = hold.replace(r'player_id COLLATE \"C\" FOR NO KEY UPDATE', r'player_id COLLATE \"C\"')
        assert unlocked != bank != hold and "FOR NO KEY UPDATE" not in unlocked
        text = replace(text, "base.keep(HOLD,", "base.keep(if " + switch("unlocked") + " { " + unlocked +
                       " } else if " + switch("bank") + " { " + bank + " } else { HOLD },")
        settle = "settle(source, &number, tries, end)"
        text = replace(text, settle, "if " + switch("repeat") + " { Next::Again } else if " + switch("assume") +
                       " { Next::Saved } else { " + settle + " }")
        text = replace(text, "if let Some(tell) = self.undone.take() { tell(); }",
                       "if let Some(tell) = self.undone.take() { if !(" + switch("undone") + ") { tell(); } }")
        text = replace(text, "open.ask(FIND,", "open.ask(if " + switch("early") +
                       ' { "SELECT 1 WHERE NOT EXISTS (SELECT action FROM rattle.receipts WHERE action = $1::uuid)" } else { FIND },')
        return replace(text, '"40001" | "40P01" => Reply::Clash,',
                       '"40001" | "40P01" => if ' + switch("deadlock") + " { Reply::Refused } else { Reply::Clash },")
    if path == "works/src/board.rt":
        text = replace(text, "pick(&waiting.keys, &waiting.busy)", "pick(&waiting.keys, if " +
                       switch("busy") + " { &[] } else { &waiting.busy })")
        # Whoever sleeps at the end is called when the board closes, and again by the last one who finds it empty.
        call, calls = "self.news.notify_all();", "if !(" + switch("wake") + ") { self.news.notify_all(); }"
        for before, after in ((".open = false;\n        ", ""), ("", "\n                return None;")):
            text = replace(text, before + call + after, before + calls + after)
        return either(text, "left_behind", "board.waiting.lock().unwrap().over()", "!board.waiting.lock().unwrap().open")
    if path == "app/src/entry.rt":
        failed = "if !result.is_ok_and(|done| done.status == 204) {"
        return replace(text, failed, "if !(" + switch("visit") + ") && !result.is_ok_and(|done| done.status == 204) {")
    if path == "app/src/lib.rt":
        text = either(text, "closed_board", "!messages.pending()", "true")
        text = either(text, "early_logout", "peers.revoke(done, &bell)", "()")
        drained = "payments.as_ref().is_none_or(|pool| pool.idle())"
        text = replace(text, drained, f'({switch("lost_grant")} || {drained})')
        condition = "(sent && onlinepush::finished() && workers.finished()"
        return replace(text, "if " + condition, "if " + switch("stop") + " || " + condition)
    return text


def fresh_players():
    from pathlib import Path
    import rows
    from check import sql
    if sql("SELECT current_database()") != [["pocketrealm_parity"]]:
        raise ValueError("expected the disposable database")
    tables = ",".join('public."' + t + '"' for t in rows.tables())
    sql("BEGIN; TRUNCATE " + tables + "; " + Path("players.sql").read_text() + " COMMIT;")
    # A trial that failed can leave a room fight, and the next one has the same players and sites.
    if sql("SELECT to_regclass('rattle.room_fights') IS NOT NULL") == [["t"]]:
        sql("DELETE FROM rattle.room_fights")


def repairs():
    """Give each selected trial the same disposable players as a fresh trial."""
    import awards_kept
    import battle
    import entry
    import hero
    import people
    import world
    from check import run_tests, server, standstill

    def fresh(test):
        def run(program):
            fresh_players()
            test(program)
        return run

    def fallback(program):
        awards_kept.seed()
        awards_kept.fallback(program)

    def fight(test):
        def run(program):
            battle.prepare()
            with server(standstill(program)) as s:
                test(s)
        return fresh(run)

    def saved_balance(program):
        with server(standstill(program)) as s:
            hero.saved_balance(s)

    run_tests({"unarmed": fresh(people.unarmed), "guild_credit": fresh(people.guild_credit), "duel_partners": fresh(people.duel_partners),
               "tick_sources": fight(battle.tick_sources), "ranks": fight(battle.ranks),
               "negative_xp": fresh(lambda p: world.negative_xp(standstill(p))),
               "saved_balance": fresh(saved_balance), "fallback": fresh(fallback), "registration": fresh(entry.refused_letter)})


def check():
    def run(script, which, *cases):
        if script in ("payments.py", "discord_links.py", "push.py", "shared_world.py", "link.py"):
            fresh_players()
        # A week trial can wait across Monday midnight and the original's first fifteen minutes, and `latency` waits for a full minute.
        weekly = {"crowns", "mondays", "seasonal", "interrupted_week"}
        timeout = 1400 if script == "shared_world.py" and weekly.intersection(cases) else 240 if "latency" in cases else 160
        return subprocess.run([sys.executable, "-B", script, "./bin/faulty", *cases],
                              env=dict(os.environ, TRIAL_FAULT=which), text=True, capture_output=True, timeout=timeout)

    missed = []
    for script, faults in CASES.items():
        # First require the same binary, with all faults off, to pass the selected trials.
        # The push page trial replaces the disposable players with the recorded world.
        cases = sorted({case for case, _ in faults.values()},
                       key=lambda case: (script == "push.py" and case == "pages", case))
        healthy = run(script, "", *cases)
        if healthy.returncode:
            raise SystemExit(healthy.stdout + healthy.stderr)
        for fault, (case, failure) in faults.items():
            result = run(script, fault, case)
            said = re.findall("^FAILED .*$", result.stdout, re.M)
            if result.returncode != 1 or len(said) != 1 or not re.fullmatch(f"FAILED {case}: {failure}", said[0]):
                missed.append(fault)
                print(result.stdout, result.stderr)
            else:
                print(f"{fault} detected by {case}", flush=True)
    if missed:
        raise SystemExit(f"Undetected or incomplete: {missed}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["./bin/faulty"]:
        repairs()
        raise SystemExit
    if sys.argv[1:] == ["check"]:
        check()
    elif sys.argv[1:] in (["order"], ["letter"], ["settlement", "clean"], ["settlement", "twice"], ["settlement", "reverse"],
                          ["settlement", "other_guild"]):
        # In a standalone database trial the release runner is in the read-only source tree.
        from pathlib import Path
        sys.path.append(str(Path.cwd().parent / "tree/online/server"))
        import exercise
        if sys.argv[1] == "settlement":
            exercise.settlement(sys.argv[2])
        elif sys.argv[1] == "letter":
            exercise.letter()
        else:
            exercise.order()
    else:
        raise SystemExit(__doc__)
