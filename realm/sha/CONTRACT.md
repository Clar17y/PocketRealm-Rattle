# WebSocket handshake

sha1 takes fewer than 2^59 bytes. Its totality and equality clauses refer to
specs/Lib.antt, including big-endian length padding, the 16-word moving schedule,
80 rounds and 20 output bytes. The block and padding proofs follow realm/digest.
Rotating right by 27, 2 and 31 rotates left by 5, 30 and 1 respectively.

accept requires a canonical standard Base64 encoding of 16 bytes. The caller
first removes the spaces that HTTP allows around a header's value. accept then
appends the RFC 6455 GUID to that text and returns the padded Base64 digest.
This composition is checked by vectors and comparison.
SHA-1 here is exclusively for interoperability with the WebSocket handshake.
