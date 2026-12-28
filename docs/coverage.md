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

A row is a **claim**; the test behind it is the **evidence**. A row marked
`tested` with no assertion under it is worse than a `no`, because the next
reader budgets against it and believes it. Every wave of this suite taught
the same lesson from both directions: rows marked `no` that were covered hid
real work, and rows marked `yes` that rested on a fixture happened to be right
about a payload Discord sends differently — the audit that searched the `no`
rows for tests found two defects, and the wave that built the structures nobody
had constructed found that five documented fetchers still handed back raw JSON,
so the structures they name were unreachable. When a row changes, change the test
with it.

Regenerate the counts with `tools/coverage-count.sh`; it prints 186 rows, 186 of 186 implemented, 185 full, 1 partial, 0 not at all (counted 27 Dec 2026). The
library-wide numbers the README quotes come from `tools/parity-count.sh`, which
also prints the reference surface this matrix is measured against. The one partial is
`ShardingManager.spawn()`, which forks — a fork inside the suite is this binary
running the suite again, so the row says so instead of claiming a test it does
not have.

A row is only worth its `yes` if a test names the behaviour, so the audit went
the other way round from the earlier waves: every row marked `no` or `part` was
searched for in `tests/`, and the ones that were already covered were promoted
with the assertion they rest on, rather than being left to look like a risk. Six
of them were wrong in the safe direction (tested but marked untested) and two
were the other way: `whenLeave` handed a handler the raw payload while the
README promises a `GuildMember`, and `StageChannel` never read `topic` from its
payload. Both are fixed, and both have a test now.

Rows fully tested more than quadrupled when the suite was split, the network path
joined them when REST and the gateway became injectable, the guild-member
permission math joined them after that, and the wave that drove User, Role,
Guild, GuildMember, Message and the channel classes through the fake transport
moved five more rows from "no" to "part".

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
| A22 | `whisper` / `aloud` | yes | yes | yes | the constant and the ephemeral flag on the wire |
| A23 | `primary` `secondary` `success` `danger` `link` | yes | yes | yes | numeric style tested, words not |
| A24 | `.nsfw()` | no | yes | yes | implemented, undocumented |
| A25 | `.contexts()` / `.installs()` | no | yes | yes | implemented, undocumented |
| A26 | `userCommand` / `messageCommand` | no | yes | yes | implemented, undocumented |
| A27 | `.localize(locale, name, description)` / `.argLocalize(...)` | yes | yes | yes | command and argument localizations in the registration payload |
| A28 | every builder field reaches `toJSON()` | yes | yes | yes | the payload-filter guard: set each field, assert the payload carries it |
| A29 | one `User` object per id while cached (`message.author === message.member.user`) | yes | yes | yes | identity across a message, a member event and an interaction, a member patched in place by its update event, and the sweep breaking both |

## B. Reading arguments inside a handler

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| B1 | `ctx.text(name)` | yes | yes | yes | |
| B2 | `ctx.whole(name)` | yes | yes | yes | |
| B3 | `ctx.number(name)` | yes | yes | yes | |
| B4 | `ctx.flag(name)` | yes | yes | yes | |
| B5 | `ctx.userArg(name)` | yes | yes | yes | |
| B6 | `ctx.memberArg(name)` | yes | yes | yes | |
| B7 | `ctx.channelArg(name)` | yes | yes | yes | |
| B8 | `ctx.role(name)` | yes | yes | yes | |
| B9 | `ctx.mention(name)` | yes | yes | yes | |
| B10 | `ctx.file(name)` | yes | yes | yes | |
| B11 | `ctx.focused` / `ctx.pick([...])` | yes | yes | yes | the focused option reads; pick() sends its choices |
| B12 | `ctx.value(id)` / `ctx.values(id)` / `ctx.field(id)` | yes | yes | yes | value, values and field |
| B13 | `ctx.from` / `ctx.where` / `ctx.server` | yes | yes | yes | each is the same object as `user` / `channel` / `guild` |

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
| C9 | `bot.whenForm(id, handler)` / `whenFormStarts(prefix, handler)` | yes | yes | yes | an exact id, and a prefix for ids that carry a user or a ticket |
| C10 | `bot.whenButton(id, handler)` | yes | yes | yes | |
| C11 | `bot.whenMenu(id, handler)` | yes | yes | yes | |
| C12 | `bot.whenComponent(id, handler)` | yes | yes | yes | |
| C13 | `bot.whenComponentStarts(prefix, handler)` | yes | yes | yes | |
| C14 | `bot.whenTyping(command, handler)` | yes | yes | yes | |
| C15 | `bot.when(event, handler)` | yes | yes | yes | a handler registered by event name fires once through dispatch |
| C16 | `bot.whenReady` / `ready` | yes | yes | yes | fires once, and only when every declared shard is up |
| C17 | `bot.whenMessage` | yes | yes | yes | a dispatched message reaches the handler once |
| C18 | `bot.whenInteraction` | yes | yes | yes | a command, a click nobody collects, a modal and an unknown command name all reach it, and it receives the same object the router hands the handler; a handler that throws is reported through `error` with its phase and the next frame is still read |
| C19 | `bot.whenJoin` / `whenLeave` | yes | yes | yes | join hands a `GuildMember`; leave hands a partial one, not the raw payload |
| C20 | `bot.hears(trigger, handler)` | yes | yes | yes | answers the trigger once and ignores the rest |
| C21 | `bot.hearsWith(trigger, handler)` | yes | yes | yes | the remainder arrives trimmed |
| C22 | `ctx.awaitModalSubmit({ timeout })` | yes | yes | yes | a button opens a modal and waits for its own submission; a click collector leaves the submission for the form handler |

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
| D11 | `send(builder)` | yes | yes | yes | an embed travels under `embeds`, a row under `components` |
| D12 | `send({ content, embeds, components })` | yes | yes | yes | |
| D13 | `send({ files: [...] })` multipart | no | yes | yes | the files list |
| D14 | `message.reply(...)` / `message.say(...)` | yes | yes | yes | including the quiet form |
| D15 | `channel.send(...)` | yes | yes | yes | string, object and builder payloads |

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
| E8 | `form(id, title).input(input(...))` | yes | yes | yes | the payload, and the modal flow that answers it |
| E9 | `input(...).placeholder/long/limits` | yes | yes | yes | |

## F. Registries, webhooks, sharding, tooling

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| F1 | `new Discord.Commands().add(...)` | yes | yes | yes | |
| F2 | `Commands.addAll(list)` | yes | yes | yes | |
| F3 | `Commands.merge(...bags)` | yes | yes | yes | |
| F4 | `bot.mount(...)` / `bot.mountAll(list)` | yes | yes | yes | |
| F5 | `tools/commands-index.sh dir out lib` | yes | yes | yes | `tests/run.sh` runs it and diffs the committed fixture, so generator drift fails the suite |
| F6 | `new Discord.WebhookClient(id, token).send(x)` | yes | yes | yes | the route, `wait=true`, and no bot authorization on the request |
| F7 | `Webhook.send/editMessage/deleteMessage` | no | yes | yes | all three through a fake transport, plus `WebhookClient`; `thread_id` on fetch/edit/delete, multipart files on edit, and `username`/`avatar_url` on execute |
| F8 | `.split(auto)` asks `/gateway/bot` | yes | yes | yes | one request for the count, and the identify spacing between the shards |
| F9 | `.split(4)` | yes | yes | yes | |
| F10 | `whenShardReady` / `whenShardDown` | yes | yes | yes | both fired by a live gateway coming up and closing |
| F11 | `bot.shards.count` / `.get(i)` / `.every(fn)` | yes | yes | yes | count, get, every, ids, toString |
| F12 | `bot.shards.restart(i)` / `.stop()` | yes | yes | yes | coroutine shards: `start`, `close`, `reconnect`; process shards: `stop`/`restart`/`restartAll` reach the right process and leave the supervisor flags as they should, but the SIGTERM itself has no child to reach because the suite never forks |
| F13 | `bot.shardOf(guildId)` | yes | yes | yes | the id shifts and mods by the shard count |
| F14 | startup spaces IDENTIFY 5s per bucket | yes | yes | yes | the wait now gates each start |
| F15 | gateway resume / reconnect / heartbeat ack | yes | yes | yes | a resume accepted with RESUMED returns `connected`, resets the backoff and reports the replayed dispatch count; an invalid session keeps the session when Discord says it is resumable |
| F16 | REST 429 -> `RateLimitError` | yes | yes | yes | the 429 raises the type with its retry-after; `request` does not retry, the opt-in `requestWithRetry` does (bounded, capped) |
| F17 | `ShardingManager` (process sharding) | yes | yes | part | the manager, its settings and `ShardProcess` are asserted; `spawn()` forks a child, which the suite never does by design, so the fork/exec path is the one behaviour no test here covers |
| F18 | `whenShardResume` | yes | yes | yes | the shard marks itself ready again and hears the replayed count |
| F19 | `awaitMessages` / `awaitReactions` / `messageCollector` / `reactionCollector` | yes | yes | yes | collected by channel, author and emoji, keyed by message id and `userId:emoji`, and a wait that times out answers an empty Collection |
| F20 | the whole `Events` table (85 names) | yes | yes | yes | one listener per name, the frame Discord really sends, and a guard that reads `Object.keys(Events)` so a name with nothing emitting it fails; `guildUnavailable` from a `GUILD_DELETE` outage and `shardError` from a socket that cannot open were the two that did not fire |
| F21 | `guild.fetchWelcomeScreen()` / `WelcomeScreen.edit()` | yes | yes | yes | fetched with `enabled`, edited by PATCH on the guild's route, only the fields set are sent, the answer patched back, and a partial answer leaves the rest alone |
| F22 | SKUs and entitlements (`fetchSKUs`, `fetchEntitlements`, `consume`, test entitlements) | yes | yes | yes | SKUs keyed by id; entitlements filtered by guild or user with `sku_ids` comma-joined in the reference's query order; `consume` posts on the entitlement's route and patches `consumed`; `active` false for deleted or expired; a test entitlement created and deleted |
| F23 | `guild.fetchOnboarding()` / `GuildOnboarding` | yes | yes | yes | GET on the guild's onboarding route; prompts and options keyed by id; default channels and option channels/roles resolved through the guild cache, an uncached id still a key; emoji is the guild emoji, a plain Emoji or null |
| F24 | `guild.editOnboarding(options)` / `GuildOnboarding.edit(options)` | yes | yes | yes | PUT of the whole flow; only the fields set are sent, so a partial edit cannot clear prompts; arrays or Collections and the structures themselves accepted; reason on the audit-log header |
| F25 | `GuildOnboarding.setEnabled/setMode/setDefaultChannels/setPrompts` | yes | yes | yes | each is the edit with one field named, and the answer patches the object the caller holds |
| F26 | `guild.scheduledEvents` / `GuildScheduledEventManager` (create, fetch, edit, delete) | yes | yes | yes | POST/PATCH/DELETE on the guild's scheduled-events routes; camelCase options become the API's keys and instants go out as ISO; an external event carries `entity_metadata.location` and no channel, a voice or stage event without a channel is refused before any request; fetch asks `with_user_count` (default true), answers a cached event unless `force`, patches it and leaves the cache alone with `cache: false`; edit patches the cached event; delete removes it; reason on the audit-log header |
| F27 | `GuildScheduledEvent` fields (`entityId`, `recurrenceRule`, `creator`, `partial`, `toString`, `_patch`) | yes | yes | yes | entity_id, the recurrence rule with timestamps and Dates beside them, the creator resolved through the client's user cache, `partial` for a nameless event, `toString()` as the event link, and `_patch` keeping fields a partial frame did not carry while a null clears a nullable one |
| F28 | `GuildScheduledEvent.createInviteURL` / `fetchSubscribers` | yes | yes | yes | invite POST on the event's own channel, or `options.channel` for an external event (refused without one), snake_case invite options and reason, link `https://discord.gg/<code>?event=<id>`; subscribers keyed by user id with the user resolved and the member a `GuildMember` when Discord sends one, query `limit`/`with_member`/`before`/`after` |
| F29 | `guild.autoModerationRules` / `AutoModerationRuleManager` (create, fetch, edit, delete) | yes | yes | yes | POST/PATCH/DELETE on the guild's auto-moderation routes; camelCase options become the API's keys, an action's `metadata.channel` becomes `channel_id`, exempt roles and channels resolve structures to ids, `triggerType` only on create; fetch answers a cached rule unless `force`, patches it and leaves the cache alone with `cache: false`; edit patches the cached rule; delete removes it; reason on the audit-log header |
| F30 | `AutoModerationRule` guild getter, partial payload and manager delegation | yes | yes | yes | a partial payload keeps defaults rather than stopping on undefined; `guild` resolves the cached guild; `edit` goes through the manager when the guild is cached and `delete` removes the rule from the cache |
| F31 | `AutoModerationActionExecution` and the four auto-moderation gateway events | yes | yes | yes | rule create/update cache the rule before the handler runs, delete emits the cached rule and leaves the cache, execution emits the structure with camelCase action metadata and `autoModerationRule`/`channel`/`user`/`member` getters resolving through the caches, null when uncached |
| F32 | `guild.stageInstances` / `StageInstanceManager` (create, fetch, edit, delete) | yes | yes | yes | POST/PATCH/DELETE on the stage-instances routes with the channel in the body or path; create defaults privacy to guild-only and resolves a scheduled event structure to its id; fetch finds the cached instance by channel unless `force`, patches it and leaves the cache alone with `cache: false`; edit patches the cached instance; delete removes it; no channel is refused before any request |
| F33 | `StageInstance` partial payload, `guildScheduledEvent` getter and manager delegation | yes | yes | yes | a partial payload keeps defaults rather than stopping on undefined; `_patch` keeps fields a partial frame did not carry; `guildScheduledEvent` resolves through the guild's scheduled-events cache and answers null when absent or uncached; `edit`/`delete` go through the manager when the guild is cached and `delete` answers the instance |
| F34 | stage instance gateway events (`stageInstanceCreate`/`Update`/`Delete`) | yes | yes | yes | create/update emit a `StageInstance` cached in the guild's manager before the handler runs, delete emits the cached instance and removes it, and a minimal frame with no cached guild still answers a structure |
| F35 | `channel.threads` / `ThreadManager` (`fetch`, `fetchActive`, `fetchArchived`) | yes | yes | yes | `channel.threads` is a `GuildTextThreadManager` on a text or announcement channel and a `GuildForumThreadManager` on a forum, both `ThreadManager`s with `channel`, `cache`, `size`, `resolveId`, `resolve` and `_add`; `fetch(id)` GETs the channel route and answers a cached thread unless `force`, `fetch()` is the active list, `{ archived: {...} }` is the archived list; `fetchActive` GETs the guild's active route, keeps only the channel's own threads and answers `{ threads, members }` keyed by thread id and user id, with no request for a guild-less channel; `fetchArchived` uses the public/private archived routes, the joined-private route for `private` without `fetchAll`, sends `limit` and `before` (a thread's archive timestamp, a snowflake id on the joined list, or an ISO instant from a date string or epoch milliseconds), answers `hasMore` from `has_more`, and `cache: false` leaves both caches alone |
| F36 | `GuildTextThreadManager.create` / `GuildForumThreadManager.create` | yes | yes | yes | POST on the channel's thread route, or the message's route when `startMessage` names a message or id; camelCase options become the API's keys, `type` defaults to public (an announcement channel always makes an announcement thread), `autoArchiveDuration` defaults to the channel's `defaultAutoArchiveDuration`, `invitable` is sent only on a private thread, and the reason is the audit-log header; a forum post requires `message` (a string, a payload or a payload with `files`, which goes out multipart), sends `applied_tags`, and a missing message or a start message with no id is refused before any request; the answer is a `ThreadChannel` cached in the client and the manager |
| F37 | `ThreadChannel.archiveTimestamp`/`archivedAt`/`_patch`, `TextChannel.defaultAutoArchiveDuration` and the thread gateway cache | yes | yes | yes | `archive_timestamp` reads as epoch milliseconds and `archivedAt` as a Date (null when absent); `_patch` moves archived, locked and the archive timestamp from `thread_metadata` and keeps what a partial frame omits; `default_auto_archive_duration` reads from the channel and patches on edit; `THREAD_CREATE` caches the thread in the parent's `threads.cache`, `THREAD_UPDATE` patches the cached object in place, `THREAD_DELETE` removes it from the parent's manager and the client |
| F38 | `client.application` / `ClientApplication` (fields, `iconURL`/`coverURL`, `guild`, `partial`, `fetch`, `edit`, `fetchSKUs`) | yes | yes | yes | READY builds `client.application` as a `ClientApplication` and sets `applicationId` from it; every payload field is read with the API's key (install params and integration configs as `PermissionsBitField`, `bot` as a `User`), `createdAt` from the snowflake, `guild` out of the cache, `partial` for a nameless application, CDN urls with a size option; `fetch()` GETs `/applications/@me` and patches the object, `edit(options)` PATCHes the same route with camelCase options renamed to the API's keys and install permissions as a string, `fetchSKUs()` reads the application's SKU route; `Routes.currentApplication()` is the route |
| F39 | `client.application.entitlements` / `EntitlementManager` (`fetch`, `createTest`, `deleteTest`, `consume`) | yes | yes | yes | the manager owns `cache`, resolves ids, structures and owners, and asks the application's routes; `fetch(id)` answers a cached entitlement unless `force`, patches it on a re-read and leaves the cache alone with `cache: false`; `fetch(options)` sends the reference's query order — `limit`, `guild_id`, `user_id`, `sku_ids` comma-joined, `exclude_ended`, `exclude_deleted`, `before`, `after` — accepting structures, a Collection of SKUs and the tree's `guildId`/`userId`/`skuIds` spellings; `createTest` posts one owner as `owner_type` 1 or 2 and refuses no owner, both owners or no SKU before any request; `deleteTest` DELETEs without touching the cache; `consume` POSTs and patches the cached entitlement, answering nothing; the client's `fetchSKUs`/`fetchEntitlements`/`fetchEntitlement`/`createTestEntitlement` delegate to it, and `Discord.ClientApplication`/`EntitlementManager`/`SKU`/`SKUFlagsBitField`/`Entitlement` are set |
| F40 | `SKUFlagsBitField`, the monetization enums, `Entitlement` predicates and the entitlement gateway events | yes | yes | yes | `SKUType`, `SKUFlags`, `EntitlementType` and `EntitlementOwnerType` carry Discord's numbers; `SKUFlagsBitField` resolves a number, a name, a list or a bitfield and reads bits while `SKU.flags` stays a number; `Entitlement` answers `startsAt`/`endsAt` as Dates or null, `guild` out of the cache, `isActive`/`isTest`/`isUserSubscription`/`isGuildSubscription`, and `_patch` moves the application id and type; `ENTITLEMENT_CREATE`/`UPDATE` emit an `Entitlement` cached in `client.application.entitlements.cache` before the handler runs, `ENTITLEMENT_DELETE` emits the cached entitlement and removes it, and a client with no application still answers structures |
| F41 | `client.application.emojis` / `ApplicationEmojiManager` (`create`, `fetch`, `edit`, `delete`, `fetchAuthor`) | yes | yes | yes | the manager owns `application`, `cache`, `resolveId`, `resolve` and `_add`, and asks the application's emoji routes; `fetch()` GETs `/applications/{id}/emojis`, reads `{ items }` and answers a Collection keyed by id and cached; `fetch(id)` answers the cached emoji unless `force`, patches it on a re-read and leaves the cache alone with `cache: false`; `create({ name, attachment })` POSTs `{ name, image }` and refuses a missing name or image before any request; `edit(emoji, { name })` PATCHes the emoji's route and patches the cached object in place, building and caching an uncached one; `delete(emoji)` DELETEs and removes it from the cache; `fetchAuthor(emoji)` GETs the emoji's route and answers the `User`; `Routes.applicationEmojis`/`applicationEmoji` are the routes, and `Discord.ApplicationEmoji`/`ApplicationEmojiManager` are set |
| F42 | `ApplicationEmoji` structure | yes | yes | yes | extends `Emoji`; `id`, `name`, `animated`, `managed`, `requiresColons`, `available`, `application`, `author` (a `User` from the payload, null without one); `createdTimestamp`/`createdAt`, `imageURL(size)`, `url`, `identifier`, `toString`, `toJSON`; `edit(options)` and `setName(name)` go through the manager and answer the same object, `delete()` sends the DELETE and answers the same object, `fetchAuthor()` reads the author through the manager, and `equals(other)` compares two emojis field by field and a raw payload by id and name |
| F43 | `client.application.subscriptions` / `SubscriptionManager` (`fetch`) | yes | yes | yes | the manager owns `client`, `cache`, `resolveId`, `resolve`, `resolveSkuId`, `resolveUserId` and `_add`; `fetch({ sku, subscriptionId })` GETs `/skus/{sku}/subscriptions/{id}` and answers a `Subscription`, patching the cached object in place; `fetch({ sku, user, before, after, limit })` GETs `/skus/{sku}/subscriptions` with the reference's query order — `limit`, `user_id`, `sku_id`, `before`, `after` — and answers a Collection keyed by id and cached; `sku` and `user` take structures or ids, `{ cache: false }` leaves the cache alone, and missing or non-object options or a missing SKU are refused before any request; `Routes.skuSubscriptions`/`skuSubscription` are the routes, `SubscriptionStatus` carries 0/1/2, and `Discord.Subscription`/`SubscriptionManager` are set |
| F44 | `Subscription` structure | yes | yes | yes | `id`, `userId`, `skuIds`, `entitlementIds`, `renewalSkuIds`, `currentPeriodStartTimestamp`/`currentPeriodEndTimestamp` (epoch milliseconds) with `currentPeriodStartAt`/`currentPeriodEndAt` Dates, `status`, `canceledTimestamp`/`canceledAt` (null when never canceled) and `country`; a partial payload keeps the defaults rather than stopping on undefined; `_patch` keeps the fields a partial frame did not carry; `toString()` names the id |
| F45 | `Widget` (public widget fields, `fetch`, `imageURL`) and `guild.fetchWidget()` | yes | yes | yes | `id`, `name`, `instantInvite`, `presenceCount`, `channels` keyed by id and `members` as `WidgetMember`s keyed by their widget id; a partial payload keeps the defaults and `_patch` keeps what a partial frame omits; `fetch()` GETs `/guilds/{id}/widget.json` and patches the object; `imageURL(style)` is the same url `Guild.widgetImageURL(style)` builds; `guild.fetchWidget()` and `client.fetchGuildWidget(guildId)` read the public route and answer null for an empty answer, while `guild.fetchWidgetSettings()` stays on `/widget-settings` and answers `{ enabled, channel }` |
| F46 | `WidgetMember` structure | yes | yes | yes | `id` (the arbitrary widget id), `username`, `discriminator`, `avatar`, `status`, `deaf`, `mute`, `selfDeaf`, `selfMute`, `suppress`, `channelId`, `avatarURL` and `activity`; absent voice flags and activity read null rather than false; `toString()` is the username |
| F47 | `GuildTemplate` structure (`edit`, `sync`, `delete`, `createGuild`) | yes | yes | yes | `client`, `code`, `name`, `description` (null when absent), `usageCount`, `creatorId`, `creator` (a `User` through `_resolveUser`, null without one), `createdTimestamp`/`createdAt`, `updatedTimestamp`/`updatedAt` (null when absent), `guildId`, `serializedGuild`, `unSynced` (null without `is_dirty`), `guild` out of the cache, `url` and `toString()` as the code; a partial payload keeps the defaults and `_patch` keeps what a partial frame omits; `edit({ name, description })` PATCHes `/guilds/{id}/templates/{code}` with only the fields set, `sync()` PUTs the same route, `delete()` DELETEs it and answers the object, and `createGuild(name, icon)` POSTs `/guilds/templates/{code}` and answers the new `Guild`, cached on the client |
| F48 | `guild.fetchTemplates()` / `guild.createTemplate()` and `client.fetchGuildTemplate` | yes | yes | yes | `fetchTemplates()` GETs `/guilds/{id}/templates` and answers a `Collection` keyed by code of `GuildTemplate`s built with the client; `createTemplate(name, description)` POSTs the same route and answers a `GuildTemplate`; `client.fetchGuildTemplate(code | link)` resolves a `discord.new` or `discord.com/template` link to its code with `resolveTemplateCode` and GETs `/guilds/templates/{code}`; `fetchTemplate(code)` is the older name for the same read; `Routes.guildTemplate`/`template` are the routes, and `Discord.GuildTemplate` is set |
| F49 | `Invite` structure (type, guild, channel, inviter, targets, roles, counts, flags, stage instance, scheduled event, `deletable`, `toJSON`, `delete`) | yes | yes | yes | `code`, `type` (`InviteType`), `guild` (the cached `Guild` or an `InviteGuild` with its `welcomeScreen`), `channel` (a channel structure built with `_addChannel(raw, false)`, or the raw object when the payload has no type) and `channelId`, `inviter`/`inviterId` (from the payload or the cache), `targetType`, `targetUser`, `targetApplication`, `roles` (a `Collection` of the guild's `Role`s or `InviteRole`s keyed by id, or `null`; `role_ids` keyed by id with the cached role or `null`), `uses`, `maxUses`, `maxAge`, `temporary`, `presenceCount`/`memberCount` (null when absent), `flags` (an `InviteFlagsBitField`), `stageInstance` (an `InviteStageInstance`), `guildScheduledEvent` (a `GuildScheduledEvent`), `createdTimestamp`/`createdAt`, `expiresTimestamp`/`expiresAt` (the payload's `expires_at`, or one `max_age` after creation, null for a permanent invite), `url`, `toString()`, `valueOf()`; `deletable` is true when the guild is cached with the bot's member and the bot holds Manage Guild or Manage Channels on the invite's channel (false rather than throwing when the member is missing); `toJSON()` answers the reference's plain object (ids under the id keys, roles as ids, flags as a number, `uses`/`presenceCount`/`memberCount` left out); `delete(reason)` DELETEs the invite's route and answers the invite; `fetchTargetUsersJobStatus()` reads the job status with camelCase keys and Dates |
| F50 | `InviteGuild`, `InviteRole`, `InviteStageInstance`, `InviteFlagsBitField` and `resolveInviteCode` | yes | yes | yes | `InviteGuild` extends `Guild` with `welcomeScreen` (a `WelcomeScreen` from `welcome_screen`, null without one); `InviteRole` extends `Role` with an empty guild id; `InviteStageInstance` carries `channelId`, `guildId`, `topic`, `participantCount`, `speakerCount`, `members` (a `Collection` of `GuildMember`s, cached on the guild when it is cached), `channel`/`guild` getters and `toJSON()`; `InviteFlagsBitField` resolves a number, a name, a list or another bitfield and reads `IsGuestInvite`; `resolveInviteCode` reads a code or a `discord.gg`, `discord.gg/invite`, `discord.com/invite` or `discordapp.com/invite` link (query, fragment and trailing slash dropped), and `client.fetchInvite` plus `guild.invites.fetch`/`delete` resolve links through it; `InviteType.Friend`, `InviteTargetType` and `InviteFlags` are exported, and `Discord.InviteGuild`/`InviteRole`/`InviteStageInstance`/`InviteFlagsBitField` are set |

| F51 | `Role` fields (`tags`, `flags`, `colors`, `rawPosition`, `guild`) and `permissionsIn`/`equals` | yes | yes | yes | `tags` in the reference's key spelling (`botId`, `integrationId`, `premiumSubscriberRole`, `subscriptionListingId`, `availableForPurchase`, `guildConnections`) with the null-valued marker tags reading true, or null without a `tags` payload; `flags` as a `RoleFlagsBitField` (`RoleFlags.InPrompt`, reading a number, a name, a list or another bitfield); `colors` as `{ primaryColor, secondaryColor, tertiaryColor }`, the stops null when the payload had no `colors`; `rawPosition` beside `position`; `guild` out of the cache (null when uncached); `permissionsIn(channel, checkAdmin)` taking a channel or its id and answering a `PermissionsBitField` — the role's permissions with the `@everyone` role's, then the channel's overwrite for `@everyone` and for the role, Administrator meaning every permission unless `checkAdmin` is false; `equals(role)` comparing id, name, colours, hoist, position, permissions, managed, icon and unicode emoji; `_patch` moves position, colours, flags and tags; `RoleFlags` and `RoleFlagsBitField` are exported and `Discord.RoleFlagsBitField` is set |
| F52 | the flag bitfields (`IntentsBitField`, `MessageFlagsBitField`, `ChannelFlagsBitField`, `GuildMemberFlagsBitField`, `SystemChannelFlagsBitField`, `ThreadMemberFlagsBitField`, `ActivityFlagsBitField`, `AttachmentFlagsBitField`, `ApplicationFlagsBitField`, `UserFlagsBitField`) and the four flag tables beside them | yes | yes | yes | each class is a `BitField` whose `Flags` is its table (`GatewayIntentBits`, `MessageFlags`, `ChannelFlags`, `GuildMemberFlags`, `SystemChannelFlags`, `ThreadMemberFlags`, `ActivityFlags`, `AttachmentFlags`, `ApplicationFlags`, `UserFlags`) and whose `resolve` reads a number, a name, a list or another bitfield through the shared `resolveFlagBits`, refusing an unknown name with the bitfield named in the message; `ActivityFlags`, `AttachmentFlags`, `ApplicationFlags` and `ThreadMemberFlags` are new tables; the tables carry the reference's missing names (`GuildBans` and `GuildEmojisAndStickers` in `GatewayIntentBits`; `FailedToMentionSomeRolesInThread`, `ShouldShowLinkNotDiscordWarning` and `HasSnapshot` in `MessageFlags`; `DmSettingsUpsellAcknowledged` and `AutoModQuarantinedGuildTag` in `GuildMemberFlags`; the full `ChannelFlags` and `UserFlags` lists) beside the tree's earlier spellings of the same bits; the classes are exported on the package, the `Discord` namespace and the `Discord` statics, and the structures keep their own flag words as numbers |
| F53 | `MessageReaction` (`meBurst`, `burstColors`, `countDetails`, `partial`, `react`, `remove`, `fetch`, `valueOf`, `toJSON`) | yes | yes | yes | a reaction reads `me_burst`, `burst_colors` and `count_details` off its payload, answering `{ burst: 0, normal: 0 }` and `null` when the payload has none; `partial` is true when the payload carried no count, and `count` is `null` rather than 0 there; `_patch` moves the emoji, count, `me`, `meBurst`, `burstColors` and the details it carries and keeps the rest; `react()` delegates to the message's own `react` with this emoji; `remove()` DELETEs the reaction route with no user (every user off) and answers the reaction with its count at 0; `fetch()` re-reads the message, takes this emoji's reaction out of the fresh reactions and patches this object (a count of 0 when it is gone), answering itself; `valueOf()` is a custom emoji's id or a unicode emoji's character; `toJSON()` answers the counts, that key as `emoji` and the message id as `message` |
| F54 | `ThreadChannel` fields and predicates (`invitable`, `totalMessageSent`, `joined`, `manageable`, `viewable`, `editable`, `joinable`, `sendable`, `unarchivable`, `guildMembers`) and `ThreadMember` fields (`joinedTimestamp`, `joinedAt`, `partial`, `user`, `guildMember`, `manageable`, `remove`) | yes | yes | yes | `invitable` reads `thread_metadata.invitable` on a private thread and is null on any other; `totalMessageSent` reads `total_message_sent` (null when absent) and both move with `_patch`; the channel holds one `ThreadMemberManager` whose `cache` is filled by `fetch`, `fetchMe`, `add`, `join` and `fetchMember` and cleared by `remove` and `leave`, and `joined` reads the bot's own member in it; `manageable` asks the bot's guild member for Manage Threads (Administrator answers yes, a timeout answers no), `viewable` for View Channel with the guild owner always true, `editable` for the bot's own thread or a manageable one, `joinable` for an open unjoined thread with View Channel or Manage Threads on a private one, `sendable` for Send Messages in Threads with the archived-and-locked and private-thread rules, `unarchivable` for an archived, sendable thread that is unlocked or manageable, and `guildMembers` maps each cached thread member to its guild member; a `ThreadMember` knows its thread, answers the join time and its Date form, is partial when its payload carried no flags word, resolves its `user` out of the client cache and its `guildMember` from the payload or the guild, answers `manageable` from the thread, and `remove()` DELETEs the thread member route |
| F55 | `Attachment` fields (`title`, `duration`, `waveform`, `flags`) and `toJSON` | yes | yes | yes | `duration` reads `duration_secs`, `waveform` the sampled waveform and `title` the rewritten name, each null on an attachment that carries none; `flags` is an `AttachmentFlagsBitField` (zero bits when the payload has none) so `flags.has(AttachmentFlags.IsClip)` reads by name; `toJSON()` answers every field the constructor read, the flags as their number and the spoiler as the filename test |

## G. Structures the layout table claims

Documented at file granularity by README "Layout"; each row is exercised by
nothing today.

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| G1 | `User` (+ `createDM`, `send`, `avatarURL`) | yes | yes | yes | profile, DM, send, fetch |
| G2 | `GuildMember` (+ roles, permissions, kick/ban) | yes | yes | yes | roles, `permissions`/`permissionsIn`, nickname, kick, ban, `timeout`, `rolesAdd`/`rolesRemove`, the edit body |
| G3 | `Role` | yes | yes | yes | `edit` setters, delete, `hexColor`, mention; the reference's `tags`, `flags`, `colors`, `rawPosition`, `guild`, `permissionsIn` and `equals` are F51 |
| G4 | `Guild` (+ channels, roles, bans, edit) | yes | yes | yes | construction, `nameAcronym`, `setName`, `createRole`, channels, bans, audit logs, rules, welcome screen, widget, templates |
| G5 | `Channel` / `TextChannel` / `DMChannel` / `ThreadChannel` | yes | yes | yes | send, fetch, `fetchAllMessages` paging, bulk delete (list, one id, count; `filterOld`; returns the deleted ids), typing, invites, DM, threads (create, join, archive, members; the manager is F35-F37) |
| G6 | `ForumChannel` / `CategoryChannel` / `VoiceChannel` / `StageChannel` | yes | yes | yes | each by type, with its own fields |
| G7 | `Message` / `Attachment` / `MessageReaction` | yes | yes | yes | edit, reply, react, pin, unpin, delete; every attachment field including the legacy `name` key and `spoiler`; an upload goes multipart with the payload in its own part, an empty file list stays JSON |
| G8 | `Emoji` / `Sticker` | yes | yes | yes | `Emoji` names, tags and both urls; `Sticker` fields, its url, the type a message sticker implies when the payload omits one, and `sticker_ids` on send |
| G9 | `Invite` / `Webhook` / `Presence` / `Activity` | yes | yes | yes | invite url/expiry, webhook url and `WebhookClient`, `Presence` with its `Activity` list; the invite's reference fields, targets, roles, flags and links are F49-F50 |
| G10 | `ApplicationCommand` | yes | yes | yes | `fetchCommands`/`fetchGuildCommands` read the registry back as structures |
| G11 | `Poll` / `GuildScheduledEvent` / `StageInstance` / `ThreadMember` | yes | yes | yes | all four, `StageInstance` including its `send_start_notification` mapping; the event's manager and own methods are F26-F28, the stage instance's manager and events are F32-F34 |
| G12 | `AutoModerationRule` / `AuditLogEntry` / `WelcomeScreen` / `Widget` / `GuildTemplate` | yes | yes | yes | each through the guild fetcher that returns it, with a partial or null answer; the rule's manager, execution and gateway events are F29-F31, the template's calls are F47-F48 |
| G13 | `PermissionsBitField` | yes | yes | yes | names, missing, toArray, serialize |
| G14 | `PermissionOverwrites` / `computePermissions` | yes | yes | yes | overwrite math, including `GuildMember.permissionsIn` |
| G15 | `Collection` | yes | yes | yes | all but `sort` by key and the `Raw` helpers |
| G16 | `BitField` / `Emitter` / `SnowflakeUtil` | yes | yes | yes | bits, listeners, snowflake round-trip |
| G17 | `Formatters` / `escapeMarkdown` / `parseEmoji` | yes | yes | yes | every formatter, all three escapers, both emoji shapes |
| G18 | `ComponentCollector` / `awaitMessageComponent` | yes | yes | yes | message, user and custom-id filters, queue, timeout |
| G19 | Cache lifetimes (`sweep`, `sweepNow`, `sweepForever`) | yes | yes | yes | the loop, last-write timing, nested member and message caches, a client-wide lifetime against a collection's own (which wins, and what it leaves behind), and the guild identity a member follows |
| G20 | `Routes` / `REST` | yes | yes | yes | routes, transport, 429 from the body or the headers (including an empty body), a storm driven the documented way, same body on every retry, 400/non-json/multipart, `requestWithRetry` retry/cap/attempt bound |
| G21 | `Gateway` | yes | yes | yes | identify, heartbeat, ack, zombie, resume, dispatch |
| G22 | `DiscordAPIError` / `HTTPError` / `RateLimitError` | no | yes | yes | all three error types |
| G23 | `CDN` / `cdnAvatar` / `cdnIcon` | no | yes | yes | static, animated, and the default-avatar index; implemented, undocumented |
| G24 | `camelEvent` (raw event -> camelCase) | no | yes | yes | one to four words, and a name with no separator; implemented, undocumented |
| G25 | threads: `createThread`, `startThread`, `join`/`leave`, `setArchived`/`setLocked`, `fetchActiveThreads` | yes | yes | yes | the metadata Discord sends, the PATCH bodies, forum `applied_tags` and opening message, a started thread cached so its messages answer their channel, and the active route as its own path |
| G26 | null-valued API fields (`global_name`, `avatar`, `nick`, `parent_id`, `last_message_id`) | yes | yes | yes | every `_patch` asks `present()`; the fields where null is the value are handled explicitly |
| G27 | the moderation example, end to end | yes | yes | yes | seven areas through the fakes: warnings, a pager, a confirmation, a modal, the audit log, automod rules, a thread, the automod pass |
| G28 | channel follow (`addFollower`, `FollowedChannel`) | yes | yes | yes | POST on the followers route with `webhook_channel_id`, the `FollowedChannel` mapped from the answer, and a channel object read for its id |
| G29 | guild prune (`pruneMembers`, `fetchPruneCount`) | yes | yes | yes | camelCase options in Discord's snake fields, the count answered from the POST, the GET with `days` and `include_roles` in the query, reason header |
| G30 | `fetchGuildTemplate(code | link)` | yes | yes | yes | GET on the template route with the resolved code, answered as a `GuildTemplate`; `fetchTemplate` is the older name (F48) |
| G31 | `fetchGuildWidget(guildId)` | yes | yes | yes | GET on the public widget route, a `Widget`, and null for an empty answer; `guild.fetchWidget()` is the same route (F45) |
| G32 | `fetchSticker(stickerId)` | yes | yes | yes | GET on the sticker route, answered as a `Sticker` with its guild id |
| G33 | `deleteWebhook(id, token)` | yes | yes | yes | DELETE on the token route, no bot authorization header |
| G34 | `StageChannel.createStageInstance(options)` | yes | yes | yes | POST on the stage-instances collection route with the channel, topic and guild-only privacy default, answered as a `StageInstance` |
| G35 | `VoiceChannel.sendSoundboardSound(sound, options)` | yes | yes | yes | POST on the channel's send-soundboard-sound route with `sound_id` and optional `volume` |
| G36 | `Sticker.fetchPack()` | yes | yes | yes | GET on the sticker's pack route answered as a `StickerPack`, null for a guild sticker |
| G37 | `GuildBanManager.bulkCreate(users, options)` | yes | yes | yes | POST on `/guilds/{id}/bulk-ban` with `user_ids` and `delete_message_seconds`, reason header, `{ bannedUsers, failedUsers }` of `GuildBan` |
| G38 | `Entitlement.fetchUser()` | yes | yes | yes | GET on the user's route answered through `_resolveUser`, null for a guild entitlement |
| G39 | `VoiceChannel.createInvite(options)` | yes | yes | yes | POST on the channel's invites route with snake_case options and the reason header, answered as an `Invite` |

## H. Direct messages

Documented by README "Direct messages"; every row is exercised by `tests/cases/260-dm-delivery.tdm` and `265-dm-pipeline.tdm`.

| # | item | documented | implemented | tested | note |
| --- | --- | --- | --- | --- | --- |
| H1 | `DMSuite.send` / `sendMany` / `replyTo` / `edit` / `remove` / `typing` / `react` | yes | yes | yes | opening and the channel cache, text, an embed, a button row, a file as multipart, a sequence, an edit, a delete, typing and a reaction, each on its own route |
| H2 | `DMQueue` (order, budget, headers, retries) | yes | yes | yes | per-recipient order, five in a five-second window, a burst of ten in one window, `x-ratelimit-remaining: 0` waits the named reset, a 429 waits exactly `retry_after`, a 5xx backs off and gives up at the attempt bound |
| H3 | `DMDeliveryError` and `DMGate` | yes | yes | yes | 50007 `blocked`, 10013 `unknown-user`, 50035 `invalid`, an exhausted 429; no stack in the text; opt-in, opt-out and cooldown, and all three across a restart |
| H4 | the DM pipeline: middleware, commands, conversations, buttons, `/dm`, `/dm-settings` | yes | yes | yes | a DM through `_dispatch` reaches the hearer, middleware, listeners and the command; an uncached channel is fetched once; attachments and embeds; a command cooldown; a three-message flow with a re-prompt and a timeout; a click that DMs and opts in; the two commands and their refusals; a group DM refused |

## Known gaps the README already states

These are honest today and stay as they are: voice audio, message/reaction
collectors being client-level, manager classes beyond the ones named in the
README, no REST queue or retry outside DMs, no profiler, and snowflake low bits
past 53 bits.

## Tandem workarounds in the library

| where | works around |
| --- | --- |
| `core.tdm` bit helpers | Tandem's bitwise operators are 32-bit; Discord masks reach 2^52 |
| `core.tdm parseTimestamp` | the `Date` host object only offers `Date.now()` |
| `namespace.tdm` | types cannot be namespaced; `Discord.Bot` is a static field |
