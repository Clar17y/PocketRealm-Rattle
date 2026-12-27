# Part `people` (`onlinepeople`)

Friends, blocks, friend mail, chat history, NPC activity reactions and live chat
actions (`chat:send`, `chat:pin`, `chat:unpin`). Sparring and the PvP Arena wait
for the shared `fighters` service.

## Application Entry Points

### HTTP routes

```rust
pub fn route(
    route: &Route,
    input: &Input,
    claims: Option<&Claims>,
    id: &str,
    seed: u32,
) -> Result<Option<Box<dyn Act + Send>>, Refusal>
```

Handles 20 routes (all require `SignedIn` claims):
- Friends & blocks:
  - `POST /api/v1/friends/request`
  - `POST /api/v1/friends/request/search`
  - `GET /api/v1/friends/requests/incoming`
  - `GET /api/v1/friends/requests/outgoing`
  - `POST /api/v1/friends/requests/:id/accept`
  - `POST /api/v1/friends/requests/:id/decline`
  - `GET /api/v1/friends`
  - `DELETE /api/v1/friends/:id`
  - `GET /api/v1/friends/:id/profile`
  - `POST /api/v1/friends/block`
  - `DELETE /api/v1/friends/block/:id`
  - `GET /api/v1/friends/block`
- Friend mail:
  - `POST /api/v1/friends/mail`
  - `GET /api/v1/friends/mail/inbox`
  - `GET /api/v1/friends/mail/sent`
  - `GET /api/v1/friends/mail/unread-count`
  - `GET /api/v1/friends/mail/:id`
  - `DELETE /api/v1/friends/mail/:id`
- Chat:
  - `GET /api/v1/chat/history`
  - `GET /api/v1/chat/activity/npc-reaction`

Returns `Ok(None)` for other routes (including `/api/v1/friends/:id/spar` and `/api/v1/pvp/*`).

### Live chat events (`Effect::Chat`)

```rust
pub fn chat(
    socket: String,
    actor: Claims,
    event: String,
    value: Json,
    seed: u32,
) -> Option<Box<dyn Act + Send>>
```

Called by the application door loop whenever `onlinelive::Hub` emits
`Effect::Chat { socket, actor, event, value }`. Returns `Some(act)` for
`"chat:send"`, `"chat:pin"` and `"chat:unpin"`, and `None` for unknown events.
Submit `act` through `Board::put` and deliver every `Live` event in `Done.live`
to `livebridge::Bridge` after `COMMIT`:
- `chat:send`: verifies channel membership (`world`, `casino`, current `zone:ID`,
  current `guild:ID`), trims and strips C0/C1/DEL control characters, enforces
  the 200 UTF-16 code unit bound and per-channel rate limit (`2000 ms` world,
  `1000 ms` zone/guild/casino), inserts into `chat_messages`, resolves any active
  achievement title via `realm/badges`, and emits `chat:message` to
  `Target::Room("chat:<channelId>")`. On authorization or rate-limit failure
  emits `chat:error` to `Target::Socket(socket)`.
- `chat:pin` / `chat:unpin`: confirms `accounts.role = 'admin'` before validating
  payload fields, emits `chat:error` (`FORBIDDEN`) to `Target::Socket(socket)` on
  refusal, and otherwise emits `chat:pinned` to `Target::Room("chat:<channelId>")`
  with a fresh UUID on pin or `id: null, message: null` on unpin.

### Online presence

`onlinepeople::set_online_players(&[String])` (re-exported from `onlinenews`)
updates the process-wide online player set read by `GET /api/v1/friends` and
`GET /api/v1/friends/:id/profile` for `isOnline`.

## Concurrency & Parity Guarantees

- Every two-player write (`request`, `accept`, `decline`, `unfriend`, `block`,
  `unblock`, `send mail`, `read mail`, `delete mail`) locks all characters of both
  accounts in canonical `COLLATE "C"` order via `Act::players` and `Act::roster`
  before reading or writing.
- Named parity differences from the original's unserialized recordings:
  - Mutual concurrent friend requests (`friends/friends-request-mutual-race`)
    serialize cleanly: one request succeeds (`200`) and the second is refused
    with `400 ALREADY_PENDING`, creating exactly one pending friendship instead
    of two duplicate rows. Subsequent steps that depended on the original's
    leftover duplicate row (`friends-requests-outgoing-a`, `friends-block-c-blocks-a`)
    reflect the single-row state.
  - Until `onlineapp` wires `livebridge`, `isOnline` defaults to `false` and
    Socket.IO steps in `chat` cannot connect through `/socket.io/`.
  - `/api/v1/friends/:id/spar` and `/api/v1/pvp/*` await the `fighters` service.
