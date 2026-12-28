# Offline bot lab

Run from the repository root with the prepared image and a game checkout containing revision 49b2bb4e. The wrapper reads the original source from the commit. It compiles that source and runs both sides in a container with only loopback. All accounts and credentials are fixtures. No live bot configuration is needed.

```
python -m online.bot.lab --game game test
python -m online.bot.lab --game game replay start lookup
python -m online.bot.lab --game game record pure-xp
python -m online.bot.lab --game game --bot ./discordbot replay start
```

In the managed lab use the request service from the root. Send `record SUITE...`, `original SUITE...`, `test` or `commit`. Use at most six suites per request. Record only when changing the reference. The wrapper copies out only the names supplied to record.

## Recordings

Each file in `recordings` is a gzip compressed JSON array. Each entry is one step, in order. Cases live in `cases`. A wire suite starts a new bot and normally adds a ready step. A case supplies the event and game answers. It can schedule a Discord failure by method and route, reject a Redis operation or stop the bot. Unrecognized requests, unused failures and unconsumed answers fail the run.

The five `pure-*` suites call the original compiled exports. Each entry holds module path, export name, arguments and value or exception. Maps become ordered pairs. Card builders use their own JSON conversion. The XP cases also include normalized text when the original returns a fingerprint. The lab checks the text against that fingerprint. A replacement started with the argument `pure` gets each recorded call as a line `{"path", "name", "args"}` and answers with a line `{"value"}` or `{"error": true}`. Whether a call fails has to agree, the words of an error and the normalized text are not compared. For the wire suites the replacement receives the environment of the original, and the argument `register` for registration.

Wire entries contain a step name, ordered requests grouped in `lanes`, allocated IDs, Redis commands and idle reads. Exits record the exit code and signal. The main lane preserves interaction order across both services. The three jobs may interleave. Each keeps its own order. Generated IDs bind by kind and occurrence, including references in paths and message text. The comparison checks request counts, methods, paths, decoded query parameters, JSON values, audit reasons, identify and resume data and observed close codes. Object key order is immaterial. Array order matters. The comparison test mutates a request sequence and swaps two independent jobs.

Initial reads and scripted job reads count. Other empty timer polls are checked for the expected method, route, query and absence of a body. Their timing and count vary and are kept in `idle` for inspection only. Redis is diagnostic because a replacement may keep claims in memory. In the suites `redis-*` it refuses commands, so only the original can replay them. Library headers, connection properties, credentials, heartbeat jitter and logs are excluded. Heartbeats are acknowledged except during the missed heartbeat case. A 429 retry must respect the supplied wait.

## Time and scope

Wall time is fixed. The original loads `time.mjs` to divide its three job intervals by 60. Redis expiry uses the same factor on a monotonic clock. The replacement must provide equivalent lab timing for timed cases. The expiry suite takes just over a minute. Network waits use real time. Steps wait for pending replies and a quiet period, with explicit waits for startup, jobs, reconnects, delays and signals. A quiet period cannot prove the absence of arbitrarily late work.

The stand-ins implement the subset exercised by the bot. The gateway supports small masked client frames and JSON dispatch. Game answers come from the original response types. The lab tests client behavior against those answers. It does not validate a live service, game persistence or operator scripts.
