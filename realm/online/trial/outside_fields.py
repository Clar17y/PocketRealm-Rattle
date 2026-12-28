"""Compare the original's field refusals before Discord handlers are installed.

First run outside_fields.py --prepare PATH/TO/recordings on the host.
Only the temporary cases file goes into the disposable lab beside this trial.
"""
import gzip
import json
from pathlib import Path
import sys


def prepare(folder):
    cases = []
    for path in sorted(folder.glob('discord-*.json.gz')):
        with gzip.open(path, 'rt', encoding='utf8') as data:
            for step in json.load(data)['steps']:
                for q, r in zip(step.get('requests', []), step.get('responses', [])):
                    if r.get('status') != 400:
                        continue
                    error = r.get('json', {}).get('error', {})
                    if error.get('code') != 'VALIDATION_ERROR':
                        continue
                    # Skip credentials and request IDs. The trial makes its own.
                    cases.append((path.name.split('.')[0], step['name'], q['method'], q['url'], q.get('body'), error['message']))
    assert cases
    output = Path(__file__).with_name('outside_cases.py')
    with output.open('x', encoding='utf8', newline='\n') as stream:
        stream.write('CASES = ' + repr(cases) + '\n')
    print(len(cases), 'recorded refusals')


def compare(program):
    from check import player, server
    from outside_cases import CASES
    key = 'd' * 32
    failed = []
    with server(program, DISCORD_INTERNAL_API_KEY=key) as app:
        for index, (suite, step, method, url, body, message) in enumerate(CASES):
            who = player(1) if url == '/api/v1/discord/link' else None
            headers = {'x-pocketrealm-bot-key': key, 'x-forwarded-for': f'192.0.2.{1 + index % 100}'}
            status, data, _ = app.ask(method, url, who, body, headers=headers)
            error = data.get('error', {}) if isinstance(data, dict) else {}
            if status != 400 or error.get('code') != 'VALIDATION_ERROR' or error.get('message') != message:
                failed.append((suite, step, status))
    print(len(CASES), 'recorded field refusals,', len(failed), 'different')
    assert not failed, failed


if __name__ == '__main__':
    if sys.argv[1] == '--prepare':
        prepare(Path(sys.argv[2]))
    else:
        compare(sys.argv[1])
