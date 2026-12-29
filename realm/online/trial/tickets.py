"""The host's export on the lab database. Never include the database URL in a failure."""
import json
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit

from check import DATABASE, sql

db = urlsplit(DATABASE)
assert db.hostname == '127.0.0.1' and db.path == '/pocketrealm_parity'
plain = urlunsplit(db._replace(query='sslmode=disable'))


def run(*args, error=None, url=plain):
    child = subprocess.run([sys.argv[1], 'tickets', *args], capture_output=True, timeout=25,
                           env={'DATABASE_URL': url, 'ALLOW_INSECURE_DATABASE': '1'})
    assert url.encode() not in child.stderr + child.stdout
    assert child.returncode == (1 if error else 0), (args, child.returncode)
    if error:
        assert not child.stdout and error.encode() in child.stderr, args
        return
    assert not child.stderr and (not child.stdout or child.stdout.endswith(b'\n'))
    for secret in (b'personal-name', b'private-note', b'private-file', b'private-text'):
        assert secret not in child.stdout
    return [json.loads(line) for line in child.stdout.splitlines()]


assert run() == []
for bad in ('--status=', '--status=new,unknown', '--limit=0', '--limit=-1', '--limit=1.1',
            '--format=', '--format=json', '--createdAfter=no'):
    run(bad, error=bad.split('=')[0])
run(error='DATABASE_URL', url='invalid-private-db')
run(error='DATABASE_URL', url='postgresql://postgres@127.0.0.1:1/pocketrealm_parity')
sql("""INSERT INTO support_tickets (id,public_id,source,privacy,category,area,title,description,
        staff_notes,reporter_account_id,reporter_display_name,realm_label,attachment_metadata,created_at,updated_at)
    SELECT 'row-'||i,'SUP-'||i,'web',CASE i WHEN 1 THEN 'public' WHEN 2 THEN 'not_sure' ELSE 'private' END,
        'bug','other','Issue',CASE i WHEN 1 THEN 'a "quote"'||chr(10)||'next' ELSE 'private-text' END,
        'private-note','account-1','personal-name','World','[{"name":"private-file"}]',
        timestamp '2026-01-01' + i * interval '1 second',now() FROM generate_series(1,501) i""")
first = run()
assert len(first) == 100 and first == run()
assert first[0]['body'] == 'a "quote"\nnext' and first[1]['reporter']['displayName'] == 'Reporter SUP-2'
assert first[1]['body'] == first[2]['body'] and 'withheld' in first[1]['body']
assert run('--limit=1') == first[:1]
assert run('--createdAfter=2025-12-31T21:00:02-03:00', '--limit=1') == first[1:2]
assert [row['id'] for row in run('--limit=501')] == [f'SUP-{i}' for i in range(1, 501)]
assert sql('SELECT count(*) FROM support_tickets') == [['501']]
print('Ticket export, privacy, limits and errors passed.')
