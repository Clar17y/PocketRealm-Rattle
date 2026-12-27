"""Run only in the disposable PostgreSQL lab, with bin/row_trial from the matching build."""
import gzip
import json
from pathlib import Path
import re
import subprocess

from check import PSQL

RECORDINGS = Path.cwd().parent / "tree/online/reference/recordings"


def query(sql):
    # Never include the connection, row values or psql's COPY context in a failure.
    result = subprocess.run(PSQL, input=sql.encode(), capture_output=True)
    if result.returncode:
        raise RuntimeError("fixture SQL failed")
    return result.stdout.splitlines()


def tables():
    names = [s.decode() for s in query("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;")]
    if len(names) != 87 or not all(re.fullmatch("[a-z_]+", s) for s in names):
        raise ValueError("expected the 87 original tables")
    return names


def load(names, changes=()):
    def read(name):
        with gzip.open(RECORDINGS / (name + ".json.gz")) as file:
            return json.load(file)

    world = read("world")
    data = {table: list(records.values()) for table, records in world.items()}
    for change in read("players")["setup"]:
        if change["before"] is not None or change["after"] is None:
            raise ValueError("expected inserts in players setup")
        data.setdefault(change["table"], []).append(change["after"])

    for change in changes:
        records = data.setdefault(change["table"], [])
        if change["before"] is not None:
            if change["before"] not in records:
                raise ValueError("fixture missing prior row")
            records.remove(change["before"])
        if change["after"] is not None:
            records.append(change["after"])

    # Restore cyclic account/player references together. Ordinary constraints are back on before the trial.
    columns = {}
    for item in query("SELECT table_name,column_name FROM information_schema.columns "
                      "WHERE table_schema='public' ORDER BY ordinal_position;"):
        table, col = item.decode().split("|")
        if not re.fullmatch("[a-z0-9_]+", col):
            raise ValueError("unexpected identifier")
        columns.setdefault(table, []).append(col)
    # Clear private standings and pending awards with the fixtures that supplied their scores.
    commands = ["BEGIN;", "SET LOCAL session_replication_role = replica;",
                "TRUNCATE rattle.season_board, rattle.roulette_phase, rattle.week_jobs, rattle.week_scores, "
                + ",".join('public."' + t + '"' for t in names) + ";",
                "CREATE TEMP TABLE fixture(payload jsonb) ON COMMIT DROP;"]
    for table, records in data.items():
        if table not in names or any(set(r) != set(columns[table]) for r in records):
            raise ValueError("fixture columns differ")
        fields = ",".join(f'"{col}"' for col in columns[table])
        # A single JSON array per COPY. The input is data, including any embedded SQL or newlines.
        commands += ["COPY fixture FROM STDIN;", json.dumps(records, ensure_ascii=False).replace("\\", "\\\\"), r"\.",
                     f'INSERT INTO public."{table}" ({fields}) SELECT {fields} FROM fixture, '
                     f'LATERAL jsonb_populate_recordset(NULL::public."{table}", fixture.payload) AS r;',
                     "TRUNCATE fixture;"]
    query("\n".join(commands + ["COMMIT;"]))
    return sum(map(len, data.values()))


def snapshot(names):
    # Preserve duplicate rows and every byte of PostgreSQL's composite output, ignoring physical order.
    sql = ["SET extra_float_digits=3;"]
    for name in names:
        sql.append(f"""SELECT '{name}', encode(convert_to(r::text,'UTF8'),'hex') FROM public."{name}" r ORDER BY 2;""")
    result = {name: [] for name in names}
    for item in query("\n".join(sql)):
        name, text = item.split(b"|")
        result[name.decode()].append(text)
    return result


def main():
    if query("SELECT current_database();") != [b"pocketrealm_parity"]:
        raise ValueError("expected the disposable database")
    names = tables()
    count = load(names)
    before = snapshot(names)
    if sum(map(len, before.values())) != count:
        raise ValueError("fixture row count mismatch")
    print(f"Loaded {count} rows in {sum(bool(v) for v in before.values())} tables", flush=True)
    subprocess.run(["bin/row_trial", str(count)], check=True)
    after = snapshot(names)
    changed = [name for name in names if before[name] != after[name]]
    if changed:
        raise ValueError("changed table text " + ", ".join(changed))
    print(f"All {len(names)} tables unchanged")


if __name__ == "__main__":
    main()
