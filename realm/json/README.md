# JSON for the server

Use `read` on a byte slice. It returns one `Json` or `None` if any part is invalid, including trailing non-whitespace.
For example, reading `{"n":1,"n":2}` keeps both entries. Calling `get("n")` finds the second one.
The HTTP layer decides which top-level values a request may contain.

Use `Json::from` for a flag, a number, a text, an `Option` or a `Vec`, and `object!` for an object:
`object! { "name": name, "level": 7u32, "guild": None::<String> }`. Neither panics.

Use `push_value` to append compact JSON to an existing byte buffer. Use `push_text` for one quoted string
or `push_number` for one number. Build objects in output order. When JavaScript would sort integer keys,
the caller must supply that order. See [the contract](CONTRACT.md) for the depth limit and Unicode rules.

## What the checks cover

The [reader](src/reader.rt) has a contract for every byte slice against [the reading rules](specs/Reading.antt).
The [writer](src/tree.rt) has a contract for every value and output prefix against [the writing rules](specs/Values.antt).
The lookup proof covers duplicate names, missing names and non-objects. The [constructors](src/build.rt)
state what they return and are proved not to panic. Reading uses the remaining bytes
to bound the work. Writing, copying, comparing and dropping use the number of nodes
to show that recursion ends.

The [unit tests](src/tests.rt) exercise the depth boundary, duplicate lookup, damaged input, rounding, building
and copying.
The [comparison](../checks/json_replay.mjs) checks generated examples against Node. It rejects unpaired surrogates
in the reference result too. It does not establish agreement with JavaScript on every input.

The proof build passed for the library, test and probe. The comparison with Node 24.24.0 found no differences
in 65,166 cases. [The evidence](CONTRACT.md#evidence) separates what those checks establish.
