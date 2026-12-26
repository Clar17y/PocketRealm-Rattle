# Chat in a private game

[Player guide](../README.md) · [Contract and sources](../CONTRACT.md) · [Rules](../src/lib.rt) · [Saved file](../../app/src/chat_store.rt) · [Pages](../../app/src/chat_page.rt)

## Draft results

The current proof, comparison, deliberate faults and HTTP campaigns are open. The earlier comparison predates ordinary dialogue. Its totals do not describe the current program.

## Findings in the original

The service cleans controls after trimming. A space exposed by cleaning remains. The server silently ignores an empty or overlong message. A block between friends does not filter chat. The exact expiry boundary relies on the Redis assumption in the contract.

The captain can mention a boss defeat twice because the activity has a World copy and a zone copy. The pinned creatures only drop common items, so the rare loot sentence has no source. The original looks for a zone name in a numeric identifier when choosing special greetings, which leaves those greetings unreachable.

## Local differences

The write view keeps a draft through a refusal. The watch view reloads and shows the newest message first. A member counts once even with several open tabs. Pin state and the memory of a conversation end with the process. The dealer's invented chat lines stay out. These choices and the exact retention rules are in the contract.

A send replaces the chat file after checking the member and the other files of the group. The game announces a deed only after committing it. A stop between writes can lose an announcement. It cannot undo the deed. A disbanded guild loses access immediately and the next start finishes interrupted cleanup.
