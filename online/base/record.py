"""Turn one successful comparison's stdout into a reproducible JSON record."""
import json
import re
import sys


def record(area, raw):
    if area in ("json", "api", "bcrypt", "pi_words"):
        return raw
    if area == "jwt":
        # Replacing a random character occasionally picks that same character.
        # Every verdict was checked, but only the combined count is repeatable.
        data = json.loads(raw)
        accepted, refused = data.pop("accepted"), data.pop("refused")
        if not (0 < accepted and 0 < refused and
                accepted + refused + data["issue"] + data["uuid"] == data["cases"]):
            raise ValueError("inconsistent JWT counts")
        data["checks"] = accepted + refused
    else:
        prefix = r"(?P<deliveries>\d+) deliveries\n" if area == "packets" else ""
        match = re.fullmatch(prefix + r"(?P<cases>\d+) native comparisons passed\n", raw)
        if not match:
            raise ValueError(f"unexpected {area} result")
        data = {key: int(value) for key, value in match.groupdict().items()}
    return json.dumps(data, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    sys.stdout.write(record(sys.argv[1], sys.stdin.read()))
