"""Expected chat.save bytes for campaigns in which only the game speaks."""
from collections import Counter
from struct import pack

from friend_restart import NAMES, NOW

CHAT = "chat.save"
ZONES = ("Millbrook", "Forest Edge", "Deep Forest", "Cave Entrance", "Ancient Grove", "Deep Mines",
         "Whispering Plains", "Thornwall", "Haunted Marsh", "Crystal Caverns", "Sunken Ruins")


def announcements(rows, names=NAMES, created=NOW):
    """Each entry gives the time, scope (zero for World) and text or activity facts."""
    if not rows:
        return {}
    updated = rows[-1][0]
    header = b"PRT1" + pack("<QB", created, len(names))
    for name in names:
        header += bytes([len(name)]) + name.encode()
    clocks = [[0]*4 for _ in names]
    kept, counts, deeds = [], Counter(), 0
    for number, (at, scope, body) in reversed(list(enumerate(rows, 1))):
        system = isinstance(body, str)
        if system:
            text = body.encode()
            data = pack("<BH", 1, len(text)) + text
        else:
            event, actor, subject, place = body
            if event != 4:
                clocks[actor-1][event] = max(at, clocks[actor-1][event])
            if updated - at > 172_800_000:
                continue
            deeds += 1
            data = pack("<BBBIBBB", 2, event, actor, subject, 0, 0, place)
        counts[scope, system] += 1
        if counts[scope, system] <= 50 or (not system and deeds <= 200):
            kept.append(pack("<IQBI", number, at, bool(scope), scope) + data)
    header += pack("<IQ", len(rows), updated)
    header += b"".join(bytes(40) + pack("<4Q", *times) for times in clocks)
    return {CHAT: header + pack("<I", len(kept)) + b"".join(reversed(kept))}
