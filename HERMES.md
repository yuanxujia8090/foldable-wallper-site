# 本地壁纸生产和发布

Hermes 负责调度两个独立的普通脚本，全程不调用模型。原来的 ComfyUI 活动单独保留，[旧批次巡检](scripts/hermes_status.py)只用于排查旧记录。新队列不会读写旧素材。

## 日常操作

在仓库根目录运行，使用带 [绘制依赖](studio/requirements.txt) 的 Python 3.10+。需要 cwebp、Git、Node、可访问此仓库的 SSH 身份和已登录的 gh。首次安装可在独立 Python 环境运行 `python3 -m pip install -r studio/requirements.txt`。

```sh
python3 studio/queue_art.py daily
python3 studio/queue_art.py review
open "$HOME/.local/state/unfoldpaper/review.html"
```

查看折痕和时钟，再点原图检查细节。只批准确认可在公开仓库发布的编号。下列 ID 由审片页复制。

```sh
python3 studio/queue_art.py approve "$ID"
python3 studio/release.py
```

最后一条在临时目录预演。添加 `--submit` 才会从远端 main 创建隔离副本、构建并推送到 studio/ 开头的分支、创建 PR。脚本没有合并权限操作，也不会推送 main。PR 分支和预览链接可公开访问。仅在确认允许公开后批准。

| 上海时间 | 入口 | 行为 |
|---|---|---|
| 07:00 | `studio/queue_art.py daily` | 以日期作种子轮换 4 种风格与 3 台设备。当天重复执行复用原文件。积压 12 件待审时停产 |
| 12:00 | `studio/release.py --submit` | 无合格作品时跳过。每天最多创建 1 个单图 PR。已有 studio PR 开放时等待，人工合并后才会发布 |

本机使用 `~/.hermes/scripts/unfoldpaper-{draw,release}.sh`，以 `--no-agent --deliver local --timezone Asia/Shanghai --catch-up off` 调度。登录后由 Gateway 执行，Mac 需要保持可运行。运行副本在 `~/.local/state/unfoldpaper/runtime`，由本站 studio 代码与 public/config/devices.json 组成。更新脚本后需同步此副本。用 `hermes cron list` 查看任务，`hermes cron runs` 查看执行记录，`hermes cron pause <ID>` 暂停。

新发布的原图文件名包含机型、英文标题、作品 ID 和内容哈希，下载名省略哈希。已上线原图保留原地址。合并发布脚本改动后再同步本机运行副本的 `studio/release.py`，无需修改调度或重新审核候选图。

## 艺术方向与质量红线

| 配方 | 绘制方式 | 审查重点 |
|---|---|---|
| ranges | 多尺度山脊与雾层 | 远近关系自然，日轮不贴山脊，渐变无断层 |
| strata | 纸层曲面、切边高光和遮蔽 | 纸边连续，阴影方向统一，色块过渡有层次 |
| silk | 相位叠加与细丝光带 | 深色区域有层次，缩小后无明显摩尔纹 |
| solstice | 平涂版画、海平面与水面高光 | 太阳反光和水平线对齐，留白干净 |

手动试做可执行 `python3 studio/queue_art.py draw strata pura-x-max 812345`。新 ID 不得复用旧图。按设备原生画布绘制，保留种子和配方。不同种子也可能构图相近，不能只凭文件不同判断质量。

**程序拦截**　单帧不透明 RGB WebP，尺寸严格匹配所选机型横向内屏，不超过 8 MiB，禁止 EXIF、XMP。缩小采样后，RGB 的 1% 至 99% 分位跨度不低于 0.16，线性亮度标准差不低于 0.018。顶部时钟区域的对比度第 10 百分位不低于 3∶1。以上为本站初始阈值。对比本地候选，完全相同或 256 位差异哈希距离不超过 10 时拦截。资产与审核清单分别绑定摘要，改动后需要重审。

**人工一票否决**　出现水印、品牌仿冒、侵权素材、文字残片、明显锯齿或色带、失焦、折痕切断主体、时钟不可读、双语描述失真、与近期作品缺乏可辨差异时均不批准。检查整图、100% 细节、缩略图和锁屏模拟。设备适配按尺寸推算，手动检查系统二次裁切。

## 发布和恢复

- 原图和四档预览随 PR 一起提交。原图位于 public/originals，文件名包含摘要。旧图继续使用 R2。站点构建核对原图哈希和预览存在性。新图无需在审查前写入公开对象存储。
- 每次写操作通过同一把文件锁串行化。待审和回执保存在 `~/.local/state/unfoldpaper/candidates/<ID>/`。审核授权为 approved.json，PR 回执为 pr.json。当天上限由 release-日期.json 记录。PR 回执只表示已提交。关闭的 PR 不自动重开，若需要修改，重新审图并使用新编号。
- 网络中断后用同一编号重跑。已有分支需核对 Git 树。清单时间以外的差异会阻止覆盖。不要强推。主分支尚未包含新版脚本时，定时提交会停止。
- Cloudflare Pages 绑定本仓库，生产分支 main，输出目录 public。PR 生成预览。人工合并后 Pages 自动部署。核验 /、/zh/、双语详情、专题、原图、四档预览、sitemap 和清单 ID。不要再并行运行 Wrangler 直推。
- 失败时核对 GitHub 检查和 Pages 部署记录，必要时回滚到上一成功部署并用修复 PR 恢复源文件。下架要同步删除公开的本地原图及预览，Git 历史仍可能保留文件。

```sh
./scripts/smoke_local.sh
python3 -B -m unittest discover -s studio
```
