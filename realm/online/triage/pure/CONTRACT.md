# Support cards

Before shortening text, redact matching emails, `Bearer` tokens, UUIDs and values of `refreshToken=`,
`accessToken=`, `sessionId=` and `password=`. Other identifiers can remain.
The polling response allows 80 UTF-16 units for the title and 240 for a public summary, including three dots if cut.
The cutoff preserves whole characters. Private and undecided reports have a fixed summary.
The separate webhook embeds the ticket number and redacted title without that 80-unit cut.
It caps the whole title including the number at 256 UTF-16 units after redaction and replaces an empty
screen with `unknown`. The original leaves the title uncapped and passes an empty screen through. It
logs a rejected post without retrying.
It omits the ticket description. For either restricted privacy the reporter field uses the public ticket number.
Realm and screen remain visible, so the destination must be suitable for staff.

The strict package checks panic freedom. Examples check each replacement, long text and private fields.
The database and webhook trial checks delivery separately.
