"""python3 -W ignore realm/checks/bcrypt_replay.py PROBE [COUNT]

Compare hashes with the C library's crypt, an implementation of its own. It stops at a zero byte, so check embedded zeros by comparing equivalent 72-byte password streams. Then ask whether each hash belongs to its password and to a changed one.
"""

import crypt
import json
import random
import subprocess
import sys

LETTERS = "./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
probe, count = sys.argv[1], int((sys.argv + ["300"])[2])
make = random.Random(20261226)


def base64(raw):
    bits = "".join(f"{byte:08b}" for byte in raw)
    bits += "0" * (-len(bits) % 6)
    return "".join(LETTERS[int(bits[i:i + 6], 2)] for i in range(0, len(bits), 6))


def ask(lines):
    run = subprocess.run([probe], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    return run.stdout.splitlines()


assert crypt.crypt("a", "$2a$06$m0CrhHm10qJ3lXRY.5zDGO") == "$2a$06$m0CrhHm10qJ3lXRY.5zDGO3rS2KdeeWLuGmsfGlMfOxih58VYVfxe"
lines, expected = [], []
for i in range(count):
    size = i if i <= 80 else make.choice([0, 1, 16, 55, 71, 72, 73, 80, make.randrange(120)])
    alphabet = make.choice(["ab1", "aZ~ !", "aé€😀"])
    password = "".join(make.choice(alphabet) for _ in range(size))
    salt = bytes(make.randrange(256) for _ in range(16))
    cost = make.choice([4, 4, 4, 5, 6])
    stored = crypt.crypt(password, f"$2b${cost:02}${base64(salt)}")
    raw = password.encode().hex()
    lines += [f"HASH\t{raw}\t{salt.hex()}\t{cost}", f"MATCH\t{raw}\t{stored}", f"MATCH\t{raw}\t{stored.replace('$2b$', '$2a$')}"]
    expected += [stored, "true", "true"]
    # A letter more or less counts only within the first 72 bytes, the zero byte at the end included.
    for other in (password + "x", password[:-1]):
        same = (other.encode() + b"\0")[:72] == (password.encode() + b"\0")[:72]
        lines.append(f"MATCH\t{other.encode().hex()}\t{stored}")
        expected.append(str(same).lower())
# Repeating a shorter password including its terminator gives the same first 72 bytes.
for text in ("", "abc", "pocket"):
    salt = bytes(make.randrange(256) for _ in range(16))
    stored = crypt.crypt(text, "$2b$10$" + base64(salt))
    repeated = ((text.encode() + b"\0") * 72)[:72]
    lines += [f"HASH\t{repeated.hex()}\t{salt.hex()}\t10", f"MATCH\t{repeated.hex()}\t{stored}"]
    expected += [stored, "true"]
got = ask(lines)
assert len(got) == len(expected), (len(got), len(expected))
wrong = [case for case in zip(lines, expected, got) if case[1] != case[2]]
for case in wrong[:5]:
    print("different at case", lines.index(case[0]) + 1, file=sys.stderr)
print(json.dumps({"cases": len(lines), "passwords": count + 3, "different": len(wrong)}))
sys.exit(bool(wrong))
