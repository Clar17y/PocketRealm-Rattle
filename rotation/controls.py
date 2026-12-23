"""Challenge key generation, lookup priority, output preservation and stats."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from batch import batch_options, reject_batch
from diagnostics import challenge_logs
from mutations import package, prove_and_replay

FAULTS = {
    "case-sensitive": ("bytes", "templates::normalize(*x as u32) as u8", "*x"),
    "wrong-prefix": ("identifier", "*j = b'_';", "*j = b'-';"),
    "raw-match": ("same", "templates::normalize(*x as u32)", "*x as u32"),
    "drop-heal": ("present", "0 < flag", "1 < flag"),
    "skip-channel": ("define", "d.channel,", "0,"),
    "erase-winner": ("search", "(pos, tail.1, tail.2)", "(pos, pos, s.2)"),
    "ignore-extra": ("alias", "1, base, more", "1, base, empty()"),
    "stale-alias": ("table", "*dst = alias(s.1, base, extra);", ""),
    "first-round-only": ("largest", "s.0.max(largest(rest))", "s.0"),
    "empty-rotation": ("size", "base.len() + extra.len() == 0", "base.len() == 0"),
    "next-round": ("locate", "s.0 == (i + 1) as u32", "s.0 == i as u32"),
    "wrong-key": ("locate", "(i, pos, d.0, d.1)", "(i, pos, d.1, d.0)"),
    "extra-first": ("choice", "locate(i, 1, base, left, more)", "if more.1 != 0 { more } else { locate(i, 1, base, left, more) }"),
    "repeat-slot": ("slots", "slots(i + 1,", "slots(i,"),
    "exact-too-short": ("assemble", "(out.len() as u32) < n", "(out.len() as u32) <= n"),
    "overwrite-on-refusal": ("assemble", "        (n, 0)", "        slots(0, n as usize, base, extra, &*left, &*right, out);\n        (n, 0)"),
    "lose-current": ("combat", "m.hp, m.cap", "m.cap, m.cap"),
    "finite-stamina": ("resources", "(infinity, infinity, 0,", "(0, infinity, 0,"),
    "swapped-identities": ("convert", "(id, name, combat(s)", "(name, id, combat(s)"),
}

ALTERNATE = [
    ("present", "if 0 < flag { 1 } else { 0 }", "if flag == 0 { 0 } else { 1 }"),
    ("size", "base.len() + extra.len() == 0", "base.len() == 0 && extra.len() == 0"),
    ("assemble", "(out.len() as u32) < n", "n > out.len() as u32"),
]


def goals(name):
    expected = ["returns-clause-exact"]
    if name == "exact-too-short":
        expected.append("returns-clause-fits")
    if name == "overwrite-on-refusal":
        expected.extend(["returns-clause-refused", "slots-requires-clause-rounds"])
    witnesses = expected if name in {"drop-heal", "finite-stamina", "lose-current"} else []
    return expected, witnesses


def main(argv=None):
    options = batch_options(argv)
    with tempfile.TemporaryDirectory(prefix="proof_controls_", dir=ROOT) as tmp:
        folder = Path(tmp)
        alt = package(folder, "rotation", "alternate", ALTERNATE, replay=True)
        prove_and_replay([Path("rotation"), alt], "rotation", {"build": "build", "id": "id"})
        reject_batch(folder, "rotation", FAULTS, goals, **options)
        challenge_logs(ROOT / "ordered/rotation/controls", FAULTS, goals)


if __name__ == "__main__":
    main()
