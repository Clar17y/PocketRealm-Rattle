# Turn projection

Read the bank and premium expiry in one statement. Only a premium account expiring strictly after
the attempt time uses champion rules. A missing bank yields NOT_FOUND. Reject malformed carry values.
The elapsed-time clauses on `known` preserve the fractional cycle and leave a full bank full.
The proved `regen` and `bank` rules compute the displayed balance, progress and time to cap.
A successful write updates exactly the locked bank. A refusal leaves it alone.
