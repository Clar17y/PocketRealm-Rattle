"""Reconstruct the original verified recursion under the same public contract."""
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from mutations import package


def stage(parent):
    rel = package(parent,"traversal","initial",[],replay=True)
    library = ROOT / rel / "src/lib.rt"
    source = library.read_text()
    start = source.index("\n{\n",source.index("pub fn resume("))
    stop = source.index("#[total]\npub fn simulate(",start)
    initial = (ROOT / "traversal/initial.rt").read_text()
    library.write_text(source[:start]+"\n"+initial.rstrip()+"\n\n"+source[stop:])
    sizes = ROOT / rel / "proofs/Invariants.antt"
    text = sizes.read_text()
    old = "abbrev pub carry-size : Rates → ℕ → ℕ → RefValue (List Float) → MutValue (List ℕ) → ℕ → ℕ\ncarry-size _ _ _ _ out _ = length out.old"
    new = "abbrev pub resume-size : Rates → ℕ → ℕ → RefValue (List Float) → MutValue (List ℕ) → ℕ\nresume-size _ _ _ _ out = length out.old"
    sizes.write_text(text.replace(old,new))
    for path,expected in ((library,"b211f636a10177da53ced1833c626fb9fdf528ababdcc65259c2b691df51e38f"),
                          (sizes,"ae061d9d512a3364b6c4725490313dc388a95f4b2ccab9982363c5dc7d86c512")):
        if sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Unexpected original file {path}")
    return rel
