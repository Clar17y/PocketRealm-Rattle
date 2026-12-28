# Browser push

The public and private signing keys must be a matching P-256 pair in unpadded base64url.
The contact uses mailto or HTTPS. A token names the endpoint origin and expires in twelve hours.
Every device gets a new P-256 key share and salt. The sender derives the key and nonce with HKDF-SHA-256
and emits a single AES-128-GCM record with no padding. Invalid device keys prevent delivery.

The [pure rules](pure/CONTRACT.md) describe the proof boundary. Tests check the message of RFC 8291
with its RFC 8188 framing, the claims of RFC 8292, signature verification and invalid keys.
The cryptographic library, randomness and interoperability are outside the proof.
