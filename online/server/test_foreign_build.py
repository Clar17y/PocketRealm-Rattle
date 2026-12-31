"""Check the repository's additions to the upstream sources."""
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import sys
import unittest

from steps import REALM, callers, foreign

sys.path.insert(0, str(REALM / "online/hosting"))
from notices import notices

CLIENT = REALM / "foreign/openrattle"


class Client(unittest.TestCase):
    def setUp(self):
        place = TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.folder = copytree(CLIENT, Path(place.name) / "client")

    def test_same_name_elsewhere(self):
        for name in ("LICENSE", "NOTICE", "README.md", "SOURCES.json", "BUILD.bazel"):
            with self.subTest(name=name):
                path = self.folder / "tls/src" / name
                path.write_bytes(b"extra")
                try:
                    with self.assertRaisesRegex(foreign.Refused, "tls/src/" + name):
                        foreign.check(self.folder)
                finally:
                    path.unlink()

    def test_builds(self):
        for part in ("crypto", "postgres", "tls", "x509"):
            path = self.folder / part / "BUILD.bazel"
            original = path.read_bytes()
            for data in (original + b"# changed", None):
                with self.subTest(part=part, missing=data is None):
                    if data is None:
                        path.unlink()
                    else:
                        path.write_bytes(data)
                    try:
                        with self.assertRaisesRegex(foreign.Refused, part + "/BUILD.bazel"):
                            foreign.check(self.folder)
                    finally:
                        path.write_bytes(original)


class Documentation(unittest.TestCase):
    def test_documented_dependencies(self):
        rows = callers()
        self.assertTrue(rows)
        with self.assertRaisesRegex(ValueError, "callers"):
            callers("\n".join(rows[1:]))
        with self.assertRaisesRegex(ValueError, "callers"):
            callers("\n".join(rows).replace("`crypto`", "`postgres`", 1))

    def test_reviews(self):
        for path in (CLIENT / "README.md", REALM.parent / "online/server/REPORT.md"):
            with self.subTest(path=path):
                self.assertIn("unpublished", path.read_text(encoding="utf8").lower())

    def test_build_entry_points(self):
        command = "python3 -B realm/checks/foreign.py realm/foreign/openrattle"
        guide = (REALM / "online/HOSTING.md").read_text(encoding="utf8")
        image = (REALM / "online/hosting/Dockerfile").read_text(encoding="utf8")
        with self.subTest("host"):
            self.assertLess(guide.index(command), guide.index("bazel build"))
            # Bazel's file is read-only, so a plain copy fails the second time.
            self.assertIn("install -m 0555 bazel-bin/realm/online/app/online realm/online/hosting/online", guide)
            self.assertIn("/realm/online/hosting/online", (REALM.parent / ".gitignore").read_text(encoding="utf8").splitlines())
        with self.subTest("image"):
            # The host has checked the sources. An image without a base needs no network and no other image.
            self.assertEqual([line for line in image.splitlines() if line.startswith("FROM")], ["FROM scratch"])
            self.assertEqual([line for line in image.splitlines() if line.startswith("COPY")], [
                # With --chmod nobody but root could enter the new folder /etc.
                "COPY ca-certificates.crt /etc/ssl/certs/ca-certificates.crt",
                "COPY notices.txt /NOTICES",
                "COPY --chmod=0555 online /online"])
            self.assertIn("USER 65532:65532", image.splitlines())
        with self.subTest("context"):
            # Without the notices there is no image. Only this folder is the build context, so its .dockerignore has an effect.
            self.assertIn("install -m 0644 /etc/ssl/certs/ca-certificates.crt realm/online/hosting/ca-certificates.crt &&\n"
                          "  python3 -B realm/online/hosting/notices.py > realm/online/hosting/notices.txt &&\n"
                          "  docker build -t realm-online realm/online/hosting\n", guide)
            self.assertEqual((REALM / "online/hosting/.dockerignore").read_text(encoding="utf8").split(),
                             ["**", "!online", "!ca-certificates.crt", "!notices.txt"])
            self.assertEqual((REALM / "online/hosting/.gitignore").read_text(encoding="utf8").split(),
                             ["/ca-certificates.crt", "/notices.txt"])

    def test_notices(self):
        ours = ("LICENSE", "power/CONTRACT.md", "realm/foreign/openrattle/LICENSE", "realm/foreign/openrattle/NOTICE")
        rattle = {name: f"text of {name}" for name in (
            "LICENSE", "NOTICE", "library/core/src/third_party/a/COPYING", "library/third_party/b/LICENSE-MIT", "library/third_party/b/NOTICE.txt",
            "library/third_party/c/COPYRIGHT", "library/third_party/c/UNLICENSE", "library/third_party/c/license.txt")}
        with TemporaryDirectory() as place:
            root = Path(place)
            for name in ours:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes((REALM.parent / name).read_bytes())
            for name, text in rattle.items():
                path = root / "deps/rattle/rattle" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf8")
            source = root / "deps/rattle/rattle/library/core/src/slice/copying.rt"
            source.parent.mkdir(parents=True)
            source.write_text("a source file", encoding="utf8")
            text = notices(root, 6)
            # A text that is gone, or a new one, needs a look.
            for number in (5, 7):
                with self.assertRaisesRegex(SystemExit, f"6 files with terms instead of {number}"):
                    notices(root, number)
        self.assertNotIn("a source file", text)
        for name in ours[2:]:
            self.assertIn((REALM.parent / name).read_text(encoding="utf8").strip(), text)
        for words in rattle.values():
            self.assertIn(words, text)
        for owner in ("2026 Scott Dyer (Clar17y)", "1999-2022, Arm Limited.", "2018 Daniel Miessler"):
            self.assertIn("Copyright (c) " + owner, text)
        # The common terms once for the game and once for Arm.
        self.assertEqual(text.count("Permission is hereby granted, free of charge"), 2)
        # The table of the README has three parts. A further one needs its notice here too.
        readme = (REALM.parent / "README.md").read_text(encoding="utf8").split("\n## Licence\n", 1)[1]
        self.assertEqual(readme.count("\n| ") - 1, 3)
