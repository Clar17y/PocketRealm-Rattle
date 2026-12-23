"""Optional independent compiler comparison with Arm Optimized Routines v23.01."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

DATA = ROOT / "ordered/power"
SOURCES = {
    "pow.c": "f1cf5dc6462e2f18b90ddedb918b77b5f0b420c38e57a00f993f813838947da2",
    "pow_log_data.c": "d28818bd95355e6854766a3818a6ec0866f7afcef592fe1e836d05d3f465392e",
    "exp_data.c": "6c93f800d0d3fdbbc8a1c3a623043800ffc3cd9306c6cfc98351e66be75799a3",
    "math_config.h": "8fcde1b1c5f64f7a624b398639b33215f5e76c1ab5be55e3d26b011e51c3bfb1",
    "math_err.c": "202a5f0b4983da16567bf707b8da02f9c1aa84bfaf1e9e2931009153b4a86676",
}
DRIVER = r"""
#include "math_config.h"
#include <inttypes.h>
#include <stdio.h>

int main(void) {
    uint64_t base, exponent, expected;
    unsigned rows = 0, original = 0, specialized = 0;
    while (scanf("%" SCNu64 "%" SCNu64 "%" SCNu64, &base, &exponent, &expected) == 3) {
        double x = asdouble(base), y = asdouble(exponent);
        double result = pow(x, y);
        rows++;
        original += asuint64(result) != expected;
        specialized += asuint64(y == 2.0 ? x * x : result) != expected;
    }
    if (!feof(stdin)) return 1;
    printf("%u %u %u\n", rows, original, specialized);
    return 0;
}
"""


def scalars(directory,contract):
    """Check the selected coefficients in their operand order, including both uses of Shift."""
    log = (directory / "pow_log_data.c").read_text()
    exp = (directory / "exp_data.c").read_text()

    def word(expression):
        value,*factors = expression.strip().split(" * ")
        x = float.fromhex(value)
        for factor in factors:
            x *= 128 if factor=="N" else int(factor)
        return pack(">d",x).hex()

    def field(text,name):
        return word(text.split("."+name+" = ",1)[1].split(",",1)[0])

    def coefficients(text,branch):
        block = text.split(branch+"\n",1)[1].split("#",1)[0]
        return [word(line.rstrip(",")) for line in block.splitlines() if line.startswith(("0x","-0x"))]

    a = coefficients(log,"#if N == 128 && POW_LOG_POLY_ORDER == 8")
    c = coefficients(exp,"#elif N == 128 && EXP_POLY_ORDER == 5 && !EXP_POLY_WIDE")
    small = exp.split("#elif N == 128\n",1)[1].split("#",1)[0]
    shift = field(exp.split("#if EXP_USE_TOINT_NARROW",1)[1].split("#else",1)[1],"shift")
    expected = {
        "series": [a[2],a[1],a[4],a[3],a[6],a[5]],
        "log_parts": [word("-0x1p0"),field(log,"ln2hi"),field(log,"ln2lo"),a[0]],
        "shifted": [field(exp,"invln2N"),shift],
        "residual": [shift,field(small,"negln2hiN"),field(small,"negln2loN")],
        "correction": [c[1],c[0],c[3],c[2]],
    }
    for name,words in expected.items():
        stage = contract.split("abbrev pub "+name+" :",1)[1].split("\n\n",1)[0]
        if re.findall(r"lit 0x([0-9a-f]{16})",stage)!=words:
            raise ValueError(f"Unexpected scalar in {name}")
    # Seven log coefficients, four exp coefficients, four split constants, multiplier and shift.
    return len(a)+len(c)+6


def tables(directory,contract):
    # Read the hexadecimal literals directly and check the chosen 128-entry branches.
    logs = (directory / "pow_log_data.c").read_text()
    rows = [pack(">d",float.fromhex(field)).hex()
            for line in re.findall(r"^A\((.+)\)",logs,re.MULTILINE) for field in line.split(",")]
    exp = (directory / "exp_data.c").read_text().rsplit("#elif N == 128\n",1)[1].split("#")[0]
    for row in exp.strip().splitlines():
        rows.extend(f"{int(word,16):016x}" for word in reversed(re.findall(r"0x[0-9a-f]+",row)))
    contract = contract.split("abbrev pub word")[0]
    if len(rows)!=640 or re.findall(r"0x([0-9a-f]{16})",contract)!=rows:
        raise ValueError("Table audit failed")
    return len(rows)


def inputs(folder,name):
    with (folder / name).open("w",encoding="ascii") as dst:
        for _,_,expected in records(DATA,name):
            if name=="prior":
                base,exponent = expected[2:4]
            elif expected[0]==2:
                base,exponent = expected[1:3]
            else:
                continue
            print(base,exponent,expected[-1],file=dst)


def check(source):
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for name,digest in SOURCES.items():
            raw = (source / name).read_bytes()
            if sha256(raw).hexdigest()!=digest:
                raise ValueError(f"Unexpected Arm source: {name}")
            (directory / name).write_bytes(raw)
        (directory / "probe.c").write_text(DRIVER)
        contract = (ROOT / "power/specs/Lib.antt").read_text(encoding="utf-8")
        result = dict(table_words=tables(directory,contract),scalars=scalars(directory,contract),gcc=subprocess.check_output(
            ["gcc","-dumpfullversion"],text=True).strip())
        for name in ("prior","curve"):
            inputs(directory,name)
        for mode in ("fast","off"):
            result[mode] = {}
            subprocess.run(["gcc","-O3","-march=x86-64-v3",f"-ffp-contract={mode}","-DUSE_GLIBC_ABI=0",
                            "-fno-builtin-pow","probe.c","pow.c","math_err.c","exp_data.c","pow_log_data.c",
                            "-lm","-o","probe"],cwd=directory,check=True)
            for name in ("prior","curve"):
                with (directory / name).open("rb") as src:
                    line = subprocess.check_output([directory / "probe"],stdin=src)
                n,before,after = map(int,line.split())
                result[mode][name] = dict(rows=n,plain=before,with_square=after)
        return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,help="math directory from the upstream v23.01 tree")
    print(json.dumps(check(parser.parse_args().directory),indent=2))
