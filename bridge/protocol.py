"""Exercise real worker processes independently of the JavaScript client."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "measure"))
from paired import records

REQUEST = struct.Struct("<4I")
ANSWER = struct.Struct("<5I")
FIGHT = struct.Struct("<822H")
MAGIC = 0x314C5544


def frame(rows,mode,seq):
    header = REQUEST.pack(MAGIC,seq,len(rows),mode)
    request = header+b"".join(FIGHT.pack(*row) for _,row,_ in rows)
    body = bytearray()
    for _,_,answer in rows:
        if len(answer)!=4+14*answer[1]:
            raise ValueError("Unexpected reference fight length")
        selected = answer if mode else answer[:4]+answer[-6:]
        body.extend(struct.pack(f"<{1+len(selected)}I",len(selected),*selected))
    response = ANSWER.pack(0x31534E41,seq,len(rows),mode,len(body))+body
    return request,response


def check(worker,data,expected,valid=True,fragment=False):
    with subprocess.Popen([worker],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
        try:
            if fragment:
                # Split header fields and rows on purpose. Leave the final
                # bytes for communicate, which drains output concurrently.
                for width in (1,3,1,7,4,17,101,1511):
                    proc.stdin.write(data[:width])
                    proc.stdin.flush()
                    data = data[width:]
            out,err = proc.communicate(data,timeout=30)
        except BaseException:
            proc.kill()
            proc.communicate()
            raise
        if (proc.returncode==0)!=valid or out!=expected:
            raise ValueError(f"Unexpected worker result (exit {proc.returncode}, {len(out)} bytes): {err[-150:]!r}")


def verify(worker):
    folder = ROOT / "ordered/duel"
    fights = list(records(folder,"battle"))+list(records(folder,"effect"))
    if len(fights)!=3968:
        raise ValueError("Unexpected duel corpus")
    check(worker,b"",b"")
    inputs,outputs = bytearray(),bytearray()
    seq = 0
    for mode in (0,1):
        start = 0
        while start<len(fights):
            size = (1,7,8,63,64,128)[seq%6]
            req,reply = frame(fights[start:start+size],mode,seq+1)
            inputs.extend(req)
            outputs.extend(reply)
            start += size
            seq += 1
    check(worker,inputs,outputs)
    sample,answer = frame(fights[:1],0,1)
    check(worker,sample,answer,fragment=True)
    req,reply = frame([fights[8]]*128,1,0xFFFFFFFF)
    if len(req)!=210448 or len(reply)!=719380:
        raise ValueError("Maximum exchange was not exercised")
    check(worker,req,reply,fragment=True)

    # A failed second request cannot emit the first valid fight within it.
    pair,_ = frame(fights[:2],1,2)
    bad = [pair[:1],pair[:15],pair[:16],pair[:-1]]
    for header in ((0,2,2,1),(MAGIC,0,2,1),(MAGIC,2,0,1),(MAGIC,2,129,1),(MAGIC,2,2,2)):
        bad.append(REQUEST.pack(*header)+pair[16:])
    for field,value in ((0,0),(1,101),(2,101),(3,31),(4,101),(5,101),(6,0),(7,61),
                        (8,15),(9,15),(10,101),(16,11),(20,1000),(821,65535)):
        invalid = bytearray(pair)
        struct.pack_into("<H",invalid,REQUEST.size+FIGHT.size+2*field,value)
        bad.append(invalid)
    for malformed in bad:
        check(worker,sample+malformed,answer,valid=False)
    return dict(battles=len(fights),frames=seq,failed_frames=len(bad),
                request_sha256=sha256(inputs).hexdigest(),response_sha256=sha256(outputs).hexdigest(),
                max_reply_bytes=len(reply))


if __name__=="__main__":
    results = [verify(Path(path).resolve()) for path in sys.argv[1:]]
    if not results or any(result!=results[0] for result in results):
        raise ValueError("Missing or inconsistent worker results")
    print(json.dumps(results[0],indent=2))
