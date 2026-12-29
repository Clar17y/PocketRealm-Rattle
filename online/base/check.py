"""Rebuild the report from the saved comparison results and check every byte."""
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from realm.field.results.check import read, require

AREAS = ("json", "api", "jwt", "bcrypt", "base64", "sha", "frames", "packets")
ORIGINAL = "https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src"
RECORDS = "bec9382f2f789a537bf5ba4cbcef223fcb7bcdc8711dc2fbd84091fe1105bc74"


def results(folder):
    names = (*AREAS, "pi_words")
    require({p.stem for p in folder.glob("*.json")} == set(names), "comparison files")
    # Bind even the individual refusal codes that are not printed in the table.
    digest = sha256()
    for name in names:
        digest.update((folder / f"{name}.json").read_bytes())
    require(digest.hexdigest() == RECORDS, "comparison records changed")
    data = {name: read(name, folder) for name in names}
    for name in ("json", "api", "jwt", "bcrypt"):
        require(data[name]["different"] == 0, f"{name} differences")
    api = data["api"]
    require(sum(api["codes"].values()) == api["compared"], "refusal counts")
    require(0 < api["deferred"] <= api["needsState"], "deferred refusals")
    require(sum(api[k] for k in ("compared", "rules", "needsState", "unreadable")) == api["requests"],
            "recorded requests")
    require(sum(data["json"]["coverage"].values()) == data["json"]["cases"], "JSON cases")
    jwt = data["jwt"]
    require(jwt["issue"] + jwt["checks"] + jwt["uuid"] == jwt["cases"], "token cases")
    return data


def report(data):
    api, jwt, bcrypt = data["api"], data["jwt"], data["bcrypt"]
    coverage = data["json"]["coverage"]
    source = HERE.parents[1] / "realm/api/src"
    heads = (source / "heads.rt").read_text(encoding="utf8").split("checks! {", 1)[1].split("}", 1)[0]
    checks = len(set(re.findall(r"\w+::\w+", heads)))
    tests = (source / "tests.rt").read_text(encoding="utf8").count("#[test]")
    clauses = sum(len(re.findall(r"^ +ensures \w+ ", path.read_text(encoding="utf8"), re.M))
                  for path in source.rglob("*.rt") if path.name != "tests.rt")
    return f"""# What a server can decide before it asks the game

A player sends a travel request with an empty JSON object (`{{}}`). The [original route][go] asks the player
to sign in first. For a signed-in player in an active season, it can report the missing destination.
The [request tests](../../realm/api/src/tests.rt) check both answers with the sender supplied.
The caller checks the season.

[go]: {ORIGINAL}/routes/zones.ts

These {len(AREAS)} libraries read requests, check credentials and write replies and live messages. The [online server](../server/REPORT.md) is built on them and has a report of its own. The proofs check the rules linked below under the language's resource assumptions. The [comparisons](../../realm/checks/) test whether those rules match examples from outside the libraries.

## What matched

| Library | Proved | Compared | Limits of the check |
| --- | --- | --- | --- |
| [JSON](../../realm/json/CONTRACT.md) | Reading, writing, termination and last matching name | {data['json']['cases']:,} cases against Node and the stated input limits | The request code's ordering of numeric and repeated names is tested |
| [Requests](../../realm/api/CONTRACT.md) | No panics, refinement after type errors and a length condition for Discord codes | {api['routes']:,} routes, {api['requests']:,} recorded requests before exclusions and {api['generated']:,} generated cases | Routing, field checks, defaults and error order are tested |
| [Tokens](../../realm/jwt/CONTRACT.md) | Signed bytes, claims and expiry in both directions within the size limits | Node HMAC and JavaScript, {jwt['issue']:,} tokens issued, {jwt['checks']:,} checks and {jwt['uuid']:,} UUIDs | UUID spelling is tested. Revocation belongs to the caller |
| [Passwords](../../realm/bcrypt/CONTRACT.md) | Hash and match against the specified algorithm | {bcrypt['cases']:,} cases for {bcrypt['passwords']:,} passwords using system crypt | Embedded zeros use equivalent byte streams. The {data['pi_words']['words']:,} starting words agree with an integer calculation whose real-number error bound is unproved |
| [Base64](../../realm/base64/CONTRACT.md) | Exact output and acceptance of canonical text for distinct alphabets | {data['base64']['cases']:,} encodings and round trips against Node with alphabet substitution | The comparison samples valid inputs |
| [Handshake](../../realm/sha/CONTRACT.md) | SHA-1 digest including padding | {data['sha']['cases']:,} digest and opening-key cases using Node crypto, a separate digest calculation and invalid keys | Key validation and the composed handshake reply are tested |
| [Frames](../../realm/frames/CONTRACT.md) | Masking a byte, length width and close codes | {data['frames']['cases']:,} cases against a separate reader that sees the whole buffer | Fragmentation, errors and wire bytes are tested |
| [Packets](../../realm/packets/CONTRACT.md) | Type marks, separator and appending a JSON body | {data['packets']['cases']:,} cases including {data['packets']['deliveries']:,} recorded deliveries | The recordings hold decoded events, so their text was rebuilt, read and written again. Event formatting, parsing and joining batches are tested. No session ran |

The [records](results/) show no differences among the cases checked. Of the recorded requests, {api['compared']:,}
matched the exact refusal status and JSON. For {api['rules']:,} the check compared the route and input variant or
confirmed that no route matched. For {api['needsState']:,} the answer depended on state. In {api['deferred']:,} of these
the probe checked that a field error waited for the game to check the player's locks. Another {api['unreadable']:,}
were handled before field checks. No later game answer was compared.

The [route table](../../realm/api/src/routes.rt) shares {checks} field checks. The request library has
{tests} unit tests and {clauses} result clauses. One clause specifies when a type error suppresses a refinement.
The other requires eight bytes when the Discord code length check succeeds.
Node supplies the fixture's account role or bot identity. The probe matches the route before decoding
address fields and parses queries and ordinary JSON. The Stripe webhook bypasses JSON field parsing.
The [server](../../realm/online/app/src/entry.rt) checks credentials, raw signatures and timers separately.

The [schema reader](../../realm/checks/api_schemas.mjs) reads the pinned TypeScript as text.
The [generated cases](../../realm/checks/api_boundaries.mjs) check converted values, refusal status and code,
or the absence of a matching route. They cover {api['bounds']:,} bounds, {api['omitted']:,} field omissions,
{api['defaults']:,} field defaults and {api['objectDefaults']:,} object defaults.
The expected handlers and some rules are [listed by hand](../../realm/checks/api_routes.txt).

## Details that affect clients

The original [signs both kinds of token with the same key]({ORIGINAL}/middleware/auth.ts#L134-L149). Its [sign-in check]({ORIGINAL}/middleware/auth.ts#L81-L104) does not distinguish a refresh token from an access token. The [library test](../../realm/jwt/src/tests.rt) accepts both recorded kinds while valid. This says nothing about whether a session is still active.

The [original writes JSON through Express]({ORIGINAL}/app.ts). When equally short decimal spellings are equally near, Node chooses the one ending in an even digit. The [number writer](../../realm/json/src/lib.rt) makes that choice explicitly. The [JSON comparison](../../realm/checks/json_replay.mjs) covers {coverage['number']:,} numbers, {coverage['text']:,} texts, {coverage['read']:,} reads and {coverage['members']:,} object conversions. It rejects malformed UTF-8 and lone surrogate halves and applies the library's nesting limit.

## Where a client may see a difference

Paths are case-sensitive here. The request code treats `page[]` and `page` as different names. A support ticket's URL gets a simpler check than a browser gives it. The token reader requires the exact header and an expiry. JSON with more than 32 lists or objects inside of each other is refused, and so is half of a surrogate pair. Events require a text name. The original packages may accept mixed-case paths, single-item query lists, other signed headers, tokens without an expiry or numeric event names. They may replace malformed text or reject additional URL hosts.

We used the original's [recordings](../reference/README.md) and source files. We did not run `Zod`, `jsonwebtoken`,
`bcrypt` or `Socket.IO` from the original. HTTP error handling, unsolicited pongs, empty session IDs and transport
upgrades are outside these libraries. The packet comparison lists six event names it expects `socket.io-parser`
version `4.2.6` to refuse. Nothing here measures speed or proves constant time.

## Repeat the checks

Follow the [build instructions](../../README.md) on Linux with Python's `crypt` module and a system library that supports bcrypt. Run `bash scripts/verify-online.sh` at the repository root. It checks the pins, builds with proofs, runs tests and probes, compares the printed records byte for byte and tries [deliberate faults](controls.py) in temporary copies. API examples that pass the panic checks must fail the named unit tests.

The [record writer](record.py) turns plain success lines into JSON. Each token run draws fresh cases. A random edit can leave a token unchanged, so the record combines accepted and refused checks after the driver compares each answer. Run `python3 -B online/base/check.py` to check just the saved records and this report.
"""


def check(root=HERE):
    expected = report(results(root / "results")).encode()
    require((root / "REPORT.md").read_bytes() == expected, "report differs from recorded results")


if __name__ == "__main__":
    check()
