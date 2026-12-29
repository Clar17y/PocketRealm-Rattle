# Waits that count on every website

For servers that share one world, see [the page for all servers](../../SHARED.md). A server alone never calls this.

| Function | Command | Used for |
| --- | --- | --- |
| `admits` | `SET KEY 1 PX TIME NX` | One chat message in one or two seconds |
| `begin`, `left` | `SET KEY 1 EX SECONDS`, `TTL KEY` | The wait after a practice fight |
| `count`, `counted` | `INCR KEY` or `GET KEY`, in one script that also sets a missing life | Failed sign-ins and reset letters |
| `claim` | `SET KEY VALUE EX SECONDS NX` | What only one server may do: a lock where the original writes 1, and the round on the table |

- Values and lives are those of the original. Its counter needs two commands. If it stops between them, the count has
  no end, and after five failures the account is locked for good. Here one script does both. It also gives a full life to
  a count without an end, as soon as somebody signs in or asks for a letter at a server of ours.
  `trial/shared_world.py endless` checks both counts.
- Each call waits at most `PATIENCE`. On `Away` the limits use the own table or memory, while the wheel and the crowns wait.
- `Desk` asks single statements before or after the transaction of an action. Each is saved at once. If the connection
  has ended, it asks a second time with a new one, so a statement must do no harm twice.
