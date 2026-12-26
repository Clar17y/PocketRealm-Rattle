# Write to another local player

[Start a private party](../friends/README.md) · [Mail rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Join the same private game in separate browser profiles. The recipient must already be an accepted friend. **Sending a letter costs the sender 25 gold.** The recipient can be offline.

1. Open **Mail → Compose** and choose a friend. You can also select **Write mail** in the Friends list.
2. Enter a subject of up to 100 characters and a message of up to 1,000. A line break counts as one. Some symbols, including many emoji, count as two or more.
3. Check the recipient and choose **Send (25 gold)**. The message appears in **Sent** after the game saves the payment and delivery.
4. In the other profile, open **Mail** and choose **Open**. Reading a new letter changes the unread badge. **Reply** starts a separate paid letter.
5. **Delete** asks for confirmation and then stays on the same page of the folder. The other player keeps their copy. The oldest visible copies fall out of each folder independently once Inbox exceeds 100 letters or Sent exceeds 50.

The count beside Mail is the number of unread incoming messages. The tabs show total visible messages. Each page holds twenty letters. Former friends can still read earlier mail. A new send or reply requires a current friendship. If you go back to an old copy of a folder and open the same letter again, the game says that the page is out of date. Choose **Mail** to load the folder again.

A friendly [Arena](../pvp/README.md) fight sends your friend a free letter with the result. It is marked **System**, takes one of the hundred places in their Inbox and has no reply button. You get no copy in Sent.

A refused letter costs nothing. The page shows the reason and still holds what you wrote, but the game doesn't save it, so copy a long letter before you leave the page. The game refuses a letter that is blank or too long. It also refuses one if you have too little gold, if the friendship has ended or if you sent another letter after opening the page.

## Backups and privacy

Use the same trusted local operator and Linux directory as the [private group](../friends/README.md). The operator can inspect the files. Do not put passwords, real contact details or other sensitive information in the game. There is no external delivery, attachment handling or public account service.

Every letter has a number, which you can see in the address when you reply to it. The whole group shares one count for these numbers. The count rises whenever anyone sends a letter, opens one for the first time or deletes one, so the difference between two numbers shows how much happened in between. In a small group it can tell you that a friend opened or deleted your letter.

After the first send, back up the entire stopped party directory, including `mail.save`, `realm.save` and every member file. Older versions of the game can't open a character who has sent a letter. If the game stopped during a send, start the same version once more before you update, so it can finish the send. Never remove `mail.save` to get past a refusal at startup. If the browser loses a reply, reopen the folder and check Sent before composing another letter. A crash during a save can leave a temporary file with letter text in the same directory. Its name starts with `.realm.save.tmp.`. The game never reads it and removes it at the next start.

## Reproduce the study

Check the recordings with Python 3.11 or later. The option `--verify-sources` works while the program's inputs match the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/d1d16ea0c55b78f375887390cfbb3c26ebf13c6d). Omit it if any have changed.

```sh
python3 -B realm/mail/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/mail/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/mail_replay.mjs --reference-only
python3 -B realm/checks/mail_restart.py --reference-only --game game
python3 -B realm/checks/mail_stress.py --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/mail/results/check.py --timings ordered/realm/mail
```
