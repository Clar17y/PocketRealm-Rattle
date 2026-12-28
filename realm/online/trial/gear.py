"""What a hero wears must work in every kind of fight: a rare Copper Ring with two luck rolls, and a blade above his skill."""
from check import server, sql


def ring(who):
    sql(f"""
        INSERT INTO item_templates(id,name,item_type,slot,required_level,max_durability,base_stats)
            VALUES ('copper','Copper Ring','armor','ring',1,60,'{{"luck":2,"critChance":0.01}}');
        INSERT INTO items(id,template_id,owner_id,rarity,quantity,in_stash,bonus_stats)
            VALUES ('twice','copper','{who}','rare',1,false,'{{"luck":2}}');
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','ring','twice');
    """)


def blade(who):
    """The Mithril Blade asks for Melee 30. It stays in the hand of a hero who has only 10 after a visit to the desk."""
    sql(f"""
        INSERT INTO item_templates(id,name,item_type,slot,required_skill,required_level,max_durability,base_stats)
            VALUES ('mithril','Mithril Blade','weapon','main_hand','melee',30,150,'{{"attack":30}}') ON CONFLICT DO NOTHING;
        INSERT INTO items(id,template_id,owner_id,rarity,quantity,in_stash)
            VALUES ('blade {who}','mithril','{who}','common',1,false);
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','main_hand','blade {who}');
        INSERT INTO player_skills(id,player_id,skill_type,level,xp) VALUES ('melee {who}','{who}','melee',10,10000)
            ON CONFLICT (player_id,skill_type) DO UPDATE SET level=10,xp=10000;
    """)


if __name__ == "__main__":
    from battle import MOUSE, NOW, ZONE, prepare, site

    prepare()
    who, _ = site(529)
    ring(who)
    low, path = site(530, power=0, rooms=2)
    blade(low)
    place = {"zoneId": ZONE, "mobTemplateId": MOUSE}
    with server("./standstill") as s:
        status, body, _ = s.ask("POST", "/api/v1/combat/start", who, place)
        assert status == 200 and body["combat"]["outcome"] == "victory", (status, body)
        assert sql("SELECT rarity,bonus_stats->>'luck' FROM items WHERE id='twice'") == [["rare", "2"]]
        print("ok rare ring with two luck rolls in ordinary combat")

        sql(f"""
            UPDATE mob_templates SET hp=60 WHERE id='{MOUSE}'; UPDATE zones SET turns_to_explore=20000 WHERE id='{ZONE}';
            INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('seen','{low}','{ZONE}');
            INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at) VALUES ('{low}','{MOUSE}',1,{NOW});
        """)
        def fight(call, data, zone=ZONE):
            sql(f"UPDATE players SET current_hp=100,is_recovering=false,current_zone_id='{zone}',tutorial_step=6 WHERE id='{low}'")
            status, body, _ = s.ask("POST", call if call.startswith(path) else "/api/v1/" + call, low, data)
            assert status == 200, (call, status, body)
            return body
        practice = fight("training/fight", {"mobTemplateId": MOUSE}, "town")["combat"]["log"]
        assert {e["attackerHitScore"] for e in practice if e["actor"] == "combatantA" and "attackerHitScore" in e} == {5}, practice
        fight(path + "start-room", {})
        while fight(path + "round", {})["outcome"] == "ongoing":
            pass
        fight(path + "auto-resolve", {})
        fight("combat/start", place)
        fight("exploration/start", {"zoneId": ZONE, "turns": 100})
        # The score is half of the skill that he has.
        scores = sql(f"""SELECT result->>'source',count(DISTINCT id),array_agg(DISTINCT score) FROM activity_logs, jsonb_path_query(
            result,'$.** ? (@.actor=="combatantA" || @.entryType=="attack").attackerHitScore') score WHERE player_id='{low}' GROUP BY 1 ORDER BY 1""")
        assert scores == [["encounter_site_room", "2", "{5}"], ["exploration_ambush", "1", "{5}"], ["zone_combat", "1", "{5}"]], scores
        print("ok a blade above the skill of its hero in practice, both kinds of rooms, a zone and an ambush")
