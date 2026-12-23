"""Challenge the sequential tape, entire roster lookup and preserved frame suffix."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "length": ("need", "        26", "        25"),
    "zero-draw": ("draw", "tape[i]", "tape[0]"),
    "swap-order": ("swap_index", "(n - top) as usize", "top as usize"),
    "omit-shuffle": ("compute_swaps", "swap_index(3, n, tape)", "0"),
    "wrong-code": ("lookup", "roster[code as usize]", "roster[0]"),
    "discard-handle": ("lookup", "item.0, item.1", "item.0, 0"),
    "add-shift": ("compute_slot", "cursor + (at - fixed)", "cursor + at"),
    "wrong-padding": ("compute_slot", "(8, 0, 0)", "(7, 0, 0)"),
    "repeat-member": ("compute_frame", "s0, s1, s2, s3, s4", "s0, s1, s2, s3, s3"),
    "drop-event": ("compute_frame", "(kind, count, event, s0", "(kind, count, 0, s0"),
    "stop-early": ("walk", "if pos < size", "if pos + 1 < size"),
    "charge-fixed": ("walk", "cursor + r.choices", "cursor + r.count"),
    "ignore-room": ("walk", "tier, pos, swaps.0", "tier, 0, swaps.0"),
    "repeat-cursor": ("walk", "cursor + r.choices", "cursor"),
    "reject-exact": ("generate", "tape.len() < need(tier)", "tape.len() <= need(tier)"),
    "only-shuffle": ("generate", "(layout.size, consumed)", "(layout.size, layout.draws)"),
}

ALTERNATE = [
    ("need", "if tier == 0", "if tier < 1"),
    ("swap_index", "let idx = (n - top) as usize;", "let idx = (n as usize) - (top as usize);"),
    ("compute_slot", "cursor + (at - fixed)", "(cursor + at) - fixed"),
    ("walk", "if pos < size", "if size > pos"),
]


def goals(_name):
    return ["returns-clause-exact"], []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "rooms", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("expedition")], "expedition", {"layout":"layout"})
        prove_and_replay([Path("rooms"), alt], "rooms", {"layout":"layout","full":"full","orders":"orders"})
        for name,edit in FAULTS.items():
            reject(folder, "rooms", name, edit, *goals(name))
        challenge_logs(ROOT / "ordered/rooms/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
