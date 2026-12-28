"""Overlapping visual themes. Existing series and style= filters stay intact."""

# Each topic has a bilingual label, short introduction, curated examples and
# exact style/tag matches for future releases. Never infer a tag from alt text.
TOPICS = {
    "quiet-nature": (
        ("Quiet nature", "静谧自然"),
        (
            "Look across mountain ridges and open water. Broad skies leave room for a clock on the unfolded screen.",
            "从山脊到海面，开阔的天空为内屏时钟留出空间。可以打开锁屏预览，比较远近层次。",
        ),
        "mist-03 mist-07 wp-261204-solstice",
        "nature landscape forest mountain lake sea snow",
    ),
    "minimal": (
        ("Minimal", "极简留白"),
        (
            "A few clear forms against open space. Compare how a single ridge, fold or arc sits beside the centre crease.",
            "用一道山脊、一处折面或几条弧线勾勒画面。展开预览，看看留白在折痕两侧如何分布。",
        ),
        "paper-04 mist-02 mist-07 paper-07 paper-06 mist-09",
        "minimal negative-space",
    ),
    "dark-texture": (
        ("Dark textures", "深色质感"),
        (
            "Small highlights reveal depth in dark surfaces. Try a light clock to see where the brightest edges fall.",
            "深色表面由细微的反光勾出层次。试试浅色时钟，留意高光是否与数字重叠。",
        ),
        "mineral-03 mist-05 mist-10 paper-03",
        "dark graphite obsidian",
    ),
    "geometry": (
        ("Geometric", "抽象几何"),
        (
            "Follow precise steps, repeated curves and angular facets across the two halves of the inner display.",
            "从重复的弧线到分明的切面，这些构图用几何形状串联内屏左右两侧。",
        ),
        "paper-02 paper-04 paper-06 paper-07 paper-08 paper-09 mineral-03 mineral-05 mineral-09",
        "geometric geometry architecture",
    ),
    "warm-light": (
        ("Warm light", "暖色光影"),
        (
            "Sunset orange, coral and soft gold, from the first light on snow to the last glow on the sea.",
            "从雪峰初照到海面落日，比较橙红、珊瑚色和浅金色在不同材质上的明暗变化。",
        ),
        "wp-261204-solstice mist-04 paper-02 paper-05 paper-09 mineral-08 wp-261202-strata",
        "sunset amber orange coral gold",
    ),
    "cool-tones": (
        ("Cool tones", "蓝绿冷调"),
        (
            "Cool greens, teal and indigo link pine forests, folded paper and the veins of stone.",
            "松林、折纸和石纹里都能找到冷调的蓝绿。对照浅色雾气与深色纹理，挑选适合桌面图标的背景。",
        ),
        "paper-01 paper-03 paper-06 paper-08 paper-10 mineral-02 mineral-06 mist-03 mist-06 mist-08",
        "teal blue green jade indigo",
    ),
}


def topics_for(row):
    tags = {row.get("style", ""), *(t.casefold() for t in row.get("tags", []))}
    return [
        key
        for key, (_, _, examples, terms) in TOPICS.items()
        if row["id"] in examples.split() or not tags.isdisjoint(terms.split())
    ]
