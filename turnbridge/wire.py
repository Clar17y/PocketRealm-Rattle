"""Direct wire-protocol and framing checks against a compiled turnbridge worker."""
from pathlib import Path
import os
import select
import struct
import subprocess
import sys
import time

TIMEOUT = 5.0
MAX_U32 = 4_294_967_295
MAX_ELAPSED = 31_536_000_999
MAX_LINE = 188


def f64_bits(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def row(*words) -> bytes:
    return ("\t".join(str(w) for w in words) + "\n").encode("ascii")


def reply(seq: int, status: int, pos: int, neg: int) -> bytes:
    return f"{seq}\t{status}\t{pos}\t{neg}\n".encode("ascii")


def run_worker(worker: Path, payload: bytes, *, args=(), timeout: float = TIMEOUT):
    return subprocess.run(
        [str(worker), *args],
        input=payload,
        capture_output=True,
        timeout=timeout,
        env={},
    )


def expect(worker: Path, label: str, payload: bytes, code: int, stdout: bytes, *, args=()):
    res = run_worker(worker, payload, args=args)
    if res.returncode != code or res.stdout != stdout or res.stderr != b"":
        raise AssertionError(
            f"{label}: expected rc={code} stdout={stdout!r} stderr=b'', "
            f"got rc={res.returncode} stdout={res.stdout!r} stderr={res.stderr!r}"
        )


def read_line_bounded(stream, timeout: float = TIMEOUT) -> bytes:
    fd = stream.fileno()
    deadline = time.monotonic() + timeout
    buf = bytearray()
    while not buf.endswith(b"\n"):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError(f"Timed out waiting for flushed reply; partial={bytes(buf)!r}")
        ready, _, _ = select.select([fd], [], [], remaining)
        if not ready:
            raise AssertionError(f"Timed out waiting for flushed reply; partial={bytes(buf)!r}")
        chunk = os.read(fd, 1)
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


def check_valid_rows(worker: Path) -> int:
    neg_zero = 0x8000_0000_0000_0000
    pos_max_f64 = 0x7FEF_FFFF_FFFF_FFFF
    neg_max_f64 = 0xFFEF_FFFF_FFFF_FFFF
    below_one = 0x3FEF_FFFF_FFFF_FFFF
    cases = [
        ("op1-forward-champ", row(1, 1, 0, 1000, 1, 99, 0, 0, 0), reply(1, 0, 2, 0)),
        ("op1-backward-0ms", row(22, 1, 1, 0, 1, 99, 0, 0, 0), reply(22, 0, 0, 0)),
        ("op1-backward-1ms", row(2, 1, 1, 1, 1, 99, 0, 0, 0), reply(2, 0, 0, 1)),
        ("op1-max-elapsed-fwd", row(3, 1, 0, MAX_ELAPSED, 0, 99, 0, 0, 0), reply(3, 0, 31_536_000, 0)),
        ("op1-max-seq-back", row(MAX_U32, 1, 1, MAX_ELAPSED, 1, 0, 0, 0, 0), reply(MAX_U32, 0, 0, 34_689_602)),
        ("op2-forward-carry", row(4, 2, 0, 1000, 1, 99, 0, 0, 0), reply(4, 0, 9, 0)),
        ("op2-backward-max", row(5, 2, 1, MAX_ELAPSED, 1, 0, 0, 0, 0), reply(5, 0, 90, 0)),
        ("op3-saturated-shortcut", row(6, 3, 64_800, 0, 1, 50_000, 1, 64_800, 99), reply(6, 0, 64_800, 0)),
        ("op3-over-cap-clamped", row(7, 3, 95_090, 0, 1, 10_000, 1, 95_040, 0), reply(7, 0, 95_040, 0)),
        ("op3-neg-u32-exceeds-u32", row(8, 3, 0, MAX_U32, 1, MAX_ELAPSED, 1, 1, 0), reply(8, 0, 0, 4_329_656_897)),
        ("op3-u32-cap-boundary", row(9, 3, MAX_U32, 0, 1, 1, 0, MAX_U32, 0), reply(9, 0, MAX_U32, 0)),
        ("op4-full-null", row(10, 4, 64_800, 0, 0, 64_800, 99, 0, 0), reply(10, 1, 0, 0)),
        ("op4-champ-carry", row(11, 4, 95_028, 0, 1, 95_040, 99, 0, 0), reply(11, 0, 11_000, 0)),
        ("op4-max-neg-wait", row(12, 4, 0, MAX_U32, 1, MAX_U32, 0, 0, 0), reply(12, 0, 7_809_031_446_000, 0)),
        ("op5-partial", row(13, 5, 100, 0, 30, 0, 0, 0, 0), reply(13, 0, 70, 0)),
        ("op5-exact-u32", row(14, 5, MAX_U32, 0, MAX_U32, 0, 0, 0, 0), reply(14, 0, 0, 0)),
        ("op5-neg-insufficient", row(15, 5, 0, 1, 1, 0, 0, 0, 0), reply(15, 1, 0, 0)),
        ("op5-zero-cost-error", row(16, 5, 100, 0, 0, 0, 0, 0, 0), reply(16, 2, 0, 0)),
        ("op5-zero-cost-on-neg", row(23, 5, 0, 5, 0, 0, 0, 0, 0), reply(23, 2, 0, 0)),
        ("op6-neg-zero", row(17, 6, neg_zero, 0, 0, 0, 0, 0, 0), reply(17, 0, 1, 0)),
        ("op6-fractional", row(18, 6, f64_bits(1.5), f64_bits(0.0), f64_bits(10.0), 0, 0, 0, 0), reply(18, 0, 0, 0)),
        ("op6-finite-extremes", row(19, 6, neg_max_f64, neg_max_f64, pos_max_f64, 0, 0, 0, 0), reply(19, 0, 1, 0)),
        ("op6-max-valid-83b", row(MAX_U32, 6, neg_max_f64, neg_max_f64, neg_max_f64, 0, 0, 0, 0), reply(MAX_U32, 0, 1, 0)),
        ("op6-inverted-bounds", row(24, 6, f64_bits(5.0), f64_bits(10.0), f64_bits(1.0), 0, 0, 0, 0), reply(24, 0, 0, 0)),
        ("op6-subnormal", row(20, 6, 1, 0, f64_bits(1.0), 0, 0, 0, 0), reply(20, 0, 0, 0)),
        ("op6-below-one", row(21, 6, below_one, 0, f64_bits(2.0), 0, 0, 0, 0), reply(21, 0, 0, 0)),
    ]
    for label, payload, expected in cases:
        expect(worker, label, payload, 0, expected)
    print(f"PASS {len(cases)} valid single-row checks across all six operations")
    return len(cases)


def check_malformed_rows(worker: Path) -> int:
    u32_over = MAX_U32 + 1
    u64_max = (1 << 64) - 1
    u64_over = 1 << 64
    pos_inf = 0x7FF0_0000_0000_0000
    neg_inf = 0xFFF0_0000_0000_0000
    qnan = 0x7FF8_0000_0000_0000
    snan = 0x7FF0_0000_0000_0001
    max_len_line = ("\t".join([str(u64_max)] * 9) + "\n").encode("ascii")
    assert len(max_len_line) - 1 == MAX_LINE

    cases = [
        # Framing, EOF, canonical numbers, delimiters, NUL, field count, length bounds
        ("empty-eof", b""),
        ("blank-line", b"\n"),
        ("missing-lf", b"1\t1\t0\t0\t0\t0\t0\t0\t0"),
        ("crlf", b"1\t1\t0\t0\t0\t0\t0\t0\t0\r\n"),
        ("leading-zero-seq", b"01\t1\t0\t0\t0\t0\t0\t0\t0\n"),
        ("leading-zero-op", b"1\t01\t0\t0\t0\t0\t0\t0\t0\n"),
        ("leading-zero-val", b"1\t1\t0\t01000\t0\t0\t0\t0\t0\n"),
        ("leading-zero-pad", b"1\t1\t0\t0\t0\t0\t0\t0\t00\n"),
        ("plus-prefix", b"+1\t1\t0\t0\t0\t0\t0\t0\t0\n"),
        ("minus-prefix", b"1\t1\t0\t-1\t0\t0\t0\t0\t0\n"),
        ("space-delimited", b"1 1 0 0 0 0 0 0 0\n"),
        ("trailing-space", b"1\t1\t0\t0\t0\t0\t0\t0\t0 \n"),
        ("leading-tab", b"\t1\t1\t0\t0\t0\t0\t0\t0\t0\n"),
        ("trailing-tab", b"1\t1\t0\t0\t0\t0\t0\t0\t0\t\n"),
        ("double-tab", b"1\t\t1\t0\t0\t0\t0\t0\t0\n"),
        ("alpha-digit", b"1\t1\t0\t1a\t0\t0\t0\t0\t0\n"),
        ("utf8-digit", "1\t1\t0\t\uff11\t0\t0\t0\t0\t0\n".encode("utf-8")),
        ("nul-in-word", b"1\t1\t0\x00\t0\t0\t0\t0\t0\t0\n"),
        ("nul-as-delim", b"1\x001\t0\t0\t0\t0\t0\t0\t0\n"),
        ("nul-leading", b"\x001\t1\t0\t0\t0\t0\t0\t0\t0\n"),
        ("nul-before-lf", b"1\t1\t0\t0\t0\t0\t0\t0\t0\x00\n"),
        ("too-few-1", b"1\n"),
        ("too-few-8", b"1\t1\t0\t0\t0\t0\t0\t0\n"),
        ("extra-col-10", b"1\t1\t0\t0\t0\t0\t0\t0\t0\t0\n"),
        ("exact-188-invalid-decode", max_len_line),
        ("exact-188-unterminated", max_len_line[:-1]),
        ("over-189-terminated", b"1" * (MAX_LINE + 1) + b"\n"),
        # Sequence, op code, and u32/u64 overflow
        ("seq-zero", row(0, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("seq-u32-overflow", row(u32_over, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("seq-u64-overflow", row(u64_over, 1, 0, 0, 0, 0, 0, 0, 0)),
        ("op-zero", row(1, 0, 0, 0, 0, 0, 0, 0, 0)),
        ("op-seven", row(1, 7, 0, 0, 0, 0, 0, 0, 0)),
        ("op-u32-overflow", row(1, u32_over, 0, 0, 0, 0, 0, 0, 0)),
        ("u64-overflow-exact-plus1", row(1, 6, u64_over, 0, 0, 0, 0, 0, 0)),
        ("u64-overflow-div10", row(1, 6, 18_446_744_073_709_551_620, 0, 0, 0, 0, 0, 0)),
        ("u64-overflow-20-nines", row(1, 6, 99_999_999_999_999_999_999, 0, 0, 0, 0, 0, 0)),
        ("u64-overflow-21-digits", row(1, 6, u64_max * 10, 0, 0, 0, 0, 0, 0)),
        # Op 1 & Op 2 bounds: back, elapsed, tier, carry, trailing padding
        ("op1-back-2", row(1, 1, 2, 0, 0, 0, 0, 0, 0)),
        ("op1-elapsed-over", row(1, 1, 0, MAX_ELAPSED + 1, 0, 0, 0, 0, 0)),
        ("op1-tier-2", row(1, 1, 0, 0, 2, 0, 0, 0, 0)),
        ("op1-carry-100", row(1, 1, 0, 0, 0, 100, 0, 0, 0)),
        ("op1-pad6", row(1, 1, 0, 0, 0, 0, 1, 0, 0)),
        ("op1-pad7", row(1, 1, 0, 0, 0, 0, 0, 1, 0)),
        ("op1-pad8", row(1, 1, 0, 0, 0, 0, 0, 0, 1)),
        ("op2-back-2", row(1, 2, 2, 0, 0, 0, 0, 0, 0)),
        ("op2-elapsed-over", row(1, 2, 0, MAX_ELAPSED + 1, 0, 0, 0, 0, 0)),
        ("op2-tier-2", row(1, 2, 0, 0, 2, 0, 0, 0, 0)),
        ("op2-carry-100", row(1, 2, 0, 0, 0, 100, 0, 0, 0)),
        ("op2-pad6", row(1, 2, 0, 0, 0, 0, 1, 0, 0)),
        ("op2-pad7", row(1, 2, 0, 0, 0, 0, 0, 1, 0)),
        ("op2-pad8", row(1, 2, 0, 0, 0, 0, 0, 0, 1)),
        # Op 3 bounds: pos/neg u32 & exclusivity, back, elapsed, tier, cap, carry
        ("op3-pos-over", row(1, 3, u32_over, 0, 0, 0, 0, 1, 0)),
        ("op3-neg-over", row(1, 3, 0, u32_over, 0, 0, 0, 1, 0)),
        ("op3-both-signed", row(1, 3, 1, 1, 0, 0, 0, 1, 0)),
        ("op3-back-2", row(1, 3, 0, 0, 2, 0, 0, 1, 0)),
        ("op3-elapsed-over", row(1, 3, 0, 0, 0, MAX_ELAPSED + 1, 0, 1, 0)),
        ("op3-tier-2", row(1, 3, 0, 0, 0, 0, 2, 1, 0)),
        ("op3-cap-zero", row(1, 3, 0, 0, 0, 0, 0, 0, 0)),
        ("op3-cap-over", row(1, 3, 0, 0, 0, 0, 0, u32_over, 0)),
        ("op3-carry-100", row(1, 3, 0, 0, 0, 0, 0, 1, 100)),
        # Op 4 bounds: pos/neg u32 & exclusivity, tier, cap, carry, padding
        ("op4-pos-over", row(1, 4, u32_over, 0, 0, 1, 0, 0, 0)),
        ("op4-neg-over", row(1, 4, 0, u32_over, 0, 1, 0, 0, 0)),
        ("op4-both-signed", row(1, 4, 1, 1, 0, 1, 0, 0, 0)),
        ("op4-tier-2", row(1, 4, 0, 0, 2, 1, 0, 0, 0)),
        ("op4-cap-zero", row(1, 4, 0, 0, 0, 0, 0, 0, 0)),
        ("op4-cap-over", row(1, 4, 0, 0, 0, u32_over, 0, 0, 0)),
        ("op4-carry-100", row(1, 4, 0, 0, 0, 1, 100, 0, 0)),
        ("op4-pad7", row(1, 4, 0, 0, 0, 1, 0, 1, 0)),
        ("op4-pad8", row(1, 4, 0, 0, 0, 1, 0, 0, 1)),
        # Op 5 bounds: pos/neg/cost u32 & exclusivity, padding
        ("op5-pos-over", row(1, 5, u32_over, 0, 1, 0, 0, 0, 0)),
        ("op5-neg-over", row(1, 5, 0, u32_over, 1, 0, 0, 0, 0)),
        ("op5-both-signed", row(1, 5, 1, 1, 1, 0, 0, 0, 0)),
        ("op5-cost-over", row(1, 5, 10, 0, u32_over, 0, 0, 0, 0)),
        ("op5-pad5", row(1, 5, 10, 0, 1, 1, 0, 0, 0)),
        ("op5-pad6", row(1, 5, 10, 0, 1, 0, 1, 0, 0)),
        ("op5-pad7", row(1, 5, 10, 0, 1, 0, 0, 1, 0)),
        ("op5-pad8", row(1, 5, 10, 0, 1, 0, 0, 0, 1)),
        # Op 6 bounds: non-finite binary64 bit patterns and padding
        ("op6-amount-pos-inf", row(1, 6, pos_inf, 0, 0, 0, 0, 0, 0)),
        ("op6-amount-neg-inf", row(1, 6, neg_inf, 0, 0, 0, 0, 0, 0)),
        ("op6-amount-qnan", row(1, 6, qnan, 0, 0, 0, 0, 0, 0)),
        ("op6-low-pos-inf", row(1, 6, 0, pos_inf, 0, 0, 0, 0, 0)),
        ("op6-low-neg-inf", row(1, 6, 0, neg_inf, 0, 0, 0, 0, 0)),
        ("op6-low-snan", row(1, 6, 0, snan, 0, 0, 0, 0, 0)),
        ("op6-high-pos-inf", row(1, 6, 0, 0, pos_inf, 0, 0, 0, 0)),
        ("op6-high-neg-inf", row(1, 6, 0, 0, neg_inf, 0, 0, 0, 0)),
        ("op6-high-u64max-nan", row(1, 6, 0, 0, u64_max, 0, 0, 0, 0)),
        ("op6-pad5", row(1, 6, 0, 0, 0, 1, 0, 0, 0)),
        ("op6-pad6", row(1, 6, 0, 0, 0, 0, 1, 0, 0)),
        ("op6-pad7", row(1, 6, 0, 0, 0, 0, 0, 1, 0)),
        ("op6-pad8", row(1, 6, 0, 0, 0, 0, 0, 0, 1)),
    ]
    for label, payload in cases:
        expect(worker, label, payload, 1, b"")

    # Extra CLI argument rejected even when stdin is a valid row.
    expect(worker, "extra-arg", row(1, 1, 0, 0, 0, 0, 0, 0, 0), 1, b"", args=("extra",))
    total = len(cases) + 1
    print(f"PASS {total} malformed, overflow, range, padding, f64 and CLI-arg rejections")
    return total


def check_sessions_and_streaming(worker: Path) -> int:
    passed = 0

    # 1. Multi-request session spanning all six operations.
    reqs = [
        (row(101, 1, 0, 1000, 1, 99, 0, 0, 0), reply(101, 0, 2, 0)),
        (row(102, 2, 1, 1, 1, 0, 0, 0, 0), reply(102, 0, 90, 0)),
        (row(103, 3, 64_800, 0, 1, 1, 0, 64_800, 0), reply(103, 0, 64_800, 0)),
        (row(104, 4, 64_800, 0, 0, 64_800, 0, 0, 0), reply(104, 1, 0, 0)),
        (row(105, 5, 10, 0, 0, 0, 0, 0, 0), reply(105, 2, 0, 0)),
        (row(106, 6, f64_bits(5.0), f64_bits(1.0), f64_bits(10.0), 0, 0, 0, 0), reply(106, 0, 1, 0)),
    ]
    expect(
        worker,
        "multi-all-six",
        b"".join(r for r, _ in reqs),
        0,
        b"".join(out for _, out in reqs),
    )
    passed += 1

    # 2. Malformed first row followed by valid suffix: nothing emitted.
    malformed = row(103, 1, 0, 0, 0, 100, 0, 0, 0)
    suffix = reqs[5][0]
    expect(worker, "malformed-first-then-valid", malformed + suffix, 1, b"")
    passed += 1

    # 3. Valid prefix -> malformed middle row -> valid suffix: only prefix emitted.
    prefix = reqs[0][0] + reqs[1][0]
    prefix_out = reqs[0][1] + reqs[1][1]
    expect(worker, "prefix-malformed-suffix", prefix + malformed + suffix, 1, prefix_out)
    passed += 1

    # 4. Valid prefix -> valid unterminated suffix (EOF mid-line): only prefix emitted.
    expect(worker, "prefix-unterminated-eof", reqs[0][0] + reqs[1][0][:-1], 1, reqs[0][1])
    passed += 1

    # 5. Per-request flush before waiting for more (interactive pipe, stdin stays open).
    proc = subprocess.Popen(
        [str(worker)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={},
    )
    try:
        for req_line, expected_line in reqs[:3]:
            proc.stdin.write(req_line)
            proc.stdin.flush()
            got = read_line_bounded(proc.stdout)
            if got != expected_line:
                raise AssertionError(f"streaming-flush: expected {expected_line!r}, got {got!r}")
        proc.stdin.close()
        rc = proc.wait(timeout=TIMEOUT)
        err = proc.stderr.read()
        if rc != 0 or err != b"":
            raise AssertionError(f"streaming-flush exit: rc={rc} stderr={err!r}")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=TIMEOUT)
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            if pipe and not pipe.closed:
                pipe.close()
    passed += 1

    # 6. Oversized unterminated input (>188 bytes) rejected BEFORE EOF (stdin kept open).
    for label, prefix_req, prefix_reply in [
        ("oversized-unterminated-before-eof", b"", b""),
        ("prefix-then-oversized-before-eof", reqs[0][0], reqs[0][1]),
    ]:
        proc = subprocess.Popen(
            [str(worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={},
        )
        try:
            if prefix_req:
                proc.stdin.write(prefix_req)
                proc.stdin.flush()
                got = read_line_bounded(proc.stdout)
                if got != prefix_reply:
                    raise AssertionError(f"{label}: expected prefix {prefix_reply!r}, got {got!r}")
            proc.stdin.write(b"1" * (MAX_LINE + 1))
            proc.stdin.flush()
            # Do NOT close stdin: worker must reject immediately on the 189th byte.
            rc = proc.wait(timeout=TIMEOUT)
            rest = proc.stdout.read()
            err = proc.stderr.read()
            if rc != 1 or rest != b"" or err != b"":
                raise AssertionError(f"{label}: expected rc=1 rest=b'' stderr=b'', got rc={rc} rest={rest!r} stderr={err!r}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=TIMEOUT)
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe and not pipe.closed:
                    pipe.close()
        passed += 1

    print(f"PASS {passed} multi-request, flush, prefix-isolation and pre-EOF oversize checks")
    return passed


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 -B turnbridge/wire.py /absolute/path/to/worker", file=sys.stderr)
        return 2
    worker = Path(sys.argv[1])
    if not worker.is_absolute() or not worker.is_file() or not os.access(worker, os.X_OK):
        print(f"Expected absolute path to executable worker: {worker}", file=sys.stderr)
        return 2

    total = 0
    total += check_valid_rows(worker)
    total += check_malformed_rows(worker)
    total += check_sessions_and_streaming(worker)
    print(f"TOTAL PASS {total} live worker wire checks")
    print(
        "SCOPE: exercises compiled worker CLI/framing/parser/decoder/dispatch boundaries only; "
        "exhaustive comparative JS parity, TypeScript adapter lifecycle, service flows and proof "
        "obligations are verified separately."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
