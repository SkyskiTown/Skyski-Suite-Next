# 联合部署与管理员认证（开发）

禁止在没有真实验收的情况下对公网开放。先备份并保留原有数据和密钥，使用全新隔离测试目录。保留既有三组件各自启动和停止的方式。

1. 运行 Console，按原组件文档创建唯一管理员及 TOTP。开启 Email 服务和 MSN 服务，服务域名分别为 `email.<domain>`、`msn.<domain>`。复制已核实的 Console 管理员稳定 subject（43 个 URL-safe 字符）；不要从用户昵称推断身份。
2. Email 按原有 SSO 文档配置独立的 `SKYSKI_EMAIL_GATEWAY_KEY`、`SKYSKI_SSO_BINDINGS` 和 `INBOX_MFA_MODE=sso`。不设置旧 `BRIDGE_IM_*`、`SKYSKI_EMAIL_REVOCATION_KEY` 或 `SKYSKI_CONSOLE_REVOCATION_PORT`。旧 .env 需在备份后人工删除过时配置项。现存旧 IM 数据表不会被新套件主动删除，但也不会使用；旧 Bridge 队列不得导入新 MSN。
3. MSN 默认本机管理模式不变。要测试 Console 管理员网关模式，在 MSN 的私有环境中设置 `SKYSKI_MSN_GATEWAY_KEY`（独立随机 32–128 URL-safe 字符）、`SKYSKI_MSN_GATEWAY_HOST=msn.<domain>`、`SKYSKI_MSN_ADMIN_SUBJECT`（已核实的唯一管理员 subject）。三项必须全部配置；不与本机密钥或其他服务密钥复用。MSN 仍只监听 `127.0.0.1:8776`。持有其他 Console 服务授权的成员不能访问 MSN 管理 API。
4. 在 Console 的 Nginx 生成器环境设置同一 MSN 网关密钥，服务目录 mapping 加入 `msn.<domain>: 127.0.0.1:8776`，与 Email/Console 共同生成独立 HTTPS 反向代理。代理从 Console 校验结果覆盖 subject 和 MSN 专用凭据；不信任客户端自行提交的头。后端均需在受信回环或隔离网络，防火墙拒绝公网直连。每次请求重新经过 Console 认证，停用/撤权后新请求被拒；已显示内容或已开始业务操作不能远程撤回。
5. Linux 开发联合 Compose 参考 `deploy/compose.suite.yaml`。设置 SUITE_CONSOLE_ENV、SUITE_EMAIL_ENV、SUITE_MSN_ENV 指向独立私有配置文件。此配置仅使用 Linux host network 和明确回环绑定，不发布容器端口。先逐组件初始化数据目录后再启动。MSN 容器默认 offline serve，不发送外部消息。Email 不授权真实邮箱时也不产生外部收发。没有正式一键安装保证；2026-12-30 [真实三容器联合 Compose 验收](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52782814190) 已通过。仍需依赖安全修复及正式环境验收。

运行离线回归：

```sh
cd apps/msn && python -m unittest discover -s tests -v
```

```sh
cd apps/console && python -m pip install -r requirements-test.txt && python -m pytest -q
```

```sh
cd apps/email && python -m pip install -r requirements-test.txt && python -m pytest -q
```

新三组件联合验收脚本 `scripts/joint_console_email_msn.py` 使用真实 Nginx HTTPS 与 Chromium、临时测试数据和回环服务。第二轮 CI 已通过，见 [实际测试日志](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52666401981)。它不连接真实外部服务；整套 Compose 部署由独立的真实 Docker 联合测试验证，见上文。


## 联合 Docker 验收（仅隔离 CI）

`scripts/joint_suite_docker.py` 使用仓库中的实际 `deploy/compose.suite.yaml`，由 GitHub Actions 临时 Linux runner 执行。该脚本检查原生 Docker 镜像、三个容器的非 root 用户、回环监听和直接请求拒绝，在真实 Nginx HTTPS + Chromium 下验证 Console MFA、Email SSO、MSN 角色隔离，然后强制重建三个容器，验证 Console 会话、Email 草稿和 MSN 房间持久化、服务撤权。临时项目及数据卷在测试后清除。脚本拒绝在未标识为 CI 的环境运行，不用于现有生产部署；不接通真实外部 Chat、Email 或 Minecraft。

[实际成功日志（2026-12-30）](https://github.com/SkyskiTown/Skyski-Suite-Next/actions/runs/52782814190)
