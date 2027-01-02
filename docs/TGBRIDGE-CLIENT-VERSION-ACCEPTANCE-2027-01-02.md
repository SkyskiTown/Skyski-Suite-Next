# TGBridge Spigot .2 — client version acceptance (2027-01-02)

## Scope and reproducibility

Follow-up to [the predeclared checkpoint](TGBRIDGE-CLIENT-VERSION-CHECKPOINT-2027-01-02.md). Exact source commit `253bb39424fbf772e7eda2549e27e65dabbe269d`; pre-live pin commit `154a7d45e077d87bab0aa7c4d0e5b033d468cc15`. The matching compatibility repository remains at C6P `e1633373c8aa8c8b16235e2b9a51952ceb6e381a`. These are experimental, isolated loopback tests, not a production deployment or an upstream release.

All thirteen original public dependencies were independently re-fetched and SHA-256 verified against `dependencies.json` without requiring an existing cache. The official Paper release is untouched.

| Input / output | SHA-256 |
|---|---|
| Original TGBridge 0.9.14 Paper | `1617d30e24c9fd3449f1898478500e2166a725cb8a478eb133c6cb10106e4dab` |
| KotlinMC 2.2.20 | `9327731da563386fa9d73ec214a6696e8811d47e7828ef32d285589ff10419d4` |
| Original Spigot 26.4 | `bb3e5642c9b4b4fcd06e6e4bdb921d7078dae7fe81e308ecb964cf2cfe856cd5` |
| Official PlaceholderAPI 2.12.3 | `fde03259f5af6938f3c33eeb4d814000a1adabf1d2304ce14970be81f609a437` |
| C6P PlaceholderAPI expansion | `7ab5b4cef5ba245c50f7f459cde1751a063440a87cb333d30aa1ba7a83d5065f` |
| C6P ViaProxy bridge | `cbdf0b252eb3dd83c045981fe91a5ecea961bbaf56f9b341ffd2cfbf42e47d4e` |
| C6P Velocity admission | `05815ec2bb044a36b793be625eb06d416e138f65a7a531e531928da30b3c09bf` |
| C6P Spigot admission | `0a381bd72644be95c540dc4d086bdf92664b90ab5fef08c166e3daf101f11d1c` |
| Experimental output tgbridge-0.9.14-skyski-spigot.2.jar (two independent builds) | `61cac6eda189418124e914a2a02b2ae8b9c3970aa0844e183591632c690acda4` |

Java 25. Original upstream common/transport/resource bytes are unchanged: 1,146 preserved non-platform entries including all 309 common classes, 34 Paper-only entries removed solely in Spigot, 2 packaging descriptors changed. The upstream official Paper JAR remains byte-identical. Build outputs and third-party dependencies remain local; no private Spigot or repacked upstream binary is added to Suite Next.

## Actual test results

| Check | Result |
|---|---|
| Java version-field checks (syntax/limits, all-or-nothing unknown, reserved tags, unchanged originals) | 27/27 passed |
| Existing complete MSN Python suite | 91/91 passed |
| JS syntax | Passed |
| Two independent full builds | Byte-identical |
| Actual original Spigot + TGBridge, default format, no PAPI | 6/6 passed |
| Actual original Spigot + TGBridge, opt-in version format, no PAPI | 7/7 passed |
| Actual ViaProxy 3.5.1 + Velocity 4.4.1 + HZL + Spigot 26.4 + PAPI + TGBridge .2, correct metadata key | 16/16 passed |
| Same real stack, Velocity 4.4.1, wrong metadata key | 16/16 passed |
| Same real stack, Velocity 4.4.2, correct metadata key | 16/16 passed |

Total: 179 checks (118 unit/regression + 13 native server checks + 48 mixed-client real-stack checks); JavaScript syntax and deterministic build checks reported separately. The existing 91 unit tests and all 27 new unit tests ran locally, not on Actions. All three mixed-client runs exited cleanly (test process plus ViaProxy, Velocity and Spigot return code 0).

Both protocol-47 and protocol-107 synthetic wire clients actually reach the HZL waiting state, cannot join the backend before the synthetic account registration, then successfully authenticate into distinct actual world sessions and execute Bukkit commands. On each good-key run, the original client protocol label from real PlaceholderAPI is observed in the actual outbound TGBridge local Bot API message and preserved through Suite Next's actual Router/GroupAdapter into the MSN outbox:

| Real source client | Exact three fields in the opt-in format |
|---|---|
| Protocol 47 | `1.8.x\|47\|26.4` |
| Protocol 107 | `1.9\|107\|26.4` |
| Both with mismatched independent metadata key | `unknown\|unknown\|unknown` |
| Native test with no PlaceholderAPI | `unknown\|unknown\|unknown` |

These values describe protocol families (not a specific patch version shared by the same protocol). The original credential/admission logic remains mandatory regardless of whether version display is known. Each good-key scenario observes exactly one matching backend metadata record per session, and the wrong-key scenario observes exactly two unknown records. Original player chat containing literal `%hzlvps_client_version%` is not resolved as a variable. An MSN fixture reply traverses the real Suite routing and real TGBridge inbound path, arriving at both real wire clients exactly once. Cross-group and echo/duplicate guards passed. No outside Telegram bot or account, MSN/CrossTalk connection, real graphical game client or actual public endpoint was used.

### 16-check mixed-client oracle (three independent runs, all pass)

1. Actual TGBridge polling.
2. Registered real PAPI expansion.
3. Protocol 47 waiting state.
4. Protocol 47 authenticated world admission.
5. Protocol 107 waiting state.
6. Protocol 107 authenticated world admission.
7. Two distinct sessions.
8. Both actual Bukkit command responses.
9. Real player chat from both.
10. Exact PAPI-generated fields for 47.
11. Exact PAPI-generated fields for 107.
12. Literal placeholders in chat not evaluated.
13. Actual Suite Router and MSN outbox.
14. Fixture MSN reply reaches both clients.
15. No echo, duplicate or foreign-group delivery.
16. Exact independent backend metadata observations.

## Remaining limits and operational warnings

- On all three mixed-client runs PAPI could not download its upstream anti-malware hash-check list in the isolated network environment. Its expansion still registered and the tests passed. This is not an assertion that the upstream list downloaded successfully or that the whole distribution has undergone a malware audit. No PAPI security function was modified.
- PAPI also logged a nonfatal Bukkit class-loader warning about loading `net.kyori.adventure.text.Component` from TGBridge, which is not a declared PAPI dependency. No upstream PAPI changes were made and this did not prevent actual parse, chat or routing. Test compatibility again with the real deployment plugin set before promoting.
- The official Paper release was byte-verified, not runtime retested. Optional fields are only in the new Spigot adapter. No exact patch-version inference, no expanded arbitrary PAPI expressions in chat, no production identity binding or authorization changes.
- These checks cover actual 1.8.x/1.9 synthetic protocol clients, not all Minecraft versions, all event formats, performance, restart/reload or actual external bot interoperability. C6P's original 13 pre-Netty login/gameplay families are still blocked; 1.6.4 STATUS retrieval is not login support.
- No production deploy, formal release, broad unrelated workflow run, private config, raw logs, worlds, user credentials or third-party binaries were published. Existing prior public compatibility CI remains separate from these Suite tests. No claim of external account acceptance.

See the reproducible [Spigot integration instructions](../apps/msn/integrations/tgbridge-spigot/README.md), including the optional native template tags and exact build requirements.
