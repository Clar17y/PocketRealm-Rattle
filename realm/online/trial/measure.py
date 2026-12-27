"""How fast the server answers, roughly. Only for the closed box, like `check.py`.

    measure.py SERVER LOAD [CLIENTS,... [WORKERS,... [KIND,... [SECONDS [TRIALS]]]]]
"""
import json
import os
import subprocess
import sys

from check import player, server, sql, token

program, load, *rest = sys.argv[1:]
clients, workers, kinds = ([x for x in text.split(",")] for text in (rest + ["1,10,100,1000", "8", "read,write"][len(rest):])[:3])
seconds, trials = (rest[3:] + ["5", "3"][len(rest[3:]):])[:2]
with open("/tmp/tokens", "w") as out:
    out.writelines(token(player(i)) + "\n" for i in range(1, 1001))
for n in workers:
    with server(program, WORKERS=n, PER_ADDRESS=4096) as s:
        for kind in kinds:
            for c in clients:
                for trial in range(int(trials)):
                    if kind == "write":
                        sql("UPDATE turn_banks SET current_turns = 60000, last_regen_at = now() AT TIME ZONE 'UTC'; VACUUM turn_banks;")
                    out = subprocess.run([load, str(s.port), "/tmp/tokens", c, seconds, kind], stdout=subprocess.PIPE, check=True).stdout
                    print(json.dumps({"workers": int(n), **json.loads(out), "load": os.getloadavg()[0]}), flush=True)
