# Coverage: documented, implemented, tested

Every word, method and behaviour the README promises, checked against what
`src/` actually does and what `tests/` actually exercises offline.

Three columns:

- **documented** - the README names it (or the code's own header comment does).
- **implemented** - `src/` provides it, not a stub.
- **tested** - a check in `tests/cases/` fails if it breaks, with no network.

Status legend: `yes`, `no`, or `—` (not applicable).

The suite is `tests/run.sh` (one process per area) and `tests/smoke.tdm` (the
same checks in one process). 674 checks, no token, no socket.

## Summary

| area | documented | implemented | tested |
| --- | --- | --- | --- |
| words (`required`, `whisper`, styles) | yes | yes | yes |
| slash command builder and its arguments | yes | yes | yes |
| embeds | yes | yes | yes |
| components, forms, Components V2 | yes | yes | payloads yes, sending no |
| polls | yes | yes | payload yes, sending no |
| event routing (`when*`, `hears*`) | yes | yes | yes |
| interaction readers (`ctx.text`, `ctx.sub`, ...) | yes | yes | yes |
| interaction responders (`ctx.say`, `ctx.form`, ...) | yes | yes | **no** - needs the transport seam |
| collections, bits, permissions | partial | yes | yes |
| structures (user, guild, member, channel, message) | partial | yes | mapping yes, REST methods no |
| REST client and routes | yes | yes | routes yes, requests no |
| gateway (identify, resume, heartbeat) | partly | yes | **no** - needs the transport seam |
| sharding | yes | yes | bookkeeping yes, connect no |
| webhooks | yes | yes | **no** - needs the transport seam |
| command index tool | yes | yes | yes |

## Words

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `required` / `skippable` | yes | yes | yes |
| `whisper` / `aloud` | yes | yes | yes |
| `primary` `secondary` `success` `danger` `link` | yes | yes | yes |

## Commands

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `slash(name, about)` | yes | yes | yes |
| `.text` `.whole` `.number` `.flag` | yes | yes | yes |
| `.user` `.channel` `.role` `.mention` `.file` | yes | yes | yes |
| `.choices` | yes | yes | yes (strings and objects) |
| `.range` | yes | yes | yes |
| `.lengths` | yes | yes | yes |
| `.auto` | yes | yes | yes |
| `.channels` | no | yes | yes |
| `.sub` / `.group` | yes | yes | yes (nesting included) |
| `.handles` | yes | yes | yes |
| `.only` | yes | yes | yes |
| `.dm` | yes | yes | yes |
| `.nsfw` | no | yes | yes |
| `.contexts` / `.installs` | no | yes | yes |
| `userCommand` / `messageCommand` | no (in `Discord.*`) | yes | yes |
| `Commands.add` / `addAll` / `merge` | yes | yes | yes |
| `Bot.mount` / `mountAll` / `slash` | yes | yes | yes |
| `tools/commands-index.sh` | yes | yes | yes (the fixtures it generates are loaded) |

## Inside a handler

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `ctx.say` / `ctx.whisper` | yes | yes | no (needs transport) |
| `ctx.think` / `ctx.edit` / `ctx.drop` | yes | yes | no (needs transport) |
| `ctx.follow` / `ctx.swap` / `ctx.form` | yes | yes | no (needs transport) |
| `ctx.reply` / `deferReply` / `editReply` / `followUp` | no | yes | no (needs transport) |
| `ctx.update` / `deferUpdate` / `showModal` | no | yes | no (needs transport) |
| `ctx.deleteReply` / `fetchReply` | no | yes | no (needs transport) |
| `ctx.text` `whole` `number` `flag` | yes | yes | yes |
| `ctx.user` `member` `channel` `role` `mention` `file` | yes | yes | yes |
| `ctx.sub` / `ctx.group` | yes | yes | yes |
| `ctx.focused` / `ctx.pick` | yes | yes | reader yes, `pick` no |
| `ctx.value` / `ctx.values` / `ctx.field` | yes | yes | yes |
| `ctx.from` / `ctx.where` / `ctx.server` | yes | yes | yes |

## Events

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `when` / `whenReady` / `ready` | yes | yes | yes |
| `whenMessage` / `whenInteraction` | yes | yes | yes |
| `whenJoin` / `whenLeave` | yes | yes | yes |
| `hears` / `hearsWith` | yes | yes | yes |
| `whenButton` / `whenMenu` / `whenComponent` | yes | yes | yes |
| `whenComponentStarts` | yes | yes | yes |
| `whenForm` / `whenTyping` | yes | yes | yes |
| `whenShardReady` / `whenShardDown` | yes | yes | yes (per-shard and once-only `ready`) |
| every gateway event reaches one listener once | no | yes | yes |

## Embeds and components

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `embed` title/about/color/url/image/thumb/footer/author/field/when | yes | yes | yes |
| `.fields(...)` | no | yes | yes (tuples and objects) |
| `row` / `button` / `.to` / `.off` / `.emoji` | yes | yes | yes |
| `menu` / `.placeholder` / `.option` / `.range` / `.channels` | yes | yes | yes |
| `userMenu` `roleMenu` `channelMenu` `mentionMenu` | no | yes | yes |
| `form` / `input` / `.limits` / `.placeholder` / `.long` | yes | yes | yes |
| `container` `display` `section` `separator` `thumb` `gallery` `file` | yes | yes | JSON yes |
| `poll` / `.answer` / `.lasting` / `.multi` | yes | yes | JSON yes |
| a builder is a valid send argument | yes | yes | `messagePayload` yes |

## Sharding

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `.split(auto)` / `.split(n)` | yes | yes | sentinel and count yes |
| `.processes()` / `.coroutines()` | no | yes | yes |
| `bot.shards.count` / `.get` / `.every` / `.ids` | yes | yes | yes |
| `bot.shardOf(guildId)` | yes | yes | yes |
| `bot.shards.restart` / `.stop` | yes | yes | yes (no-op paths) |
| `ShardingManager` / `ShardProcess` records | no | yes | yes |
| IDENTIFY spacing per bucket | yes | yes | no (needs transport) |
| resume / reconnect / heartbeat | yes | yes | no (needs transport) |

## REST and gateway

| word | documented | implemented | tested |
| --- | --- | --- | --- |
| `Routes.*` (70 routes) | no | yes | yes |
| `REST.request` / `get` / `post` / `put` / `patch` / `delete` | no | yes | no (needs transport) |
| auth header, audit-log reason, query, multipart | no | yes | no (needs transport) |
| 429 becomes `RateLimitError` with `retryAfter` | yes | yes | no (needs transport) |
| gateway identify / resume / heartbeat / zombie / backoff | yes | yes | no (needs transport) |

## Documented but missing

Nothing in the README describes a feature `src/` does not have. The gaps are
the other way round - three README claims are stale:

1. "Tandem has no dynamic `import()`" (commands-index section) - it does now
   (`import(expr)`), so the build-time index could become optional.
2. "No bitwise operators yet" (compiler limits) - Tandem has them, but they are
   32-bit and Discord's top permission bit is 2^50, so the arithmetic helpers
   in `core.tdm` are still the correct implementation for masks.
3. Sharding is described as in-process ("`Shards` runs N gateway connections in
   one event loop") while `Client` defaults to one OS process per shard;
   `coroutines()` selects the described behaviour.

## Implemented but untested

Everything that leaves the process: interaction responses, message sends and
edits, the REST request shape, and the whole gateway connection. This is the
transport seam's job (next PR) - until then a green suite says nothing about
whether a request is well formed.

## Defects found and fixed in this pass

Each one had no test before, and has one now:

- `Collection.at(-1)`-style reads were fine but `at(out of range)` was a range
  panic; it returns `undefined`, as a map read should.
- `resolveColor(255)` read the number as a string and parsed it as hex
  (`597`); a numeric colour now passes through.
- `parseEmoji` returned an object carrying a `toString` property that Tandem
  never calls, so `String(parsed)` printed the object. It returns the parts;
  `new Emoji(parsed)` stringifies.
- `Interaction` crashed on a payload with neither a user nor a member (a PING).
- `Client._dispatch` emitted every event twice - once with the raw payload and
  once with the structure - so a `whenMessage((m: Message) => ...)` handler
  failed with a type error on the first call.
- `getSubcommand()` returned `null` for a subcommand inside a group.
- `Shard.count` was copied at construction, while the shard count was still
  being discovered, so every shard reported `0`.
- `Embed.fields(...)` threw on tuples (`f.length` read on an object, `f.name` on
  an array); it accepts both shapes again.

## Known defects, open

- `GuildMember.permissions` and `permissionsIn` add masks arithmetically
  instead of OR-ing them, so a bit held by two roles double-counts
  (`ViewChannel + ViewChannel` becomes `SendMessages`). The overwrite maths in
  `computePermissions` is correct.
- Sending Components V2 (`container`, `display`, `section`, ...) does not set
  the `IsComponentsV2` message flag (`1 << 15`), which Discord requires.
- `PermissionsBitField.missing()` answers with bit values while `toArray()`
  answers with names; discord.js answers with names in both.
- `ctx.say(options, whisper)` writes `ephemeral` onto the caller's object.
