# Skyski Suite Next

**开发联调版本，尚未正式发布。**

请使用 [develop 开发分支](https://github.com/SkyskiTown/Skyski-Suite-Next/tree/develop) 查看完整的新合并项目：Console、Shared Email 与新版 MSN（CrossTalk / Telegram）。旧版 MSN Bridge 已从该开发分支移除，Email 不再提供即时通信。

- [开发状态与精确来源](https://github.com/SkyskiTown/Skyski-Suite-Next/blob/develop/docs/MERGE-STATUS.md)
- [GitHub Actions 联调记录](https://github.com/SkyskiTown/Skyski-Suite-Next/actions)

2026-12-30：新合并代码的第二轮 CI 共 12 个工作流，11 个通过（[三组件真实 HTTPS 联调](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401981) 已通过；[依赖安全审计](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401956) 仍因 Pillow CVE-2026-137940 失败）。应用级 Linux、Windows、Docker 回归已通过，[整个 Suite 的真实联合 Docker 部署](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52782814190) 也已通过，覆盖重建容器后的会话、草稿、房间持久化以及撤权。Pillow 13.1.0 修复版上游计划于 2027-01-02 发行。在安全审计及正式部署验收通过之前，不把开发分支称为正式发行版本。原项目仓库暂时保留。登录密钥、账号凭据、真实数据与 Token 不得提交。
