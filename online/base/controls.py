"""Change one rule at a time in disposable copies of the proved libraries."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "realm/checks"))
import controls as shared

# Function, original text, replacement. Each edit below should break the
# exact result clause unless another goal is named.
LIBRARIES = {
    "frames": (("permitted", "code < 1000", "code <= 999"), {
        "allow-reserved-close": ("permitted", "code < 1004", "code < 1005"),
        "exclude-first-private": ("permitted", "code < 3000", "code <= 3000"),
        "allow-five-thousand": ("permitted", "code < 5000", "code <= 5000"),
        "drop-mask-bit": ("unmask", "byte ^ key", "byte ^ (key & 127)"),
        "short-length": ("extra", "tag < 126", "tag <= 126"),
        "four-byte-length": ("extra", "else { 8 }", "else { 4 }"),
    }),
    "packets": (("separator", "30", "0x1e"), {
        "line-break": ("separator", "30", "10"),
        "probe-as-ping": ("mark", 'b"2probe"', 'b"2"'),
        "missing-engine-mark": ("mark", 'b"42"', 'b"2"'),
        "disconnect-as-close": ("mark", 'b"41"', 'b"1"'),
        "refusal-as-ack": ("mark", 'b"44"', 'b"43"'),
        "missing-prefix": ("push_all", "out.extend_from_slice(prefix);", ""),
    }),
    "sha": (("round", "rotr(a, 27)", "rotr(a, 32 - 5)"), {
        "round-rotation": ("round", "rotr(b, 2)", "rotr(b, 30)"),
        "repeat-word": ("four", "w[3]", "w[2]"),
        "skip-rotation": ("next", "rotr(a ^ b ^ c ^ d, 31)", "a ^ b ^ c ^ d"),
        "old-schedule": ("slide", "next(a,", "next(w[0],"),
        "lost-previous-block": ("add", "e.wrapping_add(j)", "j"),
        "little-endian": ("bytes", "e.to_be_bytes()", "e.to_le_bytes()"),
        "wrong-selection": ("mix", "d ^ (b & (c ^ d))", "c ^ (b & (c ^ d))"),
        "reversed-input": ("words", "[*a0, *a1, *a2, *a3]", "[*a3, *a2, *a1, *a0]"),
    }),
    "base64": (("letter", "value % 64", "value % 0x40"), {
        "last-letter": ("letter", "value % 64", "value % 63"),
        "low-pair": ("push_base64", "*a % 4 * 16)", "*a % 4 * 8)"),
        "short-tail": ("push_base64", "*b % 16 * 4)", "*b % 16 * 2)"),
        "misplaced-bits": ("push_base64", "*c / 64", "*c / 128"),
        "repeat-second-byte": ("push_base64", "letters, *c)", "letters, *b)"),
        "extra-padding": ("push_base64", "[] => {}", "[] => out.push(b'=')"),
        "missing-last-index": ("value", "0..64u8", "0..63u8"),
        "accept-spare-bits": ("read_base64", "again.as_slice() == text", "again.len() == text.len()"),
    }),
    "json": (("push_escaped", "low < 10", "low <= 9"), {
        "nonfinite-as-zero": ("push_number", 'b"null"', 'b"0"'),
        "negative-zero": ("push_number", "value.to_bits() >", "value.to_bits() >="),
        "early-exponent": ("push_digits", "place - end < 6", "place - end < 5"),
        "missing-plus": ("push_exponent", "out.push(sign);", "if sign == b'-' { out.push(sign); }"),
        "decimal-comma": ("push_pointed", "b'.'", "b','"),
        "raw-control": ("push_escaped", "0..=31", "0..=30"),
        "capital-hex": ("push_escaped", "b'a'", "b'A'"),
        "escaped-slash": ("push_escaped", "_ => out.push(byte)", r"""b'/' => push_all(out, b"\\/"), _ => out.push(byte)"""),
    }),
    "jwt": (("claims_of", "seconds(now) >= *end", "*end <= seconds(now)"), {
        "late-expiry": ("claims_of", "seconds(now) >= *end", "seconds(now) > *end"),
        "wrong-account": ("claims_of", '"accountId"', '"playerId"'),
        "lost-season": ("claims_of", 'field(payload, "seasonId")', "None"),
        "missing-token-name": ("claims_of", 'field(payload, "jti")', "None"),
        "wrong-expiry-field": ("claims_of", 'payload.get("exp")', 'payload.get("iat")'),
        "wrong-name": ("claims_of", '"username"', '"name"'),
        "missing-signature-separator": ("signed", "token.push(b'.');\n    push_base64(&mut token, &signature", "push_base64(&mut token, &signature"),
        "wrong-alphabet": ("signed", "&signature, &URL", "&signature, &base64::BCRYPT"),
    }),
    "bcrypt": (("mixed", "x % 256", "x % 0x100"), {
        "wrong-table": ("mixed", "530 +", "274 +"),
        "reused-byte": ("mixed", "x / 256 % 256", "x % 256"),
        "repeated-subkey": ("enciphered", "state[17]", "state[16]"),
        "no-wrap": ("byte_at", "k % bytes.len()", "k.min(bytes.len() - 1)"),
        "one-round-short": ("push_block", "0..64usize", "1..64usize"),
        "swapped-halves": ("push_block", "block.0.to_be_bytes()", "block.1.to_be_bytes()"),
        "wrong-byte-order": ("push_block", "block.1.to_be_bytes()", "block.1.to_le_bytes()"),
        "omit-final-key": ("enciphered", "left ^ state[16]", "left"),
    }),
}

# These are expected to pass the panic checks and fail an existing unit test.
API_TESTS = {
    "accept-extra-path": ("routes", "parts.next().is_none()", "true", "no_route_hides_another"),
    "wrong-status": ("routes", '401, "UNAUTHORIZED"', '403, "UNAUTHORIZED"', "guards_come_before_fields"),
    "early-refusal": ("routes", "if route.state_first", "if !route.state_first",
                      "nine_routes_look_at_the_state_before_they_refuse_the_fields"),
    "first-duplicate": ("check", "last.2 = value;", "", "object_order_and_repeated_keys"),
    "missing-required": ("check", 'String::from("Required")', 'String::from("Missing")',
                         "all_wrong_fields_are_named_in_order"),
    "allow-single-letter-domain": ("text", "last.len() >= 2", "last.len() >= 1", "addresses_of_mail"),
    "lost-trim": ("check", "String::from(trimmed(&value))", "String::from(value.as_str())", "pagination_and_filter_order"),
    "ordinary-signup-error": ("heads/boss", '500, "BOSS_SIGNUP_FAILED"', '400, "BOSS_SIGNUP_FAILED"',
                              "mixed_source_errors_keep_the_first_parse_and_the_route_envelope"),
}


def api_tests(parent):
    targets = {}
    for name, (module, old, new, test) in API_TESTS.items():
        package = shared.package(parent, "realm/api", name, [])
        src = ROOT / package / "src"
        path = src / (module + ".rt")
        original = path.read_text()
        if original.count(old) != 1:
            raise ValueError(f"Expected one edit for {name}")
        path.write_text(original.replace(old, new))
        # Run only the intended test in each copy. A different failure in
        # the same suite must not count as evidence for this rule.
        tests = src / "tests.rt"
        suite = tests.read_text()
        declaration = f"fn {test}()"
        if suite.count("#[test]\n" + declaration) != 1:
            raise ValueError(f"Expected one test named {test}")
        single = suite.replace("#[test]\n", "")
        tests.write_text(single.replace(declaration, "#[test]\n" + declaration))
        targets[f"//{package}:api_test"] = test
    events = parent / "events.json"
    run = subprocess.run([*shared.BAZEL, "test", "--keep_going", "--jobs=3",
                          f"--build_event_json_file={events}", *targets], cwd=ROOT)
    if run.returncode != 3:
        raise ValueError(f"Expected failed API tests, got exit {run.returncode}")
    failed = set()
    with events.open() as stream:
        for event in map(json.loads, stream):
            if event.get("testSummary", {}).get("overallStatus") == "FAILED":
                failed.add(event["id"]["testSummary"]["label"])
    if failed != targets.keys():
        raise ValueError(f"Unexpected API test results for {failed ^ targets.keys()}")
    for target, test in targets.items():
        print(f"PASS {target}, refused by {test}")


def check_api():
    with TemporaryDirectory(prefix="api_controls_", dir=ROOT) as tmp:
        parent = Path(tmp)
        # The shared editor only changes functions in lib.rt. Lift the
        # predicate there in a disposable copy, including its specification.
        source = shared.package(parent, "realm/api", "predicate", [])
        lib = ROOT / source / "src/lib.rt"
        fields = lib.with_name("check.rt")
        text = fields.read_text()
        start = text.index("#[total]\nfn refinement(")
        end = text.index("\n}", start) + 2
        lib.write_text(lib.read_text() + "\n" + text[start:end] + "\n")
        fields.write_text(text[:start] + "use crate::refinement;" + text[end:])
        alternate = ("refinement", "!broken && failed", "failed && !broken")
        faults = {
            "refine-broken": ("refinement", "!broken && failed", "failed"),
            "ignore-failure": ("refinement", "!broken && failed", "!broken"),
        }
        shared.verify(source, "api", faults, alternate, expected)
        api_tests(parent)


def expected(name):
    goal = "returns-clause-exact"
    # A different claim can also change which early return is taken.
    if name == "wrong-expiry-field":
        return ["returns-else-get-clause-exact", "returns-then-seconds-end-clause-exact", goal], []
    if name == "wrong-name":
        return ["returns-in_err-field-3-clause-exact", goal], []
    if name == "accept-spare-bits":
        goal = "returns-clause-sound"
    if name == "missing-last-index":
        goal = "loop-i-init"
    if name in ("misplaced-bits", "repeat-second-byte"):
        goal = "loop-rest-preserved"
    if name == "one-round-short":
        goal = "loop-_turn-init"
    if name == "nonfinite-as-zero":
        goal = "returns-else-digits_of-clause-exact"
    examples = {"allow-reserved-close", "exclude-first-private", "line-break",
                "refine-broken", "ignore-failure", "wrong-selection"}
    return [goal], [goal] if name in examples else []


def check(area):
    if area == "api":
        check_api()
    else:
        alternate, faults = LIBRARIES[area]
        shared.verify("realm/" + area, area, faults, alternate, expected)


if __name__ == "__main__":
    for area in sys.argv[1:] or [*LIBRARIES, "api"]:
        check(area)
