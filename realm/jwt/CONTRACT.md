# Sign and check the original's tokens

The original's website keeps two tokens. An access token names the player for 15 minutes and goes with every request. A refresh token buys new ones for 30 days. Both are [JSON Web Tokens](https://www.rfc-editor.org/rfc/rfc7519) that [`jsonwebtoken`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/auth.ts) signs with HMAC-SHA-256 and one secret key. This server must write the same tokens for the same claims, so that both servers accept each other's.

## Writing

A token is `header.payload.signature`. The header is always `{"alg":"HS256","typ":"JWT"}`. The payload is an object with `accountId`, `playerId`, `username`, `seasonId`, `role`, `iat` and `exp` in this order. `seasonId` is `null` outside of a season. Times are whole seconds since 1970, and `exp` is `iat` plus the lifetime. A refresh token has a random `jti` behind them, which makes every one of them another text. The signature is HMAC-SHA-256 over the first two parts and the point between them. All three parts are Base64 for addresses without padding.

`issue` returns an empty byte vector if the expiry would overflow a 64-bit unsigned timestamp, or if the key
or serialized payload reaches 2^50 bytes. Treat an empty result as failure. Times are converted to binary64
with rounding, so adjacent seconds above 2^53 need not remain distinguishable.

## Checking

Accept a token only if it is byte for byte one that this key signs with that header. The header fixes the
algorithm to HS256. For any given payload bytes and key there is just one accepted spelling of the signed token.
Two JSON objects with the same claims and different spacing can both pass if each was signed separately.
Refuse a token from the second `exp` on. The comparison must take the same time regardless of where two
signatures differ. This remains unverified. The caller gets the claims on success and the same failure result for every refusal.

`check` rejects tokens and keys of 2^50 bytes or more. For a signed JSON object, it reads the last member of
each name. It requires a numeric expiry and text account, player, username and role. A missing or non-text
season or token name becomes absent. Issued-at time is informational. Both access and refresh tokens can
pass this check. The caller handles revocation.

`check_with_exp` makes the same decision and returns the signed numeric expiry with the claims.
A caller can use it to end a session without parsing the payload a second time.

`jsonwebtoken` accepts more: any order of the header's fields and any spacing in it. With its usual symmetric-key defaults it can also accept HS384,
HS512 and a missing expiry. These package defaults are assumed, not measured here. The original issues HS256 with an expiry.
Comparison here scans every paired byte in a loop, with the same equality specification as accounts::same.

## Evidence

The [rules](specs/Lib.antt) define the bytes that `issue` must return, including its failure cases.
Every success of `check` must have a signed payload that parses into the returned claims and passes the
expiry test. Conversely, for every signed token and key below the size limits, `check` must give exactly
the claim reader's answer. These properties cover the implementation's results and termination.
They give no timing guarantee.

The tests exercise [RFC 7515, appendix A.1](https://www.rfc-editor.org/rfc/rfc7515#appendix-A.1),
the original's recorded access and refresh tokens, expiry, overflow, rounding and damaged tokens.
The [comparison](../checks/jwt_replay.mjs) uses Node's HMAC and fresh random inputs.
The [record](../../online/base/results/jwt.json) counts checks together because the split between
acceptances and refusals varies with each draw.

Whoever calls this crate has to take keys, names and `jti` from the system's random source, and to store refresh tokens only as SHA-256.
