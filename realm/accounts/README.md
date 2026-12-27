# Your account in a private group

[Start a private group](../friends/README.md) · [Rules](CONTRACT.md) · [Findings and limits](results/REPORT.md)

Your invitation creates your account. After that you sign in with your name and your password, also after the game has restarted. The host can't read your password, but the host owns the save directory and can always let you back in.

## Create the account

1. Open the address that the host sends you. The start page is for signing in, so choose **New here? Create an account**.
2. Enter your name exactly as the host wrote it, paste the 64 characters of your invitation and choose a password of 10 to 100 characters. The game refuses the 838 passwords that people pick most often.
3. Choose **Begin Journey**. The invitation has done its work and can't be used again.

Choose a password that you use nowhere else. The game runs without encryption on the local computer.

**Open only the game in the browser profile where you play.** Browsers don't separate cookies by port. Another program that serves a page on this computer could collect your session if you opened it there, and play as you. With regular use such a session lasts up to 30 days, and your list of sessions doesn't show it as a second one. Signing out ends it, and so does a new password.

You can sign in with up to eight browsers at once. One more ends the session that has been unused for the longest time. When you open the start address in a browser that is still signed in, you go straight to your character. **Sign out** ends only the session of that browser. A session also ends after 24 hours without use, after 30 days at the latest and whenever the game restarts. The page then says why. Hours in which the computer sleeps don't count.

Signing in takes a moment, because checking a password is slow on purpose. After five wrong passwords nobody can sign in with your name until 15 minutes after the first of them. Anyone who can open the page and knows your name can cause that. Browsers that are already signed in keep working. A new password works at once, whether you set it there or with a code from the host.

## Change the password or end a session

Open **Settings** and choose **Account**.

- **Change password** asks for the current password. All your sessions end, including this one, and you sign in again with the new password. A recovery code that nobody has used ends too.
- **Sessions** lists every browser that is signed in, with the time of its last use and, if it says so, its name and system. End one of them, or all but your own.

If you see a session that isn't yours, change your password. Ending the session alone doesn't keep out somebody who knows it.

## Forgotten password

1. Choose **Forgot password?**, enter your name and ask for a code. The page gives the same answer for every name.
2. The host sees a line such as `Recovery Alder` with a code in the terminal of the game. Ask for it in person, so that the host knows who is asking. If no line appears, the terminal may be paused. The host presses **Ctrl+Q** in it, and you ask again. A game that has lost its terminal keeps running, but the host has to restart it to see new codes.
3. Enter the code and a new password within an hour. The code works once, and a newer one replaces it.

A name can ask for three codes in an hour, and requests while the terminal is paused count too. If somebody else has used them up, the last code in the terminal still works. If there is none, wait until an hour after the first request. The host can also restart the game, which signs everybody out.

## Settings

**Settings → Game** also exists when you play alone. The choices belong to your character.

| Setting | What it changes |
|---|---|
| Default Explore Turns | The number already entered when you explore |
| Quick-Rest Heal Target | The share of missing health that the **Rest** button at your location restores. Stamina and mana always refill |
| Default to Max Quantity | Potions and materials start with the largest batch you can make |
| Low HP Warning | One more question before a fight or journey below a quarter of your health |
| Confirm Before Discard / Salvage / Sell | Gear below this rarity goes with one click, and with **Off** all gear does. A group on the salvage page follows its rarest piece. Discarding other goods always asks first, selling them never does |
| Forge Destruction Confirmation | Gear below this rarity goes into the Forge with one click |

The same page has switches for the townspeople, for descriptions and for notices. The [chat guide](../chat/README.md#people-you-meet) explains them.

At first, Common gear is discarded and sold without a question, and the Forge asks from Rare upwards. Choose **Common** to be asked every time.

## For the host

Keep the terminal private. It shows an invitation for every member without an account and each recovery code. Closing its window ends the game, and everybody signs in again after the next start. When somebody asks for a code, make sure that it's really them.

The passwords are in `accounts.save`, next to the world and the characters. Each is stored only as the result of a slow calculation with its own random part. Back up and restore this file together with the others, while the game is stopped. The game checks the list of names in order and the creation time to the millisecond. Two groups created with the same names in the same millisecond cannot be distinguished. Keep their backups separate, especially when using a fixed clock. Without the file, everybody gets a new invitation, and the characters stay as they are.

A character with changed settings can't be opened by an older version of the game.

## Check it yourself

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/account_replay.mjs --reference-only
node realm/checks/digest_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/accounts/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/accounts/results/check.py --timings ordered/realm/accounts
```
