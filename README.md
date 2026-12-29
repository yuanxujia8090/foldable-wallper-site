# Unfold Paper

面向折叠屏的静态壁纸站。英文首页在 `/`，简体中文首页在 `/zh/`。Cloudflare Pages 直接托管 `public/` 和预览图，历史原图由 Cloudflare R2 提供，新程序绘制的原图随 Pages 部署。独立仓 `yuanxujia8090/foldable-wallper-site`，Aaron 自管 Cloudflare，不合入 ZKK666/website。

## 本地开发

```sh
python3 scripts/build_pages.py
./scripts/smoke_local.sh
python3 scripts/preview.py
```

打开 http://127.0.0.1:8765/zh/ 。生成与预览只需 Python 3.10+ 标准库，冒烟检查还需要 Node.js。图片来自图床。若当前域名没有图床 CORS 授权，下载失败后可从提示中打开原图另存。无需配置密钥即可预览。

## 页面来源

- `scripts/build_pages.py` 读取数据、校验并写出完整页面。`--check` 只检查同步状态。修改数据、文案或模板后要重新构建，部署时包含所有新增和删除的页面。
- `scripts/pages.py` 生成首页、单张页 `/w/{id}/`、系列页 `/series/{series}/`、参考机型页 `/devices/iphone-duo/`、关于、隐私和版权页。每一页都有对应的 `/zh/` 版本。空系列不生成页面。顶层 `404.html` 用于未知路径。
- `scripts/content.py` 保存双语系列定义和说明文案。`public/site.css`、`public/icons.svg`、`public/app.js`、`public/wallpapers.js` 为共享资源。
- 修改 `site.css`、`app.js`、`wallpapers.js` 或 `detail.js` 后，运行 `python3 scripts/build_pages.py` 并一并提交更新的 HTML。构建器按每个文件的内容生成 `?v=…` 版本号，未改动的文件继续复用缓存。`--check` 会检查页面是否仍引用旧版本。
- 首页从内嵌的 `#app-data` 读取已发布条目，不在运行时请求清单。无脚本时仍可浏览详情页与原图。预览地址可带 `?wallpaper=paper-03`。
- 图库支持中英混搜，用空格分隔的词必须全部命中同一张壁纸。试用 `/zh/?q=mist+松&series=mist&device=galaxy-z-fold8#library`。机型筛选与专题共用入选规则。切换语言保留查询，旧的 `?style=dark` 仍可用。
- `public/config/site.json` 的 `origin` 控制 canonical、语言链接、分享链接、robots 和站点地图。`featured` 控制预览条开头的顺序，首个可用条目兼作首页分享图。`gallery_order` 控制同日图片顺序，新批次优先。`dark_clock` 指定使用深色时钟的亮图。
- `public/config/devices.json` 是内屏参考画布，机型专题只列出双边分辨率充足、居中裁切损失不超过 8% 的折叠屏图片。模拟器不代表真机验证结果。

## 搜索与引用

- `scripts/discovery.py` 按实际页面路径生成站点、页面、列表、面包屑和单图的 JSON-LD。单图的尺寸、格式、原图 URL 和授权说明均来自对应页面的数据。
- 单图结构化数据标注发布方和授权咨询入口。选编作品不推断作者或版权归属。图库卡片使用带原生懒加载的缩略图，首屏横向预览条仍按可见区域加载。
- 首页的系列入口、内屏适配问答、详情页描述和使用条款直接写入 HTML。修改图库和授权政策后同步检查中英文内容。
- `sitemap.xml` 收录两种语言的规范页面，并为每个单张页列出原图。`llms.txt` 是可选的双语阅读目录，随系列和机型页增减自动更新。查询参数只用于恢复浏览状态。
- `lastmod` 使用 YYYY-MM-DD。新增作品取清单的 `created_at`，替换原图或实质修改文案时在该条目写入 `updated_at`。首页、系列和机型专题取各自已发布作品的最新日期。构建时间、文件时间和资源版本不参与计算。
- 修改页面正文、结构化数据或下架作品时，在 `public/config/site.json` 的 `page_updates` 记录受影响页面的实际修改日。两种语言共用相对路径，空字符串表示首页，`w/` 表示所有详情页的共同变更，单页用 `w/作品ID/`。没有可信日期时省略该标签。
- 发布后核对 `/robots.txt`、`/sitemap.xml`、`/llms.txt` 和代表性单张页，确保主域与图片域均可被访问。

## 发布与维护

日常发布按 [Hermes 操作手册](HERMES.md) 走审图、PR 和 Pages 自动部署。界面改动遵循 [设计规范](DESIGN.md)。下方 R2 流程用于维护已有资产。

## 旧图床与手工发布参考

### 1. Cloudflare R2

1. 确认使用已有 bucket `foldable`。
2. 开启 **Public access**（R2.dev subdomain 或自定义域）。
3. 建 API Token：Object Read & Write，记下 Account ID / Access Key / Secret。

### 2. 填环境变量

```bash
cp .env.example .env
# 编辑 .env：R2_ACCOUNT_ID R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY R2_BUCKET R2_PUBLIC_BASE_URL
```

`R2_PUBLIC_BASE_URL` 示例：`https://pub-xxxx.r2.dev`（无尾斜杠）。

### 3. 依赖

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 4. 发布一张样图

```bash
# 先看计划（无密钥也可）
.venv/bin/python scripts/publish.py --dir /path/to/out --dry-run

# 真上传 + 写 JSON（需 .env）
.venv/bin/python scripts/publish.py --dir /path/to/out --status published
# 或指定单张 id/标题
.venv/bin/python scripts/publish.py --dir /path/to/out --id mvp1-mock-llm-01 --title "Mock LLM 01"
```

幂等：同 id 覆盖 R2 对象与 JSON 行，失败可重跑。

上传并写入清单后，补充双语文案，再运行以下命令。

```sh
./scripts/prepare_previews.sh
python3 scripts/build_pages.py
./scripts/smoke_local.sh
```

第一步需要 curl 和 cwebp（macOS 可通过 `brew install webp` 安装）。脚本从 img.unfoldpaper.com 读取已发布的大图，在 `public/previews/` 生成 240、480、800、1280 像素宽的 WebP 图片，已存在的文件会跳过。请随页面一起提交。文件名包含原图 URL 的摘要，替换图片时使用新 URL。下架时一并移除对应的预览文件。缺少本地预览时，页面会沿用清单中的图片地址。详情页用 240 像素小图展示系列，主图和放大视图按显示尺寸选择预览图。打开原图、下载和图片站点地图始终指向原图。

详情页支持方向键、左右滑动或点击缩略图切换同系列壁纸，点击主图进入大图模式，再次点击可放大两倍，Esc 退出。每张图都有独立地址，关闭 JavaScript 仍可通过链接浏览和下载。

### 5. 部署 Pages

Cloudflare Pages 跟踪本仓 `main`，输出目录为 `public`。先看 PR 预览，再合并发布。当前构建命令留空时，图库、题字和 PNG 导出可用，账号、付费和 AI 生图关闭。

要联调账号，按[联调手册](plans/0.0.10/integration.md)安装依赖、运行 `npm run build:api` 并配置隔离的测试环境。本机体验可用 `npm ci` 和 `npm run demo`，演示只连接本机临时 PostgreSQL。

部署后确认 `public/config/site.json` 的 `origin` 是真实域名（`robots.txt` 与 `sitemap.xml` 都由它生成，不要手改这两个文件）。

### 6. 冒烟清单

| 检查 | 期望 |
|------|------|
| 浏览器打开某条 `cdn_url` | R2 公开 URL 直接出图 |
| `GET /data/wallpapers.json` | 含该条且 `status: published` |
| 首页列表 | 该条可见；`wp-draft`（unlisted）不可见 |
| `GET /privacy/` `GET /copyright/` `GET /robots.txt` | 200 |

无 R2 密钥时本地冒烟：

```bash
./scripts/smoke_local.sh
python3 scripts/preview.py
```

## 壁纸数据

`public/data/wallpapers.json` 中发布项需要唯一的安全文件名式 ID、标题、正整数宽高和 HTTPS 图片地址。优先使用 `img.full`、`img.preview` 和 `img.thumb`，兼容单个 `cdn_url`。每个条目都可以设置英文 `alt`、风格 `style`、`tags` 和 `series`（`mist`、`paper`、`mineral`）。未归类条目仍有单张页。预览条只收录 `ratio: foldable`。中文标题、描述和搜索词按 ID 在 `public/data/wallpapers.zh-Hans.json` 中配置。

只有 `published` 或省略状态的条目会出现在生成页。下架后重新构建会删除带生成标记的旧详情页，并更新关联推荐与站点地图。公开清单和 R2 对象仍可能可访问，下架不提供访问控制。

## PR / 分支说明

空仓首次可直接推 `main`（本 V1 即如此）。若走 PR：分支 `feat/v1-publish`，**draft** PR，描述写清「独立仓、Aaron 自管 CF，勿碰 website」。

## 运维 / 上线

- [本地 Hermes 生图、审图与定期发布方案](./HERMES.md)（含只读巡检和故障恢复）
- **首次上线操作手册：** [LAUNCH.md](./LAUNCH.md)（含未完成清单）
- 日常运维：[OPS.md](./OPS.md)
- 访客冒烟：[SMOKE.md](./SMOKE.md)

## 一句话壁纸与账号

中英文制作页为 `/maker/` 和 `/zh/maker/`。图库配图、拖字、字体与 PNG 导出无需登录。新增可排字背景先在 `scripts/lettering.json` 标注意象、机型裁切后的排字区和样式，运行原有生成器。未标注的新壁纸不会自动加入制作页。

有 Node 22、Chrome、Python 3 和 PostgreSQL 16 命令行工具的本机，运行 `npm ci`、`npm test`、`npm run test:browser`。用 `npm run demo` 打开本地演示。测试用户只在演示进程中有效。正式服务未配置时隐藏登录、支付和生成入口。

[接入 Neon、Stripe 和私有 R2](plans/0.0.10/integration.md) · [设计取舍](plans/0.0.10/design-decisions.md)
