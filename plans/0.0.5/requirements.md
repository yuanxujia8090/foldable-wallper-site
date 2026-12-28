# 0.0.5 · 已抓取但未收录的页面

2026-12-28 · 已实现，待观察收录 · [需求索引](../README.md)

## 用户目标与已明确需求

根据 unfoldpaper.com 的 2026-12-28 Search Console 导出，优化 “Crawled - currently not indexed” 涉及的页面。此次排查覆盖全站多种页面，延续 [0.0.4](../0.0.4/requirements.md) 的详情页工作。

## 导出与线上核对

来源为 `unfoldpaper.com-Coverage-Drilldown-2026-12-28`。Metadata.csv 的范围是所有已知页面。Chart.csv 只有 12 月 25 日一个数据点，无法判断趋势。Table.csv 中 65 个网址最后抓取于 12 月 26 日，另一个为 27 日的 `/zh/w/mineral-10/`，全部早于 28 日的详情页改版。

| 页面类型 | 英文 | 简中 | 合计 |
| --- | ---: | ---: | ---: |
| 壁纸详情 | 24 | 26 | 50 |
| 机型目录及专题 | 3 | 4 | 7 |
| 系列 | 2 | 3 | 5 |
| 版权、隐私、关于 | 1 | 3 | 4 |
| 合计 | 30 | 36 | 66 |

12 月 28 日通过普通 HTTP 客户端逐项核对。66 个网址都返回 200，均出现在站点地图中。robots.txt 允许抓取，响应头及页面未见禁止索引的规则。各页 canonical 指向自身，en、zh-Hans 和 x-default 链接符合语言路径。样本内标题和 meta description 各有 66 种。50 个详情页对应 28 张作品，其 28 个主预览和 28 个原图地址的 HEAD 请求均返回 200 和 image/webp。

[Google 的索引状态说明](https://support.google.com/webmasters/answer/7440203?hl=en)指出该状态本身不能证明网站有故障。上述结果只反映当前公开响应，无法还原抓取当日 Googlebot 的判断。

## 本轮实施选择

参考 [Google 图片搜索指南](https://developers.google.com/search/docs/appearance/google-images) 中关于图片附近正文的建议，优先处理 62 个图库相关网址。保留 4 个信息页的正文与收录设置。

- 原有详情页的时钟提示只有深、浅两种。按 32 张在架作品的横向预览分别写了双语位置建议，随系列切图同步。新作品没有专属文案时仍按配置提示颜色。更换图片后需复查 `scripts/content.py` 中对应的 `LOCK_SCREEN` 条目。
- 系列页直接显示标题和选图建议，触屏用户无需悬停。机型目录对比免裁切数量。机型专题按原始像素估算单边裁切量，同尺寸图片合并说明。以 5340 × 3756 原图为例，Galaxy Z Fold8 左右各裁约 182 px，Pura X Max 各约 15 px，iPhone Duo 等比铺满。实际效果还受系统缩放影响。
- 沿用现有 URL、语言关系、原图下载和站点地图规则。更新系列与机型页的编辑日期，详情页已有当日日期。

## 验证与待定问题

本地运行 `./scripts/smoke_local.sh`，检查 104 个构建输出、Python 测试和前端搜索与下载逻辑。复查清单中全部 66 个网址。Chrome 在 360、390、768、1024、1440 px 下检查两种语言各 10 个页面，另测键盘换图、后退、规范链接同步和无脚本浏览。

建议上线后在 Search Console 先检查 `/zh/w/mineral-10/`、`/w/mist-05/`、`/series/paper/` 和 `/zh/devices/galaxy-z-fold8/`。记录最后抓取日期、Google 选择的规范网址与索引状态。等抓取日期晚于上线后，再按原清单统计已收录、仍未收录、尚未重抓和状态未知的网址。仅从报告中消失的 URL 需另查收录状态。
