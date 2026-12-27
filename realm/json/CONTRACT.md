# Write and read JSON as Node does

The original server answers with [`res.json`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/app.ts) and reads requests with `express.json`. Both use `JSON.stringify` and `JSON.parse`. A server that takes its place must write the same bytes for the same values, because players and tests compare them. This crate holds only the text format. It knows no route, no field name and no rule of the game.

## Writing

A number is written as [ECMA-262 writes it](https://tc39.es/ecma262/#sec-numeric-types-number-tostring): the fewest digits that are read back as the same number, of those the nearest, and of two equally near the even one. Rust's own printer takes the upper one of two equally near numbers, so it can't be used as it is. `140737488355328.125` must become `140737488355328.12`. From 21 digits before the point on, and from six zeros after it on, the exponent form is used. Zero never has a sign. NaN and both infinities become `null`.

A text is written byte for byte in UTF-8. Only the quote, the backslash and the 32 control characters are escaped, five of them with a letter and the others as `\u00` and two lower-case digits. The slash, DEL and the line separators stay as they are.

A list keeps its order. An object keeps the order in which its fields are given. JavaScript moves fields whose names are whole numbers to the front, so whoever builds such an object must sort it first.

## Reading

Accept exactly the texts of [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259) with these limits. Lists and objects may be nested at most 32 deep, so that a request can't exhaust the stack. A text must be valid UTF-8 after its escapes are replaced, so half a surrogate pair is refused. A number becomes the nearest `f64`, and one that is too large becomes infinity, as in `JSON.parse`. If a name occurs twice, both fields are kept and a lookup finds the last.

Refuse everything else without a position or a reason. The server answers every unreadable body alike.

## Building

`Json::from` takes a flag, a number, a text, an optional value or a list, and `object!` puts such values under names in the given order. A missing value becomes `null`, a present one what it would be alone. A list keeps its length and order. A whole number that no `f64` holds becomes the nearest one, and of two equally near the even one, as with JavaScript's `Number`. No conversion may panic, because the server builds its answers and live messages with them.

## Evidence

Prove both directions against executable definitions, for every input. Check the published examples of ECMA-262 and RFC 8259. Compare with Node 24 on generated numbers, among them every power of two and its neighbors, ties, whole numbers around 2^53, short decimal fractions and random bit patterns, on every single byte and random texts, on nested values, and on damaged texts, which both must refuse. State every difference that remains.

The proof build checked that `read` returns the result of `Reading.read` on every byte slice and that
`push_value` appends exactly `Values.written` for every value. Both terminate without a panic under the
language's resource assumptions. The proofs also cover dropping a tree, making an exact copy and comparing
two trees in order. Number comparison treats the two zeros as equal and a NaN as unequal even to itself.

`Json::get` returns the last matching member, or no value for a missing name or a non-object.
The proof tracks the last match so far while scanning the remaining members. A null member still counts as a match.

Each `Json::from` in [the constructors](src/build.rt) states what it returns, and the proof checks it for every value.
It also checks that none of them panics and that all of them end. For an optional value and a list this holds if it
holds for the type inside. The rule for a list is `Each` in [the rules](specs/Values.antt): as many items as values,
each made from its value. The rule for whole numbers is `nearest`, the language's rounding to a 64-bit float.
For example, 9,007,199,254,740,993 rounds to 9,007,199,254,740,992. An exact integer cast cannot cover that case.
That JavaScript's `Number` rounds in the same way is taken from its specification. The unit tests check four numbers
around 2^53 and the largest one. `object!` is a macro without a contract of its own. A unit test covers its order.

The comparison with Node 24.24.0 found zero differences in 58,984 numbers, 1,182 texts and 5,000 reading cases.
Of those reading cases, 2,375 were refused. The reference check rejects unpaired surrogates too.
The executable rules define the proof target. The comparison samples agreement with Node.

The [second script](../checks/json_bench.mjs) takes the 2,505 different answers in the recordings of the original,
2,472,420 bytes together. Each was read and written back byte for byte.

## Speed

The same script times the largest answers. The largest of all, `GET /api/v1/game/bootstrap`, has 257,740 bytes.
In three series of 200 runs the middle one read it in 0.90 to 1.01 milliseconds, and wrote it and dropped its value
in 1.31 to 1.50 milliseconds. The slowest single runs took 2.6 and 3.7 milliseconds. `GET /api/v1/crafting/recipes`
with 219,054 bytes took 0.76 to 0.81 and 1.12 to 1.19 milliseconds, `GET /api/v1/bestiary` with 59,414 bytes 0.22 to
0.24 and 0.30 to 0.32.

This was the proved probe as a dev build, which the server's programs are at present too, on a desktop with
16 processors and a load of 12 to 14 from other work. A fourth series under a load of 34 took nearly twice as
long: 1.82 and 2.50 milliseconds for the largest answer, with single runs of up to 28 milliseconds among the three.
The numbers are about this crate alone. They leave out building the value from rows, compression and the network,
and they say nothing about the original's speed.
A release build was not measured. No proof covers time.
