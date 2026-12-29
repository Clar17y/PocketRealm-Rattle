"""Both host commands with the trial bot and an HTTPS listener on loopback only."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from outside import Capture, certified, service

BOT = Path(sys.argv[1]).resolve()
assert BOT.name == 'botstandstill'
TOKEN = 'private-test-token'
HOOK = 'private-hook-token'
GUILD = '1500000000000000001'
USER = '1500000000000000002'
ENV = dict(DISCORD_BOT_TOKEN=TOKEN, DISCORD_CLIENT_ID=USER, DISCORD_GUILD_ID=GUILD,
           POCKETREALM_API_BASE_URL='https://game.invalid', POCKETREALM_WEB_BASE_URL='https://play.invalid',
           REDIS_URL='redis://cache.invalid', DISCORD_INTERNAL_API_KEY='k'*32)
for key in ('BOT_HEALTH_CHANNEL', 'ANNOUNCEMENT_CHANNEL', 'SUPPORT_TRIAGE_CHANNEL', 'SUPPORT_CATEGORY',
            'DUELS_CHANNEL', 'PLAYER_ROLE', 'VERIFIED_ROLE'):
    ENV['DISCORD_' + key + '_ID'] = USER


class Discord(Capture):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        assert self.headers['Authorization'] == 'Bot ' + TOKEN
        assert self.path.startswith('/api/v10/')
        req = self.command, self.path.removeprefix('/api/v10'), json.loads(body) if body else {}
        self.server.received.append(req)
        status, response = self.server.reply(*req)
        data = response if isinstance(response, bytes) else json.dumps(response).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_PATCH = do_PUT = do_POST


def invoke(command, *args, error=None, **changes):
    child = subprocess.run([BOT, command, *args], env={**ENV, **tls, 'TRIAL_DISCORD_PORT': str(box.server_port), **changes},
                           cwd=folder, text=True, capture_output=True, timeout=20)
    for secret in (TOKEN, HOOK, ENV['DISCORD_INTERNAL_API_KEY'], 'https://discord.com/api/webhooks'):
        assert secret not in child.stdout + child.stderr
    assert child.returncode == (1 if error else 0), (command, child.returncode)
    if error:
        assert not child.stdout and error in child.stderr, error
    else:
        assert not child.stderr
    return child.stdout


def setup():
    invoke('setup', DISCORD_GUILD_ID='', error='DISCORD_GUILD_ID')
    invoke('setup', DISCORD_BOT_TOKEN='', error='DISCORD_BOT_TOKEN')
    assert not box.received
    settings = folder / '.discord-setup.env'
    settings.write_text("# keep\nDISCORD_BOT_TOKEN='" + TOKEN + "'\nDISCORD_AUTOMOD_EXTRA_KEYWORDS= extra , ,word\n")
    os.chmod(settings, 0o600)
    root = '/guilds/' + GUILD
    roles, channels, rules = root + '/roles', root + '/channels', root + '/auto-moderation/rules'
    state = {roles: [], channels: [], rules: []}
    fault = [403]

    def reply(method, path, body):
        if path == '/users/@me':
            return 200, dict(id=USER)
        if method == 'PUT':
            assert path == root + '/members/' + USER + '/roles/' + state[roles][2]['id']
            return 204, b''
        if method == 'GET':
            if path.endswith('?limit=50'):
                path = path.split('?')[0]
            assert path in state or path.endswith(('/messages', '/webhooks'))
            return 200, state.setdefault(path, [])
        if method == 'PATCH':
            target, key = path.rsplit('/', 1)
            if target == '/channels':
                target = channels
            else:
                assert target == rules and 'trigger_type' not in body
            row = next(row for row in state[target] if row['id'] == key)
            row.update(body)
            return 200, row
        assert method == 'POST'
        if body.get('name') == 'duels' and fault:
            return fault.pop(), {'message': TOKEN}
        row = dict(body, id=str(1600000000000000000 + len(box.received)))
        if path.endswith('/messages'):
            row['author'] = dict(id=USER)
        if path.endswith('/webhooks'):
            row['token'] = HOOK
        state[path].append(row)
        return 200, row

    box.reply = reply
    invoke('setup', error='permissions', DISCORD_BOT_TOKEN='ignored')
    assert HOOK not in settings.read_text()
    settings.write_text("# keep\nDISCORD_AUTOMOD_EXTRA_KEYWORDS= extra , ,word\n")
    os.chmod(settings, 0o644)
    out = invoke('setup')
    assert 'Roles: 0 created, 12 existing.' in out and 'AutoMod rules: 4 created, 0 updated.' in out
    assert [r['trigger_type'] for r in state[rules]] == [3, 5, 4, 1]
    assert state[rules][-1]['trigger_metadata']['keyword_filter'][-2:] == ['extra', 'word']
    triage = next(c for c in state[channels] if c['name'] == 'support-triage')
    assert triage['permission_overwrites'][1] == dict(id=USER, type=1, allow='68608', deny='0')
    assert settings.stat().st_mode & 0o777 == 0o600
    saved = settings.read_text()
    assert saved.startswith('# keep\n') and saved.endswith('/' + HOOK + '\n') and '...oken' in out
    box.received.clear()
    out = invoke('setup')
    assert all(method != 'POST' for method, _, _ in box.received)
    assert 'Starter messages: 0 posted, 14 existing.' in out and 'AutoMod rules: 0 created, 4 updated.' in out
    assert settings.read_text() == saved
    for row, error in [(dict(trigger_type=4), 'stale'), (dict(name='other', trigger_type=3), 'conflicting')]:
        state[rules][-1].update(row)
        box.received.clear()
        invoke('setup', error=error)
        assert not any(method == 'PATCH' and path.startswith(rules) for method, path, _ in box.received)
    for status, error in [(400, 'rejected'), (401, 'DISCORD_BOT_TOKEN'), (403, 'permissions'), (404, 'IDs'), (429, 'Wait'), (500, 'connection')]:
        box.received.clear()
        box.reply = lambda method, path, body: (status, dict(message=TOKEN, retry_after=0.1)) if path == roles else reply(method, path, body)
        invoke('setup', error=error)
        assert len(box.received) == 2 and settings.read_text() == saved
    for broken in [b'{', [], {}, dict(id=False)]:
        box.reply = lambda *_: (200, broken)
        invoke('setup', error='invalid')
    print('Setup, refusal, continuation, permissions, repeat, preflight and broken replies passed.')


def emojis():
    box.received.clear()
    invoke('emojis', 'absent', error='PNG')
    (folder / 'file').touch()
    invoke('emojis', 'file', error='folder')
    for key in ENV:
        invoke('emojis', '.', error=key, **{key: ''})
    for key in ('DISCORD_WELCOME_CHANNEL_ID', 'DISCORD_SUPPORT_STAFF_ROLE_IDS', 'DISCORD_XP_IGNORED_CHANNEL_IDS',
                'DISCORD_XP_ELIGIBLE_CHANNEL_IDS', 'DISCORD_LEVEL_ROLE_MAP', 'DISCORD_EMOJI_MAP', 'LOG_LEVEL'):
        invoke('emojis', '.', error=key, **{key: 'bad'})
    assert not box.received
    (folder / 'icons').mkdir()
    (folder / 'icons/ko.PNG').write_bytes(b'abc')
    (folder / 'hp_full.png').write_bytes(b'xyz')
    items = []
    fault = [403, 429, 500]
    retry = []

    def reply(method, path, body):
        assert path == '/applications/' + USER + '/emojis'
        if method == 'GET':
            return 200, dict(items=items)
        if items:
            retry.append(time.monotonic())
            if fault:
                return fault.pop(), dict(message=TOKEN, retry_after=0.25)
        assert base64.b64decode(body['image'].split(',')[1]) == (b'xyz', b'abc')[len(items)]
        items.append(dict(name=body['name'], id=(GUILD, USER)[len(items)]))
        return 201, items[-1]

    box.reply = reply
    invoke('emojis', '.', error='permissions')
    assert len(items) == 1 and len(box.received) == 5
    assert retry[2] - retry[1] >= 0.24
    box.received.clear()
    out = invoke('emojis', '.')
    assert out == f'DISCORD_EMOJI_MAP=hp_full=<:hp_full:{GUILD}>,ko=<:ko:{USER}>\n'
    assert len(box.received) == 2
    assert invoke('emojis', '.', DISCORD_EMOJI_MAP=out.strip().split('=', 1)[1]) == out
    assert len(box.received) == 3
    for status, error, attempts in [(400, 'rejected', 1), (401, 'DISCORD_BOT_TOKEN', 1), (404, 'IDs', 1), (500, 'connection', 4)]:
        box.received.clear()
        box.reply = lambda method, *_: (200, dict(items=[])) if method == 'GET' else (status, dict(message=TOKEN))
        invoke('emojis', '.', error=error)
        assert len(box.received) == 1 + attempts
    for broken in [b'{', {}, dict(items=[{}]), dict(items=True)]:
        box.reply = lambda *_: (200, broken)
        invoke('emojis', '.', error='invalid')
    print('Emoji upload, 500 retry, 429 wait, 403 resume, map round trip, repeat and broken replies passed.')


with certified() as folder, service(folder, handler=Discord) as (box, tls):
    for command in sys.argv[2:] or ['setup', 'emojis']:
        {'setup': setup, 'emojis': emojis}[command]()
