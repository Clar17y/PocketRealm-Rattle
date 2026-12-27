"""Live admission behind a proxy. Run against the same disposable database as check.py."""
import http.client
import json
import sys
from functools import partial
from unittest.mock import patch

import check

from check import newcomer, server


def poll(client, address, sid=None, body=None, status=200):
    path = "/socket.io/?EIO=4&transport=polling"
    if sid is not None:
        path += "&sid=" + sid
    client.request("POST" if body else "GET", path, body, {"Content-Type": "text/plain", "X-Forwarded-For": address})
    answer = client.getresponse()
    text = answer.read().decode()
    assert answer.status == status, (answer.status, status)
    return text


def crowd(program):
    a, b = "192.0.2.7", "192.0.2.8"
    # Raise just the opening rate so that even the oldest session is still within its handshake timeout.
    with newcomer(program, "CrowdLogin", LIVE_OPENINGS=1000) as (s, who, _, _):
        client = http.client.HTTPConnection("127.0.0.1", s.port, timeout=6)

        def start(address):
            return json.loads(poll(client, address)[1:])["sid"]

        try:
            first = start(a)
            for _ in range(255):
                start(a)
            mine = start(b)
            poll(client, a, first, "40", 400)
            for _ in range(300):
                last = start(a)
            assert poll(client, b, mine, "40" + json.dumps({"token": s.tokens[who]})) == "ok"
            assert poll(client, b, mine).startswith("40")
            assert poll(client, a, last, "40\x1e40\x1e40\x1e40") == "ok"
            final = poll(client, a, last)
            assert final.count("Missing auth token") == 3 and final.endswith("\x1e1")
            poll(client, a, last, "40", 400)
        finally:
            client.close()
    print("sign-in during a flood and third refusal passed")


def defaults(program):
    with server(program) as s:
        client = http.client.HTTPConnection("127.0.0.1", s.port, timeout=6)
        try:
            for _ in range(10):
                poll(client, "192.0.2.7:4711")
            assert "RATE_LIMITED" in poll(client, "192.0.2.7", status=429)
            poll(client, "192.0.2.8")
        finally:
            client.close()
        # Fill the body exactly. A canonical Base64 payload reaches the full comparison before JSON parsing.
        size = 102400 - len('{"refreshToken":""}')
        token = "A" * 36 + "." + "A" * (size - 81) + "." + "A" * 43
        body = json.dumps({"refreshToken": token}, separators=(",", ":"))
        assert len(body) == 102400 and (size - 81) % 4 == 0
        for name, status in [("refresh", 500), ("logout", 200)]:
            client = http.client.HTTPConnection("127.0.0.1", s.port, timeout=10)
            try:
                client.request("POST", "/api/v1/auth/" + name, body, {"Content-Type": "application/json"})
                answer = client.getresponse()
                assert answer.status == status, (name, answer.status)
                answer.read()
            finally:
                client.close()
        s.ready()
    print("default opening rate and maximum refresh and logout bodies passed")


if __name__ == "__main__":
    defaults(sys.argv[1])
    crowd(sys.argv[1])
    # Keep the original device, event, database and receipt assertions. That trial opens
    # 300 sessions in one burst, so give its server the same explicit rate as the flood above.
    with patch.object(check, "newcomer", partial(newcomer, LIVE_OPENINGS=1000)):
        check.crowd(sys.argv[1])
    print("original crowd checks passed")
