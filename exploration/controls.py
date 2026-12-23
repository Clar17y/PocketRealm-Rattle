"""Require the expected goals for one change at a time."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from mutations import package, prove_and_replay, reject
from diagnostics import challenge_logs
from native import save

FAULTS = {
    "minimum": ("validate", "turns < 100", "turns <= 100"),
    "cache-zero": ("compute_cache", "if 0 < present", "if 0 < present && fp_u32(0) < value"),
    "site": ("compute_site", "base * factor", "base"),
    "linear": ("compute_scaled_exit", "(fp_u32(19) * x) * x", "fp_u32(19) * x"),
    "exit-zero": ("compute_enabled", "fp_u32(0) < chance", "fp_u32(0) <= chance"),
    "equal-wins": ("compute_hit", "draw < chance", "draw <= chance"),
    "shift-event": ("compute_event", "if 0 < exit_active { sixth } else { fifth }", "sixth"),
    "event-repeat": ("step", "event_active - event_hit", "event_active"),
    "exit-repeat": ("step", "exit_active - exit_hit", "exit_active"),
    "cursor": ("step", "4 + exit_active + event_active", "4 + next_exit + next_event"),
    "order": ("step", "+ 2 * site_hit\n        + 4 * resource_hit", "+ 4 * site_hit\n        + 2 * resource_hit"),
    "travel": ("travel", "frac_u32(1, 25)", "frac_u32(1, 200)"),
    "one-turn": ("compute_branch", "turns == 0", "turns <= 1"),
    "no-complement": ("probability", "compute_complement(power)", "power"),
}

ALTERNATE = [
    ("compute_event", "if 0 < exit_active { sixth } else { fifth }",
     "if exit_active == 0 { fifth } else { sixth }"),
    ("step", "4 + exit_active + event_active", "event_active + (exit_active + 4)"),
    ("validate", "if integral == 0 {\n        1\n    } else if turns < 100 {\n        2\n    } else if 2500 < turns {\n        3",
     "if integral == 0 {\n        1\n    } else if 2500 < turns {\n        3\n    } else if turns < 100 {\n        2"),
]


def goals(name):
    field = {"event-repeat":"next_event","exit-repeat":"next_exit","cursor":"used","order":"mask"}
    return ["returns-clause-"+field.get(name,"exact")],[]


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"exploration","alternate",ALTERNATE,replay=True)
        packages = [Path("exploration"),alt]
        prove_and_replay(packages,"exploration",{x:x for x in ("tours","travel","rates","curve","validate")})
        save(packages)
        for name, edit in FAULTS.items():
            reject(parent,"exploration",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/exploration/controls",FAULTS,goals)


if __name__ == "__main__":
    main()
