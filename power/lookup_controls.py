"""Check failures in the explicit array and end-to-end proofs."""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from mutations import BAZEL, package

EDITS = {
    "log-row": ("0x3ff6a00000000000","0x3ff6a00000000001"),
    "exp-row": ("0x3c5305c14160cc89","0x3c5305c14160cc88"),
    "skip-square": ("exponent == 0x4000000000000000","exponent == 0x4000000000000001"),
}


def confirm(name,text):
    errors = re.findall(r"^error: (.+)$",text,re.MULTILINE)
    if ("error executing RattleTheorem" not in text or len(errors)!=1
            or f"/{name}/proofs/Lib.antt:" not in text):
        raise ValueError(f"Unexpected {name} build error")
    if name=="skip-square":
        if ("`grind_qf` finds no proof" not in errors[0]
                or "evaluate-returns-clause-exact it = unfold model.evaluate" not in text
                or "4611686018427387905" not in text):
            raise ValueError("Missing public power contract failure")
    else:
        table = name.split("-")[0]+"_table"
        if (not errors[0].startswith(f"expected type `get_elem? model.{table} (model.bucket it.args.index)")
                or f"({table.upper()}-value " not in text):
            raise ValueError(f"Missing {name} table identity failure")


def audit(folder):
    for name in EDITS:
        text = (folder / f"{name}.log").read_text()
        confirm(name,text)
        marker = "evaluate-returns-clause-exact" if name=="skip-square" else "get_elem? model."
        for altered in (text.replace(marker,"different goal"), text+"\nerror: unrelated\n",
                        text.replace("error executing RattleTheorem","ordinary build error"),
                        text.replace(f"/{name}/proofs/Lib.antt:","/unknown:")):
            try:
                confirm(name,altered)
            except ValueError:
                continue
            raise ValueError(f"Accepted a damaged {name} diagnostic")
    print("PASS 3 explicit proof failures and 12 diagnostic corruptions")


def challenge(parent):
    folder = ROOT / "ordered/power/controls"
    folder.mkdir(parents=True,exist_ok=True)
    for name,(old,new) in EDITS.items():
        rel = package(parent,"power",name,[])
        source = ROOT / rel / "src/lib.rt"
        text = source.read_text()
        if text.count(old)!=1:
            raise ValueError(f"Ambiguous {name} edit")
        source.write_text(text.replace(old,new))
        with (folder / f"{name}.log").open("wb") as output:
            result = subprocess.run([*BAZEL,"build",f"//{rel}:power"],cwd=ROOT,
                                    stdout=output,stderr=subprocess.STDOUT)
        if result.returncode!=1:
            raise ValueError(f"Expected verification failure for {name}")
    audit(folder)
