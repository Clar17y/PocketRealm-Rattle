# Play on while somebody else's connection hangs

[Play with a friend](../friends/README.md) · [Accounts](../accounts/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

There is nothing to switch on. A browser likes to open a second connection and send nothing on it, and a program that crashes can leave half a request behind. Each of these once held up the whole game for up to three seconds. Now they wait on their own, and everybody else plays on. World boss rounds and zone events also start on time.

## What you may still notice

- **Request refused.** A request has to arrive within three seconds, and faster while more than a hundred other connections push in. If yours is refused, nothing has happened yet. Go back and send the form again. A long letter or problem report is also refused if the game was restarted after you opened its page. Copy your text, sign in again and send it from a new page.
- **A page that stops halfway.** Your browser has three seconds to take a page. If it was too busy, load the page again. The action before it is already saved.
- **Signing in takes about a third of a second, on a busy computer about a second or longer, and everybody waits for it.** The game still does one thing after the other. Only the waiting for slow connections is gone.
- **At most 128 connections are open at once.** If more come, the one that has kept the game waiting the longest has to leave. A complete request never does.

The game still belongs on one computer. It answers only on `127.0.0.1` and does not encrypt anything, so do not publish its port.

## Reproduction

Your saves do not change. Follow the [Linux setup](../../README.md#reproduce-from-source), then run the full check.

```sh
bash scripts/verify-realm.sh
```

To crowd only the connections, use the directory printed by the [build script](../../scripts/build-realm.sh) for `GAME`. The first line checks the game beside five kinds of difficult clients, the second one measures how long pages take beside them. Both start their own games and leave yours alone.

```sh
python3 -B realm/checks/connection_stress.py "$GAME/pocketrealm" "$GAME/assets"
python3 -B realm/checks/connection_stress.py "$GAME/pocketrealm" "$GAME/assets" --times
```
