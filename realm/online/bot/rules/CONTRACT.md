# Bot rules

Settings use the original field names. Level roles are ordered pairs. Duplicate levels
replace the role in place. Configuration failures return no value and no diagnostic text.
The caller keeps credentials private. Redis is validated but never contacted.

Evaluate checks the author, command prefix, channel exclusions, length in UTF-16 units
and identifiers in that order. The caller owns the cooldown. The digest is SHA-256 over
normalized UTF-8. The tables for NFKC and letter and number categories use Unicode 16.
Input is a Discord message. Normalized input of a MiB or more gives an empty fingerprint.

Permissions take guild, member and channel objects. Pass the parent channel for a thread.
The result is a bit mask, all bits for the owner or an administrator. Staff membership
is a separate check on the configured role IDs.

The strict package checks panic safety. The explicit clauses bound snowflake widths
and specify the XP length threshold. Configuration parsing, rank matching, permission
precedence, level selection and fingerprint examples are tested properties.
