# Server tokens

Use `issue` with the claims, the current Unix time in whole seconds, a lifetime in seconds and the signing key.
Use 900 seconds for access and 2,592,000 seconds for refresh. Give each refresh token a fresh random name.
Treat an empty byte vector as an issuance failure. Never store it or send it to a client.

Use `check` with the token bytes, the current Unix time and the same key. A successful result identifies the
signed claims. Use `check_with_exp` when you also need the signed expiry in seconds.
Check revocation and account state separately, also the role: the account may have lost it since. Both kinds of token pass the same signature
and expiry checks, as in the original server. See [the contract](CONTRACT.md) for input limits and field types.

## Verification

The [rules](specs/Lib.antt) describe the exact JSON bytes issued and which signed bytes yield claims.
The proofs cover signing, recovery, JSON field selection and expiry. They do not establish the security of HMAC,
the randomness of a key or token name, or how long a comparison takes.

The [unit tests](src/tests.rt) include a published signature and two tokens from the original server.
The [Node comparison](../checks/jwt_replay.mjs) checks issuance, acceptance and refusal, and UUID formatting.
The checks of UUID spelling and compatibility with the original are examples.

See the [record](../../online/base/results/jwt.json) for the comparison counts.
