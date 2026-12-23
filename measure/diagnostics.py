"""Exercise the rejection classifier against damaged copies of real logs."""
from mutations import confirm


def challenge_logs(folder, faults, goals):
    rejected = 0
    for name, (function, _, _) in faults.items():
        raw = (folder / f"{name}.log").read_text()
        expected, witnesses = goals(name)
        confirm(raw, function, expected, witnesses)
        for changed in (raw.replace("error executing RattleTheorem", "unrelated"),
                        raw.replace(expected[0], "returns-clause-other"),
                        raw + "\nerror: unrelated\n",
                        raw + "\n    goal extra, line 1\n"):
            try:
                confirm(changed, function, expected, witnesses)
            except ValueError:
                rejected += 1
            else:
                raise ValueError(f"Accepted an altered diagnostic for {name}")
    print(f"PASS {rejected} corrupted diagnostics refused")
