"""Compare Discord field refusals directly with the recorded original."""
import sys

from check import RECORDINGS, player, recording, server
from outside import BOT_KEY


def cases():
    result = []
    for path in sorted(RECORDINGS.glob('discord-*.json.gz')):
        suite = path.name.split('.')[0]
        for step in recording(suite)['steps']:
            for q, r in zip(step.get('requests', []), step.get('responses', [])):
                if r.get('status') != 400:
                    continue
                error = r.get('json', {}).get('error', {})
                if error.get('code') == 'VALIDATION_ERROR':
                    result.append((suite, step['name'], q['method'], q['url'], q.get('body'), error['message']))
    assert result, 'no recorded Discord refusals'
    return result


def compare(program):
    refusals = cases()
    failed = []
    with server(program, DISCORD_INTERNAL_API_KEY=BOT_KEY) as app:
        for index, (suite, step, method, url, body, message) in enumerate(refusals):
            who = player(1) if url == '/api/v1/discord/link' else None
            headers = {'x-pocketrealm-bot-key': BOT_KEY, 'x-forwarded-for': f'192.0.2.{1 + index % 100}'}
            status, data, _ = app.ask(method, url, who, body, headers=headers)
            error = data.get('error', {}) if isinstance(data, dict) else {}
            if status != 400 or error.get('code') != 'VALIDATION_ERROR' or error.get('message') != message:
                failed.append((suite, step, status))
    print(len(refusals), 'recorded field refusals,', len(failed), 'different')
    assert not failed, failed


if __name__ == '__main__':
    compare(sys.argv[1])
