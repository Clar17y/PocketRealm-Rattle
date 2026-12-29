# Play together on one computer

[Build a game directory](../README.md#build-and-launch) · [Private world rules](CONTRACT.md) · [Findings and limits](results/REPORT.md)

Two people can play separate characters on the same machine, send each other a request, and come back to the same friendship tomorrow. The host controls the roster and invitations. Each player needs a separate browser profile or cookie store.

**Keep the game on the local computer.** The party server uses loopback HTTP. The person operating it can see the invitation codes and the save directory. Use a private terminal and a separate empty directory on a Linux filesystem. Do not publish the port, share the terminal, capture its output or reuse a solo save directory.

Open only the game in the browser profile where you play. Browsers do not separate cookies by port, so another program that serves a page on this computer could collect your session if you opened it there. If every page answers **Request refused**, check that you opened the printed address and not `localhost`. Otherwise another program may have set a cookie the game does not accept. Clear the cookies for this address and sign in again.

The game answers one request at a time, but a connection that is stuck or slow [holds up nobody](../connections/README.md).

## Start a group

In the directory that contains the built `play` launcher, run the following with your own names.

```sh
./play --party "$HOME/.local/share/pocketrealm-friends" 0 Alder Briar
```

1. The game chooses a local port. Open the address it prints in two separate browser profiles on this computer.
2. Give each player only their own single-use invitation. They choose **New here? Create an account**, enter their name and the invitation, and pick a password. From then on they [sign in with name and password](../accounts/README.md).
3. As Alder, open **Friends**. Enter **Briar** under **Find a player**, press **Search** and choose **Send request**. Part of the name works too.
4. As Briar, open **Friends** and choose **Accept** under incoming requests. Then open **Friends** again as Alder. Both players can see the same friendship. Each keeps their own equipment, bank, travel and save. **Profile** shows a friend's level and what they wear, and nobody else can open it.
5. A player can cancel an outgoing request or decline a received one. Both sides see how long ago it was sent. Removing a friend allows a later request. Blocking removes any friendship or request between the two players. Neither player can send the other new letters. Old letters stay. Both can still see each other in chat and the Arena. A block hides each player from the other in party rankings. Unblocking does not restore the friendship.

The first launch accepts 2 to 64 names, each with 3 to 32 ASCII letters, digits or underscores. Names must be distinct even if capitalization differs. Each account has one permanent character, and one more in each [season](../seasons/README.md) that it joins. **Sign out** ends your session immediately. A form is out of date once something has changed between you and that player, perhaps in the other browser. Open the page again from its link. Refreshing would only resend the old form.

If the very first launch is cut off before it prints an address, the next one may report `DIRECTORY_NOT_EMPTY`. Choose another new directory. Nobody has played in the first one yet. If anyone has ever joined that world, stop and restore your backup instead.

## Return to the same world

Stop the game before copying or backing up the whole directory. Keep the roster and all numbered member files together. Do not rename or rearrange them. To reopen, use the same private directory without supplying a new roster.

```sh
./play --party "$HOME/.local/share/pocketrealm-friends"
```

After the invitations every start prints a line with `Host` and a code. It opens [the desk of the host](../operations/README.md), where you help members, start events, answer reports and pause the game. Keep it to yourself.

Everyone signs in again after a restart. The game prints new invitations only for members without an account. The original [solo launch](../README.md#build-and-launch) continues to work separately. The shared actions are requests, friendships, blocks and [letters](../mail/README.md). [Rankings](../standings/README.md) compare the players in the group, and [world bosses](../encounters/README.md) are fought together. The group also has the same [world events](../worldevents/README.md) and one [roulette table](../casino/README.md). All other battles, items and resources remain personal.

## Reproduce the study

At the measured revision, check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/friends/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/friends/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/friend_replay.mjs --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/friends/results/check.py --timings ordered/realm/friends
```
