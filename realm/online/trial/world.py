"""World transaction trials in the closed lab. Run world.py ground for the shared service."""
import subprocess
import sys

from check import player, sql


def ground():
    who = player(1)
    sql(f"""
        INSERT INTO seasons(id,name,starts_at,ends_at) VALUES ('season','Winter','2026-01-01','2027-01-01');
        INSERT INTO zones(id,name,season_id,travel_cost,turns_to_explore)
        VALUES ('glade','Glade',NULL,5,12),('winter','Glade','season',5,NULL);
        INSERT INTO player_zone_explorations(id,player_id,zone_id,turns_explored) VALUES ('visit','{who}','glade',3);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES ('wolves','Wolves','Den','Den','Den'), ('bears','Bears','Cave','Cave','Cave');
        INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs,discovered_at)
        VALUES ('empty','{who}','glade','wolves','Empty','small','{{}}','2026-06-17 08:00'),
               ('den','{who}','glade','wolves','Den','small','{{"mobs":[
                {{"slot":0,"mobTemplateId":"a","role":"trash","status":"alive"}},
                {{"slot":1,"mobTemplateId":"b","role":"elite","status":"alive"}},
                {{"slot":2,"mobTemplateId":"c","role":"trash","status":"alive"}}]}}','2026-06-17 08:00');
        INSERT INTO item_templates(id,name,item_type,stackable)
        VALUES ('pelt','Wolf Pelt','resource',true),('helm','Helm','armor',false),('sword','Sword','weapon',false);
        INSERT INTO chest_drop_tables(id,mob_family_id,zone_id,chest_rarity,item_template_id,drop_chance,min_quantity,max_quantity)
        VALUES ('pelts','wolves',NULL,'uncommon','pelt',1,3,3),('helmets','bears','glade','common','helm',1,1,1);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,is_advanced,mob_family_id,turn_cost,materials,xp_reward)
        VALUES ('smith','smithing',1,'sword',true,'bears',1,'[]',1);
    """)
    subprocess.run(["./bin/ground_trial"], check=True, timeout=70)
    assert sql(f"SELECT id,mobs->'mobs'->0->>'status' FROM encounter_sites WHERE player_id='{who}'") == [["den", "decayed"]]
    assert sql(f"SELECT recipe_id FROM player_recipes WHERE player_id='{who}'") == [["smith"]]
    assert sql(f"SELECT template_id,count(*) FROM items WHERE owner_id='{who}' GROUP BY 1 ORDER BY 1") == [
        ["helm", "2"], ["sword", "1"]]
    print("ground passed, three transactions")


if __name__ == "__main__":
    if sys.argv[1:] == ["ground"]:
        ground()
    else:
        raise SystemExit("world.py ground")
