# PocketRealm Discord bot

Run one copy beside the game server. The server can run on its own. The bot needs no database access.

Build `//realm/online/bot:discordbot`. Export the settings below before starting. The bot ignores local `.env` files.
With `NODE_ENV=test`, a normal launch exits without connecting.
Keep credentials out of command lines and logs.

| Name | Value |
| --- | --- |
| DISCORD_BOT_TOKEN | The bot token |
| DISCORD_INTERNAL_API_KEY | Same key as the game server. Use at least 32 printable ASCII characters after trimming. |
| POCKETREALM_API_BASE_URL | The game's HTTPS base URL without a query or `/api/v1` |
| POCKETREALM_WEB_BASE_URL | The public game URL for links |
| REDIS_URL | A valid URL for compatibility. The bot makes no Redis connection. |
| DISCORD_CLIENT_ID, DISCORD_GUILD_ID | Application and server IDs |
| DISCORD_BOT_HEALTH_CHANNEL_ID | Where to announce the first successful connection |
| DISCORD_ANNOUNCEMENT_CHANNEL_ID, DISCORD_DUELS_CHANNEL_ID | Channels for announcements and duels |
| DISCORD_SUPPORT_TRIAGE_CHANNEL_ID, DISCORD_SUPPORT_CATEGORY_ID | Staff-only ticket channel and support category. Even private reports show a filtered title, realm and sensitivity flags to everyone in the channel. |
| DISCORD_PLAYER_ROLE_ID, DISCORD_VERIFIED_ROLE_ID | Roles to give linked accounts |
| DISCORD_WELCOME_CHANNEL_ID | Optional welcome channel. Leave empty to disable greetings. |
| DISCORD_SUPPORT_STAFF_ROLE_IDS | Comma-separated staff role IDs. Without these, `/staff`, `/announcement` and ticket actions are disabled. The buttons still appear. |
| DISCORD_XP_IGNORED_CHANNEL_IDS, DISCORD_XP_ELIGIBLE_CHANNEL_IDS | Optional comma-separated channel IDs |
| DISCORD_LEVEL_ROLE_MAP | Optional comma-separated pairs of level and role ID, e.g. `2:123456789012345678` |
| DISCORD_EMOJI_MAP | Optional comma-separated emoji overrides, e.g. `welcome=<:wave:123456789012345678>` |
| SSL_CERT_FILE | Optional path to trusted roots in PEM format. Defaults to `/etc/ssl/certs/ca-certificates.crt`. |
| LOG_LEVEL | Use trace, debug, info, warn, error, fatal or silent. The default is info in production and debug elsewhere. Only silent hides startup and fatal errors. |

Enable the server members and message content intents. Allow the bot to view channels, read history,
send messages, embed links, create and manage private threads and post in them. Allow it to manage roles and
put its role above the ones it assigns. IDs have 17 to 20 decimal digits.

After [installing the binary](../HOSTING.md#discord-bot), run `./discordbot register` once to replace
the guild command list and exit.
Run `./discordbot` with the same settings for normal service. Stop with SIGTERM or SIGINT.
A fatal gateway close requires operator attention. Restarting loses cooldowns and delivery claims.

Use `//realm/online/bot:botstandstill` only in the comparison lab. Its clock reads noon UTC on
17 June 2026. Polling periods and claim lifetimes are divided by 60. Heartbeats and server retry
delays use real time. Both binaries use `SSL_CERT_FILE` and accept `pure` for local tests.
Use only invented settings in these tests. Successful `parseBotConfig` replies include the bot token and
game key.
The original's two preview scripts for developers have no counterpart here.

## Delivery and retries

A busy manual role sync can be retried after the scheduled sweep finishes.
A notice stays pending if the last attempt is rate-limited. A missing reply after a message or a ticket
registration calls for checking both services before posting a replacement.

As in the original bot, a lost reply after the game saves an XP adjustment looks like a failure, so check `/xp` before trying again.

## Fault checks

Use a checkout reserved for the lab. From the root run
`python realm/online/bot/trial/faults.py REQUEST_SCRIPT REQUEST_DIRECTORY --check` to check the manifest.
Replace the last option with proof, runtime or individual fault names to run those
cases through the lab. With no selection it runs all cases. The log in the request directory, named
`faults.log` names each detector and its request numbers.
Each build changes one source temporarily. Wait for restoration before committing.
Rebuild the unchanged program before comparing the full suites.

## Set up a Discord server

In a private working folder set DISCORD_BOT_TOKEN and DISCORD_GUILD_ID and run
`./discordbot setup`. Use a bot with View Channel, Send Messages, Read Message History,
Use Application Commands, Manage Channels, Manage Roles, Create Public Threads,
Create Private Threads, Manage Threads, Send Messages in Threads and Manage Server.
Webhook creation also needs Manage Webhooks. No kick or ban access is needed.
Keep the bot's role above the roles it assigns.

The command reads `.discord-setup.env` two folders up and then in the working folder.
Values in these files override the environment. To block extra words, set
DISCORD_AUTOMOD_EXTRA_KEYWORDS to a comma-separated list. Setup creates missing roles
and channels, puts every channel under its category and restores the permissions of the read-only
and private ones. An existing public channel keeps its permissions. Setup checks the last 50 messages
for each starter title. It updates the four AutoMod rules by name. Resolve any conflicts
it reports and run it again.

Copy the printed IDs to the bot settings. Setup does not print the roles PocketRealm Staff, Moderator
and Support Triage. Copy their IDs from Discord into DISCORD_SUPPORT_STAFF_ROLE_IDS, separated by commas,
so that their members can use the staff commands. If the API mirrors reports, copy
DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL from the working folder's `.discord-setup.env`
to the API's private settings. Keep this file private. Setup replaces it with mode 0600.

## Upload duel images

With the bot settings above, run `./discordbot emojis FOLDER`. Put the PNG bars in
that folder and action icons in its `icons` subfolder. The name before the extension
is the Discord emoji name. Use two to 32 letters, digits or underscores.
The command reuses names already in the application. If it stops, run it again.

Copy the printed DISCORD_EMOJI_MAP value into the bot environment and restart the bot.
Quote the value in a shell. Keep any other overrides you need in the same comma-separated
list. Names without an override keep their built-in images.
