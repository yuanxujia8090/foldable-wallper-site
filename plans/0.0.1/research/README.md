# 付费功能调研索引

[资料首页](../README.md) · [需求草案](../requirements.md)

调研采集于 2026-12-26，整理于 2026-12-28。以下沿用当时的商店页面、开源仓库和本地实验记录。价格可能因时间和地区变化，未据此推算成交量。两份 HTML 有部分相同竞品，样本数不宜相加。

## 原始报告与截图

| 原始资料 | 内容 | 快速看图 |
| --- | --- | --- |
| [头像与角色套装](paid-study-20261226.html) | 选角色、改名、换色、导出 PNG，附 9 个市场样本、单次交易成本示例和头像加购实验 | [桌面](screenshots/paid-study-desktop.png) · [手机](screenshots/paid-study-mobile.png) |
| [壁纸竞品与开源实验](wallpaper-lab-20261226.html) | 12 个产品、14 个开源项目及许可来源，可操作 31 张图的取景、配色和动态预览 | [桌面](screenshots/wallpaper-lab-desktop.png) · [手机](screenshots/wallpaper-lab-mobile.png) |
| [《山海来信》样片](../motion/index.html) | 静态与微动并排对照，切换屏幕和时钟。保留本地下载功能 | [外屏](screenshots/motion-cover.png) · [内屏](screenshots/motion-inner.png) |

## 历次报价为什么不同

下表是讨论过的独立假设。各行的商品内容不同，人民币和美元分别用于不同市场，均未开售。

| 讨论方向 | 当时的试价 | 想了解什么 |
| --- | --- | --- |
| 最近讨论的 Live Pairs | US$2.99 / 主题，买断 | 配套静态图、微动和同款头像作为一套商品，有没有人愿意付费 |
| 微动加价实验 | 静态 ¥9.90，增加外屏微动后 ¥14.90 | 同一主题、三种配色下，动态锁屏能否多卖 ¥5 |
| 头像加价实验 | 双屏 ¥9.90，加头像 ¥12.90。海外角色套装另提过 US$3.99 | 同角色、同名牌和配色下，额外三张头像值多少 |
| 纯风景包 | 8 组双屏构图，¥19.90 或 US$4.99 | 偏好风景的用户是否更看重数量和画风 |

如果想判断微动本身的价值，分档对照更容易解释。如果只想看整套商品能否卖出，单档买断需要说明的选项更少。跨市场比较前还需核对收款资格、固定费用和退款成本。

## 哪些竞品值得参考

| 参考产品 | 调研时看到的功能 | 对本项目的启发 |
| --- | --- | --- |
| [Flip Pairs](https://play.google.com/store/apps/details?id=com.alice51849.DuoWallpaperStudio) | 配对预览、可调焦点、免费样本、买断解锁 | 给用户一对样片试装，检查真实时钟遮挡 |
| [Glowtones](https://digisentials.gumroad.com/l/eggfk) | US$10 提供 24 款设计，每款含 5 种画幅 | 在购买前展示同一主题的不同构图 |
| [Hueloop](https://hueloop.app/) | 可免费编辑，付费提供更高规格导出和自定义尺寸 | 先让用户看清画面，再列出可获得的文件 |
| [intoLive](https://apps.apple.com/us/app/intolive-live-wallpapers/id1061859052) | 区分实况照片、动态壁纸和视频导出 | 分别说明文件格式和手机能设置的效果 |
| [FoldCover](https://play.google.com/store/apps/details?id=dev.squilo.foldcover) | 折叠前后画面呼应，另有原生铰链互动演示 | 双屏构图可在网页展示，连续铰链互动另行评估 |

## 取景与开源实验

[查看 93 组对照数据](crop-comparison.csv)。从两档预览图的原始实验结果整理，每行对应一张壁纸和一种外屏。偏移以输入图宽的百分比表示，负数向左，正数向右。最后一列为 1280px 输入图的五色样本。

- **取景**　[Smartcrop.js](https://github.com/jwagner/smartcrop.js) 2.0.5 在 31 张壁纸、3 个外屏比例、2 档尺寸下共给出 186 个取景框。1280px 档有 52/93 个框的中心偏离画面中心至少图宽的 10%。换成 480px 输入后，有 10/93 组的中心位置变化至少图宽的 10%。《余烬纸谷》在 Fold8 上相差 50.9%。这说明推荐位置可能随输入变化，最终构图仍需人工确认。
- **配色**　[Color Thief](https://github.com/lokesh/color-thief) 3.5.0 提取了 31 组五色样本。[Paper Shaders](https://github.com/paper-design/shaders) 0.0.84 在调研页中生成同色动态渐变。浏览器演示依赖 WebGL，视频样片另由本地绘图程序制作。
- **许可**　原始报告保留演示依赖的许可文本与项目来源。仓库许可初筛未覆盖每张图片、字体、模板和第三方依赖。尤其要单独查看 [DiceBear 各头像风格许可](https://www.dicebear.com/licenses/)。

## 机型与设置资料

尺寸采用当时的横向内屏和竖向外屏参考画布。三款机型均未完成真机验收。厂商链接供复核，具体功能需按机型、地区与系统版本查证。

| 机型与尺寸来源 | 内屏 / 外屏像素 | 还需验证 |
| --- | --- | --- |
| [Galaxy Z Fold8](https://www.samsung.com/uk/business/smartphones/galaxy-z/galaxy-z-fold8-lavender-256gb-sm-f971blvbeub/) | 2448 × 1848 / 1248 × 1972 | [三星视频壁纸设置](https://www.samsung.com/ca/support/mobile-devices/set-photos-or-videos-as-wallpapers-on-a-galaxy-device/) · 两块屏能否分设、实际裁切和唤醒播放 |
| [iPhone Duo](https://www.apple.com/iphone-duo/specs/) | 2670 × 1878 / 1398 × 2034 | [Apple 实况照片锁屏](https://support.apple.com/en-us/120734) · 核对可用于锁屏的实况照片交付方式，现有 MP4 样片未验证 |
| [HUAWEI Pura X Max](https://consumer.huawei.com/cn/phones/pura-x-max/specs/) | 2584 × 1828 / 1264 × 1848 | [华为壁纸设置](https://consumer.huawei.com/cn/support/content/zh-cn16098881/) · 分屏设置与自制动态文件支持需分别确认 |
