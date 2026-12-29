# Getting started

From nothing to a bot answering in your server, in one file. Every step here was
walked through on a clean machine against this repository; where a step needs a
real Discord token, the guide says what it prints when it works and what it
prints when it does not.

## 1. What you need

- A Linux x86-64 machine, or macOS on Apple silicon or Intel. There is no
  Windows build; on Windows run Tandem inside WSL.
- The latest Tandem release (4.13.0; Tandem is rolling release, so the latest
  is the only supported version).
- A Discord account, and permission to add a bot to a server you own.

You do not need Node, Bun, npm or Python.

## 2. Install Tandem

```sh
curl -fsSL https://github.com/Unanimous-Inc/tandem/releases/latest/download/install.sh | sh
tandem --version
```

The Linux release carries its own clang and linker; the macOS release uses the
Xcode command-line tools' clang.

Or build it from a checkout (needs a C compiler and `make`; compiling a
program also needs `clang` and `lld` today, on Arch
`sudo pacman -S --needed llvm clang`):

```sh
git clone https://github.com/Unanimous-Inc/tandem
cd tandem
make -j
./bin/tandem run examples/01-hello.tdm      # prints a hello line if it worked
```

`../tandem/bin/tandem` in this repository's instructions is that compiler: the
release binary on `PATH`, or the checkout's `bin/tandem` if you built one.

## 3. Get a token

1. Open <https://discord.com/developers/applications> → **New Application**.
2. **Bot** → **Reset Token** → copy it. Discord shows it once.
3. On the same page, under **Privileged Gateway Intents**, turn on
   **Message Content Intent** if you want your bot to read message text (see
   [Intents](#5-intents-what-your-bot-is-allowed-to-see)).
4. **OAuth2 → URL Generator**: scopes `bot` and `applications.commands`;
   permissions `Send Messages` and `Use Slash Commands` to start. Open the
   generated URL and add the bot to your server.

Keep the token out of the file. Put it in the environment instead:

```sh
export DISCORD_TOKEN='paste-the-token-here'
```

Tandem loads a project `.env` at start-up, so putting `DISCORD_TOKEN=...` in a
git-ignored `.env` also works.

Never commit it, and never paste it into a message, an issue or a screenshot. If
it has ever been in a file that went into git, reset it in the portal — the old
one is public.

## 4. Your first bot

Save this as `my-bot.tdm` anywhere. This library is a checkout and is imported
by path — an absolute path works as well as a relative one. (Tandem itself
resolves a bare dependency name such as `"discord-tdm"` through an installed
package and `package.tdm`, managed by `loki`; this repository is not published
that way.)

```tandem
// relative, if the file sits in the library checkout as examples/my-bot.tdm
import { Discord, Guilds, GuildMessages, MessageContent, slash }
  from "../src/index.tdm";
// or absolute, from anywhere else on the machine
// import { ... } from "/home/you/discord-tdm/src/index.tdm";

const bot: any = new Discord.Bot()
  .intends(Guilds, GuildMessages, MessageContent)
  .whenReady(() => println("online as " + bot.user.username))
  .hears("!ping", (message: any) => message.reply("pong"));

bot.slash(
  slash("ping", "Answer with pong")
    .handles((ctx: any) => ctx.reply("pong")),
);

// A handler that throws is a failed command, not a dead bot - but only if
// somebody is listening. Without this line the library keeps the bot reading
// and you never learn why a command stopped answering.
bot.on("error", (error: any, phase: string) => {
  println("a " + phase + " handler threw: " + String(error));
});

await bot.hook();            // reads DISCORD_TOKEN
```

Run it:

```sh
export DISCORD_TOKEN='paste-the-token-here'    # if you have not already
../tandem/bin/tandem run my-bot.tdm
```

What a good first run prints:

```
online as your-bot-name
```

That line comes from `whenReady`, which fires once every shard is ready. The
slash command is registered at the same moment (`bot.autoRegister` is on by
default), so `/ping` works in your server within a minute — Discord can take a
little while to show a newly registered command. Guild-scoped registration is
instant: `bot.devGuildId = "your-server-id";` before `hook()` registers to that
server only, which is what you want while iterating.

## 5. Intents: what your bot is allowed to see

An intent is a subscription. If you do not ask for it, the event does not
arrive. The three a first bot needs:

| intent | what it delivers |
| --- | --- |
| `Guilds` | guilds, channels, roles and threads — what lets the library turn an id into an object |
| `GuildMessages` | message creates, edits and deletes in servers |
| `MessageContent` | the **text** of those messages; **privileged**, and must also be enabled in the portal |

Interactions — slash commands, buttons, modals — arrive without any of these:
the intent governs events, not interactions. `Guilds` is what makes `guild`, `channel`
and `member` resolve on what you were given.

Without `GuildMessages` your `hears` handler never runs. Without
`MessageContent` it runs, and `message.content` is `""` — the message is there,
with its author, its id and its attachments, and no text. That is the most
common first-day confusion, and it is not a bug: flip the intent on in the
Developer Portal **and** add it to `.intends(...)`, both.

Only ask for what you use: `GuildMembers` and `GuildPresences` are also
privileged, and a bot asking for intents that are not enabled in the portal is
closed out by Discord on connect.

## 6. When it does not work

Each of these is a real message from this library, not an approximation.

The first part of each line is where the exception was raised. For a login
failure that is a file of the library's, not yours — read what follows the
colon.

**No token.** Exit status 1:

```
.../discord-tdm/src/client.tdm:830:30: Uncaught exception: 'client.login: a token is required'
```

`hook()` read `DISCORD_TOKEN` and found nothing — usually a new shell, or the
`export` was run in a different terminal.

**Wrong token.** The library asks Discord who the token is before it opens the
gateway, so a bad token fails at once, with Discord's own answer in the message
(this one was taken from a real run against the live API):

```
.../discord-tdm/src/core.tdm:617:5: Uncaught exception: 'client.login: Discord
refused the token (DiscordAPIError[0]: 401: Unauthorized (GET /users/@me, 401)).
Check that DISCORD_TOKEN is the bot token from the Developer Portal.'
```

Copy the token again from **Bot → Reset Token**. A client secret or an
application id in that variable fails exactly this way.

**Missing permission.** The bot connects, then the first command that needs a
permission answers with Discord's own error, naming what was missing:

```
DiscordAPIError[50013]: Missing Permissions (POST /channels/…/messages, 403)
```

Fix the permission on the bot's role in **Server Settings → Roles**, or re-invite
with the right scope. A permission the bot has but the *channel* denies fails the
same way — channel overwrites beat role permissions.

**Nothing happens on `!ping`.** The message reached the bot but no handler ran:
check `GuildMessages` is in `.intends(...)`, and that the prefix in `hears("!ping")`
is what you typed.

**Nothing happens, and the bot looks fine.** Check you attached an `error`
listener: the library catches a throwing handler so the bot keeps reading, and
without a listener the only evidence is a line on stderr — `discord.tdm: a
command handler threw: …`. `phase` says where it came from (`command`,
`component`, `modal`, `messageCreate`).

**A command fails with `RateLimitError`.** Discord is limiting the bot: the error
carries `retryAfter` in milliseconds. Nothing is retried for you, because a
synchronous call cannot wait — the retry belongs in the handler that can
`await delay(e.retryAfter)`. The README's
[When Discord rate-limits you](../README.md#when-discord-rate-limits-you)
section has the five-line helper.

**A command answers "The application did not respond".** The handler threw before
answering, or answered after Discord's three-second window. Anything that talks
to Discord first (`fetch`, `bulkDelete`) needs `ctx.think()` before it and
`ctx.edit(...)` after — `examples/moderation-bot.tdm` does exactly that in
`/purge`.

## 7. Before you change the library

The suite runs offline, against fake transports, in one process:

```sh
cd discord-tdm
./tests/run.sh                       # every case file, one process each
../tandem/bin/tandem run tests/smoke.tdm -- tests/cases/110-structures.tdm   # one file
```

One file while you iterate, the whole thing before a pull request. Nothing in
the suite touches Discord, so it needs no token and costs no rate limit. If you
add a behaviour, add the assertion in the matching `tests/cases/` file with it —
`docs/coverage.md` is the map from documented behaviour to the test that proves
it, and a row with `tested: yes` and no assertion under it is worse than a `no`.

## 8. Where to read next

- `README.md` — the whole vocabulary, with a section per idea.
- `examples/moderation-bot.tdm` — a bot a person would recognise: permissions,
  a warning store, a paginated view, a modal, an automod pass. Every handler in
  it is driven by `tests/cases/140-moderation.tdm`.
- `examples/ticket-bot.tdm` — subcommands, a button, a select menu, a modal and
  a poll, guarded by `tests/cases/100-example.tdm`.
- `docs/coverage.md` — what is implemented, what is documented, and what a test
  actually asserts.

## How this guide was checked

Every step above was walked through from a clean directory on the machine that
maintains this library, with the exceptions named here rather than glossed over:
the token was never a real one, so the `online as …` line is what `whenReady`
prints when the suite drives a ready shard through a fake socket, not a live
connection. The two failure messages were captured from real runs, the wrong
token one against the live Discord API.
