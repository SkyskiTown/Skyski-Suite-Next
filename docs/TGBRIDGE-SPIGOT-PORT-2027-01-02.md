# TGBridge Spigot 26.4 port — isolated acceptance (2027-01-02)

**Result: platform port and real local Minecraft packet/chat round trip passed; real external Telegram / CrossTalk and trusted Minecraft identity are not accepted yet.**

This is the follow-up to the [original Paper-only failure](SPIGOT-TGBRIDGE-ACCEPTANCE-2027-01-02.md). The baseline was Suite Next `45d3ba1feb6b5e754b11ab0fabc59599bff730f9`; the source and harness in this commit implement the experimental adapter. No original user-server binary or private file URL is redistributed.

## Build

- User-provided Spigot 26.4: `dev-Spigot-5a3158f-c0953e4`, API `26.4-R0.1-SNAPSHOT`, protocol **778**, JDK 25.
- Official TGBridge 0.9.14 (Modrinth version EcreOP6R), KotlinMC 2.2.20 (UKOogiGF), Adventure 5.1.1 pinned with dependency hashes. TGBridge common class bytes are verified unchanged by the builder. Paper platform classes are replaced by the Spigot adapter, not by a replacement bridge.
- Built `tgbridge-0.9.14-skyski-spigot.1.jar`, SHA-256 `be9a002b022a096013353cdef38e2c74d2e15d42a347b1e11756380280e18504`.
- [Sources, reproducible build and local acceptance instructions](../apps/msn/integrations/tgbridge-spigot/README.md).

## Observed results

| Scope | Evidence |
|---|---|
| Real Spigot server with online-mode enabled, KotlinMC and port | Both plugins enabled, TGBridge's original bot initialized and polled a synthetic local Bot API; no Paper/MiniMessage initialization failure; stopped normally. |
| Server command to Telegram fixture | Actual `/tgbridge send plain global ...` made one sendMessage call with the correct group. |
| Telegram fixture to real Spigot server | Synthetic incoming update appeared as server console text. Foreign group ignored, no echo. |
| Real Minecraft 26.4 protocol player | Real local offline-only whitelisted client joined over TCP with protocol 778; actual Spigot Async Chat Thread logged its chat; TGBridge produced one Bot API send. |
| Suite Next routing | Real TGBridge's outgoing HTTP message was passed through a synthetic Telegram update to the actual Suite `TelegramBot`, `GroupAdapter` and Router. Received once as minecraft-relay, one outgoing MSN delivery task (simulated completion); no reflection. A synthetic MSN inbound message went through Suite's actual router and GroupAdapter, resulting in one Bot API send which was supplied to TGBridge's real polling endpoint. |
| In-game receipt | The protocol client received the resulting actual Spigot system-chat packet once, including the Chinese test message. No foreign-group text or duplicate delivery observed. |
| Suite MSN regressions | 85 tests passed, including 3 new CLI allowlist tests. |

Evidence excerpts from the successful player+Suite run (timestamps and temporary local coordinates removed):

```text
[tgbridge] Enabling tgbridge v0.9.14-skyski-spigot.1
[tgbridge] tgbridge starting on spigot
[tgbridge] Spigot 26.4 platform adapter registered (TGBridge 0.9.14 common core)
[tgbridge] Logged in as @fixture_bot
[tgbridge] pollTask started
[Async Chat Thread - #0/INFO]: [Not Secure] <SkyskiTest> MC_TO_TG_264_测试
PLAYER_JOINED
PLAYER_CHAT_SENT
PLAYER_RECEIVED_TG 1
CLIENT_DONE
PASS actual Suite Router/GroupAdapter both directions through fixture
PASS wrong group dropped; no reflection or duplicate sends
[tgbridge] Disabling tgbridge v0.9.14-skyski-spigot.1
[tgbridge] pollTask finished
```

The original external Node protocol library had no complete 26.4 data support, so the test uses a small explicitly version-matched local packet client (not 26.1 or a simulated Bukkit event). Its first attempt was correctly denied by the server whitelist; the temporary test fixture was then configured with only its test player on the whitelist. No production whitelist or authentication was weakened. Offline mode and no compression apply only to the isolated protocol fixture. Online-mode startup was tested separately. Mojang's discovery service could not be resolved in this environment.

## Remaining acceptance

- Actual external Telegram bot-to-bot capability, actual CrossTalk account delivery, external connectivity/retry and soak tests.
- Trusted **online-mode** Minecraft UUID identity integration and three-platform binding. The offline test player's UUID is not identity proof. Default-disabled binding remains unchanged.
- Paper-specific optional integrations are not part of this Spigot port; advanced event rendering, reload/restart corner cases and external plugins require separate tests.
- No general production release or security audit is claimed. This is a verified local compatibility milestone.

The Suite run CLI now explicitly permits selected TGBridge bot IDs with `--bridge-bot-id`; defaults deny all other bots, and the router still distinguishes relayed messages from verified platform identities.

## Follow-up: preserve upstream and support both platforms

The independent Skyski integration now emits separate `paper/` and `spigot/` installation directories; it does not modify upstream source or depend on an upstream PR. The official Paper JAR is copied and verified byte-for-byte (SHA-256 `1617d30e24c9fd3449f1898478500e2166a725cb8a478eb133c6cb10106e4dab`); the Spigot artifact is unchanged from the runtime-tested SHA-256 above. A generated `preservation.json` documents the exact removed platform entries and added-entry count:

- 1,146 unique upstream non-platform entries preserved exactly, including all 309 common classes, shared resources, transport and metadata.
- 34 Paper-specific entries removed exclusively in the Spigot artifact; two packaging descriptors (`plugin.yml` and `META-INF/MANIFEST.MF`) replaced there.
- Six new packaging preservation regression tests; all 91 MSN tests passed. The real dual-platform build succeeded against the supplied Spigot 26.4 jar, and both artifacts were compared byte-for-byte to their respective originals.

The Paper package has not been newly runtime-tested; its original compatibility and optional features are not changed by this integration. No new server runtime or real external accounts were used in this packaging-only follow-up. The prior Spigot runtime acceptance applies to the identical Spigot JAR, not to additional server versions or missing Paper-specific modules.
