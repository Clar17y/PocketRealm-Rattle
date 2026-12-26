# Request framing

scan resumes the delimiter search on a growing buffer. Keep the offset only until the head
completes. A head includes its final blank line and fits in 16 KiB and 100 fields. Require
one nonempty Host on HTTP/1.1 and an origin-form target (also * for OPTIONS). Refuse folded
fields, controls, non-ASCII, duplicate framing, unsupported codings and ambiguous upgrades.

Body::new checks the length before accepting bytes. Give feed an initially empty output and
then the same output on every call. It appends at most the configured payload bound. A caller
must stop at the first error and close. On success discard only the returned byte count. Done
leaves a pipelined request or upgraded bytes untouched. Chunk sizes and token extensions fit in
a 1024-byte line. Trailers fit in 16 KiB and cannot change framing or authorization. They are
discarded. The driver enforces a deadline over all fragments together.

valid_json checks UTF-8, the JSON grammar, paired surrogate escapes and at most 32 levels
of objects and arrays. It accepts an object or array at the top. The door handles an empty
body and an optional UTF-8 byte order mark. The parser checks syntax without creating values.

The fits contract covers the remaining-space test. The grammar, split invariance and rejection
examples are checked by tests. No input-sized recursion.
