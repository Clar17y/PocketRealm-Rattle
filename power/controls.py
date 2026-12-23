"""Verify the second path and challenge individual arithmetic and lookup choices."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "measure"))
from lookup_controls import challenge
from diagnostics import challenge_logs
from mutations import package, prove_and_replay, reject

FAULTS = {
    "wrong-origin": ("split","0x96aab00000000","0x96aab00000001"),
    "bad-index": ("split","v >> 45","v >> 46"),
    "lost-exponent": ("split","v >> 52","v >> 53"),
    "log-coefficient": ("series","0x3fe0000000000006","0x3fe0000000000005"),
    "unfused-ratio": ("log_parts","z.mul_add(inv, from_bits(0xbff0000000000000))",
                      "z * inv + from_bits(0xbff0000000000000)"),
    "lost-tail": ("log_parts","(h - total) + l","h - total"),
    "product-sign": ("product","high, -p","high, p"),
    "unfused-grid": ("shifted","x.mul_add(from_bits(0x40671547652b82fe), from_bits(0x4338000000000000))",
                     "x * from_bits(0x40671547652b82fe) + from_bits(0x4338000000000000)"),
    "residual-sign": ("residual","first) + tail","first) - tail"),
    "exp-coefficient": ("correction","0x3f81111167a4d017","0x3f81111167a4d018"),
    "scale-shift": ("scale_bits","key << 45","key << 44"),
    "subnormal-factor": ("slow","0x0010000000000000","0x0020000000000000"),
    "dropped-compensation": ("slow","(high + low) - one","(high - one) + low"),
    "loss-of-fusion": ("combine","scale.mul_add(delta, scale)","scale * delta + scale"),
    "cutoff": ("combine","if x <=","if x <"),
}

ALTERNATE = [
    ("scale_bits","key << 45","key.wrapping_mul(0x200000000000)"),
    ("combine","if x <= from_bits(0xc080000000000000) {\n        slow(bits, delta)\n    } else {\n"
               "        let scale = from_bits(bits);\n        scale.mul_add(delta, scale)",
               "if !(x <= from_bits(0xc080000000000000)) {\n        let scale = from_bits(bits);\n"
               "        scale.mul_add(delta, scale)\n    } else {\n        slow(bits, delta)"),
    ("evaluate","if exponent == 0x3ff0000000000000 {\n        x\n    } else if exponent == 0x4000000000000000 {\n        x * x",
                "if exponent == 0x4000000000000000 {\n        x * x\n    } else if exponent == 0x3ff0000000000000 {\n        x"),
]

GRIDS = {"hit":"hit","prior":"prior","probes":"hit","curve":"curve","fresh":"prior","forecast":"curve","raw":"raw"}


def goals(name):
    return ["returns"],["returns"] if name=="scale-shift" else []


def main():
    with tempfile.TemporaryDirectory(prefix="proof_controls_",dir=ROOT) as tmp:
        parent = Path(tmp)
        alt = package(parent,"power","alternate",ALTERNATE,replay=True)
        prove_and_replay([Path("power"),alt],"power",GRIDS)
        for name,edit in FAULTS.items():
            reject(parent,"power",name,edit,*goals(name))
        challenge_logs(ROOT / "ordered/power/controls",FAULTS,goals)
        challenge(parent)


if __name__=="__main__":
    main()
