# 账号与账单联调手册

## 先体验本机演示

在项目根目录使用 Node 22、Python 3、Chrome 和 PostgreSQL 16 的 `initdb`、`pg_ctl` 命令。以普通用户运行。

```sh
npm ci
python3 -B scripts/build_pages.py --check
npm test
npm run test:browser
npm run demo
```

打开打印的本机地址，点击「使用示例」「AI 试用 1 张」。演示专用邮箱为 `demo@example.test`，验证码为 `123456`。更换 example.test 下的邮箱可测试不同账号。验证后还需确认生成。可在「我的账单」中购买模拟次数，再返回原标签页查余额。Ctrl+C 关闭演示，临时数据库和内存图片随之清理。此入口不读取服务密钥，不能对外提供。

## Pages 构建

当前 Pages 项目构建命令为空，会跳过 npm 安装。默认入口只依赖仓库内的代码，支持图库、编辑、PNG 导出和公开原图转发。此时 `/api/account` 响应中 `enabled` 为 `false`。如果配置了 `APP_MODE` 却没有构建账号接口，该请求返回 503。

本机联调先运行 `npm ci` 和 `npm run build:api`。后者把账号中间件复制到 `functions/api/_middleware.js`，该文件由 Git 忽略。修改中间件源文件后重新运行构建。预览域需要外部联调时，再为 Pages 项目设置以下构建命令。输出目录保持 `public`。下面的条件兼容没有 Node 依赖的旧分支。

```sh
if [ -f package-lock.json ]; then npm ci --omit=dev --ignore-scripts && npm run build:api; fi
```

预览与生产共用构建命令，各自使用独立的绑定和密钥。仅安装依赖或构建中间件不会启用收费。开始收款后请保留完整构建，暂停生成和结账的方法见下文。

## 外部测试环境

使用独立 Neon 测试项目、Stripe 测试账号和本地 R2 绑定。请勿将密钥、连接串、验证码或回调原文贴到聊天、PR、日志或前端代码。

1. 在 Neon 新项目的测试分支上选定同一数据库。先运行一次 [schema.sql](../../backend/schema.sql)，用独立角色访问 paper 架构。运行角色只授予架构 USAGE 和所需表的读写权限，不授予建表权限和认证表访问权。测试与生产使用不同数据库。迁移不会覆盖已有架构。
2. 在分支启用 [Neon 托管邮箱验证码](https://neon.com/docs/auth/guides/plugins/email-otp)，允许邮箱注册和登录，在受信来源中加入 `http://localhost:8788`。取 Auth 基础 URL（含数据库和 auth 路径），不要包含具体接口或密钥。数据库 URL 使用该库的 SSL 连接。
3. 将 [.dev.vars.example](../../.dev.vars.example) 复制为仓库根目录的 `.dev.vars`，设为仅本人可读。在本机填入 `DATABASE_URL`、`NEON_AUTH_URL`、`STRIPE_SECRET_KEY` 和 `STRIPE_WEBHOOK_SECRET`。只用测试密钥。保持 `APP_MODE=test` 和空的 `LUEE_KEY`。用测试预算演练暂停逻辑，模板数值并非真实成本。
4. Stripe 测试环境使用[本地转发](https://docs.stripe.com/webhooks)或独立 HTTPS 测试域。转发时使用监听程序输出的签名密钥，不能混用控制台另一端点的密钥。监听以下事件。

```sh
stripe listen --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,checkout.session.expired,charge.refunded,charge.dispute.created,charge.dispute.closed --forward-to http://localhost:8788/api/webhook
```

5. 另开终端运行下列命令，确保访问域名与 `SITE_ORIGIN` 完全一致。若通过 Pages 预览域联调，改用完整 HTTPS 来源、相应受信来源、独立私有 R2 绑定及该域的 Stripe 测试回调。Pages 的 Preview 与 Production 配置必须隔离。

```sh
npx wrangler@4.177.0 pages dev public --local --ip 127.0.0.1 --port 8788 --compatibility-date=2026-01-01 --r2 PRIVATE_ART
```

6. 访问 `http://localhost:8788/zh/maker/`，确认显示测试标记。用自己的邮箱收码。此时会真实发信，生图只取本站背景。使用 Stripe 测试收银台，核对购买一次、重复通知、取消、全额退款和部分退款。登录另一账号验证无法读取别人的订单和图片。用新会话重新登录，余额与同一账号的试用状态不应重置。
7. 测试下调日预算，确认额度不足时既不能发起新生成，也不能创建新结账。已付款的签名通知仍可处理。核对 [report.sql](../../backend/report.sql) 的预留额、次数流水和异常记录。故障排查仅记录任务 ID、订单 ID 与状态。

## 发布及运营条件

- Pages 输出仍为 `public`。函数只处理 `/api/*`。未配置时登录、付费与生成关闭。应用不需要公开任何测试凭据。通过 [Pages 绑定](https://developers.cloudflare.com/pages/functions/bindings/)配置生产密钥和 `PRIVATE_ART`，使用独立非公开桶，设 1 天对象过期规则。应用在任务创建后 24 小时拒绝读取，存储侧实际清理取决于生命周期。预览域不要共享生产库、密钥和桶。
- 确认正式价格、币种、退款政策、收款主体、图片许可、数据与票据要求后，才可另行批准启用真实服务。生产需 HTTPS、正式认证、[Turnstile](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/) 站点与服务端密钥、合适的发信配置。真实生成使用独立 Luee 项目密钥和供应商侧支出上限。测试环境不能使用正式 Stripe 密钥。消费流水、个人数据访问和注销由客服按核实的身份处理。
- 每天用只读角色执行报表，核对 Stripe、Luee 账单及 Neon 配额。预算以美分、UTC 日月、每请求保守上限预留，不能替代供应商硬上限。数据库、生成或支付异常时把 `MAX_IMAGE_CENTS` 调为 0 后重新部署，保留支付回调和对账权限。恢复后从 Stripe 重发遗漏事件，按业务订单只入账一次。拒付或部分退款进入人工复核，全额退款自动冲销，已消费次数可能造成负余额。
- 结果不明时先核对提供方账单、私有桶和任务，禁止自动再发。确认没有图片、没有在途任务后，仅管理员可在受控终端用 `DATABASE_URL` 指向对应库，运行 `node scripts/return-credit.mjs 任务UUID billed` 退回次数并保留成本，或将最后参数改为 `unbilled` 释放已确认无扣费的预留。操作单独留存审批与原因。成功任务不能走此流程。发生故障时优先保全支付和任务记录，恢复后复核再开放新业务。
- 上线前另需验证生产域、供应商限额、真实支付退款链路、数据备份恢复以及费用告警。未实施自动定时对账、生产报警或自动退款。
