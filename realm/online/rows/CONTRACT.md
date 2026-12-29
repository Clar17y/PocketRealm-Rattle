# Original database rows

`tools/rows.py` takes all 87 models of PocketRealm 49b2bb4e. The ordinary server checks 77 tables.
Use `//realm/online/rows:rows` for ordinary tables. For the nine Discord models and push subscriptions
add `//realm/online/rows/outside:rowoutside`. Import their modules from `rowoutside` and the record trait from `rows`. The optional daily XP date uses calendar text
(YYYY-MM-DD with the default ISO date style), with a date cast on write. The manifest `tables.txt` lists
tables, columns, keys and ordered enum labels. Run from the repository root.

```sh
python -B realm/online/tools/rows.py --schema PATH/TO/packages/database/prisma/schema.prisma
python -B realm/online/tools/rows.py --check
python -B -m unittest discover -s realm/online/tools
```

Without `--schema` the generator uses `tables.txt`. Without `--check` it writes the files.
Both the generated modules and the trial's list of tables follow schema declaration order.
The ordinary library exports the seven groups
of generated tables. Each group builds separately and shares the implementation in
`common`. The generator splits at named tables so adding a column only rebuilds one group.

## Connecting

Use UTC and `extra_float_digits=3` on each connection. Before accepting traffic, call
`rows::check(&mut base)`. Proceed only on `Ok` with an empty list. Each mismatch names the
table and column, key or enum. The check includes native type and size, nullability, default
expression, ordered primary and ordinary unique keys and ordered enum labels. It ignores
column position, unrelated tables, partial indexes, checks, triggers and foreign keys.
It makes no schema changes.

## Reading and writing

Import `rows::Record`. Each table module has the database name, a struct named after the
model, `TABLE`, a projection `COLUMNS` and uppercase field constants. Struct fields use database column
names except that `type` becomes `kind`. For example,

```rust
use rows::{Record, players};
let sql = format!("{} WHERE id=$1::text", players::TABLE.select());
let result = tx.ask(&sql, &[&id])?;
let before = players::Player::read(result.get(0).ok_or(Fault::BadRow)?)?;
let mut after = before.clone();
after.gold = amount;
before.patch(tx, &after, &[players::GOLD], false)?;
```

- The caller owns the transaction, locks, filters, order, business conditions and retries.
  Use the matching projection. A row has no column metadata of its own. Wrong width,
  missing required values and conversion errors return `BadRow`.
- `insert(tx)` uses all values exactly. `create(tx, overrides)` takes all fields without
  defaults and only the listed fields with defaults. Use `..Default::default()` for
  placeholders. A non-placeholder value in an omitted defaulted field returns `BadRow`
  before issuing SQL. UUIDv4 and CUID1 use operating system randomness. A generated ID collision
  gets another attempt, up to four attempts. The transaction clock supplies creation and
  update times. Both inserts return the row via `RETURNING`, including sequence values.
- `patch(tx, next, mask, force)` updates selected changed columns only. Force selects
  even equal values. Empty changes issue no SQL. A real update sets `@updatedAt` to
  the transaction clock unless the mask specifies the value explicitly. Unknown names,
  key masks and key changes fail. `delete(tx)` addresses the row by its full key.
  Both guard all original values, including the sign of zero and the scale of numbers
  in PostgreSQL's JSONB text. A guarded update or delete that affects no rows returns `Replan`.
- SQL NULL is `None`. JSON stays in PostgreSQL text form, including `Some("null")`.
  JSON syntax is checked by PostgreSQL. Support ticket arrays preserve SQL NULL, empty
  arrays and null elements separately. The caller checks which are valid for the domain.
- Times are signed UTC milliseconds. The magnitude bound in `common/specs/Lib.antt` applies
  on reading and binding. PostgreSQL also enforces its own timestamp range. `numeric(5,4)`
  accepts an optional minus sign, one digit, a decimal point and four digits. Doubles must be finite. Parameters
  use the driver's decimal spelling, including negative zero.

## Evidence

The proof covers the range predicate. SQL semantics, the schema and the driver conversions
are checked by running the trial in the disposable database. Run `bash scripts/verify-server.sh trials`
to build and run the trials. `trial/rows.py` loads the two starting recordings. The trial rewrites rows
in the 77 ordinary tables, commits if the count matches and compares sorted row text across all 87
tables, keeping duplicates. Synthetic writes and schema drift tests roll back. Sequence allocation
itself is outside PostgreSQL rollback.

Timestamp and decimal projections use a separate `rattle_` alias. Unqualified ORDER BY
therefore uses the native input column. Row readers always use positions.
