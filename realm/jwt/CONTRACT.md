# Sign and check the original's tokens

The original's website keeps two tokens. An access token names the player for 15 minutes and goes with every request. A refresh token buys new ones for 30 days. Both are [JSON Web Tokens](https://www.rfc-editor.org/rfc/rfc7519) that [`jsonwebtoken`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/auth.ts) signs with HMAC-SHA-256 and one secret key. This server must write the same tokens for the same claims, so that both servers accept each other's.

## Writing

A token is `header.payload.signature`. The header is always `{"alg":"HS256","typ":"JWT"}`. The payload is an object with `accountId`, `playerId`, `username`, `seasonId`, `role`, `iat` and `exp` in this order. `seasonId` is `null` outside of a season. Times are whole seconds since 1970, and `exp` is `iat` plus the lifetime. A refresh token has a random `jti` behind them, which makes every one of them another text. The signature is HMAC-SHA-256 over the first two parts and the point between them. All three parts are Base64 for addresses without padding.

## Checking

Accept a token only if it is byte for byte one that this key signs with that header. So no other algorithm can be chosen, `none` included, and no second text is accepted for the same claims. Refuse it from the second `exp` on. The time that the comparison takes must not depend on where two signatures differ. Then the claims must be there with their types. The caller hears only yes or no, as in the original, whose answer is the same for every reason.

`jsonwebtoken` accepts more: any order of the header's fields and any spacing in it. The original's server never writes such tokens.

## Evidence

Prove what is signed and what is accepted for every token and key of fewer than 2^50 bytes. Check the example of [RFC 7515, appendix A.1](https://www.rfc-editor.org/rfc/rfc7515#appendix-A.1) and the tokens that the yardstick recorded from the original. Compare with `node:crypto` on random claims and keys and on damaged tokens.

Whoever calls this crate has to take keys, names and `jti` from the system's random source, and to store refresh tokens only as SHA-256.
