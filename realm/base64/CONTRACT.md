# Write bytes as Base64 letters and read them back

Tokens and stored password hashes hold bytes as letters of six bits each. Tokens use the [URL alphabet of RFC 4648](https://www.rfc-editor.org/rfc/rfc4648#section-5) without padding, as [RFC 7515](https://www.rfc-editor.org/rfc/rfc7515#section-2) demands. bcrypt has an alphabet of its own in the same order of bits, also without padding.

The WebSocket handshake uses the standard alphabet with `+` and `/`. The caller handles its padding.

Three bytes become four letters. One byte at the end becomes two letters and two bytes become three, with zeros for the bits that are missing.

The reader accepts a text only if the writer writes it for some bytes, and returns those bytes. So it refuses letters outside of the alphabet, padding, a single letter at the end and bits that no byte takes. Node's `Buffer.from` accepts all of those. A token or a hash that differs in such a detail is not one that the original wrote.

Prove both directions for every text and every alphabet of 64 different letters. Check the examples of RFC 4648, and compare the URL and bcrypt alphabets with Node 24 on random bytes
with [the probe](../checks/base64_replay.mjs). The probe also reads each result back.
The [handshake comparison](../checks/sha_replay.mjs) exercises the standard alphabet.
