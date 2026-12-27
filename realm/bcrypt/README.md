# Password hashes for existing accounts

Use `hash` with the password bytes, a fresh random 16-byte salt and cost 10 to write the original server's
60-byte `$2b$` text. Use `matches` with the password bytes and the entire stored text to check a sign-in.
Do not trim the password or stop at a zero byte. Only the first 72 bytes of the password followed by a zero count.

Both functions require a password shorter than 2^50 bytes. A caller has to check that, or have a lower
limit of its own, as the server's sign-in with 1 MiB. The writer accepts a cost up to 31.
The checker accepts costs 4 through 31 and versions `2a` and `2b`. A cost below 4 produces text the checker
will refuse. Read stored hashes from trusted account storage and limit sign-in attempts before checking them.
Each increment of the cost doubles the number of key expansion rounds.

## What the checks cover

The [rules](specs/Lib.antt) describe the initial state, expansion of the password and salt, the three
blocks of the digest and the spelling of the stored text. The [proofs](proofs/Lib.antt) follow the same steps.
The initial words are checked against the [integer formula](specs/Pi.antt).

The [tests](src/tests.rt) cover published examples, a recorded account, embedded zeroes, the 72-byte limit,
a change of password and malformed texts. The [comparison with C](../checks/bcrypt_replay.py) checks examples
of interoperability. It skips passwords containing zero bytes because the C interface ends a password at the
first zero.

The proof build passed for the library, the tests and the probe. The comparison found no differences in
1,500 questions about 300 passwords. Not covered are timing, the choice of the salt and the number of
sign-in attempts. See [the contract](CONTRACT.md) for the evidence and its limits.
