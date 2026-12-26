"""Disposable database exercises for the battle service and routes."""
import subprocess
import sys

from check import player, sql


def fighters(settle):
    who = player(1)
    sql(f"""
        INSERT INTO zones(id,name,travel_cost) VALUES ('field','Field',1);
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('mouse','Mouse','field',8,8,0,0,1,2,12);
        INSERT INTO player_skills(id,player_id,skill_type,level,xp) VALUES ('s','{who}','magic',2,80);
        INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES ('plan','{who}','Plan',false,now());
        INSERT INTO combat_template_slots(id,template_id,sort_order,action_id)
            VALUES ('second','plan',2,'use_hp_potion'),('first','plan',1,'defend');
        INSERT INTO item_templates(id,name,item_type,required_skill,base_stats)
            VALUES ('wand','Wand','weapon','magic','{{"magicPower":5}}');
        INSERT INTO item_templates(id,name,item_type,stackable,consumable_effect)
            VALUES ('bottle','Bottle','consumable',true,'{{"type":"heal_percent","value":0.25}}');
        INSERT INTO items(id,template_id,owner_id,quantity,in_stash)
            VALUES ('weapon','wand','{who}',1,false),('potion','bottle','{who}',2,false),('spare','bottle','{who}',4,true);
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','main_hand','weapon');
        INSERT INTO drop_tables(id,mob_template_id,item_template_id,drop_chance)
            VALUES ('one','mouse','wand',1),('two','mouse','bottle',1);
    """)
    subprocess.run(["bin/fighter_trial", "settle" if settle else "read"], check=True, timeout=60)
    assert sql(f"SELECT kills FROM player_bestiary WHERE player_id='{who}'") == [[str(2 + settle)]]
    assert sql(f"SELECT kills FROM player_bestiary_prefixes WHERE player_id='{who}'") == [[str(1 + settle)]]
    assert sql("SELECT quantity FROM items WHERE id='potion'") == [[str(2 + settle)]]
    assert sql("SELECT quantity FROM items WHERE id='spare'") == [["4"]]
    assert sql(f"SELECT count(*) FROM items WHERE owner_id='{who}'") == [[str(3 + settle)]]
    if settle:
        assert sql("SELECT xp FROM player_skills WHERE id='s'") == [["92"]]
    print("fighters passed", "with settlement" if settle else "reads and bestiary")


if __name__ == "__main__":
    assert sql("SELECT current_database()") == [["pocketrealm_parity"]]
    fighters("settle" in sys.argv)
