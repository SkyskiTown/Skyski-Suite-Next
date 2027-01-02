# TGBridge 0.9.14 — original Paper + experimental Skyski Spigot 26.4 port

This is a platform compatibility port of [vanutp/tgbridge](https://github.com/vanutp/tgbridge), not a new Telegram/Minecraft bridge. It keeps the official [TGBridge 0.9.14 Paper release](https://modrinth.com/mod/tgbridge/version/EcreOP6R) common core and bundled transport classes byte-for-byte unchanged, replaces its Paper adapter with a Spigot 26.4 Java adapter, removes the Paper module classes/metadata, and supplies the pinned Adventure 5.1.1 libraries. The original MIT license and licenses for the newly bundled libraries are included. This is an independent experimental adaptation, not an official upstream build. The upstream project and Paper artifact are not modified; all Skyski changes live in this integration. This project deliberately does not depend on an upstream pull request or merge. No separate forwarding process is introduced.

**One maintained integration, two platform-specific distributions.** Paper uses the untouched official release; Spigot uses the same original shared core plus the additive adapter. They are not a single universal JAR or two plugins intended for installation together.

## Build against your own server

Requirements: Python 3.11+, full Java 25 JDK, a legitimately obtained **Spigot 26.4 bundler jar** with its API included, and access to the exact public Modrinth/Maven dependencies in `dependencies.json`. No Spigot/Minecraft binaries, private credentials, or generated jars are checked into Suite Next.

From this directory:

```sh
python build.py --spigot /private/spigot-26.4.jar --jdk /path/to/jdk-25 \
  --cache /private/tgbridge-build-cache --output /private/tgbridge-dist
```

The default `--platform both` build writes separate install directories:

```text
tgbridge-dist/
  paper/
    tgbridge-0.9.14-paper.jar
    KotlinMC-2.2.20.jar
  spigot/
    tgbridge-0.9.14-skyski-spigot.2.jar
    KotlinMC-2.2.20.jar
  preservation.json
```

For only Paper, run `python build.py --platform paper --cache /private/tgbridge-build-cache --output /private/tgbridge-dist` (no Spigot binary or JDK required). For only Spigot, add `--platform spigot` to the first command.

The builder verifies every pinned SHA-256 and copies the official Paper JAR byte-for-byte. For Spigot, it verifies the embedded Spigot component hashes, compiles against the actual bundled Spigot API/server, and checks that every upstream non-platform entry (including classes, transport, resources, translations, license and Kotlin metadata) is unchanged, except the two platform packaging entries `plugin.yml` and `META-INF/MANIFEST.MF`. It refuses conflicting duplicate upstream entries and any remaining Paper-only code in the Spigot package. The original Paper JAR preserves the original Paper module and all of its optional integrations. The separate Spigot JAR removes only Paper-specific entries, replaces the platform descriptors and adds adapter/dependency entries. The generated `preservation.json` records exactly what was retained and removed, as well as the checksums for the outputs selected by this invocation. A repackaging warning for the identical repeated upstream license entry is possible in Python; the pinned official jar is verified before extraction.

Verified with TGBridge 0.9.14: **1,146** unique upstream non-platform entries retained byte-for-byte, including **309** common classes; **34** Paper-platform entries omitted only from the Spigot copy (including module metadata); **2** packaging descriptors replaced. The historical .1 Spigot JAR (prior runtime acceptance) was byte-for-byte identical, SHA-256 `be9a002b022a096013353cdef38e2c74d2e15d42a347b1e11756380280e18504`. The Paper JAR remains byte-for-byte identical to upstream, SHA-256 `1617d30e24c9fd3449f1898478500e2166a725cb8a478eb133c6cb10106e4dab`. The .2 candidate has now been independently built twice (same SHA-256 `61cac6eda189418124e914a2a02b2ae8b9c3970aa0844e183591632c690acda4`), preserving those same upstream non-platform bytes and the official Paper artifact. See the [.2 acceptance record](../../../../docs/TGBRIDGE-CLIENT-VERSION-ACCEPTANCE-2027-01-02.md) for actual Spigot runtime results and limits; there is no new Paper runtime claim.

## Install

1. Back up your server and existing plugin configuration. Stop your server.
2. On Spigot, install Java 25 and the validated Spigot 26.4 build. Keep production `online-mode=true` and your normal Minecraft authentication enabled. On Paper, use the upstream release's supported Paper/Java requirements.
3. Copy only the contents of the matching `spigot/` **or** `paper/` directory into `plugins/`; remove any other TGBridge JAR, and avoid multiple copies of the Kotlin provider. Do not install both TGBridge packages in the same server.
4. Use the existing TGBridge `plugins/tgbridge/config.yml` schema from upstream. Create a dedicated TGBridge bot and ordinary Telegram test group first. Keep the bot token out of repository/config screenshots/logs. The upstream TGBridge core calls deleteWebhook when it initializes, so do not share this token with another bot process or webhook integration.
5. On Spigot, start the server and verify logs identify `tgbridge starting on spigot`. On Paper, use the original upstream startup checks. The existing `/tgbridge reload`, `/tgbridge toggle`, and operator-only `/tgbridge send` commands are retained.

Suite Next uses a **different** Telegram bot. To explicitly allow the TGBridge bot to relay messages from preflight-approved groups:

```sh
python -m skyski_msn run --bot-id YOUR_MSN_BOT_ID \
  --bridge-bot-id YOUR_TGBRIDGE_BOT_ID --acknowledge-legacy-plaintext
```

Repeat `--bridge-bot-id` for additional individually verified bots. The default remains an empty allowlist, unknown bots and the MSN bot itself are rejected, and this is never a proof of a player's Minecraft UUID. Verify Telegram's actual bot-to-bot capability and group permissions with isolated test bots before real external interoperability.

## Optional original Minecraft client version in Telegram/MSN

The .2 experimental Spigot adapter provides three TGBridge MiniMessage tags, backed by the optional PlaceholderAPI expansion from [HyperZoneLogin-ViaProxy-Velocity-Spigot C6P](https://github.com/SkyskiTown/HyperZoneLogin-ViaProxy-Velocity-Spigot/blob/main/docs/CLIENT-VERSION-PLACEHOLDERAPI.md). The official Paper package is unchanged.

| TGBridge template tag | PlaceholderAPI variable |
|---|---|
| `<hzlvps_client_version>` | `%hzlvps_client_version%` |
| `<hzlvps_client_protocol>` | `%hzlvps_client_protocol%` |
| `<hzlvps_server_version>` | `%hzlvps_server_version%` |

For the existing `chats[].telegramFormat` config, opt in by setting a format such as:

```yaml
telegramFormat: "<b>[<username>]</b> [<hzlvps_client_version>] <text>"
```

Using the native TGBridge tags is intentional: ordinary user chat and the rest of the template are not run through arbitrary PAPI expansion. The old default format stays unchanged. The adapter calls the three fixed PAPI variables only on an actual live Bukkit player event; asynchronous TGBridge routing uses a frozen string snapshot, not a player UUID lookup. Version display is not an identity credential. Without PlaceholderAPI, the dedicated C6P expansion, or verified ViaProxy metadata, all three return `unknown`; outgoing chat otherwise works unchanged. Quit events may already have lost the version because the admission plugin clears it on disconnect. This port does not invent a patch version or show the backend as the original client version.

The actual dependencies are official PAPI 2.12.3 and the matching experimental C6P expansion plus its ViaProxy, Velocity and Spigot admission components; they are not included in the TGBridge distribution. Read the C6P scope restrictions before testing; no general deployment approval. See [predeclared .2 test checkpoint](../../../../docs/TGBRIDGE-CLIENT-VERSION-CHECKPOINT-2027-01-02.md) and [completed .2 acceptance](../../../../docs/TGBRIDGE-CLIENT-VERSION-ACCEPTANCE-2027-01-02.md).

## Acceptance

Use only a fresh, loopback-bound temporary server and explicit EULA consent for the given test. The harness builds no Minecraft binaries, uses a local synthetic Telegram Bot API (no real token or webhook), and cleans the temporary server when it exits.

```sh
python test_local.py --spigot /private/spigot-26.4.jar --java /path/to/jdk-25/bin/java \
  --dist /private/tgbridge-dist --evidence /private/acceptance --eula-accepted
```

The harness selects the Spigot package under `--dist/spigot` (and still accepts the historical flat Spigot output directory). Optional `--player-fixture` runs a headless, loopback-only protocol 778 client against an offline-mode, explicitly whitelisted temporary player. This fixture solely tests real packet/event/message transport; it cannot establish identity or online-mode security, and no such settings are intended for a production server. The tested packet IDs and codecs are documented in the fixture. No 26.1 protocol is substituted. This mode also exercises Suite Next's actual Router and GroupAdapter across the synthetic Telegram boundary, with simulated CrossTalk delivery; see the [acceptance record](../../../../docs/TGBRIDGE-SPIGOT-PORT-2027-01-02.md).

## Boundaries

- The port maps Spigot's ordinary chat events, player join/leave, death and advancement events; bridges Adventure output through Spigot's native Bungee component API and schedules Minecraft API message delivery on the server thread. The unmodified core remains responsible for configuration, formatting, routing and Telegram transport.
- The original Paper-specific third-party optional modules (CarbonChat, FlectonePulse, Paper chat plugins, Discord and voice integrations) are not registered. Their behavior and plugin-specific interactions, rich event formatting, performance and restart/reload edge cases need separate acceptance. A basic vanished metadata snapshot is retained; no claim of compatibility with arbitrary vanish or chat plugins.
- The adapter is compiled for the provided Spigot 26.4 version; older/newer releases and other server loaders have not been validated.
- Real Telegram/CrossTalk, production deployment, authenticated Minecraft UUID binding, and long-duration recovery remain distinct acceptance gates. Offline UUID or Telegram display-name text must never enable trusted identity binding. The port is not a production security sign-off.
