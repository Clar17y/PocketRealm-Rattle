"""Isolated mutations, all using the same frozen sale predicates and proof rules."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
FAULTS = {
    "half-inclusive": ("quote", "if 2 * current < maximum", "if 2 * current <= maximum"),
    "no-minimum": ("damaged_price", "if truncated < 1 { 1 } else { truncated }", "truncated"),
    "ignore-whole": ("compute_wanted", "if 0 < whole { stock } else { quantity }", "quantity"),
    "exact-rejected": ("compute_quantity_status", "if stock < quantity", "if stock <= quantity"),
    "wrong-priority": ("compute_status",
                       "if 0 < equipped {\n        2\n    } else if 0 < stashed {\n        3",
                       "if 0 < stashed {\n        3\n    } else if 0 < equipped {\n        2"),
    "underpay": ("compute_earned", "    s * p\n", "    s * p / 2\n"),
    "reverse-write": ("compute_action", "if 0 < remaining { 1 } else { 2 }", "if 0 < remaining { 2 } else { 1 }"),
    "limit-inclusive": ("compute_fits", "if gold_after < 2147483648", "if gold_after <= 2147483648"),
}


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one match for {old!r}")
    return source.replace(old, new)


def stage(folder, name):
    package = folder / name
    for f in ("BUILD.bazel", "proofs/Lib.antt", "specs/Lib.antt", "src/tests.rt"):
        (package / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "sales" / f, package / f)
    relative = package.relative_to(ROOT)
    text = (ROOT / "sales/src/lib.rt").read_text()
    if name == "equivalent":
        text = replace(text, "if 2 * current < maximum", "if current < (maximum + 1) / 2")
        text = replace(text, "let unit_price = quote(base, rank, current, maximum);\n    let earned = compute_earned(sold, unit_price);",
                       "let earned = if sold == 0 { 0 } else {\n        compute_earned(sold, quote(base, rank, current, maximum))\n    };")
        shutil.copytree(ROOT / "sales/replay", package / "replay")
        build = package / "replay/BUILD.bazel"
        build.write_text(replace(build.read_text(), "//sales:sales", f"//{relative}:sales"))
    else:
        function, old, new = FAULTS[name]
        start = text.index("\n{\n", text.index(f"fn {function}("))
        end = text.index("\n}", start) + 1
        text = text[:start] + replace(text[start:end], old, new) + text[end:]
    (package / "src/lib.rt").write_text(text)
    return relative
