# Chat in a private game

[Player guide](../README.md) · [Contract and sources](../CONTRACT.md) · [Rules](../src/lib.rt) · [Saved file](../../app/src/chat_store.rt) · [Pages](../../app/src/chat_page.rt)

## Draft results

The chat rules, dialogue and local save tests passed with proofs. The [comparison](chat_replay.json) with the pinned game passed, including ordinary dialogue. The application proof, deliberate fault run and HTTP campaigns are open.

## Findings in the original

The service cleans controls after trimming. A space exposed by cleaning remains. The server silently ignores an empty or overlong message. A block between friends does not filter chat. The exact expiry boundary relies on the Redis assumption in the contract.

The captain can mention a boss defeat twice because the activity has a World copy and a zone copy. The pinned creatures only drop common items, so the rare loot sentence has no source. The original looks for a zone name in a numeric identifier when choosing special greetings, which leaves those greetings unreachable.

The [reaction hook](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useNpcActivityReaction.ts) remembers even an empty response for ten seconds. A quick return can therefore repeat a remark or delay a new one. The [dialogue timers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useNpcDialogue.ts) can also coincide. When an answer ends exactly one minute into a visit, the banner picks a farewell and immediately covers it with idle talk. The farewell still counts toward the rotation.

## Local differences

The write view keeps a draft through a refusal. The watch view reloads and shows the newest message first. A member counts once even with several open tabs. Pin state and the memory of a conversation end with the process. The dealer's invented chat lines stay out. These choices and the exact retention rules are in the contract.

A send replaces the chat file after checking the member and the other files of the group. The game announces a deed only after committing it. A stop between writes can lose an announcement. It cannot undo the deed. A disbanded guild loses access immediately and the next start finishes interrupted cleanup.
