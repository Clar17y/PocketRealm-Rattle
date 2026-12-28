"""Compare the first page and premium status with their recorded replies and public rows, and what they write."""
from check import receipts, recording, server, token, until
from rows import load, query, snapshot, tables


def differences(expected, actual, path=""):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for k in expected:
            if k in actual:
                yield from differences(expected[k], actual[k], path + "." + k)
            else:
                yield path + "." + k + " missing"
        if actual.keys() - expected.keys():
            yield path + " extra fields"
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            yield path + " length"
        for i, (a, b) in enumerate(zip(expected, actual)):
            yield from differences(a, b, f"{path}[{i}]")
    elif expected != actual or isinstance(expected, bool) != isinstance(actual, bool):
        yield path


def ask(who, url):
    with server("./standstill") as one:
        one.tokens[who["id"]] = token(who["id"], accountId=who["accountId"], username=who["username"], role=who["role"])
        status, actual, _ = one.ask("GET", url, who["id"])
    if status != 200:
        raise AssertionError(f"{url} unexpected status {status}")
    return actual


def check(names, suite, name):
    changes, step = until(suite, name)
    if step["rows"]:
        raise ValueError(f"{suite}/{name} is no longer a read-only fixture")
    load(names, changes)
    before = snapshot(names)
    request, = step["requests"]
    expected, = step["responses"]
    who = recording("players")["users"][request["who"]]
    if request["method"] != "GET" or expected["status"] != 200:
        raise ValueError(f"{name} expected a successful GET")
    saved = receipts()
    actual = ask(who, request["url"])
    # The time of the visit has no receipt.
    assert receipts() == saved, receipts() - saved
    errors = list(differences(expected["json"], actual))
    if errors:
        raise AssertionError(f"{name} {len(errors)} differences, first paths " + ", ".join(errors[:20]))
    after = snapshot(names)
    changed = [table for table in names if after[table] != before[table]]
    if changed:
        raise AssertionError(f"{name} changed tables " + ", ".join(changed))
    print(f"{name} status, {len(actual)} projections and {len(names)} public tables match")


def check_events(names):
    # The recorded first page has no active events. Place its reader outside and then inside
    # the zone of a recorded event to check both filtering and the full event view.
    step = next(s for s in recording("overview")["steps"] if s["name"] == "events")
    event, = (row for row in step["rows"] if row["table"] == "world_events")
    players = recording("players")
    who = players["users"][step["requests"][0]["who"]]
    player, = (c["after"] for c in players["setup"] if c["table"] == "players" and c["after"]["id"] == who["id"])
    zone = event["after"]["zone_id"]
    assert zone and zone != player["current_zone_id"]
    move = {"table": "players", "before": player, "after": {**player, "current_zone_id": zone}}
    for changes, expected in [([event], []), ([event, move], step["responses"][0]["json"]["events"])]:
        load(names, changes)
        actual = ask(who, "/api/v1/game/bootstrap")["zoneEvents"]
        assert not list(differences({"events": expected}, actual)), "zone event mismatch"
    print("Bootstrap filters by zone and returns the complete recorded event")


def check_full_page(names):
    changes, step = until("player", "game-bootstrap")
    load(names, changes)
    who = recording("players")["users"][step["requests"][0]["who"]]
    owner = who["id"]
    query(f"""
        INSERT INTO player_zone_discoveries(id,player_id,zone_id)
            SELECT 'seen-' || id,'{owner}',id FROM zones WHERE zone_type='wild' ON CONFLICT DO NOTHING;
        INSERT INTO player_bestiary(player_id,mob_template_id,kills)
            SELECT '{owner}',id,1 FROM mob_templates ON CONFLICT (player_id,mob_template_id) DO UPDATE SET kills=1;
        INSERT INTO items(id,owner_id,template_id,created_at,in_stash)
            SELECT 'extra-' || n,'{owner}','starter_training_sword',TIMESTAMP '2030-01-01' + n * INTERVAL '1 second',n>201
            FROM generate_series(1,220) AS n;
        UPDATE player_equipment SET item_id='extra-220' WHERE player_id='{owner}' AND slot='main_hand';
    """)
    page = ask(who, "/api/v1/game/bootstrap")
    assert [item["id"] for item in page["inventory"]["items"]] == [f"extra-{n}" for n in range(201, 1, -1)]
    worn = {slot["slot"]: slot["item"] for slot in page["equipment"]["equipment"]}
    assert worn["main_hand"]["id"] == "extra-220" and worn["main_hand"]["inStash"]
    assert worn["off_hand"]["templateId"] == "starter_wayfinder_buckler" and not worn["off_hand"]["inStash"]
    world = recording("world")
    mobs = {m["id"]: m for m in world["mob_templates"].values()}
    names_by_id = {f["id"]: f["name"] for f in world["mob_families"].values()}
    wild = [zone for zone in page["zones"]["zones"] if zone["zoneType"] == "wild"]
    assert len(wild) > 1
    for zone in wild:
        nodes = [n for n in world["resource_nodes"].values() if n["zone_id"] == zone["id"]]
        nodes.sort(key=lambda n: (n["level_required"], n["resource_type"]))
        assert [n["resourceNodeId"] for n in zone["prospectableResourceNodes"]] == [n["id"] for n in nodes]
        families = {}
        for member in world["mob_family_members"].values():
            mob = mobs[member["mob_template_id"]]
            if mob["zone_id"] == zone["id"]:
                families.setdefault(member["mob_family_id"], []).append(mob["exploration_tier"] or 1)
        expected = [(names_by_id[key], key, min(tiers)) for key, tiers in families.items()]
        assert [(f["name"], f["mobFamilyId"], f["minTier"]) for f in zone["trackableMobFamilies"]] == sorted(expected)
    print(f"Bootstrap keeps equipped stash and overflow, 200 visible items and {len(wild)} wild zones in order")


def check_stale(names):
    # Something is to be written, so the read starts again as a write with a receipt of its own.
    changes, step = until("player", "game-bootstrap")
    load(names, changes)
    who = recording("players")["users"][step["requests"][0]["who"]]
    query(f"SET session_replication_role = replica; UPDATE players SET active_encounter_site_id = 'nowhere' WHERE id = '{who['id']}';")
    saved = receipts()
    page = ask(who, "/api/v1/game/bootstrap")
    assert page["player"]["player"]["activeEncounterSiteId"] is None and receipts() == saved + 1, receipts() - saved
    assert query(f"SELECT active_encounter_site_id IS NULL FROM players WHERE id = '{who['id']}';") == [b"t"]
    print("Bootstrap clears a stale encounter site and writes nothing else")


def main():
    if query("SELECT current_database();") != [b"pocketrealm_parity"]:
        raise ValueError("expected the disposable database")
    names = tables()
    check(names, "player", "game-bootstrap")
    check(names, "admin", "premium-status-before")
    check(names, "admin", "premium-status-after")
    check_events(names)
    check_stale(names)
    check_full_page(names)


if __name__ == "__main__":
    main()
