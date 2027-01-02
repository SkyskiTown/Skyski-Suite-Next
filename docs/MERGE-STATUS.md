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
| 真实 Console / Email / MSN Nginx HTTPS 浏览器联调 | 第二轮通过（真实 Nginx/Chromium，隔离测试数据） |
| Docker 联合部署与 Windows 运行 | 应用级 Linux/Windows/Docker CI 已通过；第三轮真实 Suite 联合 Compose 亦通过 |
| 真实外部 CrossTalk、Telegram、Minecraft 联机 | 新仓库待验收 |

测试依赖安装成功。pytest 提示 Starlette/httpx 测试客户端弃用警告，不视为测试失败。跳过项保留原有断言及依赖限制。不存在以旧验收记录冒充当前版本通过的情况。

## 首轮 GitHub Actions（`b0b7a79bc79df48be143d99607fbc094437c4ac1`）

- Console 回归、真实 Console/Email HTTPS SSO、MSN 跨平台回归、原生 Foxel 和 MCSManager OIDC 已通过。
- [三组件 HTTPS 联调](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52665973586)：测试夹具误将 MSN 数据库置于 Nginx 可遍历的 0755 根目录，MSN 正确拒绝启动（`state_directory_not_private`）。把数据库改为独立 0700 子目录，不放宽鉴权或状态目录限制；修正待 CI 重测。
- [依赖安全审计](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52665973629)：源码检测和 Console 依赖审计通过；Email 的 Pillow 13.0.0 报告 CVE-2026-137940，审计没有提供修复版本。本次不忽略漏洞、不伪造通过，也不删除图片功能作为替代。待上游确认修复并重新审计；不宜将此基线用作生产发布。
- 其余工作流的结果见对应提交的 [Actions](https://github.com/SkyskiTown/Skyski-Suite-Next/actions)。


## 第二轮 GitHub Actions（`7d6e345a75ef7494e3ffa5994c72890966da0e66`）

2026-12-30：12 个自动触发工作流中 11 个成功，1 个失败（依赖审计）。所有工作流已结束。

| 范围 | 实际结果 |
|---|---|
| [Console / Email / MSN 三组件 HTTPS 联合验收](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401981) | 通过；Console MFA、管理员创建 MSN 房间、Email SSO、非管理员拒绝、伪造请求头拒绝、服务停用后的撤权。测试使用真实 Nginx、Chromium 和回环服务，不使用真实外部账户 |
| [Console 与 Email 联合 SSO](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401831) | 通过 |
| [Email 全量回归](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401957) | Linux 后端/浏览器、Docker、Windows Python 3.12 和 3.13 全通过 |
| [新版 MSN 回归](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401871) | Linux/Windows Python 3.11/3.12、Docker 全通过 |
| [Console 回归](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401820) | 通过 |
| [原生 Halo](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401934)、[Foxel](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401796)、[MCSManager OIDC](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401864)、[MCSManager Panel](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401825) | 均通过 |
| [收件人与外观](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401774) | 通过 |
| [输入与稳定性](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401938) | 通过 |
| [源码与依赖安全审计](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401956) | 源码检测和 Console 依赖通过；Email 仍因 Pillow 13.0.0 的 CVE-2026-137940 失败 |

### 依赖发布阻塞

[Pillow 官方安全公告 GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) 将 13.1.0 列为修复版本，但第二轮 CI 解析的可用 Pillow 版本仍为 13.0.0，pip-audit 没有列出已可安装的修复版本。漏洞涉及 ImageMath 的特定整数运算；静态检查发现当前 Email 的图片相关业务仅使用 PIL Image 的解码、缩放、转换、检查和保存，并无 ImageMath 调用。这不是正式安全豁免或完全不存在风险的证明。保留原有依赖审计失败，等待正式发行版并升级，再运行完整测试；不以忽略 CVE、删减图片功能或修改检测结果作为修复。

原 Skyski-MSN 的真实 CrossTalk ↔ Telegram 双向通信、身份绑定验收记录仍然有效（对应原源码版本）。新仓库的隔离测试证明了整合后的认证及权限控制，但没有重新连到真实聊天、邮箱或 Minecraft 服务。整套 Suite 的联合 Docker Compose 仍需独立部署测试；应用级 Docker CI 成功不能替代它。


## 第三轮新增真实联合 Docker 验收（`27d8039f8094cb8c67ef90ad2d02a69ccf75c3f9`）

2026-12-30：[整套 Docker Compose 验收](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52782814190) 已成功完成。实际 GitHub Actions 日志证实：

- 实际构建三个镜像，同时启动 Console、Email、MSN，确认三个容器为非 root、仅回环监听、直接访问被拒绝。
- 使用实际 Nginx TLS 和 Chromium 完成容器中的 MFA/SSO、MSN 独立管理员边界及伪造请求头拒绝。
- 强制重建全部三个容器后，验证 Console 会话、Email 草稿、MSN 房间数据持久化，并且服务撤权仍生效。
- 测试结束移除唯一临时项目的全部容器及测试卷；没有触碰旧仓库、实际用户数据或真实外部服务。

同一提交的 [依赖审计](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52782814549) 仍报告 Pillow 13.0.0 CVE-2026-137940；[上游发行计划](https://github.com/python-pillow/Pillow/issues/10276) 指向 2027-01-02 的 13.1.0。计划日期不等于已发行；正式版实际可用后再更新最低依赖版本并重跑审计和完整 CI。审计仍保留失败，不以本次 Docker 测试成功代替安全审计。

此前的真实 MSN ↔ Telegram 验收记录继续保留。此轮仅为隔离环境中的开发整合与部署测试，未对生产服务或真实外部连接宣称通过。

### 2027-01-02 — MCSManager 源码归档后的 CI 调整

旧 Fork 的固定候选提交 `bc032b76eaf3b185af83c69ddcdaa594f783510b` 已确认仍在私有归档中；不是源码丢失。公开 CI 保留原公开上游基线，候选的 OIDC 和真实 Panel SSO 测试改由私有调用方使用只读 token 调用同一套固定版本的可复用工作流。两套源码均明确检查 Git SHA，不复制私有代码到公开仓库，不将私有访问令牌交给公开 PR。候选测试必须在私有 CI 中真实通过后才记为通过。历史手动 Docker / 发行包 / 安装器测试仍需按实际保留的归档附件迁移，不静默替换历史产物。

同日检查官方 PyPI 包索引，Pillow 13.0.0 仍为当前可用的最新正式版；CVE-2026-137940 的审计输出未列出修复版。继续保留全部图片功能和严格依赖审计，不跳过漏洞、不设置尚未发布的依赖下限、不以 CI 其他项目通过代替安全验收。
