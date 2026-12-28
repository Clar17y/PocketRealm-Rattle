# Support cards

Redact email addresses, bearer tokens, session hints and identifiers before shortening text.
The card title has room for 80 UTF-16 units and a public summary for 240, including three dots if cut.
The cutoff preserves whole characters. Private and undecided reports have a fixed summary.
The webhook never contains the description. Its reporter field for either restricted privacy is the public ticket number.

The strict package checks panic freedom. Examples exercise the order of replacements, long text and private fields.
The database and webhook trial checks delivery separately.
