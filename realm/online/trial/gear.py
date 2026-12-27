"""A rare Copper Ring with two luck rolls must work for either side of a fight."""
from check import server, sql


def ring(who):
    sql(f"""
        INSERT INTO item_templates(id,name,item_type,slot,required_level,max_durability,base_stats)
            VALUES ('copper','Copper Ring','armor','ring',1,60,'{{"luck":2,"critChance":0.01}}');
        INSERT INTO items(id,template_id,owner_id,rarity,quantity,in_stash,bonus_stats)
            VALUES ('twice','copper','{who}','rare',1,false,'{{"luck":2}}');
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','ring','twice');
    """)


if __name__ == "__main__":
    from battle import MOUSE, ZONE, prepare, site

    prepare()
    who, _ = site(529)
    ring(who)
    with server("./standstill") as s:
        status, body, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE})
        assert status == 200 and body["combat"]["outcome"] == "victory", (status, body)
        assert sql("SELECT rarity,bonus_stats->>'luck' FROM items WHERE id='twice'") == [["rare", "2"]]
    print("ok rare ring with two luck rolls in ordinary combat")
