"""Prints the licences and notices of everything that is compiled into the server, for the file /NOTICES of its image."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def notices(root: Path = ROOT) -> str:
    def text(name: str) -> str:
        return (root / name).read_text(encoding="utf8")

    rattle = root / "deps/rattle/rattle"
    library = sorted(path for path in (rattle / "library").rglob("*")
                     if path.is_file() and path.name.startswith(("LICENSE", "NOTICE", "COPYING")))
    if not library:
        raise SystemExit("deps/rattle has no library with licences")
    parts = [
        ("PocketRealm and its port to Rattle", text("LICENSE")),
        ("The power function: Arm Optimized Routines", text("power/CONTRACT.md").split("## Source and license\n", 1)[1]),
        ("The common passwords: SecLists", "Copyright (c) 2018 Daniel Miessler\n\nThe terms are those of PocketRealm above."),
        ("The packages for the network: Open Rattle, licence", text("realm/foreign/openrattle/LICENSE")),
        ("The packages for the network: Open Rattle, notice", text("realm/foreign/openrattle/NOTICE")),
        *((f"Rattle: {path.relative_to(rattle).as_posix()}", path.read_text(encoding="utf8"))
          for path in (rattle / "LICENSE", rattle / "NOTICE", *library)),
    ]
    line = "=" * 100
    return "\n\n".join(f"{line}\n{title}\n{line}\n\n{body.strip()}\n" for title, body in parts)


if __name__ == "__main__":
    print(notices(), end="")
