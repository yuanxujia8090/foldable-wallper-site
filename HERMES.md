# 本地壁纸生产和发布

## 每天如何审图

在 Mac 上双击项目根目录的 `审核壁纸.command`，浏览器会打开一个只监听本机的临时服务。终端窗口保持打开，闲置 12 小时后服务自行退出。重开入口即可继续。只看图片和切换预览不会批准发布。

1. 默认打开「今日入选」。此前尚未处理的作品保留在「历史待审」。用时钟和折痕模拟检查构图，再点大图看 100% 细节。对照中英文标题、描述和尺寸。箭头前为生成尺寸，后为导出尺寸。
2. 不满意时点「淘汰」，文件留在本地。满意时点「批准并发布」并确认。这会让原图、预览和双语页面进入公开的 GitHub 仓库，并授权合并这一张图的内容 PR。多张通过时按审批时间排队，上海时间每天最多一张。
3. 在「发布队列」和「提交记录」核对进展。只有生产清单、双语页面和原图哈希都匹配才显示「已上线」。已合并但仍等待部署时，稍后点「检查发布」。旧版 PR 只有历史提交信息。

| 上海时间 | Hermes 脚本 | 工作内容 |
| --- | --- | --- |
| 07:00 | `unfoldpaper-draw.sh` | 运行 `studio/daily.py`，本机 ComfyUI 串行生成最多 4 张，技术检查和偏好排序后最多选 2 张进入人工队列 |
| 07:20 | `unfoldpaper-review-open.sh` | 有待审壁纸时在本机打开审核页，错过后可在 4 小时内补跑 |
| 人工确认时 | `studio/review.py` | 有今日名额时尝试立即提交，按已批准的顺序处理 |
| 12:00 | `unfoldpaper-release.sh` | 运行 `studio/release.py --submit --auto`，取已批准库存，重试未完成提交并核验生产。无库存不发布 |

本机三条任务均为 `--no-agent`，时区为 Asia/Shanghai。生图和发布关闭补跑。Mac 需登录、保持唤醒、Hermes Gateway 运行。检查 `hermes cron list` 与 `~/.hermes/cron/output/`。任务没有获准作品时允许断更。信任范围只涵盖审核页确认的内容，代码和页面功能 PR 要由维护者合并。

## 本地生成与筛选

- 只访问 `127.0.0.1:8000`，离线时尝试打开 Comfy Desktop。用本机已安装的 Qwen Image 2.1 权重与手写提示词。每次等本机队列空闲，提交前保存工作流，按回执核对结果。没有外部生图、提示词润色或视觉模型调用。
- 16 个创作方向轮换，含水墨、建筑、插画和材质。源图 1792 × 1264，经居中裁切和 Lanczos 重采样导出到目标尺寸。放大不增加原始细节。保存之前去除工作流元数据。用户应核对细节与描述是否相符。
- 除下列技术门槛外，在本机从色彩分位、九宫格明暗、边缘密度等特征中找出每类评价最近的样本，按距离加权并考虑时钟、折痕附近的细节。初始记录来自本地盲选的 30 张参考，之后加入本站人工批准和淘汰结果。只用于相对排序。没有本地 `preferences.json` 时从已有历史和技术项开始。该方法不能识别侵权、水印、语义错误或所有生成瑕疵。
- 每天的记录位于 `~/.local/state/unfoldpaper/batch-YYYY-MM-DD.json`，素材、工作流、回执与落选原因在本地 `sources/<ID>/` 及批次记录中。技术检查通过但排序靠后的保留作备选。待审积压 12 张暂停。每批给生成预留 53 分钟，最后不足 10 分钟不开始下一张。
- 旧的独立 ComfyUI 活动和素材不变。程序绘制仍可手动用作备选。

## 安装与恢复

使用 macOS 上已有的 Hermes、Comfy Desktop、`~/miniconda3/bin/python3` 与 [绘制依赖](studio/requirements.txt)，以及 cwebp、Git、Node、此仓库的 SSH 身份和已登录的 gh。核对本仓库和现有任务指向后运行以下命令。安装器备份并更新运行副本、两个脚本入口和审图启动器，不创建新的定时任务。

```sh
./studio/install_local.sh
# 在项目根目录运行
open ./审核壁纸.command
```

安装器会同步 Hermes 脚本。首次配置审核提醒时，先用 `hermes cron list` 确认没有同名任务，再注册：

```sh
hermes cron create '20 7 * * *' --name unfoldpaper-review-open \
  --script unfoldpaper-review-open.sh --no-agent --deliver local \
  --timezone Asia/Shanghai --catch-up on --grace-minutes 240 --jitter-seconds 0
```

运行副本位于 `~/.local/state/unfoldpaper/runtime`。脚本会清除继承的 Python 路径，避免从其他解释器导入 Pillow。回滚时从安装器打印的 `before-sync.*` 目录恢复 runtime 和原有脚本，保留 candidates、审批记录与日回执。运行副本只含生产组件，离线发布预演应从完整的仓库运行。

- 同日重跑 `~/.hermes/scripts/unfoldpaper-draw.sh` 会复用已完成的批次。有提交回执时继续收取同一任务。只有不确定提交记录时先核对本地队列和历史，禁止盲目重提。审核页后台发布错误见 `~/.local/state/unfoldpaper/review.log`。
- 发布使用独立锁和隔离的 main 克隆。校验清单、图片、全部待提交路径、公开分支的树、PR 仓库和目标分支，按已核验的提交 SHA 合并。中断可重跑发布入口，不强推，不代合并其他 PR。分支不匹配、保护规则阻止合并或手动关闭 PR 时需人工检查。
- 生产入口为 Cloudflare Pages 的 main 分支，输出目录 public。不得另行 Wrangler 直推。上线异常可从 Pages 回滚，并用修复 PR 恢复源文件。Git 历史可能永久保留公开文件。

## 手动绘制与仅提 PR

```sh
python3 studio/queue_art.py review
open "$HOME/.local/state/unfoldpaper/review.html"
python3 studio/queue_art.py approve "$ID"
python3 studio/release.py
```

传统 CLI 的 approve 仅用于提 PR。最后一条在临时目录预演。明确需要手动提交时使用 `--submit`，不带 `--auto`。自动合并单独要求审核页写入与清单摘要绑定的 publish 决定。已淘汰、已提交和文件校验失败的作品不会再次自动发布。

## 艺术方向与质量红线

| 配方 | 绘制方式 | 审查重点 |
|---|---|---|
| ranges | 多尺度山脊与雾层 | 远近关系自然，日轮不贴山脊，渐变无断层 |
| strata | 纸层曲面、切边高光和遮蔽 | 纸边连续，阴影方向统一，色块过渡有层次 |
| silk | 相位叠加与细丝光带 | 深色区域有层次，缩小后无明显摩尔纹 |
| solstice | 平涂版画、海平面与水面高光 | 太阳反光和水平线对齐，留白干净 |

手动试做可执行 `python3 studio/queue_art.py draw strata pura-x-max 812345`。新 ID 不得复用旧图。程序图按设备原生画布绘制，保留种子和配方。不同种子也可能构图相近，不能只凭文件不同判断质量。

**程序拦截**　单帧不透明 RGB WebP，尺寸严格匹配所选机型横向内屏，不超过 8 MiB，禁止 EXIF、XMP。缩小采样后，RGB 的 1% 至 99% 分位跨度不低于 0.16，线性亮度标准差不低于 0.018。顶部时钟区域的对比度第 10 百分位不低于 3∶1。以上为本站初始阈值。对比本地候选，完全相同或 256 位差异哈希距离不超过 10 时拦截。资产与审核清单分别绑定摘要，改动后需要重审。

**人工一票否决**　出现水印、品牌仿冒、侵权素材、文字残片、明显锯齿或色带、失焦、折痕切断主体、时钟不可读、双语描述失真、与近期作品缺乏可辨差异时均不批准。检查整图、100% 细节、缩略图和锁屏模拟。设备适配按尺寸推算，手动检查系统二次裁切。

## 离线自检

```sh
./scripts/smoke_local.sh
python3 -B -m unittest discover -s studio
```

集成测试在临时目录用本地 Git 远端与模拟 GitHub、生产站响应，不会真实提交。
