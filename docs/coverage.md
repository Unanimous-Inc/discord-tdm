# Coverage matrix

Every word and method the README documents, against what `src/` implements and
what the test suite exercises offline. Counted from `README.md` (the source of
truth for what we claim) and from reading all of `src/`.

Counting rule: a row is one documented item. `yes` / `no` / `part` in each of
the three columns. `part` means "implemented or tested for some values only";
the note says which.

- **documented** — the README names it and describes what it does.
- **implemented** — `src/` does what the README says. `no` here is a bug.
- **tested** — a test in `tests/` runs it offline and asserts on the result.
  `no` here is a risk: nothing catches a regression.

Regenerate the counts with `tools/coverage-count.sh`. Last counted: 16 Dec 2026,
after the user-identity wave: 91 full, 20 partial, 17 not at all. Rows fully tested
went 13 -> 58 when the suite was split, the network path joined them when REST
and the gateway became injectable, the guild-member permission math joined them
after that, and the wave that drove User, Role, Guild, GuildMember, Message and
the channel classes through the fake transport moved five more rows from "no"
to "part".

## A. Command vocabulary

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| A1 | `slash(name, about)` | yes | yes | yes | |
| A2 | `.text(name, about, required)` | yes | yes | yes | builder only |
| A3 | `.whole(...)` (integer) | yes | yes | yes | builder only |
| A4 | `.number(...)` (float) | yes | yes | yes | builder type 10 asserted |
| A5 | `.flag(...)` (boolean) | yes | yes | yes | builder type 5 asserted |
| A6 | `.user(...)` | yes | yes | yes | builder and ctx.user |
| A7 | `.channel(...)` | yes | yes | yes | builder type 7 asserted |
| A8 | `.role(...)` | yes | yes | yes | builder type 8 asserted |
| A9 | `.mention(...)` (mentionable) | yes | yes | yes | builder type 9 asserted |
| A10 | `.file(...)` (attachment) | yes | yes | yes | builder type 11 asserted |
| A11 | `.choices(...)` shapes the last argument | yes | yes | yes | |
| A12 | `.range(min, max)` | yes | yes | yes | |
| A13 | `.lengths(min, max)` | yes | yes | yes | |
| A14 | `.auto()` autocomplete | yes | yes | yes | |
| A15 | `.only(permissions)` | yes | yes | yes | |
| A16 | `.dm(false)` | yes | yes | yes | |
| A17 | `.sub(name, about, build)` | yes | yes | yes | one level |
| A18 | `.group(name, about, build)` | yes | yes | yes | two levels |
| A19 | `ctx.sub()` | yes | yes | yes | |
| A20 | `ctx.group()` | yes | yes | yes | |
| A21 | `required` / `skippable` | yes | yes | yes | both words |
| A22 | `whisper` / `aloud` | yes | yes | part | constants asserted; the ephemeral reply needs the transport |
| A23 | `primary` `secondary` `success` `danger` `link` | yes | yes | yes | numeric style tested, words not |
| A24 | `.nsfw()` | no | yes | yes | implemented, undocumented |
| A25 | `.contexts()` / `.installs()` | no | yes | yes | implemented, undocumented |
| A26 | `userCommand` / `messageCommand` | no | yes | yes | implemented, undocumented |
| A27 | `.localize(locale, name, description)` / `.argLocalize(...)` | yes | yes | yes | command and argument localizations in the registration payload |
| A28 | every builder field reaches `toJSON()` | yes | yes | yes | the payload-filter guard: set each field, assert the payload carries it |
| A29 | one `User` object per id while cached (`message.author === message.member.user`) | yes | yes | yes | identity across a message, a member event and an interaction; the sweep breaking it is pinned too |

## B. Reading arguments inside a handler

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| B1 | `ctx.text(name)` | yes | yes | yes | |
| B2 | `ctx.whole(name)` | yes | yes | yes | |
| B3 | `ctx.number(name)` | yes | yes | yes | |
| B4 | `ctx.flag(name)` | yes | yes | yes | |
| B5 | `ctx.user(name)` | yes | yes | yes | |
| B6 | `ctx.member(name)` | yes | yes | yes | |
| B7 | `ctx.channel(name)` | yes | yes | yes | |
| B8 | `ctx.role(name)` | yes | yes | yes | |
| B9 | `ctx.mention(name)` | yes | yes | yes | |
| B10 | `ctx.file(name)` | yes | yes | yes | |
| B11 | `ctx.focused` / `ctx.pick([...])` | yes | yes | part | the focused option reads; pick() needs the transport |
| B12 | `ctx.value(id)` / `ctx.values(id)` / `ctx.field(id)` | yes | yes | yes | value, values and field |
| B13 | `ctx.from` / `ctx.where` / `ctx.server` | yes | yes | part | guild and channel lookups asserted; the getters follow |

## C. Answering an interaction

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| C1 | `ctx.say(x)` | yes | yes | yes | |
| C2 | `ctx.say(x, whisper)` | yes | yes | yes | |
| C3 | `ctx.whisper(x)` | yes | yes | yes | |
| C4 | `ctx.think()` then `ctx.edit(x)` | yes | yes | yes | |
| C5 | `ctx.follow(x)` | yes | yes | yes | |
| C6 | `ctx.drop()` | yes | yes | yes | |
| C7 | `ctx.swap(x)` | yes | yes | yes | |
| C8 | `ctx.form(modal)` | yes | yes | yes | |
| C9 | `bot.whenForm(id, handler)` | yes | yes | yes | |
| C10 | `bot.whenButton(id, handler)` | yes | yes | yes | |
| C11 | `bot.whenMenu(id, handler)` | yes | yes | yes | |
| C12 | `bot.whenComponent(id, handler)` | yes | yes | yes | |
| C13 | `bot.whenComponentStarts(prefix, handler)` | yes | yes | yes | |
| C14 | `bot.whenTyping(command, handler)` | yes | yes | yes | |
| C15 | `bot.when(event, handler)` | yes | yes | part | dispatch through `_dispatch`; the typed event handlers it feeds follow |
| C16 | `bot.whenReady` / `ready` | yes | yes | no | |
| C17 | `bot.whenMessage` | yes | yes | no | |
| C18 | `bot.whenInteraction` | yes | yes | part | interactionCreate asserted; the generic event is the same path |
| C19 | `bot.whenJoin` / `whenLeave` | yes | yes | no | |
| C20 | `bot.hears(trigger, handler)` | yes | yes | no | |
| C21 | `bot.hearsWith(trigger, handler)` | yes | yes | no | |

## D. Embeds and components

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| D1 | `embed().title/.about/.color/.field` | yes | yes | yes | |
| D2 | `.footer(text, iconURL)` | yes | yes | yes | |
| D3 | `.when()` timestamp | yes | yes | yes | |
| D4 | `.url/.image/.thumb/.author/.fields` | no | yes | yes | implemented, undocumented |
| D5 | `row(...)` | yes | yes | yes | |
| D6 | `button(id, label, style)` | yes | yes | yes | |
| D7 | `button(...).to(url)` | yes | yes | yes | |
| D8 | `menu(id).placeholder/.option` | yes | yes | yes | |
| D9 | `userMenu` / `roleMenu` / `channelMenu` / `mentionMenu` | no | yes | yes | implemented, undocumented |
| D10 | `send("string")` | yes | yes | yes | payload and the request that carries it |
| D11 | `send(builder)` | yes | yes | part | embed and action row only |
| D12 | `send({ content, embeds, components })` | yes | yes | yes | |
| D13 | `send({ files: [...] })` multipart | no | yes | yes | the files list |
| D14 | `message.reply(...)` / `message.say(...)` | yes | yes | no | |
| D15 | `channel.send(...)` | yes | yes | no | |

## E. Components V2, polls, forms

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| E1 | `container(...)` | yes | yes | yes | JSON only; no `flags` so the API rejects it |
| E2 | `display(text)` | yes | yes | yes | JSON only |
| E3 | `separator()` | yes | yes | yes | JSON only |
| E4 | `section(text).accessory(thumb(url))` | yes | yes | yes | JSON only |
| E5 | `gallery()` / `file(url)` | yes | yes | yes | |
| E6 | `poll(q).answer(a).lasting(h)` | yes | yes | yes | json and the reply that sends it |
| E7 | `poll(...).multi()` / `.layout()` | no | yes | yes | implemented, undocumented |
| E8 | `form(id, title).input(input(...))` | yes | yes | no | |
| E9 | `input(...).placeholder/long/limits` | yes | yes | yes | |

## F. Registries, webhooks, sharding, tooling

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| F1 | `new Discord.Commands().add(...)` | yes | yes | yes | |
| F2 | `Commands.addAll(list)` | yes | yes | yes | |
| F3 | `Commands.merge(...bags)` | yes | yes | yes | |
| F4 | `bot.mount(...)` / `bot.mountAll(list)` | yes | yes | yes | |
| F5 | `tools/commands-index.sh dir out lib` | yes | yes | no | fixture is checked in, tool never run |
| F6 | `new Discord.WebhookClient(id, token).send(x)` | yes | yes | no | |
| F7 | `Webhook.send/editMessage/deleteMessage` | no | yes | part | the webhook transport is exercised by follow-ups; edit/delete asserted |
| F8 | `.split(auto)` asks `/gateway/bot` | yes | part | part | split(auto) reads the count; the spacing is not enforced yet |
| F9 | `.split(4)` | yes | yes | yes | |
| F10 | `whenShardReady` / `whenShardDown` | yes | yes | no | |
| F11 | `bot.shards.count` / `.get(i)` / `.every(fn)` | yes | yes | part | `count` and `ids` only |
| F12 | `bot.shards.restart(i)` / `.stop()` | yes | yes | part | shard reconnect paths partially |
| F13 | `bot.shardOf(guildId)` | yes | yes | no | |
| F14 | startup spaces IDENTIFY 5s per bucket | yes | yes | yes | the wait now gates each start |
| F15 | gateway resume / reconnect / heartbeat ack | yes | yes | yes | |
| F16 | REST 429 -> `RateLimitError` | yes | part | part | 429 shape asserted; no retry |
| F17 | `ShardingManager` (process sharding) | yes | yes | no | two fixtures exist, not wired into any suite |

## G. Structures the layout table claims

Documented at file granularity by README "Layout"; each row is exercised by
nothing today.

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| G1 | `User` (+ `createDM`, `send`, `avatarURL`) | yes | yes | yes | profile, DM, send, fetch |
| G2 | `GuildMember` (+ roles, permissions, kick/ban) | yes | yes | part | roles, `permissions`/`permissionsIn`, nickname, kick, ban; `timeout` and `rolesAdd`/`rolesRemove` are not covered |
| G3 | `Role` | yes | yes | part | `edit` setters, delete, `hexColor`, mention |
| G4 | `Guild` (+ channels, roles, bans, edit) | yes | yes | part | construction, `nameAcronym`, `setName`, `createRole` |
| G5 | `Channel` / `TextChannel` / `DMChannel` / `ThreadChannel` | yes | yes | part | send, fetch messages, `fetchAllMessages` paging, bulk delete, typing, invite; threads only via sharding tests |
| G6 | `ForumChannel` / `CategoryChannel` / `VoiceChannel` / `StageChannel` | yes | yes | no | |
| G7 | `Message` / `Attachment` / `MessageReaction` | yes | yes | part | edit, reply, react, pin, unpin, delete; attachments are read only |
| G8 | `Emoji` / `Sticker` | yes | yes | part | `Emoji` names, tags and both urls; `Sticker` only via components |
| G9 | `Invite` / `Webhook` / `Presence` / `Activity` | yes | yes | part | invite url/expiry, webhook url; `Presence`/`Activity` not covered |
| G10 | `ApplicationCommand` | yes | yes | part | select-menu and modal-submit flows end to end; the structure itself only via the registry |
| G11 | `Poll` / `GuildScheduledEvent` / `StageInstance` / `ThreadMember` | yes | yes | part | `Poll`, `GuildScheduledEvent` and `ThreadMember`; `StageInstance` is not covered |
| G12 | `AutoModerationRule` / `AuditLogEntry` / `WelcomeScreen` / `Widget` / `Template` | no | yes | no | implemented, undocumented |
| G13 | `PermissionsBitField` | yes | yes | yes | names, missing, toArray, serialize |
| G14 | `PermissionOverwrites` / `computePermissions` | yes | yes | yes | overwrite math, including `GuildMember.permissionsIn` |
| G15 | `Collection` | yes | yes | yes | 21 of 23 methods; `sort` by key and the `Raw` helpers are not covered |
| G16 | `BitField` / `Emitter` / `SnowflakeUtil` | yes | yes | yes | bits, listeners, snowflake round-trip |
| G17 | `Formatters` / `escapeMarkdown` / `parseEmoji` | yes | yes | yes | every formatter, all three escapers, both emoji shapes |
| G18 | `ComponentCollector` / `awaitMessageComponent` | yes | yes | yes | message, user and custom-id filters, queue, timeout |
| G19 | Cache lifetimes (`sweep`, `sweepNow`, `sweepForever`) | yes | yes | yes | lifetimes, last-write timing, nested member and message caches, the loop |
| G18 | `Routes` / `REST` | yes | yes | yes | routes, transport, 429/400/non-json/multipart |
| G19 | `Gateway` | yes | yes | yes | identify, heartbeat, ack, zombie, resume, dispatch |
| G20 | `DiscordAPIError` / `HTTPError` / `RateLimitError` | no | yes | yes | all three error types |
| G21 | `CDN` / `cdnAvatar` / `cdnIcon` | no | yes | no | implemented, undocumented |
| G22 | `camelEvent` (raw event -> camelCase) | no | yes | no | implemented, undocumented |

## Known gaps the README already states

These are honest today and stay as they are: voice, cross-process sharding as a
product (the manager exists), collectors, manager classes, monetization/SKUs,
entitlements, welcome-screen editing, localization, REST queueing.

## Tandem workarounds in the library

| where | works around |
| --- | --- |
| `core.tdm` bit helpers | no bitwise operators in Tandem |
| `core.tdm parseTimestamp` | the `Date` host object only offers `Date.now()` |
| `namespace.tdm` | types cannot be namespaced; `Discord.Bot` is a static field |
