# TGBridge 0.9.14 — experimental Skyski Spigot 26.4 port

This is a platform compatibility port of [vanutp/tgbridge](https://github.com/vanutp/tgbridge), not a new Telegram/Minecraft bridge. It keeps the official [TGBridge 0.9.14 Paper release](https://modrinth.com/mod/tgbridge/version/EcreOP6R) common core and bundled transport classes byte-for-byte unchanged, replaces its Paper adapter with a Spigot 26.4 Java adapter, removes the Paper module classes/metadata, and supplies the pinned Adventure 5.1.1 libraries. The original MIT license and licenses for the newly bundled libraries are included. This is an independent experimental adaptation, not an official upstream build.

## Build against your own server

Requirements: Python 3.11+, full Java 25 JDK, a legitimately obtained **Spigot 26.4 bundler jar** with its API included, and access to the exact public Modrinth/Maven dependencies in `dependencies.json`. No Spigot/Minecraft binaries, private credentials, or generated jars are checked into Suite Next.

From this directory:

```sh
python build.py --spigot /private/spigot-26.4.jar --jdk /path/to/jdk-25 \
  --cache /private/tgbridge-build-cache --output /private/tgbridge-dist
```

The builder verifies every pinned SHA-256, verifies the embedded Spigot component hashes, compiles against the actual bundled Spigot API/server, and verifies that all upstream common class bytes are unchanged. It produces `tgbridge-0.9.14-skyski-spigot.1.jar` and its required KotlinMC 2.2.20 dependency. A repackaging warning for the identical repeated upstream license entry is possible in Python; the pinned official jar is verified before extraction.

## Install

1. Back up your server and existing plugin configuration. Stop your server.
2. Install Java 25 and Spigot 26.4. Leave production `online-mode=true` and your normal Minecraft authentication enabled.
3. Put the generated adapter JAR and KotlinMC JAR in `plugins/`; remove the old Paper-only TGBridge JAR and avoid multiple copies of the Kotlin provider. Do not install both TGBridge builds in the same server.
4. Use the existing TGBridge `plugins/tgbridge/config.yml` schema from upstream. Create a dedicated TGBridge bot and ordinary Telegram test group first. Keep the bot token out of repository/config screenshots/logs. The upstream TGBridge core calls deleteWebhook when it initializes, so do not share this token with another bot process or webhook integration.
5. Start the server and verify logs identify `tgbridge starting on spigot`. The existing `/tgbridge reload`, `/tgbridge toggle`, and operator-only `/tgbridge send` commands are retained.

Suite Next uses a **different** Telegram bot. To explicitly allow the TGBridge bot to relay messages from preflight-approved groups:

```sh
python -m skyski_msn run --bot-id YOUR_MSN_BOT_ID \
  --bridge-bot-id YOUR_TGBRIDGE_BOT_ID --acknowledge-legacy-plaintext
```

Repeat `--bridge-bot-id` for additional individually verified bots. The default remains an empty allowlist, unknown bots and the MSN bot itself are rejected, and this is never a proof of a player's Minecraft UUID. Verify Telegram's actual bot-to-bot capability and group permissions with isolated test bots before real external interoperability.

## Acceptance

Use only a fresh, loopback-bound temporary server and explicit EULA consent for the given test. The harness builds no Minecraft binaries, uses a local synthetic Telegram Bot API (no real token or webhook), and cleans the temporary server when it exits.

```sh
python test_local.py --spigot /private/spigot-26.4.jar --java /path/to/jdk-25/bin/java \
  --dist /private/tgbridge-dist --evidence /private/acceptance --eula-accepted
```

Optional `--player-fixture` runs a headless, loopback-only protocol 778 client against an offline-mode, explicitly whitelisted temporary player. This fixture solely tests real packet/event/message transport; it cannot establish identity or online-mode security, and no such settings are intended for a production server. The tested packet IDs and codecs are documented in the fixture. No 26.1 protocol is substituted. This mode also exercises Suite Next's actual Router and GroupAdapter across the synthetic Telegram boundary, with simulated CrossTalk delivery; see the [acceptance record](../../../../docs/TGBRIDGE-SPIGOT-PORT-2027-01-02.md).

## Boundaries

- The port maps Spigot's ordinary chat events, player join/leave, death and advancement events; bridges Adventure output through Spigot's native Bungee component API and schedules Minecraft API message delivery on the server thread. The unmodified core remains responsible for configuration, formatting, routing and Telegram transport.
- The original Paper-specific third-party optional modules (CarbonChat, FlectonePulse, Paper chat plugins, Discord and voice integrations) are not registered. Their behavior and plugin-specific interactions, rich event formatting, performance and restart/reload edge cases need separate acceptance. A basic vanished metadata snapshot is retained; no claim of compatibility with arbitrary vanish or chat plugins.
- The adapter is compiled for the provided Spigot 26.4 version; older/newer releases and other server loaders have not been validated.
- Real Telegram/CrossTalk, production deployment, authenticated Minecraft UUID binding, and long-duration recovery remain distinct acceptance gates. Offline UUID or Telegram display-name text must never enable trusted identity binding. The port is not a production security sign-off.
