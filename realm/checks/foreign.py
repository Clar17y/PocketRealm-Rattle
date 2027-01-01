"""Check the foreign sources and our build rules before a server build.

    foreign.py FOLDER             check the source inventory in SOURCES.json and the local BUILD hashes
    foreign.py FOLDER --propose   print the lists of SOURCES.json for the present files, for a reader to judge

SOURCES.json names the origin and the commit, the SHA-256 of every file, each place that can reach
something outside the program, and each module of tests that was left out. Its `ours` are files that we
have put beside them. Whatever is not on a list fails: a new file, a changed byte, `unsafe`, foreign functions, an unknown macro or attribute, and any
new use of files, network, programs, environment, threads or clock.
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import sys

# Parts of the standard library that only compute. All other names from outside count as reaching out.
COMPUTES = re.compile(
    r"(std|core|alloc)::(alloc::Layout|any|array|ascii|borrow|boxed|cell|char|clone|cmp|collections|convert|default|"
    r"error|fmt|hash|hint|iter|marker|mem|num|ops|option|primitive|rc|result|slice|str|string|sync|vec|"
    r"[iu](8|16|32|64|128|size)|f32|f64|bool|time::Duration|"
    r"io::(Error|ErrorKind|Result|Read|Write|BufRead|Cursor|Seek|SeekFrom))(::.*)?")
ROOTS = ("std", "core", "alloc")
FORBIDDEN = {"unsafe", "extern", "asm", "global_asm", "macro", "union"}
BUILDS = {
    "crypto/BUILD.bazel": "e5d362bf0e05479959473a8efb53e3708105874c01d8d84e5427787e1abb4668",
    "postgres/BUILD.bazel": "d7d61131e7d2cb6599868e0734bf93f288203155f332b18929eb54b8c2511d6c",
    "redis/BUILD.bazel": "33a85f00bc6ebd807f5bf3ea138d5441aeb01b27fa0e177a462dbb422983e371",
    "tls/BUILD.bazel": "3a91ab29412da21d9e4a78f0c2abf79a57ece8d61bd8bee93bd27458436c3db5",
    "x509/BUILD.bazel": "d7e9272a5ea0d19385756bee107d0fef46076b9fe3e1ece9527ee77efa17bb59",
}
OWN = {"LICENSE", "NOTICE", "README.md", "SOURCES.json", *BUILDS}
# Our lines in a file of a package. Without them it is the file that was read.
ADDED = {"postgres/src/lib.rs": (
    b"// Changed by PocketRealm-Rattle: this comment and the two lines with `batch` are ours. The rest is as it came.\n",
    b"mod batch;\n", b"pub use batch::{Answers, Order};\n")}
TOKEN = re.compile(
    r"""(?P<skip>\s+|//[^\n]*)
    |(?P<open>/\*)
    |(?P<text>(?:b|c|br|cr|r)?(?P<marks>\#*)"|b?'(?:\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]+\}|.)|[^\\'\n])')
    |(?P<life>'[A-Za-z_]\w*)
    |(?P<word>(?:r\#)?[^\W\d]\w*)
    |(?P<number>\d[\w.]*)
    |(?P<sign>::|=>|->|.)""", re.X | re.S)


class Refused(Exception):
    pass


def tokens(text, where):
    """The words and signs of the code. Comments, literals and lifetimes are left out."""
    for char in text:
        if (ord(char) < 32 and char != "\n") or 127 <= ord(char) < 160 or char in "\u200b\u200c\u200d\ufeff\u2060" \
                or "\u200e" <= char <= "\u200f" or "\u202a" <= char <= "\u202e" or "\u2066" <= char <= "\u2069":
            raise Refused(f"{where}: hidden character U+{ord(char):04X}")
    found, at = [], 0
    while at < len(text):
        match = TOKEN.match(text, at)
        at = match.end()
        if match["open"]:
            depth = 1
            while depth:
                step = re.compile(r"/\*|\*/").search(text, at)
                if not step:
                    raise Refused(f"{where}: a comment without an end")
                depth += 1 if step[0] == "/*" else -1
                at = step.end()
        elif match["text"]:
            start = match["text"]
            if start.endswith('"'):
                raw = "r" in start.split('"')[0].split("#")[0]
                if match["marks"] and not raw:
                    raise Refused(f"{where}: unclear text literal {start}")
                end = re.compile(f'"{match["marks"]}' if raw else r'(?:[^"\\]|\\.)*"', re.S)
                close = end.search(text, at) if raw else end.match(text, at)
                if not close:
                    raise Refused(f"{where}: a text without an end")
                at = close.end()
            found.append('""')
        elif match["word"] or match["sign"]:
            word = (match["word"] or match["sign"]).removeprefix("r#")
            if match["word"] and not re.sub("[ℕℤλ𝓁]", "", word).isascii():  # letters of the formal clauses
                raise Refused(f"{where}: a name with other letters, {word}")
            found.append(word)
        elif match["number"]:
            found.append("0")
    return found


def tree(words, at, before):
    """All names of one `use`, each with the word that it is known by afterwards."""
    path, names = list(before), []
    while True:
        word = words[at]
        if word == "{":
            at += 1
            while words[at] != "}":
                inner, at = tree(words, at, path)
                names += inner
                at += words[at] == ","
            return names, at + 1
        if word == "*":
            return names + [("::".join([*path, "*"]), "*")], at + 1
        path.append(word)
        at += 1
        if words[at] == "::":
            at += 1
            continue
        known = path[-1]
        if known == "self":
            path.pop()
            known = path[-1]
        if words[at] == "as":
            known, at = words[at + 1], at + 2
        return names + [("::".join(path), known)], at


def study(sources):
    """What the files name from outside, and where every such word is used."""
    outside, macros, attributes, modules = {}, set(), set(), []
    for where, words in sources.items():
        size, words = len(words), words + [";"] * 3  # room to look ahead
        known = {}
        for at, word in enumerate(words[:size]):
            if word in FORBIDDEN and words[at + 1] != "!":
                raise Refused(f"{where}: `{word}`")
            if word == "use" and words[at + 1] != "<":
                start = at + 1 + (words[at + 1] == "::")
                for name, short in tree(words, start, [])[0]:
                    known[short] = name
            if word == "mod" and words[at + 2] == ";":
                modules.append((where, words[at + 1]))
            if words[at + 1] == "!" and words[at + 2] in ("(", "[", "{") and re.match(r"[A-Za-z_]\w*\Z", word):
                macros.add(word)
            if word == "macro_rules":
                macros.add(word)
            if word == "#" and "[" in words[at + 1:at + 3]:
                start = words.index("[", at) + 1
                while words[start] != "]":
                    if re.match(r"[A-Za-z_]\w*\Z", words[start]):
                        attributes.add(words[start])
                    start += 1
            if word == "$" and words[at + 1] != "crate" and "::" in (words[at - 1], words[at + 2]):
                # A macro that puts a path together. A reader has to see what it is called with.
                part = words[at - 2:at] if words[at - 1] == "::" else []
                outside.setdefault("".join([*part, *words[at:at + 4]]), set()).add("$")
        for short, name in known.items():
            note(outside, name, short, known)
        for at, word in enumerate(words[:size]):
            if words[at + 1] == "::" and (words[at - 1] != "::" or word in ROOTS) and re.match(r"[A-Za-z_]\w*\Z", word):
                path, end = [word], at + 1
                while words[end] == "::" and re.match(r"[A-Za-z_]\w*\Z", words[end + 1]):
                    path.append(words[end + 1])
                    end += 2
                if words[end] == "::" and words[end + 1] in ("{", "*"):
                    continue  # part of a `use`, seen above
                note(outside, "::".join(path), path[-1], known)
    return outside, macros, attributes, modules


def note(outside, name, short, known):
    first, _, rest = name.partition("::")
    if first in known and known[first] != name and known[first].partition("::")[0] in ROOTS:
        name = known[first] + ("::" + rest if rest else "")
    if name.partition("::")[0] in ROOTS and not COMPUTES.fullmatch(name):
        if name.endswith("*") or "::" not in name or short in ("*", "_"):
            raise Refused(f"`{name}` hides what is used")
        outside.setdefault(name, set()).update({short, *name.split("::")[2:]})


def lists(folder, files):
    sources = {}
    for name in files:
        try:
            sources[name] = tokens((folder / name).read_text(encoding="utf-8"), name)
        except UnicodeDecodeError:
            raise Refused(f"{name}: not UTF-8") from None
    outside, macros, attributes, modules = study(sources)
    # Such a module can only belong to tests that were left out. Without its file nothing else compiles.
    absent = []
    for where, name in modules:
        base = Path(where)
        inside = base.parent if base.stem in ("lib", "main", "mod") else base.parent / base.stem
        if not any((inside / f"{name}{end}").as_posix() in sources
                   for end in (".rs", ".rt", "/mod.rs", "/mod.rt")):
            absent.append(f"{where}: {name}")
    hot = set().union(*outside.values()) if outside else set()
    places = {}
    for where, words in sources.items():
        count = collections.Counter(word for word in words if word in hot)
        if count:
            places[where] = dict(sorted(count.items()))
    return dict(outside=sorted(outside), places=places, macros=sorted(macros), attributes=sorted(attributes),
                absent=sorted(absent))


def present(folder):
    names = []
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise Refused(f"{path.name}: a link")
        name = path.relative_to(folder).as_posix()
        if path.is_file() and name not in OWN:
            names.append(name)
    return names


def digest(path, name=""):
    data = path.read_bytes()
    for line in ADDED.get(name, ()):
        if data.count(line) != 1:
            raise Refused(f"{name}: changed")
        data = data.replace(line, b"")
    return hashlib.sha256(data).hexdigest()


def check(folder):
    listed = json.loads((folder / "SOURCES.json").read_text(encoding="utf-8"))
    names = present(folder)
    hashes = {**listed["files"], **listed["ours"]}
    for name in sorted(set(names) ^ set(hashes)):
        raise Refused(f"{name}: {'not on the list' if name in names else 'missing'}")
    for name in names:
        if digest(folder / name, name) != hashes[name]:
            raise Refused(f"{name}: changed")
    packages = {name.partition("/")[0] for name in names}
    for name, expected in BUILDS.items():
        path = folder / name
        if path.is_file():
            if digest(path) != expected:
                raise Refused(f"{name}: changed")
        elif name.partition("/")[0] in packages:
            raise Refused(f"{name}: missing")
    seen = lists(folder, names)
    for key, value in seen.items():
        if value != listed[key]:
            raise Refused(f"{key}: {json.dumps(value)} instead of {json.dumps(listed[key])}")
    return len(listed["files"])


def main():
    folder = Path(sys.argv[1])
    try:
        if sys.argv[2:] == ["--propose"]:
            names = present(folder)
            ours = json.loads((folder / "SOURCES.json").read_text(encoding="utf-8"))["ours"]
            hashes = {name: digest(folder / name, name) for name in names}
            print(json.dumps(dict(files={name: hashes[name] for name in names if name not in ours},
                                  ours={name: hashes[name] for name in names if name in ours}, **lists(folder, names)),
                             indent=2))
        else:
            print(f"{check(folder)} foreign files are as they were read")
    except Refused as refused:
        raise SystemExit(f"Foreign code: {refused}") from None


if __name__ == "__main__":
    main()
