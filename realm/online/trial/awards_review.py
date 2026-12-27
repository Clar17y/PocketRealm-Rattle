"""Temporary database checks for tied collectors and bounded ranking transfers."""
import sys
from pathlib import Path

from check import Proxy, player, server, sql

PATH = "/api/v1/leaderboard/"


class Meter(Proxy):
    received = 0

    def down(self, far, near):
        while data := self.read(far):
            self.received += len(data)
            self.write(near, data)
        self.cut(near, far)


def regressions(program):
    proxy = Meter()
    with server(program, proxy.url) as s:
        sql(f"""
            INSERT INTO seasons(id,name,status,starts_at,ends_at)
            VALUES('ties','Ties','active','2026-06-01','2026-07-01');
            UPDATE players SET season_id='ties',username='Fox' WHERE id='{player(703)}';
            UPDATE players SET username='Fox' WHERE id='{player(702)}';
            INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start)
            SELECT gen_random_uuid()::text,id,'total_kills',coalesce(season_id,'permanent'),1,'2026-06-01'
            FROM players WHERE username='Fox';
        """)
        ranks = [s.ask("GET", PATH+"crowns", player(702))[1]["myRank"]["rank"] for _ in range(20)]
        assert ranks == [1]*20, ranks
        before = proxy.received
        st, body, elapsed = s.ask("GET", PATH+"character_level", player(1))
        transferred = proxy.received - before
        assert st == 200 and body["totalPlayers"] == 999 and body["myRank"]["rank"] == 999, body
        assert len(body["entries"]) == 25 and transferred < 40000, (transferred, elapsed)
        print("ok 20 tied collector reads, 999 players, one page and viewer", transferred, "database bytes", elapsed, "s")


if __name__ == "__main__":
    regressions(str(Path(sys.argv[1]).absolute().with_name("standstill")))
