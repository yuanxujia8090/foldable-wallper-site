"""Editorial copy in English and Simplified Chinese, in that order."""

SERIES = {
    "mist": (
        ("Mist Mountains", "雾山"),
        (
            "Clouds and low light soften the edges of distant ridges, pine forests and rocky shores.",
            "云雾沿山脊、松林和石岸游走，远处的轮廓渐渐淡去。",
        ),
    ),
    "paper": (
        ("Paper Layers", "层叠纸艺"),
        (
            "Cut edges, folded paper and soft shadows turn flat sheets into waves, steps and canyons.",
            "纸张经过裁切与折叠，在柔和的光影里变成波浪、阶梯与峡谷。",
        ),
    ),
    "mineral": (
        ("Dark Mineral", "暗色矿石"),
        (
            "Slivers of light reveal crystal faces, fine veins and rough textures in dark stone.",
            "微光落在深色岩石上，照出晶面、矿脉与粗糙的纹理。",
        ),
    ),
}

STYLES = {
    "nature": ("Nature", "自然"),
    "dark": ("Dark", "暗色"),
    "abstract": ("Abstract", "抽象"),
    "minimal": ("Minimal", "极简"),
}

INFO = {
    "about": (
        ("About", "关于"),
        (
            "Unfold Paper is a collection of wallpapers for the inner screen of a foldable phone. Explore mountain mist, the edges of layered paper and the fine veins in dark stone. Try an image with a clock, then move the hinge to see how the composition sits across the centre of the screen.",
            "Unfold Paper 为折叠屏手机的内屏挑选壁纸。你可以浏览云雾中的山峦、层叠的纸艺和暗色矿石，打开锁屏时钟，再拖动折叠滑杆，看看画面的主体与屏幕中线、时间文字的位置关系。",
        ),
        (
            "We generate or select images for this collection and publish a description and pixel dimensions with each one. Download the original file for personal, non-commercial use on your own devices. You can browse, preview and download the collection without an account. For other uses or questions about an image, please contact us.",
            "站内图片由我们生成或挑选，每张都附有画面描述和文件尺寸。浏览、预览和下载都无需注册。你可以把原图下载到自己的设备上，作为个人非商业用途的壁纸。如需了解其他用途或反馈图片问题，欢迎来信。",
        ),
    ),
    "privacy": (
        ("Privacy", "隐私说明"),
        (
            "Browsing, text layout and downloading gallery art require no account. We do not sell personal data.",
            "浏览、排字和下载图库壁纸无需登录。我们不出售个人数据。",
        ),
        (
            "Where enabled, email login uses Neon. A session cookie lasts up to 7 days. We associate orders, credits and generation records with your account. Stripe processes checkout. We do not receive your card number.",
            "开通账号服务后，邮箱登录由 Neon 提供，会话 Cookie 最长保留 7 天。订单、次数和生成记录关联到账号。收银台由 Stripe 提供，本站不接收卡号。",
        ),
        (
            "Gallery lettering stays in the editor. Confirming AI generation sends the quote and style to Luee. Private results are available for 24 hours. Cloudflare may verify challenges to prevent abuse. Contact us for data access or deletion requests.",
            "图库题字在编辑器内完成。确认 AI 生成后，原句和风格会发送给 Luee。私人背景可取回 24 小时。Cloudflare 可能进行防滥用验证。如需访问或删除数据，请联系我们。",
        ),
        (
            "Saved wallpaper IDs stay in this browser’s local storage. We do not receive your list. Clearing site data removes it.",
            "收藏的壁纸编号仅保存在当前浏览器的本地存储中，本站不接收收藏清单。清除站点数据会移除收藏。",
        ),
        (
            "Cloudflare Pages may record standard hosting logs, including IP address, user agent and request path.",
            "Cloudflare Pages 可能记录常规访问日志，包括 IP 地址、浏览器标识和请求路径。",
        ),
        (
            "If you contact us by email, we use your address only to reply.",
            "如果你通过邮件联系我们，我们仅使用你的邮箱地址回复来信。",
        ),
    ),
    "copyright": (
        ("Copyright", "版权说明"),
        (
            "Unless a listing says otherwise, images are generated or selected for personal wallpaper use. You may download them for personal, non-commercial use on your own devices.",
            "除非单张壁纸另有说明，本站图片均为个人壁纸用途而生成或挑选。你可以下载并在自己的设备上用于个人非商业用途。",
        ),
        (
            "Do not redistribute the gallery as a competing product, scrape the CDN at scale, or misleadingly claim that AI-assisted work is entirely human-made.",
            "请勿将图库再分发为竞争产品、批量抓取图床，或将 AI 辅助创作的作品误称为纯人工创作。",
        ),
        (
            "For other uses, email us with the wallpaper link and your intended use to ask about permission. You can also send copyright or takedown requests.",
            "如需用于其他场景，请将壁纸链接和用途发至下方邮箱，咨询授权。版权或下架请求也可发送至该邮箱。",
        ),
    ),
}

# Observations from the landscape previews. Keep the clock colour in sync
# with the simulator. New releases without a note use the general clock tip.
LOCK_SCREEN = {
    "mineral-01": (
        "Keep a {clock} clock high enough to leave the thin rim of the shard visible.",
        "把{clock}时钟放高些，留出黑曜石顶部那一圈细亮的轮廓。",
    ),
    "mineral-02": (
        "The blue veins meet below centre. A {clock} clock fits in the black upper left corner.",
        "蓝色矿脉在中线偏下交汇，左上角的黑色空隙适合放{clock}时钟。",
    ),
    "mineral-03": (
        "Set a {clock} clock to the left of the bright tips that rise just past the fold.",
        "银亮的尖端探出折痕右侧，{clock}时钟可以放在左上方。",
    ),
    "mineral-04": (
        "The red seam crosses the fold halfway up. Leave a {clock} clock above it on the left.",
        "红色裂纹从画面中央穿过折痕，左上方的暗部适合放{clock}时钟。",
    ),
    "mineral-05": (
        "The crystals fill the lower half, leaving a wide black band for a large {clock} clock.",
        "晶针集中在下半屏，上方的黑色横带能容下大号{clock}时钟。",
    ),
    "mineral-06": (
        "Place a {clock} clock above the flat top of the stone so it clears the silver ledges.",
        "把{clock}时钟放在平整的岩石顶面上方，避开一层层银色亮边。",
    ),
    "mineral-07": (
        "Try bold {clock} digits against the fine ridges that run across both halves.",
        "细密斜纹铺满两侧屏幕，选粗一点的{clock}数字更容易看清。",
    ),
    "mineral-08": (
        "A {clock} clock near the top leaves the fork in the gold vein visible just right of the fold.",
        "金色矿脉在折痕右侧分叉，把{clock}时钟放在靠上的位置，能看清整个分岔。",
    ),
    "mineral-09": (
        "The tallest purple points sit right of centre. Try a {clock} clock over the empty left side.",
        "最高的紫色晶尖偏右，左上方留给{clock}时钟。",
    ),
    "mineral-10": (
        "Light catches the upper left edge of the pebble. Set a {clock} clock above its darker right half.",
        "卵石左上缘最亮，右半边较暗，上方适合放{clock}时钟。",
    ),
    "mist-02": (
        "Two rows of peaks straddle the fold. Put a {clock} clock in the pale sky above the higher row.",
        "两排山峰分布在折痕两侧，{clock}时钟放在第一排峰顶上方的浅色天空里。",
    ),
    "mist-03": (
        "Centre a {clock} clock in the mist between the two banks of pines.",
        "两侧松枝向中间伸展，居中的{clock}时钟刚好落在谷口白雾里。",
    ),
    "mist-04": (
        "Keep a {clock} clock in the cool grey sky to leave the strip of peach light across both screens.",
        "把{clock}时钟留在灰蓝色天空里，两侧雪峰上的粉橙色晨光就能连成一线。",
    ),
    "mist-05": (
        "The tiny moon sits almost on the fold. Try a {clock} clock to one side and check the moon in the fold preview.",
        "小月亮几乎落在折痕上。把{clock}时钟移到一侧，折叠预览时留意月亮是否还看得见。",
    ),
    "mist-06": (
        "A {clock} clock reads best in the high mist, clear of the green slope rising from the left.",
        "左侧青坡起伏，{clock}时钟放在山顶上方的浅雾里更清楚。",
    ),
    "mist-07": (
        "Line up a wide {clock} clock with the flat summit. The fold runs through the middle of the plateau.",
        "折痕穿过平顶山中部，横排的{clock}时钟可以和山顶上下对齐。",
    ),
    "mist-08": (
        "The stream bends across the fold near the bottom. Keep the {clock} clock above the distant valley.",
        "溪流在屏幕下方拐过折痕，把{clock}时钟放在远处谷口上方。",
    ),
    "mist-09": (
        "A low shoreline leaves room for a tall {clock} clock without covering the wet stones.",
        "石岸贴近屏幕下沿，纵向排列的{clock}时钟也能避开湿润的岩石。",
    ),
    "mist-10": (
        "Leave a gap between the {clock} digits and the summit just to the right of the centre crease.",
        "山尖紧挨折痕右侧，往上挪一点{clock}时钟，给山峰留出空隙。",
    ),
    "paper-01": (
        "Use the pale strip above the first turquoise crest for a {clock} clock.",
        "第一道青绿波峰偏左，沿着浪尖上方的浅色横带放置{clock}时钟。",
    ),
    "paper-02": (
        "The fold bisects the rings. Try a small {clock} clock in the ivory centre to keep the circles intact.",
        "折痕平分纸环，小号{clock}时钟放进象牙白的圆心，能保留完整的圆环。",
    ),
    "paper-03": (
        "Keep the winding channel in view by placing a compact {clock} clock in the pale opening at the top.",
        "峡谷沿着折痕蜿蜒向下。把小号{clock}时钟放在顶部浅蓝色的开口处。",
    ),
    "paper-04": (
        "Align a {clock} clock with the base of the fan where the pleats meet the centre crease.",
        "扇骨在折痕下端收拢，把{clock}时钟放在扇轴正上方。",
    ),
    "paper-05": (
        "The orange ribbons cross below the clock area. Keep the {clock} digits above the highest loop on the left.",
        "左侧纸带拱得最高，{clock}时钟放在弧顶上方，能看清纸带交叠的位置。",
    ),
    "paper-06": (
        "The steps climb to the right of the fold. Balance them with a {clock} clock in the open upper left.",
        "阶梯向折痕右侧升高，左上角的薄荷色空白可以放{clock}时钟。",
    ),
    "paper-07": (
        "The pale gap narrows at both ends. A wide {clock} clock fits in the middle between the curves.",
        "两端的纸弧逐渐收拢，中间的浅色空隙最宽，适合放横排{clock}时钟。",
    ),
    "paper-08": (
        "The small blue window sits just right of the fold. Place a {clock} clock on the white margin to the left.",
        "蓝色小窗落在折痕右边，左侧白色边距可以放{clock}时钟。",
    ),
    "paper-09": (
        "The rings fade towards the lower right. Try a {clock} clock there to leave the sharper arcs in view.",
        "圆环往右下方逐渐变淡，{clock}时钟放在那里，能避开左边清晰的纸边。",
    ),
    "paper-10": (
        "The blue branches spread below the fold line’s midpoint. Try a {clock} clock over the pale upper right.",
        "蓝色支流从折痕中部向下散开，右上方的浅色区域适合放{clock}时钟。",
    ),
    "wp-261202-strata": (
        "Place a {clock} clock over the ivory layers on the left, away from the red arch on the right.",
        "红色拱顶偏右，{clock}时钟可以放在左上方的象牙白纸层上。",
    ),
    "wp-261204-solstice": (
        "The sun and its reflection stay on the left. A {clock} clock fits in the sky between the sun and the headland.",
        "太阳和倒影都在左半屏，落日和右侧山岬之间的天空适合放{clock}时钟。",
    ),
    "wp-2026122800-headland": (
        "The pine sits near the left edge. Keep a {clock} clock above the open water and check the tree when zooming in.",
        "松树紧靠左边缘，{clock}时钟可以放在水面上方。放大裁切时留意树冠是否完整。",
    ),
}
