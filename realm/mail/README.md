# Write to another local player

[Start a private party](../friends/README.md) · [Mail rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Join the same private game in separate browser profiles. The recipient must already be an accepted friend. **Sending a letter costs the sender 25 gold.** The recipient can be offline.

1. Open **Mail → Compose** and choose a friend. You can also select **Write mail** in the Friends list.
2. Enter a subject and message. The limits are 100 and 1,000 UTF-16 code units. Most characters and each line break count as one unit. Some symbols, including many emoji, count as two.
3. Check the recipient and choose **Send (25 gold)**. The message appears in **Sent** after the game saves the payment and delivery.
4. In the other profile, open **Mail** and choose **Open**. Reading a new letter changes the unread badge. **Reply** starts a separate paid letter.
5. **Delete** asks for confirmation. The other player keeps their copy. The oldest visible copies fall out of each folder independently once Inbox exceeds 100 letters or Sent exceeds 50.

The count beside Mail is the number of unread incoming messages. The tabs show total visible messages. Each page holds twenty letters. Former friends can still read earlier mail. A new send or reply requires a current friendship. If you go back to an old copy of a folder and open the same letter again, the game says that the page is out of date. Choose **Mail** to load the folder again.

A refused letter costs nothing, but the game doesn't keep its text. Copy a long one before you send it. The game refuses a letter that is blank or too long. It also refuses one if you have too little gold, if the friendship has ended or if you sent another letter after opening the page.

## Backups and privacy

Use the same trusted local operator and Linux directory as the [private group](../friends/README.md). The operator can inspect the files. Do not put passwords, real contact details or other sensitive information in the game. There is no external delivery, attachment handling or public account service.

The whole group shares one count of letter numbers. It rises whenever anyone sends a letter, opens one for the first time or deletes one. A gap between the numbers of two of your letters shows how often that happened in between. In a small group it can tell you that a friend opened your letter.

After the first send, back up the entire stopped party directory, including `mail.save`, `realm.save` and every member file. A sender gets a `PR27` marker in their character save. A restart can finish an interrupted decision. Never remove a pending mailbox to work around a startup refusal. If the browser loses a reply, reopen the folder and check Sent before composing another letter. A crash during a save can leave a temporary file with letter text in the same directory. Its name starts with `.realm.save.tmp.` and the game never reads it.

## Reproduce the study

At the measured revision, check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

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
