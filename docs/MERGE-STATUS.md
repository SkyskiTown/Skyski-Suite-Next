# 合并状态

日期：2026-12-30

## 精确来源

- Suite main：SkyskiTown/Skyski-Suite @ `810b4c45cce03bd4471f92e27dbe51bbe57a3b9a`。
- 新版 MSN develop：SkyskiTown/Skyski-MSN @ `2fa1e1c578cafdf1e81df12b6baa7ca69fa688a3`。
- Console 和 Email 保留 Suite 的应用源码，旧 `apps/bridge` 替换为新的 `apps/msn`，不导入旧存储。
- Email 去除旧 IM HTTP 路由、导航/授权 UI、定时撤权消费者和 Bridge 配置；保留邮件本身的 SSO、角色、账户停用、邮件收发处理及数据。
- 退役功能专属测试和旧三方联动 CI 移除，保留历史验收记录及源提交；新增退役 API 拒绝测试、配置回归、新 MSN 跨平台测试、网关请求边界及新三组件联合验收。
- Console 旧 Email 撤权版本逻辑保留（默认关闭）以避免破坏既有数据库迁移；新套件不为 Email 启用旧 IM 撤权消费者。
- MSN 新增可选、独立密钥的 Console 代理认证模式；绑定一个已核实的 Console 管理员稳定 subject，拒绝其他主体。默认不改变旧本机管理模式。现阶段只是开发集成，尚需实测 TLS 反代、撤权、浏览器与联合部署。
- 原仓库不改动。新仓库为公开 CI 开发基线，不包含旧历史提交的完整 Git 对象；历史文档、来源 SHA 和原仓库链接保留。不使用 GitHub 的旧 Secrets。

## 本机验收（Linux Python 3.12，合并后）

| 范围 | 结果 |
|---|---|
| Email pytest | 90 passed, 1 skipped；另 109 subtests passed |
| Console pytest（含新 MSN proxy 配置测试） | 56 passed, 1 skipped；另 114 subtests passed |
| MSN unittest（含新网关实际 loopback 测试） | 82 passed |
| JavaScript 语法检查 | MSN app.js、Email app.js/layout.js 通过 |
| 真实 Console / Email / MSN Nginx HTTPS 浏览器联调 | 首轮 CI 失败（测试状态目录权限）；已修正测试目录，待重测 |
| Docker 联合部署与 Windows 运行 | 待验收 |
| 真实外部 CrossTalk、Telegram、Minecraft 联机 | 新仓库待验收 |

测试依赖安装成功。pytest 提示 Starlette/httpx 测试客户端弃用警告，不视为测试失败。跳过项保留原有断言及依赖限制。不存在以旧验收记录冒充当前版本通过的情况。

## 首轮 GitHub Actions（`b0b7a79bc79df48be143d99607fbc094437c4ac1`）

- Console 回归、真实 Console/Email HTTPS SSO、MSN 跨平台回归、原生 Foxel 和 MCSManager OIDC 已通过。
- [三组件 HTTPS 联调](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52665973586)：测试夹具误将 MSN 数据库置于 Nginx 可遍历的 0755 根目录，MSN 正确拒绝启动（`state_directory_not_private`）。把数据库改为独立 0700 子目录，不放宽鉴权或状态目录限制；修正待 CI 重测。
- [依赖安全审计](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52665973629)：源码检测和 Console 依赖审计通过；Email 的 Pillow 13.0.0 报告 CVE-2026-137940，审计没有提供修复版本。本次不忽略漏洞、不伪造通过，也不删除图片功能作为替代。待上游确认修复并重新审计；不宜将此基线用作生产发布。
- 其余工作流的结果见对应提交的 [Actions](https://github.com/SkyskiTown/Skyski-Suite-Next/actions)。
