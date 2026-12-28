"""Check the repository's additions to the upstream sources."""
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from steps import REALM, callers, foreign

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
                "COPY --from=realm foreign/openrattle/LICENSE foreign/openrattle/NOTICE /",
                "COPY --chmod=0555 online /online"])
            self.assertIn("USER 65532:65532", image.splitlines())
        with self.subTest("context"):
            self.assertIn("install -m 0644 /etc/ssl/certs/ca-certificates.crt realm/online/hosting/ca-certificates.crt\n", guide)
            # Only this folder is the build context, so its .dockerignore has an effect.
            self.assertIn("docker build --build-context realm=realm -t realm-online realm/online/hosting\n", guide)
            self.assertEqual((REALM / "online/hosting/.dockerignore").read_text(encoding="utf8").split(),
                             ["**", "!online", "!ca-certificates.crt"])
            self.assertEqual((REALM / "online/hosting/.gitignore").read_text(encoding="utf8").split(), ["/ca-certificates.crt"])
