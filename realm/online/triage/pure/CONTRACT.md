# Support cards

Redact email addresses, bearer tokens, session hints and identifiers before shortening text.
The polling response allows 80 UTF-16 units for the title and 240 for a public summary, including three dots if cut.
The cutoff preserves whole characters. Private and undecided reports have a fixed summary.
The separate webhook embeds the ticket number and redacted title without that 80-unit cut.
It caps the whole title including the number at 256 UTF-16 units after redaction and replaces an empty
screen with `unknown`. The original can lose the card in either case when Discord rejects the embed.
It omits the ticket description. For either restricted privacy the reporter field uses the public ticket number.
Realm and screen remain visible, so the destination must be suitable for staff.

The strict package checks panic freedom. Examples exercise the order of replacements, long text and private fields.
The database and webhook trial checks delivery separately.
