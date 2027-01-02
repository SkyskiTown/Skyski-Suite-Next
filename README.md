# Skyski Suite Next

> **开发和联调版本，尚未达到正式部署条件。** 新仓库整合原 Skyski-Suite 的 Console 与协作邮件，以及从零重写的 Skyski-MSN（CrossTalk ↔ Telegram）。不再运行旧版 MSN Bridge 或 Email 即时通信。

## 下一步计划

1. 三组件真实 HTTPS 联调和整套 Linux 联合 Docker 部署验收均已通过。等待 Pillow 13.1.0 安全修复正式发行（上游计划 2027-01-02），升级并重跑安全审计。
2. 保留新 MSN 原有独立运行能力，重新完成真实 CrossTalk/Telegram 联机、Telegram 掉线恢复及长时间运行；使用隔离测试账号、群组和外部 Secrets，公开日志不包含凭据或用户消息。
3. 已完成TGBridge 0.9.14 原版 Paper + 独立 Spigot 适配层双平台构建，以及 [Spigot 26.4 实验移植与本地双向通信验收](docs/TGBRIDGE-SPIGOT-PORT-2027-01-02.md)；真实外部互联、可信 Minecraft UUID 对接、Windows 原生一键安装/自启及 Debian Docker 正式部署仍待验收。
4. 重新审计升级迁移、权限撤销及完整业务流程。历史代码仅用于回溯，不覆盖当前部署数据。

## 组件

| 组件 | 目录 | 职责 |
|---|---|---|
| Console | [apps/console](apps/console/) | 统一登录、二步验证、管理入口与授权 |
| Shared Email | [apps/email](apps/email/) | 独立公务邮箱，不提供即时通信 |
| MSN | [apps/msn](apps/msn/) | 独立 CrossTalk / Telegram 房间桥接、联系人、身份绑定及管理页面 |

统一认证只用于管理后台，不将 MSN、Telegram、Minecraft 聊天身份和 Console/Email 用户强制绑定。各组件独立数据目录和凭据，禁止自动导入旧 Bridge 队列、联系人、邮箱 IM 授权或旧账户数据。

## 历史仓库归档

- [Skyski-Suite](https://github.com/SkyskiTown/Skyski-Suite-Next/tree/archive/Skyski-Suite/main)
- [Skyski-MSN](https://github.com/SkyskiTown/Skyski-Suite-Next/tree/archive/Skyski-MSN/develop)
- [Skyski-MSN-Bridge](https://github.com/SkyskiTown/Skyski-Suite-Next/tree/archive/Skyski-MSN-Bridge/main)
- [Skyski-Shared-Email](https://github.com/SkyskiTown/Skyski-Suite-Next/tree/archive/Skyski-Shared-Email/main)
- [完整 Git 备份、发布附件和历史 CI 记录](https://github.com/SkyskiTown/Skyski-Suite-Next/tree/archive/migration-index/legacy-index)

四个公开旧库共 16 个原始分支及 16 个版本标签的内容已验证归档。13 个轻量标签为命名空间标签，3 个原始注释标签保存在可完整还原的 Git bundle 中，另有对应版本分支。历史代码与发布附件不是当前正式发行版。2026-12-31，四个原公开仓库在归档校验及用户确认后已删除；原仓库的 Actions 链接失效，保存的是历史文档及 27 次引用的 CI 结论，不含原仓库 Secrets 或完整原始日志。私有 Skyski-Console 继续保留。

## 验收与开发

- [合并来源和验收状态](docs/MERGE-STATUS.md)
- [联合部署与认证配置（实验）](docs/SUITE-DEPLOYMENT.md)
- [Suite 历史三组件验收](docs/history/suite/AUDIT-STATUS.md)
- [Suite 历史稳定性专项](docs/history/suite/ADVERSARIAL-TESTS.md)
- [新版 MSN 原始真实验收记录](docs/history/msn-rewrite/STATUS.md)

此前的验收记录只属于各自原提交，不能替代合并后测试。真实外部服务测试不会因正常提交自动执行。所有私密配置、Token、密码、SQLite 数据库和证书私钥必须在仓库之外。当前没有已发布正式版本。
