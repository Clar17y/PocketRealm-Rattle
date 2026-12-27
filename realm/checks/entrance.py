"""Sign-in side of an imitated private game, for the tests of the group workloads."""
from email.message import Message
from secrets import token_hex
from struct import pack

import friend_restart as party
from friend_restart import PASSWORD, require


def answer(html="", status=200, media="text/html", **headers):
    message = Message()
    message["Content-Type"] = media
    for name, value in headers.items():
        message[name.replace("_", "-")] = value
    return status, message, html.encode()


class Entrance:
    """A subclass has `files`, `write`, `clock` and `scope`, and `admit(name)` returns a client and its first page."""
    registered = ()
    opened = None
    leak = ""  # Shown on the start page outside the rankings.

    def invite(self):
        """Lines on the host's terminal. A member with an account gets no new invitation."""
        self.codes = {name: token_hex(32) for name in self.names if name not in self.registered}
        return [*(f"Invite {name} {code}" for name, code in self.codes.items()), f"Host {token_hex(32)}"]

    def register(self, name):
        self.registered = {*self.registered, name}
        raw = b"PRA1" + pack("<QB", party.NOW, len(self.names))
        for member in self.names:
            raw += bytes([len(member)]) + member.encode("ascii")
            raw += b"\1" + bytes(52) if member in self.registered else b"\0"
        self.write(self.save.with_name("accounts.save"), raw)

    def door(self, path, fields, cookie):
        """The reply to anything before the second page of a member, otherwise None."""
        if path == "/":
            self.clock += 5
            return answer(status=303, Location=self.scope)
        if path == self.scope:
            require(fields is None and cookie is None, "public start page")
            return answer('<form method="post" action="/login"><input name="name"><input name="password"></form>'
                          f'<section id="rankings">{" ".join(self.names)}</section>'
                          f'<section class="tiles" id="features"></section>{self.leak}')
        if path in ("/register", "/login"):
            name = fields["name"]
            form = dict(name=name, password=PASSWORD)
            if path == "/register":
                form.update(code=self.codes[name], confirm=PASSWORD)
                self.register(name)
            require(cookie is None and fields == form and name in self.registered, "owner of the account")
            client, html = self.opened = self.admit(name)
            self.clock += 1
            return answer(status=303, Location=client.base+"/", Set_Cookie=(
                f"{client.cookie}; Path={self.scope}; SameSite=Strict; Max-Age={31*24*3600}; HttpOnly"))
        if self.opened and path == self.opened[0].base+"/":
            (client, html), self.opened = self.opened, None
            require(fields is None and cookie == client.cookie, "first page of the owner")
            return answer(html)
        return None
