# Skyski Suite Next

> **开发和联调版本，尚未达到正式部署条件。** 新仓库整合原 Skyski-Suite 的 Console 与协作邮件，以及从零重写的 Skyski-MSN（CrossTalk ↔ Telegram）。不再运行旧版 MSN Bridge 或 Email 即时通信。

## 下一步计划

1. 三组件真实 HTTPS 联调和整套 Linux 联合 Docker 部署验收均已通过。等待 Pillow 13.1.0 安全修复正式发行（上游计划 2027-01-02），升级并重跑安全审计。
2. 保留新 MSN 原有独立运行能力，重新完成真实 CrossTalk/Telegram 联机、Telegram 掉线恢复及长时间运行；使用隔离测试账号、群组和外部 Secrets，公开日志不包含凭据或用户消息。
3. 完成现有 TGBridge 的可信 Minecraft 对接、Windows 原生一键安装/自启及 Debian Docker 正式部署。
4. 重新审计升级迁移、权限撤销及完整业务流程。新仓库正式验收前不删除原仓库或数据。

## 组件

| 组件 | 目录 | 职责 |
|---|---|---|
| Console | [apps/console](apps/console/) | 统一登录、二步验证、管理入口与授权 |
| Shared Email | [apps/email](apps/email/) | 独立公务邮箱，不提供即时通信 |
| MSN | [apps/msn](apps/msn/) | 独立 CrossTalk / Telegram 房间桥接、联系人、身份绑定及管理页面 |

统一认证只用于管理后台，不将 MSN、Telegram、Minecraft 聊天身份和 Console/Email 用户强制绑定。各组件独立数据目录和凭据，禁止自动导入旧 Bridge 队列、联系人、邮箱 IM 授权或旧账户数据。

## 验收与开发

- [合并来源和验收状态](docs/MERGE-STATUS.md)
- [联合部署与认证配置（实验）](docs/SUITE-DEPLOYMENT.md)
- [Suite 历史三组件验收](docs/history/suite/AUDIT-STATUS.md)
- [Suite 历史稳定性专项](docs/history/suite/ADVERSARIAL-TESTS.md)
- [新版 MSN 原始真实验收记录](docs/history/msn-rewrite/STATUS.md)

此前的验收记录只属于各自原提交，不能替代合并后测试。真实外部服务测试不会因正常提交自动执行。所有私密配置、Token、密码、SQLite 数据库和证书私钥必须在仓库之外。当前没有已发布正式版本。
