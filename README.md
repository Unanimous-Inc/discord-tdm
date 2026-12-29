# discord.tdm

A Discord bot library for [Tandem](../tandem): it gives a bot the shape
discord.js taught everyone — guilds, channels, messages, interactions — in
Tandem's own vocabulary, for people writing Tandem bots who would rather not
carry TypeScript and a `node_modules` tree.

**Docs status:** documents discord-tdm against Tandem 4.13.0, checked against
the tree at `07272ab`. `./tools/parity-count.sh --check` holds every number in
[Parity with discord.js](#parity-with-discordjs) to `src/` and `tests/`, so a
stale count fails a command rather than misinforming a reader. The counts are
derived, not hand-edited: after changing `src/` or `tests/`, run
`./tools/parity-count.sh --fix` instead of editing a number yourself.

**Voice** means two different things here, so this page says which one it has.
Voice *channels* are modelled and voice *state* is tracked: `VoiceChannel`
carries `bitrate`, `userLimit`, `rtcRegion` and `videoQualityMode` with the
setters Discord accepts, `VoiceRegion` and `fetchVoiceRegions()` read the region
list, and `voiceStateUpdate` arrives as a `VoiceState` and is cached per guild.
Voice *audio* — joining a voice connection, sending or receiving Opus — is not
implemented and there is no call that pretends to be. What can be measured
without a token — the Opus round trip and the RTP packet layout — is in
[`voice/`](voice/README.md); see [Known gaps](#known-gaps).

<img src="assets/icon.svg" width="64" height="64" alt="">

**Memory:** the bot keeps an in-memory cache of every guild, channel, member and
user it has seen, and *users include every message author* — so a bot in a busy
hall grows with the number of distinct people it has ever seen. That is
discord.js's default too, and so is the answer: a cache with no lifetime keeps
everything, and `bot.sweep({ users: 600000 })` drops a user nobody has seen for
ten minutes (see [Cache lifetimes](#cache-lifetimes)). Nothing else is unbounded:
messages are cached per channel only for pages the bot asked for, and a lifetime
on any of them is the same one-line option.

## Requirements

- The Tandem compiler, 4.12.0 or newer. Install the latest release with the
  one-script installer:

  ```sh
  curl -fsSL https://github.com/Unanimous-Inc/tandem/releases/latest/download/install.sh | sh
  ```

  or build `../tandem/bin/tandem` with `make` there. Tandem is rolling release:
  there is no LTS, and the latest release is the only supported version. This
  tree is documented against 4.13.0, and CI builds the `v4.13.0` tag; a unit
  that needs a newer compiler moves the pin in its own commit.
- Nothing else. Networking, WebSockets, TLS and the filesystem are in the
  Tandem runtime.

**New here?** [docs/getting-started.md](docs/getting-started.md) goes from a clean
machine to a bot answering in your server: installing Tandem, a token that stays
out of your files, the intents a first bot needs, and what each failure actually
prints.

## Quick start

```tandem
import { Bot, GatewayIntentBits, slash, required } from "./src/index.tdm";

const bot = new Bot()
  .intends(GatewayIntentBits.Guilds, GatewayIntentBits.GuildMessages)
  .whenReady(() => println("online as", bot.user.username))
  .hears("!ping", (message: any) => message.reply("pong"));

bot.slash(
  slash("echo", "Says it back")
    .text("text", "What to say", required)
    .handles((ctx: any) => ctx.say(ctx.text("text"))),
);

await bot.hook("YOUR_BOT_TOKEN");   // or set DISCORD_TOKEN and call hook()
```

Commands are registered automatically on READY. Set `bot.devGuildId` first to
register in one guild while developing (updates appear instantly).

## Run

```sh
../tandem/bin/tandem run src/main.tdm
../tandem/bin/tandem run tests/smoke.tdm   # offline suite, no token needed
```

## Tests

The suite is offline: no token, no network, no Discord connection. It is one
case file per area under `tests/cases/`, each of which exports `run()` holding
one `area(name, body)` per group of assertions. An area that throws fails that
area and the areas after it still run.

```sh
../tandem/bin/tandem run tests/smoke.tdm                        # every area
../tandem/bin/tandem run tests/smoke.tdm -- tests/cases/010-core.tdm
./tests/run.sh                                                  # one process per file
./tests/run.sh 050                                             # only matching files
```

`tests/smoke.tdm` runs the areas in one process and prints a line per area,
then `total pass=… fail=…`, and exits nonzero if anything failed.
`tests/run.sh` starts one compiler per case file, so a case that takes the
process down with it cannot hide the others.

`docs/coverage.md` is the matrix of what the README documents against what is
implemented and what is tested; `tools/coverage-count.sh` prints its totals.

Benchmarks run under a shared lock and print the load average before and after,
because a number without it is not a measurement on a machine other work also
uses:

```sh
./benchmarks/run.sh              # library costs per operation
./benchmarks/run.sh full         # adds the 100,000-entry collection
./benchmarks/run.sh collectors   # waiting collectors and interaction dispatch
./benchmarks/run.sh dispatch     # the dispatcher on its own
./benchmarks/run.sh interactions # one INTERACTION_CREATE, split into its parts
./benchmarks/run.sh hotpath      # one MESSAGE_CREATE handler, split into its parts
./benchmarks/prof.sh             # the event path by percentile, ten runs
./benchmarks/rest-io.sh          # one REST call out and back over loopback
```

Each line is `bench,<name>,…,min_us=,median_us=,ops_per_sec=`; the minimum of
five rounds is the number to read, and a row that moved by less than the load
difference between two runs is not a result.

`interactions` runs one row per process on purpose: a program that ran all six
rows used to end with exit 139 and no message past a few thousand `JSON.parse` calls
or structure constructions. That was a Tandem collector fault — it read an object
map's key table as a coroutine and scanned it as a C stack — fixed in tandem at
`b8ba9df`. `benchmarks/repro-json-parse-crash.tdm` is the 59-line program
that showed it with no library involved, and its header says what it really was
rather than the cumulative-allocation reading it was first reported as.

`prof.sh` is the other shape: a batch of five rounds answers what one operation
costs and cannot describe a tail. `benchmarks/prof.tdm` times every iteration
and prints p50/p95/p99 beside a batched throughput figure with no clock in it,
one row per layer (`decode` is `JSON.parse` alone, `dispatch` is the parsed
payload through `Client._dispatch`, `full` is both) across the event types a bot
receives, with allocations per event from the runtime's counters and the live
heap per cached member. It compiles once, then starts a process per run only
when the box is quiet in `vmstat`: a run beside another lane's compile measures
the other lane, and the runner says so. `rest-io.sh` measures one REST call out
and back over loopback against a server that keeps the connection open and one
that closes after every answer, which separates the library's work from the
socket.

## Parity with discord.js

Every number in this section is printed by `tools/parity-count.sh`, which reads
`src/` and `tests/` instead of trusting this file. `./tools/parity-count.sh
--check` exits non-zero when a number here disagrees with the tree, so a stale
claim fails a command rather than misinforming a reader.

| measure | count |
| --- | --- |
| exported classes in `src/` | 156 |
| class members | 2192 |
| case files under `tests/cases/` | 68 |
| case areas | 576 |
| assertions | 5355 |
| events in `Events` | 85 |
| reference classes | 206 |
| reference class members | 1843 |
| reference classes present here | 106 |
| reference members not here | 243 |

The reference side is `tools/reference-surface.txt`: the names discord.js 14.28.1
exports, taken from the package's `typings/index.d.ts` and committed here because
the suite never touches the network. It holds names only, no code — 206 classes
and 1843 declared members. **106 of those classes exist here, and 243 members the
reference declares on the classes that do exist are not in this tree.** The
script prints both lists by name, so "what is missing" is a command rather than a
paragraph that goes stale.

A member counts as present when it is reachable through the chain a class
extends, in the tree and in the reference alike, so an inherited member is not
reported missing. What these counts cannot say is whether a name that exists
behaves the way discord.js does; that is the suite's job, and the differences
this library keeps on purpose are recorded in
[docs/reference-divergences.md](docs/reference-divergences.md).

## The syntax

The library reads like a sentence. Small exported words fill in the blanks:

| word | meaning |
| --- | --- |
| `required` / `skippable` | whether an argument must be given |
| `whisper` / `aloud` | ephemeral reply or not |
| `primary` `secondary` `success` `danger` `link` | button styles |

### Commands

```tandem
slash("userinfo", "About a user")
  .user("who", "The user", required)
  .text("format", "How to show it")
  .choices("json", "text")        // shapes the last argument
  .whole("page", "Page")
  .range(1, 10)                   // min/max of the last argument
  .text("note", "Note")
  .lengths(1, 200)
  .text("query", "Search")
  .auto()                        // autocomplete on the last argument
  .flag("private", "Only you see it")
  .only(PermissionFlagsBits.ManageGuild)
  .dm(false)
  .handles((ctx: any) => {
    const who = ctx.userArg("who");
    ctx.say(who.username, whisper);
  });
```

Argument kinds: `.text`, `.whole` (integer), `.number`, `.flag` (boolean),
`.user`, `.channel`, `.role`, `.mention`, `.file`.

Subcommands and groups take a callback scoped to them:

```tandem
slash("admin", "Admin tools")
  .sub("ban", "Ban a member", (s) => {
    s.user("target", "Who", required);
    s.text("reason", "Why");
  })
  .group("config", "Settings", (g) => {
    g.sub("get", "Read a setting", (s) => { s.text("key", "Which"); });
  });
```

Read them with `ctx.sub()` and `ctx.group()`; arguments nest automatically.

Components V2 and polls go straight into a message:

```tandem
channel.send(container(display("Status"), separator(),
  section("All good").accessory(thumb(iconURL))));

channel.send({ poll: poll("Best?").answer("A").answer("B").lasting(24) });
```

A message built from Components V2 carries the `IsComponentsV2` flag for you,
because Discord only renders them with it. Discord also refuses `content`,
`embeds` and `poll` in the same message as those components, so mixing them is
an error that says which one to remove; put the text inside `display(...)`.

A standalone webhook needs only an id and a token:

```tandem
const hook = new Discord.WebhookClient(id, token);
hook.send("hi");
```

### Localizations

```tandem
slash("ping", "Reply with pong")
  .localize("de", "ping", "Antwortet mit pong")
  .localize("fr", "ping", "Repond pong")
  .text("reason", "Why", required)
  .argLocalize("de", "grund", "Warum");
```

`.localize(locale, name, description)` is the command's own name and
description in another locale; `.argLocalize(...)` is the argument declared
last. Either argument may be left out when you only have one of the two, and a
locale is whatever tag the API accepts — `"de"` or `"de-DE"`. Both land in
`name_localizations` / `description_localizations` in the registration payload,
where Discord shows them to a client whose language matches.

### Commands in other files

A command file is an ordinary module exporting a command named after the
file:

```tandem
// commands/ping.tdm
import { slash, CommandInteraction } from "../index.tdm";
export const ping = slash("ping", "Replies with pong")
  .handles((ctx: CommandInteraction) => ctx.say("pong"));
```

Tandem's dynamic `import()` resolves against modules already in the program, so
a folder of command files is indexed at build time:

```sh
tools/commands-index.sh commands commands/all.tdm ../index.tdm
```

That writes `commands/all.tdm`, and the bot mounts it:

```tandem
import { all } from "./commands/all.tdm";
bot.mountAll(all);            // or: bot.mount(new Discord.Commands().addAll(all));
```

The registry itself is the library feature: `Commands.add(...)`,
`Commands.addAll(list)`, `Commands.merge(...bags)`, and `Bot.mount(...)` /
`Bot.mountAll(list)`. A working example lives in
`tests/fixtures/commands/`.

### Sharding

One gateway connection per shard. With more than one shard the default is a
separate OS process per shard, supervised by `ShardingManager` (`.processes()`);
`.coroutines()` runs them all in one process instead, sharing the caches.

```tandem
const bot: Discord = new Discord.Bot()
  .intends(Guilds, GuildMessages)
  .split(auto)                        // or .split(4)
  .whenShardReady((shard: Shard) => println("shard", shard.id, "ready"))
  .whenShardDown((shard: Shard, code: number) => println("shard", shard.id, "down"))
  .ready(() => println("all shards ready as", bot.user.info.username));

await bot.hook(Token);

bot.shards.count;                     // running shards
bot.shards.get(2);                    // a Shard
bot.shards.every((s: Shard) => s.ready);
bot.shardOf(guildId);                 // which shard owns a guild
bot.shards.restart(2);                // reconnect one
bot.shards.stop();                   // all
```

`split(auto)` asks `/gateway/bot` for the recommended count and
`max_concurrency`; startup spaces IDENTIFY calls 5 seconds per bucket, where
shard `i` belongs to bucket `i % max_concurrency`. `bot.shards.identifySpacing`
changes that interval, which a test or a local gateway wants small.
`ready` fires once when every shard is ready; `shardReady` fires per shard.
A shard that comes back on its existing session rather than identifying again
is `shardResume`, and its second argument is how many dispatches Discord
replayed to fill the gap:

```tandem
bot.whenShardResume((shard, replayed) => println("shard", shard.id, "back,", replayed));
```

A reconnect the gateway asks for (`op 7`) is answered at once rather than after
a backoff: Discord sends it to move a client off a session that is still
healthy, so waiting first delays the thing it asked for.

An invalid session (`op 9`) carries the same distinction one level down: Discord
sets `d` to say whether the session may still be resumed (`true`) or is gone
(`false`). The gateway keeps the session when `d` is true and re-identifies only
when it is false, after the one-to-five second wait the protocol asks for.

### Inside a handler

```tandem
ctx.say("hello");            // reply
ctx.say("hello", whisper);   // ephemeral
ctx.whisper("psst");         // ephemeral
ctx.think();                // defer, then ctx.edit("done") later
ctx.edit("done");
ctx.follow("one more");
ctx.drop();                 // delete the reply
ctx.swap({ content: "new" }); // component interactions: replace the message
ctx.form(modal);            // open a modal
```

Readers: `ctx.text(name)`, `ctx.whole(name)`, `ctx.number(name)`,
`ctx.flag(name)`, `ctx.userArg(name)`, `ctx.memberArg(name)`, `ctx.channelArg(name)`,
`ctx.role(name)`, `ctx.mention(name)`, `ctx.file(name)`, `ctx.sub()`,
`ctx.group()`. The three that would shadow a structure carry `Arg` — `ctx.user`
is the person who ran the command, `ctx.channel` the channel it ran in,
`ctx.member` their guild member — so those options are read with
`ctx.userArg(name)`, `ctx.channelArg(name)` and `ctx.memberArg(name)`.
Autocomplete: `ctx.focused` and `ctx.pick([...])`. Modal submit: `ctx.value(id)`,
`ctx.values(id)`, `ctx.field(id)`. Everywhere: `ctx.from` (user), `ctx.where`
(channel), `ctx.server` (guild).

### Embeds and components

```tandem
const card = embed()
  .title("Status").about("All systems go").color("Blurple")
  .field("uptime", "42s", true)
  .footer("discord.tdm", iconURL)
  .when();

const controls = row(
  button("ok", "OK", success),
  button("docs", "Docs", link).to("https://example.com"),
  menu("pick").placeholder("Choose").option("One", "1", "The first"),
);

channel.send(card);            // a builder is a valid send argument
channel.send(row(button("hi", "Hi")));
channel.send({ content: "hi", embeds: [card], components: [controls] });
```

Forms:

```tandem
const modal = form("rename", "Rename")
  .input(input("name", "New name").placeholder("...").limits(1, 32));

bot.whenForm("rename", (ctx: any) => ctx.reply("hello " + ctx.value("name")));
```

The component that opened a modal can wait for its own submission instead:
`const submitted = await ctx.awaitModalSubmit({ timeout: 30000 });` answers the
`ModalSubmitInteraction` (or `null` on timeout), with the same `value(id)`,
`values(id)` and `field(id)` readers.

### Events

`bot.when(name, ...)` hands a handler the structure the library models for that
event (a `Message`, a `GuildMember`, an `Interaction`) and the payload Discord
sent for events it does not model yet. A handler fires once per event. A leave
carries only what Discord sends for one — `member.user` and the id — so
`roles`, `joinedAt` and the rest are empty there; fetch the member if you need
them and the person is still in the guild.

```tandem
bot.when("messageCreate", (message: Message) => { ... });
bot.whenReady(() => ...);
bot.whenMessage((message: Message) => ...);
bot.whenInteraction((interaction: Interaction) => ...);
bot.whenJoin((member: GuildMember) => ...);
bot.whenLeave((member: GuildMember) => ...);
bot.hears("!ping", (message: Message) => ...);
bot.hearsWith("!say", (message: Message, rest: string) => ...);
bot.whenButton("id", (interaction: ButtonInteraction) => ...);
bot.whenMenu("id", (interaction: StringSelectMenuInteraction) => ...);
bot.whenComponent("id", (interaction: any) => ...);
bot.whenComponentStarts("ticket:", (interaction: any) => ...);
bot.whenForm("id", (interaction: ModalSubmitInteraction) => ...);
bot.whenFormStarts("note:", (interaction: ModalSubmitInteraction) => ...);
bot.whenTyping("command", (interaction: AutocompleteInteraction) => ...);
```

Every name in `Events` reaches a handler, and that is now a test rather than a
claim: `tests/cases/145-events.tdm` registers a listener for every one of them,
dispatches the frame Discord really sends, and reads `Object.keys(Events)` at
the end so a name added to the table with nothing emitting it fails the suite.
Two names were failing that audit:

- **A guild outage is not a guild deletion.** Discord sends `GUILD_DELETE` with
  `unavailable: true` when a guild goes down, and it used to arrive as
  `guildDelete`: the guild left the cache and a handler said goodbye to a guild
  the bot never left. It now keeps the guild, marks it `available = false`, and
  raises `guildUnavailable`.
- **A shard that cannot connect says so.** A socket that could not be opened
  threw into the `Promise.allSettled` in `Shards.spawn` and disappeared, so a
  bot with a broken transport heard nothing at all. It now raises `shardError`
  with `(error, shardId)`, the shape discord.js uses.

### When a handler throws

A handler that throws is a failed command, not a dead bot. Every handler the
library calls — an event listener, a command, a button, a modal, an autocomplete
response, a collector's callback — runs inside a guard that reports the exception
and carries on:

```tandem
bot.on("error", (error: any, phase: string) => {
  println("a " + phase + " handler threw: " + String(error));
});
```

`phase` is the event name for a listener (`"messageCreate"`) or the kind of
interaction that failed (`"command"`, `"component"`, `"modal"`, `"autocomplete"`,
`"collector"`). The value is whatever was thrown, including a bare string, which
is how Tandem's own runtime errors arrive.

Without a listener the same line goes to stderr, because an author who never
learned the bot was failing has nothing to go on. What the library will not do is
answer the interaction for you: an unanswered command shows Discord's own "The
application did not respond", which is honest about a handler that threw before
it replied.

This is not decoration. Before it existed, a single throwing handler unwound
through the gateway's read loop — and that loop is a coroutine, so it ended: the
process stayed up, the shard looked connected, and the bot never read another
frame. `tests/cases/095-gateway.tdm` drives two message frames through a fake
gateway, one that throws and one that does not, and asserts the second one is
still routed.

### Cache lifetimes

Caches keep what they are given until you tell them otherwise:

```tandem
bot.sweep({ guilds: 3600000, users: 600000, members: 900000, messages: 300000 })
   .start();                                   // lifetimes in milliseconds
await bot.sweepForever(30000);                 // sweep every 30 s, from main
```

`sweepNow()` runs one pass and returns what it dropped:
`{ guilds, users, channels, members, messages }`. Members live in per-guild
caches and messages in per-channel ones, so their lifetimes are applied as the
pass walks the guilds and channels. `sweepForever(interval)` repeats until
`stopSweeper()`, and has to be awaited from the bot's own main because a
coroutine nothing awaits never starts in Tandem. A lifetime of 0 — the default —
keeps everything, and a write with no lifetime set costs one comparison and
nothing else.

An entry is timed from its **last write**, not its first, so re-caching a member
on every event keeps that member alive. Entries that predate the lifetime being
set are stamped by the first sweep rather than dropped by it.

A lifetime can be written in two places, and they mean different scopes.
`bot.sweep({ members: … })` is the client's number: it applies to every guild for
that pass and is handed to the sweep rather than written onto each cache, so it
never erases a number set on one. A collection's own `ttl` is the narrow one:

```tandem
guild.members.ttl = 900000;      // this guild only, left alone by the client
channel.messages.ttl = 300000;   // this channel only
```

The client's number wins while it is set. Setting it back to 0
(`bot.sweep({ members: 0 })`) hands the decision to the collections again, so a
guild can be cached tighter than the rest without losing that when the client
passes over it.

### One object per user

A `User` is built in one place, so a payload naming a user the cache already
holds gets that object back rather than a second copy. That is the reference
identity discord.js gives, and code compares these objects with `===`:

```tandem
bot.whenMessage((message: any) => {
  message.author === message.member.user;              // true, not just .equals()
  message.author === bot.users.get(message.author.id); // and it is the cache entry
});
```

The cache is the boundary of that promise. Inside one frame the author and the
member's user are always the same object. Across frames it holds while the entry
is in `bot.users`, which with no lifetime means until the process exits. Give
users a lifetime (`bot.sweep({ users: 600000 })`) and one nobody has written for
ten minutes is dropped: the next payload for that id builds a new object, so
`===` against a reference you kept is then false while `.equals()` — by id — is
still true. Carry ids across frames, not user objects.

Every user the client sees goes into that cache, message authors included — the
reason the opening says to set a `users` lifetime on a busy bot.

Members and guilds follow the same rule, one level out. A `GUILD_MEMBER_UPDATE`
patches the member already in `guild.members` instead of building a second one,
so a handler that kept the object from the join event still sees the new
nickname on it, and `member === guild.members.get(member.id)` stays true across
events. `member.guild` is a getter onto `bot.guilds`, not a copy: it answers the
cached guild, and answers `undefined` once that guild has been swept rather than
handing back a stale one.

### Direct message channels

A DM is a channel with one recipient, and the door to it hangs off the person
rather than the client: `user.createDM()` posts to Discord and answers the
`DMChannel`, `user.dmChannel` answers the conversation the cache already holds
(`null` when there is none), and `user.deleteDM()` closes it. A `GuildMember`
answers both from the user behind them, so a bot that greets a new member never
has to look the user up first.

```tandem
import { DMChannel, GuildMember } from "./src/index.tdm";

const member: GuildMember = guild.members.get(id);
const dm: DMChannel = member.createDM();     // POST, the channel comes back
dm.send({ content: "welcome" });

const open: any = member.dmChannel;          // null when no DM is cached
if (open !== null) { member.deleteDM(); }    // DELETE, by the user's id
```

`DMChannel` extends `TextChannel`, so everything a text channel does — `send`,
typing, pins, the message cache — works there unchanged, and `recipient` is the
`User` at the other end. Cases 110, 113 and 117 pin these calls and the routes
they take.

### What a message carries

A message's attachments, stickers and reactions are plain arrays, read in the
order Discord sent them:

```tandem
bot.whenMessage((message: any) => {
  for (const file of message.attachments) {
    println(file.name, file.contentType, file.size, file.url);
  }
  if (message.stickers.length > 0) { println(message.stickers[0].name); }
  for (const reaction of message.reactions) {
    println(reaction.emoji.identifier, reaction.count, reaction.me);
  }
});
```

A reaction is an object with its own calls:

```tandem
const reaction = message.reactions[0];
reaction.count;          // how many people reacted
reaction.countDetails;   // { burst, normal }: super reactions and ordinary ones
reaction.meBurst;        // the bot super-reacted
reaction.burstColors;    // ["#ff0000", ...], or null
reaction.partial;        // true when the payload carried no count at all
reaction.valueOf();      // a custom emoji's id, or a unicode emoji's character
reaction.toJSON();       // count, me, meBurst, burstColors, countDetails, emoji, message
await reaction.react();  // the bot's own reaction, on this emoji
await reaction.remove(); // clear the reaction for everyone; answers the reaction
await reaction.fetch();  // read the message again and take this count back out
```

`remove()` answers the reaction with its count at 0. `fetch()` reads the message
and patches this reaction from it; a reaction the message no longer carries
reads a count of 0 rather than the stale one.

An attachment's `name` is its filename — Discord calls the field `filename`
there, and older payloads call it `name`, so both are read — `spoiler` is true
when the filename starts with `SPOILER_`, and `height`/`width` are `null` rather
than 0 for a file with no dimensions. A sticker in a message carries no `type`, so it reads
as a standard sticker (1) unless it names a guild.

A voice message's attachment carries its own fields, and every attachment
answers a bitfield and a plain object:

```tandem
file.duration;   // duration_secs: the length in seconds, or null
file.waveform;   // the sampled waveform, or null
file.title;      // the title Discord rewrote the name into, or null
file.flags;      // AttachmentFlagsBitField: file.flags.has(AttachmentFlags.IsClip)
file.toJSON();   // every field above, flags as a number and spoiler as the test
```

Sending a file is `files:` on the options, and it goes as multipart with the
payload in its own part:

```tandem
await channel.send({ content: "the log", files: [{ name: "log.txt", data: text }] });
```

An empty `files` list is a plain JSON request, not an empty multipart one.

### When Discord rate-limits you

A 429 raises `RateLimitError`, never a silent wait, and it carries the three
things a caller needs:

```tandem
try {
  await channel.send({ content: "hello" });
} catch (e) {
  if (e is RateLimitError) {
    println(e.retryAfter + "ms, bucket " + e.bucket + ", global: " + String(e.global));
  }
}
```

`retryAfter` is in **milliseconds**, `global` says whether the whole bot is
limited or only this route, and `bucket` is Discord's own bucket id when it sent
one. The number comes from the response body when there is one and from the
`X-RateLimit-Reset-After` header when there is not, so a proxy that answers a 429
with an empty body still gives you the wait instead of a JSON error.

There is no retry inside the transport, and no bucket queue: a synchronous
function cannot wait for `delay`, and blocking the event loop for a second would
stall the heartbeat and drop the connection. For code that is already async,
`rest.requestWithRetry(method, path, options, retry)` is the opt-in wrapper: it
retries only a `RateLimitError`, after the wait Discord named, at most
`attempts` times (default 4), and throws the error rather than waiting when
`retryAfter` is past `maxWait` milliseconds (default 15000). `rest.request`
itself still sends once and never sleeps. Otherwise the wait belongs to whatever
is already async — which, in a bot, is the handler:

```tandem
async fn sendWithRetry(channel: any, payload: any): any {
  let last: any = null;
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      return channel.send(payload);      // the same payload object, every time
    } catch (e) {
      if (!(e is RateLimitError)) { throw e; }
      last = e;
      await delay(e.retryAfter);
    }
  }
  throw last;
}
```

Re-sending the same `payload` sends the same body: the transport serialises what
it is handed and keeps nothing, so a retry cannot double-encode or lose a field
(and a test pins it). What the library will not do for you is decide how many
times to try — an unbounded retry on a bot being limited by its own bug is an
outage that lasts.

### Reading history

One request carries at most 100 messages, so anything past a screenful has to
walk a cursor:

```tandem
const recent = await channel.fetchAllMessages({ limit: 500 });
for (const message of recent.values()) {
  if (message.author.bot) { continue; }
  await message.delete();
}
```

`fetchAllMessages(options)` returns a `Collection` newest first, paging with
`before` until it has `limit` messages (default 500) or reaches the end of the
channel. `pageSize` (default 100, capped at Discord's 100) is how many it asks
for per request, and `before` starts the walk older than a given message id.
Every page also lands in the channel's message cache — so a bot that pages
1,000 messages has 1,000 message objects in memory whether or not it keeps the
returned `Collection`, and a `bot.sweep({ messages: ... })` is what gives them
back. A `limit` below 1 is refused rather than answering an empty collection,
because "no messages" and "a limit nobody meant to pass" look identical
downstream.

Wherever a `Collection` is what you get back, the single-value reads answer
`undefined` instead of ending the program: `first()` and `last()` on an empty
collection, and `at()` on an empty collection or past either end. The counted
forms are lists, so `first(2)` on an empty collection is `[]`. That is the shape a caller
guards on — `const last = history.last(); if (last === undefined) { ... }` — and
on this runtime a read past the end of an array is an error that stops the
process, so the guard has to be answered by the library rather than written by
every author.

### Bulk deleting

`channel.bulkDelete(messages, filterOld)` takes a list of ids or `Message`s, one
id, or a count meaning "the newest N", and returns the ids it deleted rather
than the API's (empty) answer. Discord refuses a bulk delete that contains a
message older than two weeks, so `filterOld` — default `false`, as in discord.js
— drops those client-side first, rather than letting the whole request come
back as a 400 that names none of the offenders. What survives goes out as one
request when two or more remain, as a plain delete when exactly one does, and
nowhere at all when the filter leaves none:

```tandem
channel.bulkDelete(50, true);               // the newest 50 it is allowed to delete
channel.bulkDelete(recent.values(), true);  // a Collection of messages
```

More than 100 ids is refused with a message that says so, because the endpoint
takes at most a hundred and the caller is the only one who can decide how to
page.

`Webhook#url` is `https://discord.com/api/webhooks/<id>/<token>` and
`Webhook#toString()` returns it, as discord.js does — which means **the url is
a live credential**. Do not log a webhook object or an error message that
interpolates one.

### What a guild can be read for

The fetchers that return a collection return one, and the rest return the
structure the docs name:

```tandem
const logs = guild.fetchAuditLogs({ limit: 50, actionType: 20 });
for (const entry of logs.entries.values()) {
  entry.action;          // the numeric action type
  entry.userId;          // who, or "" when Discord did not say
  logs.users.get(entry.userId);   // the same object the message cache holds
}

for (const rule of guild.fetchAutoModerationRules().values()) {
  rule.name; rule.enabled; rule.triggerMetadata;
}
guild.fetchWelcomeScreen().welcomeChannels;
guild.fetchWidget();                // the public Widget, or null when switched off
guild.fetchTemplates().get("abc").url;  // https://discord.new/<code>, keyed by code
bot.fetchGuildTemplate("abc");          // one GuildTemplate by its code or link
bot.fetchCommands();                // what is registered, as ApplicationCommand
bot.fetchGuildCommands(devGuildId);
bot.fetchGuildWidget(guildId);      // the same public Widget by guild id
bot.fetchSticker(stickerId);        // one Sticker by id, guild or standard
bot.deleteWebhook(id, token);       // a token webhook, without the bot token
```

`guild.fetchWidget()` and `bot.fetchGuildWidget(guildId)` read the public
`/guilds/{id}/widget.json` route and answer a `Widget` — `id`, `name`,
`instantInvite`, `presenceCount`, `channels` keyed by id and `members` as
`WidgetMember`s keyed by their widget id (each with `username`, `status`,
`avatarURL`, `deaf`/`mute`/`selfDeaf`/`selfMute`/`suppress`, `channelId` and
`activity`). `widget.fetch()` re-reads the route and patches the object;
`widget.imageURL(style)` is the PNG widget image, the same url
`guild.widgetImageURL(style)` builds. The on/off switch and its channel are
`guild.fetchWidgetSettings()`, which reads `/widget-settings` and answers
`{ enabled, channel }`.

A guild's templates are `GuildTemplate` objects keyed by code:
`guild.fetchTemplates()` reads `/guilds/{id}/templates` and answers a
`Collection` keyed by code, `guild.createTemplate(name, description)` posts a
new one, and `bot.fetchGuildTemplate(code)` reads one by its code or by a
`https://discord.new/<code>` or `https://discord.com/template/<code>` link (the
older `bot.fetchTemplate(code)` is the same read). A template carries `code`,
`name`, `description`, `usageCount`, `creatorId`, `creator`, `createdTimestamp`
and `createdAt`, `updatedTimestamp` and `updatedAt`, `guildId`,
`serializedGuild`, `unSynced` and `url`; `template.edit({ name, description })`
PATCHes its route, `template.sync()` PUTs it to copy the guild's current layout
into it, `template.delete()` DELETEs it, and `template.createGuild(name, icon)`
POSTs the public route and answers the new `Guild`.

Pruning is two calls on one route: `guild.fetchPruneCount({ days: 7,
includeRoles })` answers how many members a prune would remove and kicks nobody,
and `guild.pruneMembers({ days: 7, computePruneCount: true, includeRoles },
reason)` kicks them and answers the count. An announcement channel follows
another with `target.addFollower(webhookChannelId)`, which answers a
`FollowedChannel` carrying the target `channelId` and the `webhookId` it posts
through. A stage channel opens its instance with
`stage.createStageInstance({ topic })`, which posts `/stage-instances` and
answers a `StageInstance`; a bot in a voice channel plays a soundboard sound with
`voice.sendSoundboardSound(soundId, { volume })`; and a standard sticker fetches
its pack with `sticker.fetchPack()`. A ban manager bulk-bans with
`guild.bans.bulkCreate(users, { deleteMessageSeconds, reason })`, which answers
`{ bannedUsers, failedUsers }` keyed by user id; an entitlement's owner is read
with `entitlement.fetchUser()`; and a voice channel invites with
`voice.createInvite({ maxAge, maxUses, reason })`.

`fetchAuditLogs` takes `{ limit, before, userId, actionType }` and answers
`{ entries, users, webhooks, integrations }`, with `entries` and `users` keyed by
id and users resolved through the client's cache.

The welcome screen and the onboarding flow are the two of those that are also
editable, because what a new member reads and answers is the first thing a
guild gets wrong:

```tandem
const screen = guild.fetchWelcomeScreen();
screen.enabled;                     // false for a guild that never turned it on
screen.setDescription("Read #rules, then say hi in #general");
screen.setEnabled(true);
screen.edit({ welcomeChannels: [
  { channelId: rules.id, description: "start here", emojiName: "📜" },
] });
```

`edit()` takes `{ enabled, description, welcomeChannels }`, sends only what you
set, and patches the answer back onto the object you already hold - the same
shape as `Role.edit` and `Channel.edit`. An entry in `welcomeChannels` may set
only some of `{ channelId, description, emojiId, emojiName }`.

### Invites

An invite is an `Invite` carrying the reference's fields: `code`, `type`
(`InviteType.Guild`, `GroupDM` or `Friend`), `guild` (the cached `Guild` or an
`InviteGuild` with its `welcomeScreen`), `channel` (a channel structure) and
`channelId`, `inviter` and `inviterId`, `targetType` (`InviteTargetType.Stream`
or `EmbeddedApplication`), `targetUser`, `targetApplication`, `roles` (a
`Collection` of the guild's `Role`s or `InviteRole`s keyed by id, or `null`),
`uses`, `maxUses`, `maxAge`, `temporary`, `presenceCount` and `memberCount`
(the approximate counts when Discord sends them), `flags` (an
`InviteFlagsBitField`), `stageInstance` (an `InviteStageInstance`),
`guildScheduledEvent`, `createdTimestamp`/`createdAt`,
`expiresTimestamp`/`expiresAt`, `url`, `toString()` (the url) and `valueOf()`
(the code).

```tandem
const invite = bot.fetchInvite("https://discord.gg/abc123");  // a code or a link
invite.channelId; invite.inviterId; invite.presenceCount;
invite.targetUser; invite.flags.has(InviteFlags.IsGuestInvite);
invite.deletable;                    // the bot may delete it
invite.delete("expired");            // DELETE and answers the invite
invite.toJSON();                     // the plain object, ids under the id keys
guild.invites.fetch("https://discord.com/invite/abc123");  // the manager resolves links too
```

`bot.fetchInvite`, `guild.invites.fetch` and `guild.invites.delete` accept a
code or a `discord.gg` / `discord.com/invite` / `discordapp.com/invite` link,
resolved by `resolveInviteCode`. `deletable` is true when the guild is cached
with the bot's member in it and the bot holds Manage Guild on the guild or
Manage Channels on the invite's channel; it answers false rather than throwing
when the member is missing. `invite.fetchTargetUsersJobStatus()` reads the
target-users job's status with camelCase keys and Dates for the two stamps.

### Roles

A role carries what the reference answers on it, not just its name and colour:

```tandem
const role = guild.roles.get(roleId);
role.tags;              // { botId, integrationId, premiumSubscriberRole,
                        //   subscriptionListingId, availableForPurchase,
                        //   guildConnections }, or null when the role has none
role.flags;             // RoleFlagsBitField: role.flags.has(RoleFlags.InPrompt)
role.colors;            // { primaryColor, secondaryColor, tertiaryColor }
role.rawPosition;       // the position the API sent
role.guild;             // the cached Guild, or null when it is not cached
role.permissionsIn(channel);             // what the role holds in one channel
role.permissionsIn(channel, false);      // honour the overwrites over Administrator
role.equals(otherRole);                  // every compared field
```

`tags` uses the reference's key spelling, and the marker tags Discord sends as
null-valued keys (`premium_subscriber`, `available_for_purchase`,
`guild_connections`) read `true`. `flags` reads a number, a name, a list or
another bitfield, like `SKUFlagsBitField`. `colors` is always an object: a
payload with no `colors` answers the two gradient stops as `null` beside the
primary. `permissionsIn(channel, checkAdmin)` takes a channel or its id and
answers a `PermissionsBitField`: the role's permissions with the `@everyone`
role's beside them, then that channel's overwrite for `@everyone` and for the
role, with Administrator meaning every permission unless `checkAdmin` is
`false`. `equals(role)` compares id, name, colours, hoist, position,
permissions, managed, icon and unicode emoji.

### Flag bitfields

Every flag word the reference wraps in a `BitField` has its class here:
`IntentsBitField`, `MessageFlagsBitField`, `ChannelFlagsBitField`,
`GuildMemberFlagsBitField`, `SystemChannelFlagsBitField`,
`ThreadMemberFlagsBitField`, `ActivityFlagsBitField`,
`AttachmentFlagsBitField`, `ApplicationFlagsBitField` and
`UserFlagsBitField`. `Flags` names the table, and the constructor and
`resolve` take a number, a name, a list of them or another bitfield:

```tandem
new IntentsBitField(["Guilds", "GuildMessages"]).bitfield;   // 513
MessageFlagsBitField.resolve("HasSnapshot");                 // 16384
const flags = new MessageFlagsBitField(["Ephemeral"]);
flags.has(MessageFlags.Ephemeral);                           // true
```

A name a table does not carry is refused rather than read as `NaN`, and the
message names the bitfield that refused it. The structures in this tree keep
their own flag words as numbers (`guild.systemChannelFlags`,
`message.flags`), so these classes are the helpers that read and build them,
the part `SKUFlagsBitField` plays for a SKU's flags. `ActivityFlags`,
`AttachmentFlags`, `ApplicationFlags` and `ThreadMemberFlags` are exported
beside the flag tables this tree already carried.

### Onboarding

A guild's onboarding flow is read and replaced as one object:

```tandem
const onboarding = guild.fetchOnboarding();
onboarding.enabled;                 // false for a guild that never turned it on
onboarding.mode;                    // GuildOnboardingMode.OnboardingDefault or OnboardingAdvanced
for (const prompt of onboarding.prompts.values()) {
  prompt.title; prompt.singleSelect; prompt.required; prompt.inOnboarding;
  for (const option of prompt.options.values()) {
    option.title; option.description;
    option.channels;                // Collection of the guild's channels, keyed by id
    option.roles;                   // Collection of the guild's roles, keyed by id
    option.emoji;                   // the guild's emoji, a plain Emoji, or null
  }
}
onboarding.defaultChannels;         // Collection of the channels new members join

onboarding.setEnabled(true);
onboarding.setMode(GuildOnboardingMode.OnboardingAdvanced);
onboarding.setDefaultChannels([guild.channels.get(rulesId)]);
onboarding.setPrompts([{
  title: "What brings you here?",
  singleSelect: true, required: true, inOnboarding: true,
  type: GuildOnboardingPromptType.MultipleChoice,
  options: [{
    title: "Chatting", description: "say hello",
    channels: [general], roles: [member], emoji: "👋",
  }],
}]);
```

`fetchOnboarding()` answers a `GuildOnboarding` whose `prompts` are
`GuildOnboardingPrompt`s and whose options are `GuildOnboardingPromptOption`s,
each keyed by id. A channel or role the guild has not cached is still a key in
the collection, with no object behind it. `editOnboarding(options)` replaces the
flow with one PUT and answers the new `GuildOnboarding`; `onboarding.edit(options)`
does the same and patches the object you already hold. Only the fields you set
are sent, so `guild.editOnboarding({ enabled: true })` switches the flow on
without clearing its prompts or default channels. `prompts` and `defaultChannels`
accept arrays or Collections, and a prompt or option may be a plain object or
the structure `fetchOnboarding()` answered, so a fetched flow can be edited and
sent back. Each prompt needs an id; a new one gets a generated id because
Discord requires the field even for a prompt it will replace.

### Scheduled events

A guild's events are a manager on the guild, the way discord.js answers them:

```tandem
const event = guild.scheduledEvents.create({
  name: "Game night",
  privacyLevel: GuildScheduledEventPrivacyLevel.GuildOnly,
  entityType: GuildScheduledEventEntityType.Voice,
  channel: voiceChannel,                       // a channel or its id
  scheduledStartTime: new Date("2024-03-01T18:00:00Z"),
  scheduledEndTime: new Date("2024-03-01T20:00:00Z"),
  description: "bring snacks",
  reason: "scheduling",
});

const external = guild.scheduledEvents.create({
  name: "Meetup in the park",
  privacyLevel: 2,
  entityType: GuildScheduledEventEntityType.External,
  entityMetadata: { location: "the park" },
  scheduledStartTime: 1709316000000,
});

guild.scheduledEvents.fetch();                  // Collection keyed by id
guild.scheduledEvents.fetch(event.id);          // one event, cached unless { force: true }
guild.scheduledEvents.edit(event, { name: "Game night!" });
guild.scheduledEvents.delete(event.id, "cancelled");
guild.scheduledEvents.fetchSubscribers(event.id, { limit: 50, withMember: true });

event.entityId; event.recurrenceRule; event.creator; event.partial;
event.toString();                               // https://discord.com/events/<guild>/<event>
event.createInviteURL();                        // https://discord.gg/<code>?event=<event>
event.fetchSubscribers();                       // Collection keyed by user id
```

`guild.scheduledEvents` is a `GuildScheduledEventManager` whose `cache` holds
every event it has read, and `guild.fetchScheduledEvents()` is the same list.
`fetch()` asks for subscriber counts unless `{ withUserCount: false }`, and
answers a cached event unless `{ force: true }`; `{ cache: false }` leaves the
cache alone. `create()` and `edit()` rename the caller's camelCase options to
the API's keys and send the instants as ISO strings; an external event carries
`entityMetadata.location` and no channel, while a voice or stage event names its
channel and is refused before any request when it has none. A recurrence rule
takes `{ startAt, frequency, interval, byWeekday, byNWeekday, byMonth,
byMonthDay }` and reads back as `{ startAt, startTimestamp, endAt, endTimestamp,
frequency, interval, byWeekday, byNWeekday, byMonth, byMonthDay, byYearDay,
count }`; `recurrenceRule: null` clears it. `edit()` patches the cached event
and answers it, and `delete()` removes it from the cache.

An event's `fetchSubscribers()` and the manager's answer a `Collection` keyed by
user id, each entry `{ guildScheduledEventId, user, member }` with the user
resolved through the client's cache and the member a `GuildMember` of the
event's guild when Discord sends one. `createInviteURL(options)` posts an invite
in the event's own channel, or in `options.channel` for an external event, and
answers the link with the event id on it. `partial` is true for an event Discord
sent without a name, and `_patch` keeps the fields a partial frame did not
carry.

### Auto moderation

A guild's rules are a manager on the guild, the way discord.js answers them:

```tandem
const rule = guild.autoModerationRules.create({
  name: "no invite links",
  eventType: AutoModerationRuleEventType.MessageSend,
  triggerType: AutoModerationRuleTriggerType.Keyword,
  triggerMetadata: { keywordFilter: ["discord.gg/", "discord.com/invite"] },
  actions: [{
    type: AutoModerationActionType.SendAlertMessage,
    metadata: { channel: modLogChannel, customMessage: "invites are not allowed here" },
  }],
  exemptRoles: [moderatorRole],
  exemptChannels: [generalChannel],
  reason: "invite spam",
});

guild.autoModerationRules.fetch();               // Collection keyed by id
guild.autoModerationRules.fetch(rule.id);       // one rule, cached unless { force: true }
guild.autoModerationRules.edit(rule, { enabled: true });
guild.autoModerationRules.delete(rule.id, "no longer needed");

rule.guild;                                     // the cached guild
rule.setEnabled(true);
rule.delete("gone");
```

`guild.autoModerationRules` is an `AutoModerationRuleManager` whose `cache`
holds every rule it has read, and `guild.fetchAutoModerationRules()` and
`guild.createAutoModerationRule(options)` are the same manager calls.
`fetch()` answers a cached rule unless `{ force: true }`, and `{ cache: false }`
leaves the cache alone; `edit()` patches the cached rule and answers it, and
`delete()` removes it from the cache. `create()` and `edit()` rename the
caller's camelCase options to the API's keys, map an action's `metadata.channel`
to `channel_id`, and resolve `exemptRoles` and `exemptChannels` structures to
their ids; `triggerType` is sent only by a create, because the API will not
change what a rule watches once it exists.

The four gateway events answer structures: `autoModerationRuleCreate` and
`autoModerationRuleUpdate` emit an `AutoModerationRule` cached in the guild's
manager before the handler runs, `autoModerationRuleDelete` emits the rule that
was cached, and `autoModerationActionExecution` emits an
`AutoModerationActionExecution` carrying the rule, the user, the channel, the
message, the matched keyword and content, and the action's metadata in the
reference's camelCase (`durationSeconds`, `channelId`, `customMessage`). Its
`autoModerationRule`, `channel`, `user` and `member` getters resolve through the
caches and answer `null` when the client has not seen one.

### Stage instances

A guild's stage instances are a manager on the guild, keyed by the channel each
instance belongs to, the way discord.js answers them:

```tandem
const instance = guild.stageInstances.create(stageChannel, {
  topic: "Ask anything",
  privacyLevel: 2,                       // guild-only, the default
  sendStartNotification: true,
  guildScheduledEvent: event,            // an event structure or its id
});

guild.stageInstances.fetch(stageChannel);          // cached unless { force: true }
guild.stageInstances.edit(stageChannel, { topic: "New topic" });
guild.stageInstances.delete(stageChannel);

instance.guildScheduledEvent;          // the event from the guild's cache, or null
instance.setTopic("New topic");
instance.delete();                     // answers the instance
```

`guild.stageInstances` is a `StageInstanceManager` whose `cache` holds every
instance it has read, keyed by instance id and searched by channel: a stage
channel has at most one instance, so `fetch(channel)` answers the cached one
unless `{ force: true }`, and `{ cache: false }` leaves the cache alone.
`create(channel, options)` posts `/stage-instances` with the channel in the body
and defaults the privacy level to guild-only; `edit(channel, options)` renames
`privacyLevel` to `privacy_level` and patches the cached instance;
`delete(channel)` removes it. `stage.createStageInstance(options)` is the same
create through the guild's manager. The three gateway events answer structures:
`stageInstanceCreate` and `stageInstanceUpdate` emit a `StageInstance` cached in
the guild's manager before the handler runs, and `stageInstanceDelete` emits the
instance that was cached and removes it. `guildScheduledEvent` resolves through
`guild.scheduledEvents.cache` and answers `null` when the client has not seen the
event.

### Selling something

Monetization is two questions: what the application sells, and who owns one.
`client.application` is a `ClientApplication` once the gateway is READY, and
`client.application.entitlements` is the `EntitlementManager` that answers both,
the way discord.js names them:

```tandem
for (const sku of bot.application.fetchSKUs().values()) {
  sku.name; sku.slug;
  sku.type;        // SKUType: 2 durable, 3 consumable, 5 a subscription
  new SKUFlagsBitField(sku.flags).has(SKUFlags.Available);
}

// A guild's purchases, with the expired ones left out.
const owned = bot.application.entitlements.fetch({
  guild: guild.id, excludeEnded: true,
});
for (const entry of owned.values()) {
  entry.skuId; entry.ownerType;    // "guild" or "user"
  entry.isActive();                // false when deleted, or past endsAt
  entry.endsAt;                    // a Date, or null for a durable purchase
  if (entry.skuId === pro.id && entry.isActive()) { paidFeature(guild); }
}

// A consumable is spent once: Discord answers consumed: true.
const held = bot.application.entitlements.fetch({
  user: person.id, skus: [coinsSku.id],
});
if (held.size > 0) {
  const coins = held.at(0);
  bot.application.entitlements.consume(coins.id);
  coins.consumed;    // true
}
```

`entitlements.fetch()` takes `{ limit, guild, user, skus, excludeEnded,
excludeDeleted, before, after }` and answers a `Collection` keyed by entitlement
id, cached in `entitlements.cache`. `guild` and `user` take a structure or an
id, `skus` takes SKUs or ids as an array or a `Collection` (what `fetchSKUs()`
answers), and the tree's own `guildId`/`userId`/`skuIds` spellings are accepted
beside them. The query reaches Discord in the
reference's order — `limit`, `guild_id`, `user_id`, `sku_ids` as one
comma-joined parameter, the two exclusions, then the cursor. A bot asks by guild
or by user, never both. `fetch(id)` answers one entitlement from the cache
unless `{ force: true }`, and `{ cache: false }` leaves the cache alone.

The client keeps its own doors — `bot.fetchSKUs()`,
`bot.fetchEntitlements(options)`, `bot.fetchEntitlement(id, options)` and
`bot.createTestEntitlement({ skuId, ownerId, ownerType })` — and they are the
same calls on `client.application` and its manager.

Test entitlements are the only ones a bot creates, and the way to exercise a
paid path without paying:

```tandem
const test = bot.application.entitlements.createTest({
  sku: pro.id, guild: guild.id });
bot.application.entitlements.deleteTest(test);   // only test entitlements can be deleted
```

`createTest` takes `{ sku, guild }` or `{ sku, user }` — one owner, never both —
and `deleteTest` sends the DELETE without touching the cache, as the reference
leaves the cache to the gateway. `entitlementCreate` and `entitlementUpdate`
emit an `Entitlement` cached in `client.application.entitlements.cache` before
the handler runs, and `entitlementDelete` emits the entitlement that was cached
and removes it.

`client.application` also carries the application's own fields — `name`,
`description`, `icon`, `cover`, `tags`, `installParams`, `integrationTypesConfig`,
`customInstallURL`, `flags`, the approximate counts, `bot`, `guildId` and the
webhook settings — with `iconURL()`/`coverURL()`, `guild` out of the cache,
`partial`, `createdAt`, `fetch()` (GET `/applications/@me`), `edit(options)`
(PATCH the same route, camelCase options renamed to the API's keys) and
`fetchSKUs()`. `SKU.flags` stays the number the payload carried, like every
other flags field in this tree; `SKUFlagsBitField` is the helper that reads it.
The enums are `SKUType`, `SKUFlags`, `EntitlementType` and `EntitlementOwnerType`.

### Subscriptions

A subscription is who is paying for a SKU and when the current period runs.
`client.application.subscriptions` is the `SubscriptionManager` that reads them:

```tandem
const one = bot.application.subscriptions.fetch({
  sku: pro.id, subscriptionId: subId,
});
one.status;                    // SubscriptionStatus: 0 active, 1 ending, 2 inactive
one.currentPeriodEndAt;        // a Date
one.canceledAt;                // a Date, or null when it was never canceled
one.renewalSkuIds;             // what the user will be subscribed to at renewal

const page = bot.application.subscriptions.fetch({
  sku: pro.id, user: person.id, limit: 10, before: lastId,
});
for (const sub of page.values()) {
  sub.skuIds; sub.entitlementIds; sub.country;
}
```

`fetch({ sku, subscriptionId })` GETs `/skus/{sku}/subscriptions/{id}` and
answers a `Subscription`, cached in `subscriptions.cache`; `fetch({ sku, user,
before, after, limit })` GETs `/skus/{sku}/subscriptions` and answers a
`Collection` keyed by subscription id. `sku` and `user` take a structure or an
id, and the query goes out in the reference's order — `limit`, `user_id`,
`sku_id`, `before`, `after` — with the SKU named in the query as well as the
route. `{ cache: false }` leaves the cache alone; a missing or non-object
option and a missing SKU are refused before any request. `Subscription` carries
`id`, `userId`, `skuIds`, `entitlementIds`, `renewalSkuIds`, the period bounds
as `currentPeriodStartTimestamp`/`currentPeriodEndTimestamp` and as
`currentPeriodStartAt`/`currentPeriodEndAt` Dates, `status`, `canceledTimestamp`
and `canceledAt`, and `country`.

### Application emojis

An application's own emojis belong to the bot rather than to a guild, so they
work in every guild it is in. `client.application.emojis` is the
`ApplicationEmojiManager` that reads and changes them:

```tandem
const emojis = bot.application.emojis.fetch();      // a Collection keyed by id
for (const emoji of emojis.values()) {
  emoji.name; emoji.identifier;                     // "party:123…"
  emoji.imageURL(128);                              // the CDN link
  emoji.author;                                     // who uploaded it, a User
}

const made = bot.application.emojis.create({
  name: "party", attachment: "data:image/png;base64,…",
});
made.setName("party-hard");                         // PATCH the emoji's route
made.delete();                                      // DELETE, and it leaves the cache
```

`fetch()` with no id GETs `/applications/{id}/emojis` and answers a `Collection`
keyed by emoji id, cached in `emojis.cache`; `fetch(id)` answers the cached
`ApplicationEmoji` unless `{ force: true }`, and `{ cache: false }` leaves the
cache alone. `create({ name, attachment })` POSTs the image as the API's
`image` field (a data URL; `image` is accepted beside `attachment`) and refuses
a missing name or image before any request. `edit(emoji, { name })` PATCHes the
emoji's own route and patches the cached object in place; `delete(emoji)` sends
the DELETE and removes it from the cache, because application emojis have no
gateway event to do that for them. `fetchAuthor(emoji)` reads the emoji's route
and answers the `User` who uploaded it.

An `ApplicationEmoji` is an `Emoji` with the application's own fields —
`application`, `author`, `managed`, `requiresColons`, `available` — plus
`edit(options)`, `setName(name)`, `delete()`, `fetchAuthor()` and
`equals(other)`, which compares two emojis field by field and a raw payload by
id and name. `imageURL(size)` takes a size number like every other emoji in
this tree.

### Answering, and waiting on the answer

`reply` answers with the message Discord created, so a view that needs another
click keeps hold of it:

```tandem
.handles(async (ctx: CommandInteraction) => {
  const shown = ctx.reply({ content: "Page 1", components: [row(next())] });
  const collector = shown.componentCollector({ timeout: 60000, userId: ctx.user.id });
  while (true) {
    const click = await collector.next(60000);   // null when nobody clicked
    if (click === null) { return; }
    click.update({ content: "Page 2" });         // replaces the same message
  }
})
```

A resolved option is the structure, not the JSON: `ctx.userArg("who")` is a
`User`, `ctx.memberArg("who")` a `GuildMember`, `ctx.channelArg("where")` the
channel. That is what makes `ctx.userArg("who").toString()` a mention.

### Threads

A channel's threads are a manager on the channel, the way discord.js answers
them, and a thread is a channel of its own, so it sends, fetches and deletes
like one:

```tandem
const thread = channel.threads.create({
  name: "bug: login",
  autoArchiveDuration: 1440,
  rateLimitPerUser: 5,
  reason: "needed a thread",
});

const post = forum.threads.create({
  name: "login broken",
  message: { content: "I cannot log in" },   // required for a forum post
  appliedTags: ["tag-1"],
});

channel.threads.fetch(thread.id);             // one thread, cached unless { force: true }
channel.threads.fetch();                      // { threads, members } of the active list
channel.threads.fetchActive();                // the same, named
channel.threads.fetchArchived({ limit: 50 }); // { threads, members, hasMore }
channel.threads.fetchArchived({ type: "private", fetchAll: true });
channel.threads.fetchArchived({ before: "2026-12-20T00:00:00.000Z" });  // or a thread, paged by its archive timestamp

thread.join();                        // follow it
thread.fetchMembers();                // who is following it
thread.members.add(user.id);          // and the manager form: add, remove, fetchMe
thread.setArchived();                 // setLocked(), setAutoArchiveDuration(60)
```

`channel.threads` is a `GuildTextThreadManager` on a text or announcement
channel and a `GuildForumThreadManager` on a forum; both extend `ThreadManager`,
whose `cache` holds every thread the manager has read and whose `size` counts
them. `create()` renames the caller's camelCase options to the API's keys,
defaults `type` to a public thread (an announcement channel always makes an
announcement thread) and `autoArchiveDuration` to the channel's
`defaultAutoArchiveDuration`, sends `invitable` only on a private thread, and
posts on the message's route when `startMessage` names one. A forum post
requires `message`, which may be a string, a payload or a payload with `files`,
and carries `appliedTags` as `applied_tags`. `fetch()` with no argument is the
active list, `fetch(id)` is one thread, and `{ archived: {...} }` pages the
archived list: `type` is `"public"` or `"private"`, `fetchAll` asks for every
private thread rather than the ones the current user joined, `limit` caps the
page, and `before` takes a thread, a snowflake, epoch milliseconds or an ISO
timestamp. The active and archived answers are `{ threads, members }` — both
`Collection`s keyed by thread id and user id — with `hasMore` when Discord sent
`has_more`.

`thread.parentId` is the channel it hangs under, `archived` and `locked` come
from what Discord sent, `archiveTimestamp` and `archivedAt` say when it was
archived, and `messageCount` counts what is in it. `invitable` is the private thread's flag from its
metadata and `null` on any other thread, and `totalMessageSent` is the count
Discord sends beside `messageCount` (null when it sends none).

A thread answers what the bot may do in it, the way the reference does:

```tandem
thread.joined;        // the bot's member is in this thread's member cache
thread.viewable;      // it can see the thread
thread.manageable;    // Manage Threads, and not timed out
thread.editable;      // its own thread, or one it can manage
thread.joinable;      // open, not joined, and View Channel or Manage Threads
thread.sendable;      // Send Messages in Threads, and not a locked archive
thread.unarchivable;  // archived, sendable, and unlocked or manageable
thread.guildMembers;  // the members behind the cached thread members
```

`joined` reads the cache `thread.members` keeps: `fetch()`, `fetchMe()`,
`join()` and `leave()` fill and clear it, and `thread.members` is one manager
per channel (so the cache survives between calls). discord.js fills the same
cache from the gateway's thread member events, which this tree does not read —
a thread nobody has fetched answers `joined` false.

A thread member carries its own fields and can take itself off:

```tandem
const member = thread.fetchMember(userId);
member.thread;           // the ThreadChannel it was read from
member.joinedTimestamp;  // the join time, and joinedAt as a Date
member.partial;          // the payload carried no flags word
member.user;             // the cached User, or null
member.guildMember;      // the payload's member, else the guild's, else null
member.manageable;       // the thread is open and the bot may edit it
member.remove();         // DELETE the thread member route, answers the member
``` Type 11 is a public thread
and 12 a private one. `channel.createThread(options)` and
`channel.fetchActiveThreads()` remain as the channel's short doors, and the
gateway's `THREAD_CREATE`, `THREAD_UPDATE` and `THREAD_DELETE` keep the parent's
`threads.cache` in step.

### Waiting for a click

A confirmation or a pager needs the next click, not a handler for every
button:

```tandem
bot.whenButton("confirm", async (ctx: any) => {
  await ctx.swap({ content: "Saving...", components: [] });
  const click = await ctx.awaitMessageComponent({ timeout: 30000 });
  if (click === null) {
    await ctx.edit({ content: "Timed out.", components: [] });
    return;
  }
  await click.whisper("Saved.");
});
```

`ctx.awaitMessageComponent(options)` and `message.awaitMessageComponent(options)`
both wait on one message and return the interaction, or `null` after `timeout`
milliseconds (`0` waits for as long as the process lives). Options:
`timeout`, `userId` (only that person's clicks count), `customIds` (exact ids
or prefixes, so `["page:"]` takes any page button), `interval` (how often the
wait looks, 5 ms by default).

A collector takes the interaction before any `whenComponent` handler sees it,
so the click that ends the wait is not also dispatched to a handler. When you
need the wait to be registered before you dispatch the click yourself — a
test, or a bot that drives its own interactions — call
`ctx.componentCollector(options)` / `message.componentCollector(options)` (or
`bot.componentCollector(options)`) and await `collector.next(timeout)`:

```tandem
const collector = ctx.componentCollector({ customIds: ["page:"], timeout: 60000 });
while (true) {
  const click = await collector.next(60000);
  if (click === null) { break; }          // timed out
  await click.whisper("page " + click.customId);
}
collector.stop();                          // done: unregister it
```

A component that is not a `row(...)`, a builder or a component object is
refused with `components must be rows(...), builders, or component objects`,
rather than reaching the runtime as an unreadable property error.

### Waiting for messages and reactions

The same seam collects messages and reactions, on the client rather than on a
channel or a message, so the id is an option like any other filter:

```tandem
const said: Collection = await bot.awaitMessages({
  channelId: channel.id, authorId: userId, max: 1, time: 60000 });

const votes: Collection = await bot.awaitReactions({
  messageId: poll.id, emoji: "\u{1F44D}", max: 5, time: 300000 });
```

`awaitMessages` resolves with a `Collection` keyed by message id and
`awaitReactions` with one keyed `userId:emoji` — the pair identifies a reaction,
because a user can only react once with each emoji. Both stop at `max` items or
after `time` milliseconds, whichever comes first, and answer an empty
`Collection` when nothing arrived: a bot that reads `.size` needs no null check.
`filter` (a function) narrows beyond the fields the options name, `channelId`,
`guildId`, `authorId` do it without one, and `emoji`/`userId` are the reaction
equivalents. A custom emoji is matched as `name:id`, the same form the reaction
route takes.

A collector takes the message before any `whenMessage` handler sees it, so a
wait does not stop the rest of the bot from working; `bot.messageCollector()`
and `bot.reactionCollector()` register one you drive with `collector.next()`
and `collector.stop()`, the way `componentCollector` works.

`next()` hands out each click once: a second call waits for the next one
rather than repeating the first. `collector.stop()` unregisters the collector,
so the client stops scanning it on every interaction and a pending `next()`
returns `null`; call it whenever a bot stops waiting for a reason of its own
(a "close" button, a delete), or the collector stays in the client's list for
the life of the process.

**What a wait costs.** There is no way in Tandem to settle a promise from
outside the code that made it, so a wait looks for its click every `interval`
milliseconds instead of being woken by the gateway: one timer per waiting
collector, and up to `interval` (5 ms by default) of latency on the click.
Measured on a 4-core box at load 7.6 (`./benchmarks/run.sh collectors`, min of
5 rounds):

| waiting collectors | click latency at `interval: 5` | at `interval: 25` |
| --- | --- | --- |
| 10 | 4.1 ms | 24.1 ms |
| 100 | 3.2 ms | 24.1 ms |
| 1000 | 4.1 ms | 24.1 ms |

So the latency is the interval and nothing else — the number of waits does not
change it. What the count does change is how much of the event loop the timers
take: with 1,000 waits pending, a reference coroutine doing `await delay(1)`
got through 112–152 of its usual ~175 turns in a 200 ms window at `interval: 5`,
and all ~175 at `interval: 25`. A few confirmations at once cost nothing; a bot
that keeps hundreds of pagers open should pass `interval: 25`, which returns
the event loop to itself for 20 ms of click latency.

Dispatch itself does not pay for waiting collectors: with 1,000 registered, one
INTERACTION_CREATE frame still costs 5.0 µs (it cost 199.7 µs before the
per-message index — every frame scanned every collector).

### Direct messages

A DM is a channel like any other for reading: `user.createDM()` opens it, a
`MESSAGE_CREATE` from one reaches `Events.MessageCreate` exactly as a guild
message does, and `message.reply` and `message.react` work with no guild. What
is different is writing to people on purpose, so that is what `DMSuite` adds: a
gate, a queue and a typed failure.

```tandem
import { DMSuite, dmCommand, dmSettingsCommand } from "./src/index.tdm";

const dms = new DMSuite(bot, { store: "./dm-gate.json" }).attach();

bot.mount(dmCommand(dms), dmSettingsCommand(dms.gate));

await dms.send(userId, embed().title("Your order shipped"));  // needs an opt-in
const answer = await dms.conversation(userId).ask("Which size?");
```

- **The gate.** `send` is the unsolicited call and it needs an opt-in, recorded
  per user in the `store` file so it survives a restart. `dmSettingsCommand`
  gives people `/dm-settings opt-in` and `/dm-settings opt-out`, `optInButton`
  does the same as a click, and `optOut` takes effect on the next attempt, not
  on the next restart. A per-user cooldown (`cooldownMs`, a minute by default)
  stops two features writing back to back. `replyTo` is the in-conversation
  call and skips the gate, because the person wrote first.
- **The queue.** One lane per recipient, so two features that both write to one
  person land in the order they were asked. Each lane spends Discord's
  five-messages-a-second budget itself, waits the reset when a response says
  `x-ratelimit-remaining: 0`, repeats a 429 after exactly the `retry_after`
  Discord named, and backs off on 5xx with jitter. A burst of ten at an empty
  channel takes one window, not two.
- **The failure.** Anything that does not land throws `DMDeliveryError`, whose
  `kind` is what a caller switches on: `blocked` (50007 - DMs closed, or the
  bot is blocked), `unknown-user`, `invalid`, `server`, `rate-limited`,
  `not-opted-in`, `cooldown`. `retryable` says whether trying again could work,
  and `toString()` is one line, never a stack.
- **Inbound.** `attach` listens once, routes only DMs (a guild message is the
  client's business), fetches a channel it has not cached to learn its type,
  then runs middleware, message listeners and text commands - the same stages a
  guild message goes through. `command("!order", handler, { cooldownMs })`
  gives a DM command its own cooldown; a conversation in flight for that person
  takes the message first, so a command never fires mid-flow.
- **Group DMs.** Discord does not let a bot take part in one. A group channel
  that arrives anyway is reported as a `group-dm` error rather than handled
  halfway.

`tests/live/dm-live.tdm` is the same suite against the real API: it opens a DM,
waits for a reply through the gateway, sends ten at once and prints the elapsed
time, and asks a blocked account for a message so the typed error can be seen.
It needs a token and a recipient id and is not part of CI.

## An example bot

`examples/ticket-bot.tdm` is a complete one: subcommands, a button, a select
menu, a modal, a poll and two shards. It exports `build()` so its handlers can
be driven with no token, and `tests/cases/100-example.tdm` does exactly that
through the fake transports - if a program a person would plausibly write
cannot be expressed, that test is where it shows up.

```sh
DISCORD_TOKEN=... ../tandem/bin/tandem run examples/ticket-bot.tdm
```

## Testing a bot without Discord

Two objects sit between the library and the network, and both are replaceable:
`REST` sends through a `RestTransport` (`send(method, url, headers, body)`) and
the gateway talks through a `SocketTransport` (`connect`, `recv`, `send`,
`close`, `isOpen`). The real ones are `HttpTransport` and `WsSocket`, the
defaults, so nothing changes for a running bot:

```tandem
bot.rest.withTransport(fake);   // { send(method, url, headers, body) -> {status, headers, body} }
bot.gatewaySocket = fakeSocket; // { connect, recv, send, close, isOpen }
```

A fake that records what it was asked lets a test assert on the wire rather
than on an internal call, and drive a whole dispatch with no token:

```tandem
const bot = new Discord.Bot().intends(Guilds);
bot.rest.withTransport(fake);
bot.mount(slash("echo", "Says it back")
  .text("text", "What to say", required)
  .handles((ctx) => ctx.say(ctx.text("text"))));

bot._dispatch("INTERACTION_CREATE", rawPayload);  // or from a fake gateway
// fake.last: POST /interactions/<id>/<token>/callback, body {type: 4, data: ...}
```

`tests/support/fakes.tdm` is such a pair: `FakeRest` queues answers and records
every request, `FakeSocket` replays a script of gateway frames and records every
frame sent. `tests/cases/090-transport.tdm` and `095-gateway.tdm` use them to
pin the request shapes, the ephemeral flag, deferred replies, follow-ups,
registration on READY, identify, resume, heartbeat and zombie detection.

## Layout

| file | contents |
| --- | --- |
| `src/constants.tdm` | Events, intents, partials, channel/message/interaction/component/permission/color enums, statuses |
| `src/core.tdm` | Collection, BitField, Emitter, SnowflakeUtil, errors, formatters, safe object access, timestamp parsing |
| `src/permissions.tdm` | PermissionsBitField, PermissionOverwrites, channel permission math |
| `src/rest.tdm` | Routes and the REST client |
| `src/gateway.tdm` | WebSocket gateway: identify, resume, RESUMED, invalid-session flag, heartbeat, zombie detection, reconnect, sharding fields |
| `src/client.tdm` | Bot/Client, caches, event dispatch, command registry, component/form/autocomplete routing, interaction responses |
| `src/structures.tdm` | User, Guild, GuildMember, Role and its flags bitfield, channels, Message, Attachment, Emoji, Sticker, Invite, Webhook, Presence, ApplicationCommand, Poll, ThreadManager and its text and forum subclasses, ThreadMember and its manager, GuildPreview, StickerPack, SoundboardSound, VoiceRegion, PrimaryGuild, GuildOnboarding and its prompt and option, GuildScheduledEvent and its manager, AutoModerationRule and its manager and action execution, StageInstance and its manager, SKU and its flags bitfield, Entitlement and its manager, ClientApplication, ApplicationEmoji and its manager, Subscription and its manager, Widget and WidgetMember, GuildTemplate, InviteGuild, InviteRole, InviteStageInstance, InviteFlagsBitField, and the flag bitfields IntentsBitField, MessageFlagsBitField, ChannelFlagsBitField, GuildMemberFlagsBitField, SystemChannelFlagsBitField, ThreadMemberFlagsBitField, ActivityFlagsBitField, AttachmentFlagsBitField, ApplicationFlagsBitField and UserFlagsBitField |
| `src/interactions.tdm` | Interaction classes, option resolver, modal fields |
| `src/shards.tdm` | `Shard`, `Shards`, `ShardingManager` and `ShardProcess` |
| `src/collectors.tdm` | `ComponentCollector`: waiting for the next click on a message |
| `src/dm.tdm` | `DMSuite`: the gate, the per-recipient queue, typed delivery errors, conversations, `/dm` and `/dm-settings` |
| `src/builders.tdm` | `slash`, `embed`, `row`, `button`, `menu`, `form`, `input` and their classes |
| `src/main.tdm` | A runnable bot: token from `DISCORD_TOKEN`, two example commands, signal shutdown |
| `src/namespace.tdm` | Fills `Discord`'s static members (`Discord.Bot`, `Discord.Intents`, `Discord.slash`, …) |
| `src/index.tdm` | Public re-exports |
| `voice/` | RTP framing for voice, the offline Opus and RTP tools, their fixture, and the two FFI acceptance programs — [`voice/README.md`](voice/README.md) |

## Known gaps

- Voice **audio** is excluded: there is no voice connection, no UDP voice
  socket and no Opus, so a bot cannot join a channel and speak. Voice channels,
  their settings and voice state are modelled — see the note at the top.
- **Why voice audio is excluded, and what is proved anyway.** The offline half
  is in `voice/`: the Opus round trip measured against libopus and ffmpeg, and
  the RTP packet layout Discord puts around the cipher, with the numbers and the
  commands that produced them in [`voice/README.md`](voice/README.md). The live
  half is not built, and the reason is DAVE: a Discord call is an MLS group, an
  unencrypted client is not a participant in it, and DAVE is `libdave`. Tandem
  has an FFI door (`extern`, `unsafe`, `extern load`), but no DAVE
  implementation is in this repository, the FFI does not yet carry the
  byte-buffer type the Opus and DAVE calls need, and the live path is unproven
  because a test-bot token is not available to join a call with. Nothing here
  claims a channel join, a handshake or encrypted audio.
- Sharding runs each shard as its own OS process by default (`ShardingManager`
  forks the bot again with `SHARD_ID`/`SHARD_COUNT` set); `.coroutines()` runs
  the shards in one process instead. The fork/exec path itself has no offline
  test, because a fork in the suite would just run the suite again.
- Message waits are client-level: `bot.awaitMessages({ channelId })` and
  `bot.awaitReactions({ messageId })` are the documented entry points, because
  `channel.awaitMessages()` is not implemented. On a message,
  `message.awaitReactions()`, `message.createReactionCollector()` and
  `message.createMessageComponentCollector()` exist and are tested.
- Reactions take a string (`"👍"`, `"name:id"`) or an `Emoji`, and the route is
  built with the escaped identifier — a unicode emoji reaches Discord as its
  UTF-8 bytes, a custom one as `name:id`. The route is encoded with `core.tdm`'s
  `encodeSegment` (UTF-8 and percent-escapes by hand), and the route table is
  its only caller.
- discord.js managers exist where a structure owns one — `channel.threads` is a
  `GuildTextThreadManager` or `GuildForumThreadManager` (both `ThreadManager`s)
  with `fetch`, `fetchActive`, `fetchArchived` and `create`, `thread.members` is
  a `ThreadMemberManager` with `add`, `remove`, `fetch` and `fetchMe`,
  `client.application.entitlements` is an `EntitlementManager` with `fetch`,
  `createTest`, `deleteTest` and `consume`, `client.application.emojis` is an
  `ApplicationEmojiManager` with `create`, `fetch`, `edit`, `delete` and
  `fetchAuthor`, `client.application.subscriptions` is a `SubscriptionManager`
  with `fetch`, and
  `Poll`/`ReactionUserManager`/`ShardingManager` are their own classes — but most
  managers are still direct methods on the structure. Which names are absent is
  printed by `tools/parity-count.sh`, not listed here, because a hand-kept list
  is what went stale.
- REST does not queue or retry a 429 on its own; `request` throws
  `RateLimitError` with `retryAfter`, because a synchronous function cannot wait
  for `delay`. `rest.requestWithRetry` is the opt-in wrapper for callers that
  are already async. See [When Discord rate-limits you](#when-discord-rate-limits-you). An async REST client (one the whole library awaits, the way
  discord.js works) would allow a real bucket queue, and it would change every
  method that returns a structure synchronously today.
- **There is no profiler.** `ir`, `asm`, `lint` and `check` count nothing, so a
  cost can only be attributed by splitting it into parts and timing each one —
  which is what `benchmarks/hotpath.tdm` does for a message handler. Two of this
  library's own defects were found that way and nowhere else.
- `core.tdm` carries `encodeSegment` (UTF-8 by hand and percent-escapes for
  anything outside `A-Z a-z 0-9 - _ . ~`) rather than calling Tandem's
  `encodeURIComponent`, which has been a builtin since 4.10.0. The route table
  is its only caller — an emoji in a reaction route.
- Snowflakes are kept as strings, so ids round-trip exactly. `SnowflakeUtil.decompose`
  converts an id to a Tandem number (a double) to split its fields, so the low
  bits past 53 bits are not exact: `workerId`, `processId` and `increment` are
  exact only for ids small enough to fit in 53 bits. `timestamp` is always
  right. Nothing in the library routes on them.

## What the runtime checks for you

Filling a typed field with `undefined` on a typed receiver is a **runtime type
error that ends the process** — it prints the class, the field and the source
position, and exits 1:

```
$ tandem run undef.tdm
src/structures.tdm:274:16: Type error: field 'color' of class 'Role' expects number but got undefined
  at _patch (src/structures.tdm:267:1)
  at tandem_init
```

It is not raised when the receiver is `any`: `role.color = undefined` through an
`any` binding stores `undefined` and a later read returns it. So a `_patch`
method — the place where a partial API answer lands — has to guard each field
itself, which is what every `_patch` in `src/structures.tdm` now does, and why a
partial answer is pinned by a test.

The guard is `present(data, key)` rather than `data.key !== undefined`, because
Discord sends **null** for an absent value: `global_name` on a person who never
set a display name, `avatar`, `banner`, `nick`, `premium_since`,
`communication_disabled_until`, `last_message_id`, `topic`, `parent_id`. A null
written into a field typed as a string, number or boolean ends the process the
same way `undefined` does, and `!== undefined` cannot tell "absent" from
"cleared". Where null *is* the answer — a nickname cleared, a thread moved out of
its category, a topic removed — the `_patch` compares for null explicitly and
writes the empty value, because a blanket "skip nulls" rule would quietly refuse
to clear anything.

## Compiler limits worked around

- Tandem's `&`, `|`, `^` and shifts are 32-bit, and Discord's permission masks
  use bits up to 2^52, so `core.tdm` does masks through its arithmetic helpers
  (`bitHas`, `bitOr`) instead.
