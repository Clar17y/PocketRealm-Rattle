# Discord messages

The package builds the command list, modal forms, buttons and Components V2 payloads.
The public call takes the original module path, export name and argument list. A missing
result signals a failed call. A JSON null is a normal result, including for invalid
button IDs. The line adapter returns just one JSON object, without logging inputs.
It is a local comparison interface. Configuration replies contain the supplied settings.

Use the message adapter in the caller to translate allowedMentions and ephemeral
to their wire fields. Cards suppress mentions unless they explicitly allow them.
Announcement lengths count UTF-16 units after formatting. The timestamp parser accepts
the ISO dates the game sends. When truncation splits a surrogate pair the text helper
uses a replacement character. The comparison protocol can send the exact half as an escape.

The strict package checks panic safety, the announcement length test and the remaining
replay text allowance. The allowance follows the original count, excluding separators
and trailing notices. Card text, button layout, icons and protocol results are tested
against examples. The package has no connection, clock, queue or delivery state.
