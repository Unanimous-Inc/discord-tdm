# Reference divergences

Names this tree answers differently from discord.js 14.28.1, each one a deliberate decision with a
reason a reader can check. Everything here is a **value** divergence: the name exists, it answers, and
what it answers is not what the reference would.

A name whose value differs may never be added together with a case that pins the difference. If a
divergence is not in this file, it is a defect.

## The size query on every icon url

- **The reference:** `Role#iconURL(options)` builds the `role-icons/<role>/<hash>` path and **omits**
  the `size` query when the caller gives no size.
- **This tree:** `Role#iconURL`, `Emoji#imageURL` and every neighbour built on the same helper
  (`User#avatarURL`, `User#bannerURL`, `Guild#iconURL`, `Guild#bannerURL`,
  `Guild#discoverySplashURL`, …) always carry a `?size=`, defaulting to `128`.
- **Where the decision lives:** one shared helper, not a per-structure choice. Before `Role#iconURL`
  landed, every other icon url in the tree already carried the parameter.
- **Why:** a role icon that alone omitted the parameter would be the one url whose shape differs from
  its neighbours, and a caller building a CDN url by pattern would have exactly one exception to
  remember.
- **What the case pins:** the tree's form, `?size=128`, never the bare reference form. The bytes served
  are identical; only the presence of the query string differs.
- **If you change it:** change the helper for every caller in one unit, and update this entry in the
  same pull request. Do not special-case one structure.

## An absent field on a user reads as empty

- **The reference:** a user resolved from an id alone carries `username: undefined`, and `User#partial`
  is the predicate that tells a caller so (`kind this.username !== 'string'`).
- **This tree:** every field of a user is typed, and an absent one reads as its empty form — `""` for
  `username`, `""` for `globalName`, `null` for `avatar`. `User#partial` answers the same question by
  asking whether that username is empty.
- **Why:** a typed field holding `undefined` is a runtime type error in this language, not a missing
  value, so the tree's fields have to have a value. The convention is the one `topic`, `parentId` and
  `icon` already follow: absent reads empty, and a caller asking `partial` gets the truth.
- **What the case pins:** a bare `{ id }` is partial with an empty name; a full payload is whole. It
  never pins `undefined`.
- **If you change it:** change the convention for every structure in one unit, and update this entry.

## An embed's timestamp stays a number

- **The reference:** `EmbedBuilder#setTimestamp(timestamp)` stores
  `new Date(timestamp).toISOString()` — a string on the wire.
- **This tree:** `setTimestamp` (and the `when()` it delegates to) stores the number it was given,
  because every timestamp in this tree is a number and the JSON a caller sends is the tree's own shape.
- **Why:** two spellings of one field that store different types is the worse defect; a bot that sets a
  timestamp and reads it back gets what it set.
- **What the case pins:** the number (`tests/cases/030-builders.tdm`, `embed-reference-names`), and that
  the reference's names and this tree's short names produce a byte-identical embed.

## Ready answers to two names

- **The reference:** discord.js 14.28 renamed this event — `Events.ClientReady` is `"clientReady"`,
  and there is no `"ready"` in the enum at all.
- **This tree:** both names are emitted at the same moment. `Events.Ready` (`"ready"`) is what every
  bot written against this tree listens on, and `Events.ClientReady` (`"clientReady"`) is what a bot
  ported from the reference listens on. Dropping the old one would silence the first group; keeping
  only the old one leaves the second group silent, which is the worse failure.
- **Why two emissions rather than one:** this is a rename in the reference, not a new event, and the
  tree cannot rename without breaking the bots it was written for. A caller registering both handlers
  subscribes twice; that is the cost of the compatibility, and it is stated here rather than hidden.
- **What the case pins:** a single readiness raises both names once each (`tests/cases/060-shards.tdm`,
  the shard-readiness area), and `tests/cases/145-events.tdm` counts `ClientReady` among the names the
  client raises itself, so it can never be a name with no source.

## The guild's sounds changed type under their own name (a shape change, not a value divergence)

The one entry here that is not a value divergence: after it the tree answers exactly what the
reference answers. It is recorded because the change moved a field an earlier unit had shipped, so a
caller who wrote code against that field finds the reason here instead of in a closed pull request.

- **What changed:** `Guild#soundboardSounds` answered a bare `Collection` — the cache the gateway keeps
  in step, and nothing that could change it. It now answers a `GuildSoundboardSoundManager`, the
  reference's own class, whose `.cache` is that same `Collection` and which adds `guild`, `create`,
  `fetch`, `edit` and `delete`.
- **Why the type moved rather than a manager sitting beside the collection:** there is one cache of a
  guild's sounds, and it is the gateway's. A second object claiming to be that cache is the worse lie,
  so `.cache.size` and the event cases in `tests/cases/145-events.tdm` moved to the manager's name
  rather than a parallel field being added.
- **What the cases pin:** `tests/cases/113-guild-settings.tdm`, area `sound-manager` — that the field
  is a manager, that `cache` is **the same collection on every read**, that two reads of one sound
  answer one object, and that an edit through the manager patches the object the first read returned.
  The method, route and body of every route are asserted too, so the identity cases cannot pass on a
  manager that never sends anything.
- **If you change it:** the field goes back to a `Collection` only with a second cache built by the
  gateway events in one unit, and this entry is rewritten in the same pull request. Do not add a
  deprecated alias for the old field: a `Collection`-shaped alias is the same two-caches lie spelled
  differently.

## Mention collections are resolved from the payload, not scanned out of the text

- **The reference:** `MessageMentions` declares four content patterns (`UsersPattern`, `RolesPattern`,
  `ChannelsPattern`, `EveryonePattern`) and a `parsedUsers` member, and answers `channels` by scanning
  the message's content with the channel pattern.
- **This tree:** the four collections are built from the payload's own lists — `mentions` (whole user
  objects), `mention_roles` (ids) and `mention_channels` (a small channel payload each) — and the content
  is never re-scanned for ids. `parsedUsers` is therefore absent rather than empty, because a collection
  that always answers nothing is a name that lies about what the tree does.
- **Why:** Discord populates `mention_channels` for every guild message that mentions a channel, so the
  payload's list is the same set the content scan would find, and it carries each channel's own type and
  name — the scan has to resolve those from a cache that may not hold a channel from another guild. The
  four pattern constants are not needed for a resolver that reads the payload, and this tree's one other
  content reader (`Message#cleanContent`) already owns parsing for display.
- **Where the difference shows:** a message whose content names `<#id>` but whose payload carries no
  `mention_channels` entry answers that channel in the reference and not here, and the reference would
  also answer `parsedUsers` for a `<@id>` in the text that `mentions` does not list. Neither shape is
  reachable from a gateway payload: Discord sends the lists for the mentions it renders.
- **What the cases pin:** `tests/cases/111-messages.tdm`, area `message-mentions` — a role or channel id
  the caches do not hold is **dropped** from its collection rather than kept as a hole or stubbed, a
  mentioned member is the object the guild cache holds, a DM answers `null` for `members`, and a
  reference without its message answers `null` for `repliedUser`.
- **If you change it:** add the content scan and `parsedUsers` in one unit, keep the payload's list as
  the first source so the cross-guild channel payload is not lost, and rewrite this entry.

## A stage instance's `discoverableDisabled` reads `send_start_notification`

- **The reference:** `StageInstance#discoverableDisabled` is read from the payload's
  `discoverable_disabled` field, which Discord deprecated and no longer sends.
- **This tree:** the field is read from `send_start_notification` — the create option that
  says whether `@everyone` is notified when the stage starts — so a caller can see the
  choice it made on the instance it got back.
- **Why:** the deprecated field is absent from every payload Discord sends today, so the
  reference's value is always `undefined`; the notification flag is the only boolean the
  payload carries for that question.
- **What the case pins:** `tests/cases/112-channels.tdm`, area `structures` — a payload with
  `send_start_notification: true` answers `discoverableDisabled: true`, and
  `tests/cases/300-stage-instances.tdm` pins the same mapping through the manager.
- **If you change it:** read `discoverable_disabled` again only together with a case that
  shows a payload carrying it, and rewrite this entry.

## An auto-moderation rule keeps the API's own shapes for its nested fields

- **The reference:** `AutoModerationRule#triggerMetadata` is camelCased
  (`keywordFilter`, `regexPatterns`, `presets`, `allowList`, `mentionTotalLimit`,
  `mentionRaidProtectionEnabled`), `actions[].metadata` is camelCased
  (`durationSeconds`, `channelId`, `customMessage`), and `exemptRoles`/`exemptChannels` are
  Collections keyed by id with the cached Role/Channel (or `undefined`) behind each key.
- **This tree:** `triggerMetadata` and `actions` keep the payload's own snake_case shape,
  and `exemptRoles`/`exemptChannels` are id arrays. The manager's `create` and `edit` accept
  the reference's camelCase options and rename them on the way out, and
  `AutoModerationActionExecution#action` answers the camelCase metadata the reference does.
- **Why:** the rule's fields were already pinned in that shape by
  `tests/cases/111-messages.tdm` and `tests/cases/116-edits.tdm` before the manager landed;
  changing them would break every caller reading `rule.triggerMetadata.keyword_filter` for a
  shape the tree has answered since the rule existed.
- **What the cases pin:** `tests/cases/111-messages.tdm` pins `triggerMetadata.keyword_filter`;
  `tests/cases/295-auto-moderation.tdm` pins the camelCase options going out and the
  execution's camelCase metadata coming back.
- **If you change it:** camelCase the rule's fields and turn the two exempt lists into
  Collections in one unit, update both cases and this entry together.

## A forum's threads changed type under their own name (a shape change, not a value divergence)

The second entry here that is not a value divergence: after it the tree answers exactly what the
reference answers. It is recorded because the change moved a field an earlier unit had shipped, so a
caller who wrote code against that field finds the reason here instead of in a closed pull request.

- **What changed:** `ForumChannel#threads` answered a bare `Collection` that nothing ever filled. It
  now answers a `GuildForumThreadManager`, the reference's own class, whose `.cache` is the
  collection of the forum's threads and which adds `channel`, `fetch`, `fetchActive`, `fetchArchived`
  and `create`. `TextChannel#threads` is the same manager's text subclass, `GuildTextThreadManager`.
- **Why the type moved rather than a manager sitting beside the collection:** there is one cache of a
  channel's threads, and it is the client's channel cache filtered by parent. A second object claiming
  to be that cache is the worse lie, so `forum.threads.size` still answers the count (the manager has
  a `size` getter over its cache) and the gateway's `THREAD_CREATE`/`THREAD_DELETE` keep that cache in
  step rather than a parallel field being added.
- **What the cases pin:** `tests/cases/305-threads.tdm`, area `wiring` — that a text channel's
  `threads` is a `GuildTextThreadManager`, a forum's is a `GuildForumThreadManager`, both are
  `ThreadManager`s, the manager names its channel and answers the same object on every read, and its
  `cache` is a `Collection`. `tests/cases/112-channels.tdm` still pins `forum.threads.size === 0` on a
  fresh forum, which the `size` getter answers.
- **If you change it:** the field goes back to a `Collection` only with a second cache built by the
  gateway events in one unit, and this entry is rewritten in the same pull request. Do not add a
  deprecated alias for the old field: a `Collection`-shaped alias is the same two-caches lie spelled
  differently.

## An archived-threads `before` is read as ISO-8601

- **The reference:** `ThreadManager#fetchArchived` accepts any `DateResolvable` for `before` and
  turns it into a query value with `new Date(before).toISOString()`, so every spelling the host's
  `Date` parser understands is accepted.
- **This tree:** a string `before` is read as an ISO-8601 instant (`YYYY-MM-DD` alone is midnight
  UTC), a number is epoch milliseconds, and a `Date` is used as it is; anything else is refused with
  an error before a request is sent. A thread or a snowflake is paged by its archive timestamp (its
  id on the joined-private list), as the reference does.
- **Why:** this tree parses timestamps by hand (`parseTimestamp`) because Tandem's `Date` host object
  only provides `Date.now()`, and a string it cannot read would otherwise go out as the epoch rather
  than as the instant the caller meant. Refusing is the honest answer for a spelling the tree cannot
  read.
- **What the case pins:** `tests/cases/305-threads.tdm`, area `fetch-archived` — an ISO string and
  epoch milliseconds both go out as the same ISO instant, a thread pages by its archive timestamp, a
  snowflake on the joined-private list goes out as the id, and `"yesterday"` throws without sending.
- **If you change it:** add the host date parser to `parseTimestamp` (or a shared helper) in one unit
  and rewrite this entry; do not accept a spelling in one manager and refuse it in another.

## `SKU#flags` stays a number

- **The reference:** `SKU#flags` is a `SKUFlagsBitField` built from the payload's `flags` word.
- **This tree:** `SKU#flags` is the number the payload carried, like every other flags field in the
  tree (`Guild#flags`, `User#flags`, `ApplicationCommand#flags`), and `SKUFlagsBitField` is the
  exported helper that reads it: `new SKUFlagsBitField(sku.flags).has(SKUFlags.Available)`.
- **Why:** a single field answering a bitfield while every neighbour answers a number is the one
  exception a caller has to remember. The helper is the same class the reference exports, so a
  ported caller wraps the number in one call.
- **What the case pins:** `tests/cases/310-entitlements-manager.tdm`, area `sku-flags` — `SKU#flags`
  is the number, and `SKUFlagsBitField` resolves a number, a name, a list and a bitfield and reads
  bits.
- **If you change it:** wrap the field in the bitfield for every flags field in one unit, update
  this entry and the case together.

## Absent fields on an entitlement, an application and a subscription read as empty

- **The reference:** an entitlement's `guildId` and `userId` are `null` when the payload carries
  none, and `startsAt`/`endsAt` are `Date | null`; an application's `guildId`, `icon` and `cover`
  are `null` when absent; a subscription's `userId` is `undefined` without one, its `skuIds` and
  `entitlementIds` are `undefined` when the payload omits them, and its period timestamps are
  `NaN` from `Date.parse(undefined)`.
- **This tree:** the same convention as the user entry above — `guildId` and `userId` read as `""`,
  `startsTimestamp`/`endsTimestamp` as `0`, and the `startsAt`/`endsAt` getters answer a `Date` or
  `null`; `ClientApplication#guildId`, `icon` and `cover` read as `""` and `iconURL()`/`coverURL()`
  answer `null` when there is no hash; `Subscription#userId` reads as `""`, `skuIds` and
  `entitlementIds` as `[]`, the period timestamps as `0` (their `At` getters still answer a
  `Date`), and `renewalSkuIds`, `canceledTimestamp`/`canceledAt` and `country` as `null`.
- **Why:** a typed field holding `undefined` is a runtime type error in this language, so every
  field has a value and the getters answer the reference's `null` where the reference has one.
- **What the case pins:** `tests/cases/310-entitlements-manager.tdm`, areas
  `entitlement-predicates` and `application-fields` — the getters answer `null` for an absent
  start, end, guild, icon or cover, and the predicates (`isTest`, `isUserSubscription`,
  `isGuildSubscription`) read the same empty forms; `tests/cases/320-subscriptions.tdm`, area
  `subscription-fields` — a bare `{ id }` subscription reads the empty forms and `null` for the
  nullable fields.
- **If you change it:** change the convention for every structure in one unit, and update this
  entry.

## `entitlementUpdate` emits one argument

- **The reference:** `entitlementUpdate` emits `(oldEntitlement, newEntitlement)`.
- **This tree:** every update event emits one argument, the structure that was patched
  (`guildUpdate`, `channelUpdate`, `stageInstanceUpdate`, `autoModerationRuleUpdate` and now
  `entitlementUpdate`), and the cached object is patched in place before the handler runs, so a
  handler holding the old object already sees the new state.
- **Why:** the tree-wide convention is one argument for every update event; a second argument on
  one event would be the exception, and the old object is the same object the handler already
  holds.
- **What the case pins:** `tests/cases/310-entitlements-manager.tdm`, area `gateway-events` — the
  handler receives the cached `Entitlement`, patched with the update, and the same object stays in
  `client.application.entitlements.cache`.
- **If you change it:** change every update event in one unit and rewrite this entry; do not add a
  second argument to one event alone.

## An emoji's identifier is `name:id`

- **The reference:** `Emoji#identifier` prefixes an animated emoji with `a:`, so an animated custom emoji
  identifies as `a:name:id` and a still one as `name:id`.
- **This tree:** `Emoji#identifier` — and `GuildEmoji#identifier` and `ApplicationEmoji#identifier`
  with it — is `name:id` for both, the form Discord's reaction routes take; `toString()` carries the
  `a:` prefix for an animated emoji (`<a:name:id>`).
- **Why:** the identifier is what a route or a reaction is addressed by, and the tree has always sent
  `name:id` there; `tests/cases/111-messages.tdm` pins that form for a custom emoji.
- **What the cases pin:** `tests/cases/111-messages.tdm` pins `name:id` for a custom emoji and the
  name alone for a unicode one; `tests/cases/315-application-emojis.tdm` pins `name:id` for an
  application emoji and `<a:name:id>` for its display form.
- **If you change it:** change `Emoji#identifier` for every emoji in one unit, update the reaction
  route callers and both cases, and rewrite this entry.

## `ApplicationEmoji#imageURL` takes a size number

- **The reference:** `ApplicationEmoji#imageURL(options)` takes an options object (`{ extension, size }`)
  and answers a string.
- **This tree:** `ApplicationEmoji` extends `Emoji`, whose `imageURL(size: number = 128)` takes a size
  number and always carries `?size=` (see the size-query entry above); the emoji's id is always
  present, so the answer is a string.
- **Why:** one `imageURL` shape for every emoji in the tree; a second signature on one emoji would be
  the exception a caller has to remember.
- **What the case pins:** `tests/cases/315-application-emojis.tdm`, area `emoji-fields` — the url
  with the default size and with `256`, and the animated `.gif` form.
- **If you change it:** change `Emoji#imageURL` for every emoji in one unit, update the existing
  `117-payloads` assertions and this entry together.

## `ApplicationEmojiManager.delete` removes the emoji from the cache

- **The reference:** `ApplicationEmojiManager#delete` sends the DELETE and leaves the cache entry in
  place.
- **This tree:** `delete(emoji)` sends the DELETE and removes the emoji from `emojis.cache`, and
  `ApplicationEmoji#delete()` answers the same object.
- **Why:** application emojis have no gateway event that would ever remove a deleted one from the
  cache, so an entry left behind would be handed out forever; the tree's `GuildEmojiManager#delete`
  already removes its entry for the same reason.
- **What the case pins:** `tests/cases/315-application-emojis.tdm`, areas `manager-edit-delete` and
  `emoji-methods` — the DELETE goes out and the cache no longer holds the emoji.
- **If you change it:** leave the cache alone only with a gateway event or a sweep that removes the
  entry, and rewrite this entry in the same pull request.

## The guild widget is the public widget, not the settings (a shape change, not a value divergence)

The third entry here that is not a value divergence: after it the tree answers exactly what the
reference answers. It is recorded because the change moved fields an earlier unit had shipped, so a
caller who wrote code against them finds the reason here instead of in a closed pull request.

- **What changed:** `Widget` used to carry `enabled` and `channelId` from the settings route, and
  `guild.fetchWidget()` read `/guilds/{id}/widget` (the settings). It now carries the public
  widget's fields — `id`, `name`, `instantInvite`, `presenceCount`, `channels` keyed by id and
  `members` as `WidgetMember`s keyed by their widget id — with `fetch()` and `imageURL(style)`, and
  `guild.fetchWidget()` reads `/guilds/{id}/widget.json` through `client.fetchGuildWidget`, as the
  reference does. The on/off switch and its channel are `guild.fetchWidgetSettings()`, which still
  reads `/widget-settings` and answers `{ enabled, channel }`.
- **Why:** the reference's `Widget` is the public embed and its `Guild#fetchWidget()` is the public
  route; the tree's `Widget` was the settings payload under the public structure's name, so a bot
  ported from the reference read `widget.members` and got nothing. The settings read already had its
  own method (`fetchWidgetSettings`), so the two no longer share one structure.
- **What the cases pin:** `tests/cases/325-widget.tdm` — the public fields, `WidgetMember`, `fetch()`
  on the public route, `imageURL(style)` matching `guild.widgetImageURL(style)`, `guild.fetchWidget()`
  on the public route, `guild.fetchWidgetSettings()` on the settings route, and
  `client.fetchGuildWidget`. `tests/cases/111-messages.tdm` and `tests/cases/117-payloads.tdm` were
  updated to answer the public widget payload on that route.
- **If you change it:** put the settings back on `Widget` only with a second structure for the
  public widget, and rewrite this entry in the same pull request; do not add `enabled`/`channelId`
  back to `Widget` as aliases.

## The guild template is `GuildTemplate`, and its collection is keyed by code (a shape change, not a value divergence)

The fourth entry here that is not a value divergence: after it the tree answers exactly what the
reference answers. It is recorded because the change moved names and a return shape an earlier unit
had shipped, so a caller who wrote code against them finds the reason here instead of in a closed
pull request.

- **What changed:** the tree's `Template` is now the reference's `GuildTemplate` — the class name,
  the `(client, data)` constructor, `createdTimestamp`/`createdAt` as a Date (the tree's `createdAt`
  was the epoch number), `updatedTimestamp`/`updatedAt`, `guildId`, `serializedGuild` (was
  `serializedSourceGuild`), `unSynced`, `creator`, `guild`, `toString()` and the four calls `edit`,
  `sync`, `delete` and `createGuild`. `guild.fetchTemplates()` now answers a `Collection` keyed by
  code instead of a plain list, `guild.createTemplate()` answers a `GuildTemplate`, and
  `client.fetchGuildTemplate(code | link)` is the reference's name for the read (the older
  `client.fetchTemplate(code)` is kept as an alias). `GuildTemplate` is exported on the package, the
  `Discord` namespace and the `Discord` statics.
- **Why:** the reference's class is `GuildTemplate` and its `fetchTemplates()` answers a Collection
  keyed by code; the tree's `Template` had no client, so none of the four calls could exist, and
  `createdAt` was the number the reference calls `createdTimestamp`. `GuildTemplatesPattern` is a
  RegExp in the reference and Tandem has no RegExp, so `resolveTemplateCode` reads the same
  `discord.new` and `discord.com/template` links by hand and `fetchGuildTemplate` accepts a code or
  a link.
- **What the cases pin:** `tests/cases/330-guild-templates.tdm` — the fields, the partial payload
  and `_patch`, `edit`/`sync`/`delete`/`createGuild` on their routes, `guild.fetchTemplates()` as a
  Collection keyed by code, `guild.createTemplate()`, `client.fetchGuildTemplate` with a code and
  with both link shapes, `resolveTemplateCode`, and the exports. `tests/cases/111-messages.tdm` and
  `tests/cases/113-guild-settings.tdm` were updated to the `GuildTemplate` name and the Collection
  shape.
- **If you change it:** put `Template` back only with a second class for the reference's
  `GuildTemplate`, and rewrite this entry in the same pull request; do not add
  `serializedSourceGuild` or a numeric `createdAt` back as aliases.

## The invite's guild, channel and target application are this tree's structures (a shape change, not a value divergence)

The fifth entry here that is not a value divergence: after it the tree answers what the
reference answers, with the shapes below recorded because an earlier unit shipped the raw
payloads.

- **What changed:** `Invite` used to carry the raw `guild` and `channel` payloads and only the
  code/guild/channel/inviter/uses/maxUses/maxAge/temporary fields and the two timestamps. It now
  carries the reference's fields: `type`, `guild` as the cached `Guild` or an `InviteGuild`,
  `channel` as a channel structure (the raw object is kept only when the payload has no `type`),
  `channelId`, `inviterId`, `targetType`, `targetUser`, `targetApplication`, `roles` as a
  `Collection` of `Role`s or `InviteRole`s, `presenceCount`, `memberCount`, `flags` as an
  `InviteFlagsBitField`, `stageInstance` as an `InviteStageInstance`, `guildScheduledEvent` as a
  `GuildScheduledEvent`, `deletable`, `toJSON()`, and `delete()` answers the invite rather than
  the raw answer. `client.fetchInvite`, `guild.invites.fetch` and `guild.invites.delete` accept a
  link as well as a code.
- **Why:** the reference's `Invite` is the structure a bot reads `targetUser`, `presenceCount`,
  `channelId` and `deletable` off; the tree's was the raw payload with a handful of fields.
  `InviteGuild` is a `Guild` here because the tree has no `AnonymousGuild`; `InviteRole` is a
  `Role` with an empty guild id because the tree has no `BaseRole`; `targetApplication` stays the
  raw payload because the tree has no `IntegrationApplication`/`Application`; `deletable` answers
  false rather than throwing `GuildUncachedMe` when the bot's member is not cached, the way
  `Role.editable` does; `flags` is not frozen because the tree's `BitField` has no `freeze()`;
  and `InvitesPattern` is a RegExp in the reference while Tandem has no RegExp, so
  `resolveInviteCode` reads the same links by hand.
- **What the cases pin:** `tests/cases/335-invites.tdm` — the fields, the partial payload, the
  guild/channel resolution, the roles, the flags bitfield, the stage instance and scheduled
  event, `deletable` in each permission case, `delete`, `toJSON`, the job status,
  `resolveInviteCode`, the link resolution in `fetchInvite` and the invite manager, and the
  exports.
- **If you change it:** put the raw payloads back only with a second structure for the
  reference's `Invite`, and rewrite this entry in the same pull request.

## A role's colours are always an object, and its position is the API's number

- **The reference:** `Role#colors` is set only when the payload carries `colors`, so an older payload leaves it undefined; `Role#position` is a rank computed by counting the guild's roles, and `rawPosition` is the API's number.
- **This tree:** `Role#colors` is always `{ primaryColor, secondaryColor, tertiaryColor }`, with the two gradient stops `null` when the payload carried no `colors` (the primary falls back to `color`), so `role.colors.primaryColor` never has to be guarded; `Role#position` and `Role#rawPosition` both read the API's number the payload carried, which is what `position`, `comparePositionTo` and the setters already answered before this unit; `Role#permissionsIn(channel)` answers a `PermissionsBitField` of `0` for an unknown channel and every permission for an Administrator role unless `checkAdmin` is `false`, where the reference throws `GuildChannelResolve` for the channel; `Role#guild` answers `null` when the guild is not cached.
- **Why:** the tree's `_patch` and constructor-writes convention answers empty forms rather than leaving a field undefined, every getter in it answers null for an absent structure, and changing `position` would move every role comparison a bot already makes against the API's ordering.
- **What the case pins:** `tests/cases/340-roles.tdm`, areas `role-colors`, `role-guild-and-position` and `role-permissions-in` — the object with null stops, `position === rawPosition === 3` then `7` after a patch, the bitfield of `0` for an unknown channel, and Administrator answering everything with `checkAdmin: true` and honouring the overwrites with `false`.
- **If you change it:** change `roleColors` and `permissionsIn` together with this entry and the case, and do not read `role.colors` as possibly undefined.

## The flag tables keep this tree's earlier spellings beside the reference's

- **The reference:** `GuildMemberFlags.DmSettingsUpsellAcknowledged` is bit 512 and `MessageFlags.FailedToMentionSomeRolesInThread` is bit 256.
- **This tree:** `GuildMemberFlags` carries the reference's `DmSettingsUpsellAcknowledged` beside its own earlier `DMSettingsUpsellAcknowledged`, and `MessageFlags` carries `FailedToMentionSomeRolesInThread` beside `FailedToMentionRoles`, each pair on the same bit, so a `GuildMemberFlagsBitField` or `MessageFlagsBitField` built by the reference's name and one built by the older name read the same mask. `GatewayIntentBits` does the same for `GuildBans`/`GuildModeration` (4) and `GuildEmojisAndStickers`/`GuildExpressions` (8).
- **Why:** both spellings were already public here (`User` and `GuildMember` flags are read by name through `resolve`), and dropping one would break a bot that wrote it; a second key on the same bit costs nothing and keeps the reference's names working.
- **What the case pins:** `tests/cases/345-bitfields.tdm`, areas `intents`, `message-flags` and `guild-member-flags` — the two names on each of the three pairs resolve to the same bit.
- **If you change it:** remove the older spelling only when nothing in `src/`, `tests/` or the README names it, and say so in the same pull request.

## `thread.joined` reads the member cache this tree fills by asking

- **The reference:** `ThreadChannel#joined` is `members.cache.has(client.user.id)`, and that cache is filled by the gateway's `THREAD_MEMBERS_UPDATE` frames; a bot that has connected sees its own membership without asking.
- **This tree:** the same cache and the same field, but nothing reads thread member frames, so `joined` answers true only after `thread.members.fetch()`, `fetchMe()`, `thread.join()` or `fetchMember()` has put the bot's own member in the cache, and false until then; `thread.leave()` and `thread.members.remove(id)` clear it. `thread.members` is one manager per channel so the cache survives between calls.
- **Why:** a `joined` that guessed from the guild member's state would be wrong in a private thread the bot was never added to; an honest empty cache answers "not known to be joined" rather than inventing a membership.
- **What the case pins:** `tests/cases/355-thread-state.tdm`, area `thread-joined` — a fresh thread reads false, `fetchMe()` makes it true, `leave()` false again and `join()` true.
- **If you change it:** fill the cache from `THREAD_MEMBERS_UPDATE` first, and keep the four calls that fill it today.

## An attachment's spoiler is still its filename, not its flag

- **The reference:** `Attachment#spoiler` is `flags.has(AttachmentFlags.IsSpoiler)`.
- **This tree:** `spoiler` stays the filename test it has always been (`SPOILER_` at the front of the name), while `flags` is now an `AttachmentFlagsBitField` that reads the payload's flags word (`IsClip`, `IsThumbnail`, `IsRemix`, `IsSpoiler`, `IsAnimated`). Discord marks an upload a spoiler in the filename, so the two agree on anything this tree sends; a payload that carries only the flag reads `spoiler` false and `flags.has(AttachmentFlags.IsSpoiler)` true.
- **Why:** the filename test predates the flags word here and the suite pins it; changing it would move a field bots already read.
- **What the case pins:** `tests/cases/360-attachments.tdm`, area `attachment-flags` — `SPOILER_x.png` reads `spoiler` true with no flag set, and a payload with `flags: 8` reads the flag by name.
- **If you change it:** change `spoiler` to the flag test together with this entry and the cases in `tests/cases/111-messages.tdm` that pin the filename rule.
