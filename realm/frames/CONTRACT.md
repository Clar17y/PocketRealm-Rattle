# RFC 6455 server frames

Reader consumes a prefix and returns the byte count and at most one completed
message or control. Feed the rest again. No result means the reader needs more bytes.
Close or error ends that stream. The caller echoes close and answers ping with pong.
No extensions. Only masked client frames with minimal lengths are accepted.
The caller's byte limit applies across fragments, checked before payload allocation.
A partial header needs at most 14 bytes, interleaved controls at most 125 more.
Text and close reasons require UTF-8. Binary is available here. The caller of a text protocol must refuse it.

Errors are 1002 for protocol violations, 1007 for invalid UTF-8 and 1009 for
oversize. Close codes 1000–1003, 1007–1014 and 3000–4999 are accepted.
encode checks the completed payload and emits an unmasked final frame.

Clauses specify masking a byte, extended length width and allowed status codes.
State transitions and the wire representation are covered by split tests and
comparison against a separate whole-buffer reader.
