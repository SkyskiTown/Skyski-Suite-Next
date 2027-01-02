# Spigot 26.4 / TGBridge 专项验收（2027-01-02）

**结论：阻塞，未通过 Minecraft 真实互联验收。** 本记录对应 Suite Next `ccbe46c9626b824c1e82885746be6ed3542dceac`，不是生产部署记录。

## 环境和复现条件

- 用户指定的 Spigot 26.4 构建；从授权的私有文件库读取，并在本地验证了 SHA-256 和 MD5 与文件元数据一致。不将服务端二进制或私有下载地址提交至仓库。
- 服务端实际版本：`dev-Spigot-5a3158f-c0953e4 (MC: 26.4)`，API `26.4-R0.1-SNAPSHOT`。
- Linux x64；Temurin Java `25.0.5.1+2`；启动类的 class file major version 为 69，不能使用原环境 Java 21。Java 发行包校验通过。
- 从官方 [TGBridge Modrinth 项目](https://modrinth.com/mod/tgbridge) 获取明确标记 Minecraft 26.4 的 Paper/Folia/Purpur 发布文件 `tgbridge-0.9.14-paper.jar`（Modrinth version ID `EcreOP6R`），SHA-512 与发布元数据一致，SHA-256 `1617d30e24c9fd3449f1898478500e2166a725cb8a478eb133c6cb10106e4dab`。
- 安装其声明的 KotlinMC 依赖 `KotlinMC-2.2.20.jar`（Modrinth version ID `UKOogiGF`），SHA-512 与发布元数据一致。KotlinMC 未单独标记 26.4，但在本次实际运行中正常启用。
- 仅在用户明确同意 EULA 的一次性隔离环境中启动：127.0.0.1、独立测试用途端口 25576、online-mode=true、无 RCON、无真实 Token、无生产数据。先单独启动 Spigot，正常执行 `version` 和 `stop`；然后将上述两个插件放入 plugins，重新启动，执行 `plugins`、`tgbridge` 和 `stop`。两次均正常停止。

## 实际结果

| 验收项 | 结果 |
|---|---|
| Spigot 启动 / 版本 / 正常停止 | 通过 |
| KotlinMC 启用 | 通过 |
| TGBridge 初始化、启用及命令 | **失败，插件被禁用** |
| MSN 全量本地 unittest | 82 项通过 |
| Minecraft ↔ Telegram ↔ MSN 真实双向消息、反馈回路、断线恢复 | 未运行：实际插件不能启用 |
| 真实 online-mode 玩家 UUID 身份绑定 | 未运行：可信服务端适配器仍未接入；测试环境不能解析 Mojang 服务发现域名 |

实机日志摘录（第一处错误并非 Kotlin 缺失）：

```text
This server is running Spigot version dev-Spigot-5a3158f-c0953e4 (MC: 26.4) (Implementing API version 26.4-R0.1-SNAPSHOT)
[tgbridge] Loading tgbridge v0.9.14
[tgbridge] tgbridge starting on paper
net/kyori/adventure/text/minimessage/MiniMessage initializing tgbridge v0.9.14 (Is it up to date?)
java.lang.NoClassDefFoundError: net/kyori/adventure/text/minimessage/MiniMessage
[Kotlin] Enabling Kotlin v2.2.20
[tgbridge] Enabling tgbridge v0.9.14
[tgbridge] tgbridge initialization failed, see logs above for details
[tgbridge] Disabling tgbridge v0.9.14
Done (0.304s)! For help, type "help"
org.bukkit.command.CommandException: Cannot execute command 'tgbridge' in plugin tgbridge v0.9.14 - plugin is disabled.
```

检查发布 jar：`EventManager$registerChatMessageListener$1.class` 引用了 `io/papermc/paper/event/player/AsyncChatEvent`。指定 Spigot API jar 不包含该类；存在 Spigot 的 `org/bukkit/event/player/AsyncPlayerChatEvent`。这意味着单纯补 MiniMessage 不能作为 Spigot 兼容性修复的证明。上游 [源码](https://github.com/vanutp/tgbridge/tree/e6363c700fa33580cfaaa8e10f02bd46cb0b71ed) 的 Paper 模块声明的加载器也是 Paper/Folia/Purpur；不能将它描述为已经支持 Spigot。

## Suite Next 模拟接口专项检查（不是外部服务实测）

从 `apps/msn` 执行 `python -m unittest discover -s tests -v`，82 项全部通过。另用现有 FakeAPI、临时 Router 存储和合成机器人 ID 验证：

- 实际 run CLI 创建 TelegramBot 时未传 `bridge_bot_ids`，并无相应 CLI 参数。使用相同默认构造方式，TGBridge 类型的机器人消息被忽略。
- 显式配置受信任机器人 ID 的测试夹具中，受信任机器人消息只创建一次向 MSN 的发送任务，历史记录标记为 `minecraft-relay`；未授权机器人及本机器人被拒绝，处理重复更新为零，不向原 Telegram 群组回显。
- 默认 Minecraft 身份控制仍以 `minecraft_identity_not_enabled` 拒绝；不得使用 TGBridge 聊天文本、昵称或离线 UUID 作为玩家身份凭据。

这些结论只证明已测试的本地逻辑，并不代表真实 Telegram 机器人之间可收发消息。实际联机前须验证 bot-to-bot 权限和专用测试群组。

## 后续阻塞

1. 保持指定 Spigot 26.4 时，需要现有 TGBridge 的 Spigot 兼容发布或经审查的兼容移植及实机复验；若用户另行允许，才可改用 Paper 兼容服务端。
2. 为 Suite Next 的运行配置增加仅允许指定 TGBridge 机器人 ID 的显式受信任配置，同时维持默认拒绝未知机器人和默认禁用 Minecraft 身份证明。
3. 在隔离的真实 Telegram/CrossTalk 测试账号及可达的 online-mode 服务中重做双向消息、跨房间隔离、重复/循环、可信 UUID 双方验证及断线恢复。

本次只记录测试事实，不修改业务代码、依赖、插件源代码或正式部署配置，不把失败或未运行项目标记为通过。

## 后续移植

原始官方 Paper 版失败记录保留。后续完成的 Spigot 兼容层及隔离实测见 [TGBridge Spigot 移植验收](TGBRIDGE-SPIGOT-PORT-2027-01-02.md)；真实外部三端互联及可信 Minecraft UUID 尚待验收。
