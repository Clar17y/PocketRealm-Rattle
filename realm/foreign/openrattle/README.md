# The PostgreSQL client of Open Rattle

The game uses four packages of others to speak to PostgreSQL. They come from [Open Rattle](https://github.com/openrattleorg/rattle), a changed copy of Rattle that Anthropic neither makes nor approves.

| Folder | What it does |
|---|---|
| `postgres` | Speaks to the server and signs in without ever sending the password |
| `tls` | Encrypts the connection (TLS 1.3 only) |
| `x509` | Checks that a certificate belongs to the server |
| `crypto` | Does the arithmetic behind both |

The 73 files in the `src` folders are unchanged. They come from the folder `stack` at commit `f9cd6f89d1423695806cc7320c71807d98fb471c` under the [Apache License 2.0](LICENSE) with this [notice](NOTICE). The four `BUILD.bazel` files are ours. Separate test files, scripts and build files were left out.

## What was checked

In December 2026 two AI reviews, by models of two companies, read every line of these files. Neither found a trojan or a backdoor. No person has read all of them.

Outside of their tests the packages do only this:

- look up the name of the server and connect to it
- read and write on that connection
- read random bytes from `/dev/urandom`
- read the clock

The first builds and runs took place in a closed box without network or other files, and its log shows nothing else.

## What every build checks

[`SOURCES.json`](SOURCES.json) lists the SHA-256 of each file and every place that reaches out of the program. [`foreign.py`](../../checks/foreign.py) compares them before anything is built. A new file, a changed byte, `unsafe` code, a foreign function or a new place of that kind stops the build.

## How the game uses them

Only [one file](../../storage/postgres/src/lib.rt) of the game calls them, and only as a client. It also adds what they don't say: whether a change was saved, was not saved, or whether nobody knows.

## A newer version

Read every changed line first. Then `python3 -B realm/checks/foreign.py realm/foreign/openrattle --propose` prints the new lists for `SOURCES.json`.
