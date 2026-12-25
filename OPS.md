# 运维一页（Unfold Paper）

首次上线步骤、域名核对与未完成清单见 [LAUNCH.md](./LAUNCH.md)。

## 下架一张图

默认保留 R2 对象。将清单状态改为 `unlisted`，重建并重新部署后，列表、详情、推荐及站点地图都会移除该条目。

```bash
.venv/bin/python scripts/publish.py --unpublish <id>
# 可选：连 R2 对象一起删
.venv/bin/python scripts/publish.py --unpublish <id> --delete-object
```

改完 JSON 后**两步**：先重建页面，再重新部署 Pages（或 Git push 触发）。

```bash
python3 scripts/build_pages.py
python3 scripts/build_pages.py --check
./scripts/smoke_local.sh
```

静态 HTML、robots 和 sitemap 由脚本管理。不要直接修改这些生成物。修改单张标题、描述、系列或图片地址时，更新 `public/data/` 中相应的英文清单和中文条目，然后重新构建。相同 ID 也会刷新。新增或删除的页面须一同部署。

## 重跑失败上传

`publish.py` 按 id 幂等覆盖。网络中断或半成功时，用**同一** `--dir` / `--id` 再跑一次即可。

```bash
.venv/bin/python scripts/publish.py --dir /path/to/out --id <same-id> --dry-run   # 先确认
.venv/bin/python scripts/publish.py --dir /path/to/out --id <same-id>
```

## Pages 部署

```bash
# 方式 A：Wrangler
npx wrangler pages deploy public --project-name=foldable-wallper-site

# 方式 B：Git 接入 CF Pages
# Dashboard → Pages → Connect to Git → yuanxujia8090/foldable-wallper-site
# Production branch: main；Output directory: public；Build command: （留空）
# 核对变更清单后提交并推送 main，避免夹带密钥或未发布素材。
```

## 本地预览

```bash
python3 scripts/preview.py
# http://127.0.0.1:8765/
```

## 密钥

`.env` 仅本机；已在 `.gitignore`。轮换 R2 Key 后更新 `.env`，旧 Key 在 CF 作废。

## 改 R2 CORS

仓里 `r2-cors.json` 是当前应生效的规则（主域 + `*.pages.dev` + 本机 8765）。改完适用就推上去，不要只在控制台改而不留档。

```bash
npx wrangler login
npx wrangler r2 bucket cors set <bucket-name> --file r2-cors.json
npx wrangler r2 bucket cors list <bucket-name>
```

核对：`curl -sI -H "Origin: https://unfoldpaper.com" <任一真图URL> | grep -i access-control`。
