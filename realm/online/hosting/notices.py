"""Prints the licences and notices of everything that is compiled into the server, for the file /NOTICES of its image."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NAMES = "LICENSE", "UNLICENSE", "COPYRIGHT", "COPYING", "NOTICE"
# So many of them has the library of the pinned Rattle. With another version look at what has come or gone.
FILES = 60


def notices(root: Path = ROOT, files: int = FILES) -> str:
    def text(name: str) -> str:
        return (root / name).read_text(encoding="utf8")

    rattle = root / "deps/rattle/rattle"
    library = sorted(path for path in (rattle / "library").rglob("*")
                     if path.is_file() and path.name.upper().startswith(NAMES) and path.suffix not in (".rt", ".antt"))
    if len(library) != files:
        raise SystemExit(f"The library in deps/rattle has {len(library)} files with terms instead of {files}")
    parts = [
        ("PocketRealm and its port to Rattle", text("LICENSE")),
        ("The power function: Arm Optimized Routines", text("power/CONTRACT.md").split("## Source and license\n", 1)[1]),
        ("The common passwords: SecLists", "Copyright (c) 2018 Daniel Miessler\n\nThe terms are those of PocketRealm above."),
        ("The packages for the network: Open Rattle, licence", text("realm/foreign/openrattle/LICENSE")),
        ("The packages for the network: Open Rattle, notice", text("realm/foreign/openrattle/NOTICE")),
        *((f"Rattle: {path.relative_to(rattle).as_posix()}", path.read_text(encoding="utf8"))
          for path in (rattle / "LICENSE", rattle / "NOTICE", *library)),
        ("The CA bundle", "It comes from the computer that built the image. Debian and Ubuntu make it from Mozilla's list of certificates,\n"
                          "which has the Mozilla Public License 2.0: https://www.mozilla.org/MPL/2.0/"),
    ]
    line = "=" * 100
    return "\n\n".join(f"{line}\n{title}\n{line}\n\n{body.strip()}\n" for title, body in parts)


if __name__ == "__main__":
    print(notices(), end="")
