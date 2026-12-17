import datetime
import json
import re
from bs4 import BeautifulSoup

# Series detection map
SERIES_MAP = {
    "18": "iPhone 18",
    "17": "iPhone 17",
    "16": "iPhone 16",
    "15": "iPhone 15",
    "14": "iPhone 14",
    "13": "iPhone 13",
}

# Sub-model normalization rules per series
SERIES_VALID_SUBMODELS = {
    "iPhone 13": [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro"), ("mini", r"(?i)mini")],
    "iPhone 14": [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro"), ("Plus", r"(?i)plus")],
    "iPhone 15": [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro"), ("Plus", r"(?i)plus")],
    "iPhone 16": [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro"), ("Plus", r"(?i)plus")],
    "iPhone 17": [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro"), ("Plus", r"(?i)plus")],
    "iPhone 18": [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro")],
}

# Capacity normalization rules (lookarounds support Chinese boundaries and standalone numbers)
CAPACITY_PATTERNS = [
    (re.compile(r"(?i)(?<!\d)2\s*(?:tb|t(?![a-zA-Z\d]))"), "2TB"),
    (re.compile(r"(?i)(?<!\d)1\s*(?:tb|t(?![a-zA-Z\d]))"), "1TB"),
    (re.compile(r"(?i)(?<!\d)512\s*(?:g\s*b?|g)?(?!\d)"), "512G"),
    (re.compile(r"(?i)(?<!\d)256\s*(?:g\s*b?|g)?(?!\d)"), "256G"),
    (re.compile(r"(?i)(?<!\d)128\s*(?:g\s*b?|g)?(?!\d)"), "128G"),
    (re.compile(r"(?i)(?<!\d)64\s*(?:g\s*b?|g)?(?!\d)"), "64G"),
    (re.compile(r"(?i)(?<!\d)32\s*g\s*b?(?!\d)"), "32G"),
    (re.compile(r"(?i)(?<!\d)16\s*g\s*b?(?!\d)"), "16G"),
]

# Official released capacities table for strict validation
VALID_MODEL_CAPACITIES = {
    # iPhone 13
    "iPhone 13 mini": ["128G", "256G", "512G"],
    "iPhone 13": ["128G", "256G", "512G"],
    "iPhone 13 Pro": ["128G", "256G", "512G", "1TB"],
    "iPhone 13 Pro Max": ["128G", "256G", "512G", "1TB"],
    # iPhone 14
    "iPhone 14": ["128G", "256G", "512G"],
    "iPhone 14 Plus": ["128G", "256G", "512G"],
    "iPhone 14 Pro": ["128G", "256G", "512G", "1TB"],
    "iPhone 14 Pro Max": ["128G", "256G", "512G", "1TB"],
    # iPhone 15
    "iPhone 15": ["128G", "256G", "512G"],
    "iPhone 15 Plus": ["128G", "256G", "512G"],
    "iPhone 15 Pro": ["128G", "256G", "512G", "1TB"],
    "iPhone 15 Pro Max": ["256G", "512G", "1TB"],
    # iPhone 16
    "iPhone 16": ["128G", "256G", "512G"],
    "iPhone 16 Plus": ["128G", "256G", "512G"],
    "iPhone 16 Pro": ["128G", "256G", "512G", "1TB"],
    "iPhone 16 Pro Max": ["256G", "512G", "1TB"],
    # iPhone 17
    "iPhone 17": ["128G", "256G", "512G"],
    "iPhone 17 Plus": ["128G", "256G", "512G"],
    "iPhone 17 Pro": ["256G", "512G", "1TB", "2TB"],
    "iPhone 17 Pro Max": ["256G", "512G", "1TB", "2TB"],
    # iPhone 18
    "iPhone 18": ["128G", "256G", "512G"],
    "iPhone 18 Pro": ["256G", "512G", "1TB", "2TB"],
    "iPhone 18 Pro Max": ["256G", "512G", "1TB", "2TB"],
    # iPad mini 8 (A20 Pro: 128G, 256G, 512G, 1TB)
    "iPad mini 8 (WiFi)": ["128G", "256G", "512G", "1TB"],
    "iPad mini 8 (Cellular)": ["128G", "256G", "512G", "1TB"],
    # iPad mini 7 (A17 Pro: 128G, 256G, 512G)
    "iPad mini 7 (WiFi)": ["128G", "256G", "512G"],
    "iPad mini 7 (Cellular)": ["128G", "256G", "512G"],
    # iPad mini 6 (64G and 256G)
    "iPad mini 6 (WiFi)": ["64G", "256G"],
    "iPad mini 6 (Cellular)": ["64G", "256G"],
    # iPad mini 5 (64G and 256G)
    "iPad mini 5 (WiFi)": ["64G", "256G"],
    "iPad mini 5 (Cellular)": ["64G", "256G"],
    # iPad mini 4 (16G, 32G, 64G, 128G)
    "iPad mini 4 (WiFi)": ["16G", "32G", "64G", "128G"],
    "iPad mini 4 (Cellular)": ["16G", "32G", "64G", "128G"],
}

# Status keywords
SOLD_KEYWORDS = [
    "已售出", "（已售出）", "(已售出)", "[已售出]", "【已售出】",
    "已售", "（已售）", "(已售)", "[已售]", "【已售】",
    "售出了", "售出", "（售出）", "(售出)", "[售出]", "【售出】",
    "己售出", "己售",
    "已賣出", "（已賣出）", "(已賣出)", "[已賣出]", "【已賣出】",
    "賣出了", "賣出", "（賣出）", "(賣出)", "[賣出]", "【賣出】",
    "已經售出", "已經賣出",
    "已停售", "停售了", "停售", "（停售）", "(停售)", "[停售]", "【停售】",
]

# Sold phrases safe to match anywhere in article body outside negated/policy clauses
EXPLICIT_BODY_SOLD_KEYWORDS = [
    "已售出", "已售", "己售出", "己售",
    "已賣出", "已經售出", "已經賣出",
    "售出了", "賣出了", "停售了",
    "已停售", "停售",
    "全數售出", "全部售出", "皆已售出", "皆售出", "全售出", "全數已售", "全部已售",
    "全部賣出", "全數賣出", "皆已賣出", "皆賣出",
    "本篇停售", "全部停售", "全數停售", "皆停售", "全部已停售",
    "此項售出",
]

POST_WIDE_SOLD_KEYWORDS = (
    "全部售出", "全數售出", "皆已售出", "皆售出", "全售出", "全數已售", "全部已售",
    "全部賣出", "全數賣出", "皆已賣出", "皆賣出",
    "本篇停售", "全部停售", "全數停售", "皆停售", "全部已停售",
)
POST_WIDE_RESERVED_KEYWORDS = ("全部暫售", "全數暫售", "皆已暫售", "皆暫售", "全部保留", "全數保留")
POST_WIDE_PENDING_KEYWORDS = ("全部洽中", "全數洽中", "皆洽中")

STATUS_RANK = {"販售中": 0, "洽中": 1, "暫售": 2, "已售出": 3}

RESERVED_KEYWORDS = [
    "暫售", "（暫售）", "(暫售)", "[暫售]", "【暫售】",
    "暫售中", "暫售勿擾", "暫售勿信", "暫售勿來信",
    "已暫售", "保留中", "暫保留",
]

PENDING_KEYWORDS = [
    "洽中", "（洽中）", "(洽中)", "[洽中]", "【洽中】",
    "來信眾多洽中", "面交中",
]

TITLE_RESERVED_EXTRA_KEYWORDS = (
    "已預訂", "預訂中", "已預定", "預定中",
    "已暫訂", "暫訂", "已暫定", "暫定",
    "已收訂", "收訂", "已收定", "收定",
)


def _bracketed_char_status_re(char):
    """Match bracketed single-character status markers, complete or truncated at end."""
    return re.compile(rf"[\(（\[［【]\s*{char}\s*(?:[\)）\]］】]|$)")


TITLE_STATUS_RULES = (
    ("已售出", tuple(SOLD_KEYWORDS), _bracketed_char_status_re("售")),
    ("暫售", tuple(RESERVED_KEYWORDS) + TITLE_RESERVED_EXTRA_KEYWORDS, _bracketed_char_status_re("暫")),
    ("洽中", tuple(PENDING_KEYWORDS), _bracketed_char_status_re("洽")),
)

# Pure accessory / peripheral keywords (cases, folios, keyboards, styluses, cables, brands)
ACCESSORY_KEYWORDS = [
    # Cases / Folios / Covers
    "手機殼", "保護殼", "防摔殼", "透明殼", "聰穎殼", "聰穎雙面夾", "雙面夾",
    "極薄殼", "原廠殼", "矽膠殼", "織紋殼", "皮革殼", "磁吸殼", "軍規殼", "散熱殼",
    "清水套", "保護套", "皮套", "保護框", "邊框條", "邊框", "背蓋", "背板", "手機夾片",
    "ipad殼", "平板殼", "ipad套", "smart folio", "folio", "versacover", "origami",
    # Screen / Lens Protectors
    "鋼化膜", "保護貼", "玻璃貼", "保貼", "鏡頭貼", "鏡頭膜", "類紙膜", "水凝膜",
    "背貼", "包膜", "貼膜", "防窺膜", "防窺貼", "殼貼",
    # Keyboards / Trackpads / Mice / Styluses
    "巧控鍵盤", "聰穎鍵盤", "鍵盤式聰穎雙面夾", "magic keyboard", "smart keyboard",
    "combo touch", "key-to-go", "鍵盤", "keyboard",
    "巧控板", "magic trackpad", "trackpad", "巧控滑鼠", "magic mouse",
    "apple pencil", "pencil pro", "pencil usb", "pencil", "pencel", "penicl",
    "觸控筆", "手寫筆", "電容筆", "副廠筆", "筆尖",
    # Cables / Chargers / Adapters / Boxes / Straps / Stands / Generic
    "充電線", "傳輸線", "原廠線", "快充線", "編織線", "充電頭", "豆腐頭", "快充頭",
    "充電器", "行動電源", "原廠空盒", "空盒", "僅盒子", "單賣盒", "掛繩", "支架",
    "轉接線", "轉接頭", "耳機線", "錶帶", "讀卡機", "hub", "dock", "配件",
    # Accessory Brands
    "犀牛盾", "casetify", "caudabe", "hoda", "惡魔殼", "devilcase", "uag", "spigen",
    "torras", "圖拉斯", "閃魔", "imos", "benks", "alto", "casefinite", "moft",
    "mageasy", "魚骨", "pitaka", "supcase", "jtlegend", "switcheasy", "vxtra",
    "esr", "億色", "tomtoc", "elago", "uniq", "belkin", "羅技", "logitech", "logitch",
]

# Pre-compiled patterns
SALES_TAG_RE = re.compile(r"\[\s*販售.*?\]|【\s*販售.*?】")
REPEATED_SALES_TAG_RE = re.compile(r"^(?:\[\s*販售[^\]]*\]|【\s*販售[^】]*】|\s)+")
OTHER_BOARD_TAG_RE = re.compile(
    r"[\[［【]\s*(?:徵求|公告|問題|討論|心得|情報|新聞)(?:[/／][^\]］】]*)?\s*[\]］】]"
)
SALE_BODY_MODEL_TAG_RE = re.compile(r"[\[［【]\s*型號\s*[\]］】]")
SALE_BODY_PRICE_TAG_RE = re.compile(r"[\[［【]\s*(?:售價|價格|欲售價格)\s*[\]］】]")

BRACKETED_SOLD_RE = re.compile(
    r"[\(（\[【［]\s*(?:全數|全部|此項|本項|該項|已|已經)?(?:售出|賣出|停售)了?(?:\s*[\)）\]】］]|$)"
)
def _standalone_status_re(words_pat):
    return re.compile(
        rf"(?m)^[\s=＝\-—~～*＊★☆•·\[\]［］【】\(\)（）]*(?:全數|全部|皆已?|已|商品)?(?:{words_pat})了?[\s=＝\-—~～*＊★☆！!。.~～\]］】\)）]*$"
    )


def _decorated_status_re(words_pat):
    return re.compile(
        rf"(?m)^(?:[=＝\-—~～*＊★☆]\s*){{2,}}(?:全數|全部|皆已?|已|商品)?(?:{words_pat})了?(?:\s*[=＝\-—~～*＊★☆]){{2,}}[！!。.~～\s]*$"
    )


def _section_sold_re(tag_pat):
    return re.compile(
        rf"(?m)^[\[［【]\s*{tag_pat}\s*[\]］】]\s*[:：\-]?\s*(?:已|已經)?(?:售出|賣出|停售)了?[！!。.~～\s]*$"
    )


STANDALONE_BODY_SOLD_RE = _standalone_status_re(r"售出|賣出|停售")
STANDALONE_BODY_RESERVED_RE = _standalone_status_re(r"暫售中|已暫售|暫售|保留中|暫保留")
STANDALONE_BODY_PENDING_RE = _standalone_status_re(r"已洽中|洽中|面交中")
DECORATED_BODY_SOLD_RE = _decorated_status_re(r"售出|賣出|停售")
DECORATED_BODY_RESERVED_RE = _decorated_status_re(r"暫售中|已暫售|暫售|保留中|暫保留")
DECORATED_BODY_PENDING_RE = _decorated_status_re(r"已洽中|洽中|面交中")
SECTION_SOLD_RE = _section_sold_re(r"[^\[\]［］【】\n\r]{1,15}")
POST_WIDE_SECTION_SOLD_RE = _section_sold_re(r"(?:連絡方式|聯絡方式|交易方式/地點|交易方式|交易地點)")
TRAILING_ITEM_SOLD_RE = re.compile(
    r"(?m)(?:^|[\s\-—~～=＝*＊★☆/／:：,，\d元])(?:全數|全部|皆已?|此項|已|已經)?(?:售出|賣出|停售)了?[\s=＝\-—~～*＊★☆！!。.~～\]］】\)）]*$"
)
TAGGED_FIELD_TRAILING_SOLD_RE = re.compile(
    r"(?m)^[\[［【]\s*(?:型號|規格|售價|價格|欲售價格)\s*[\]］】][^\n\r]*?(?:[\s\-—~～:：\d元])(?:已|已經)?(?:售出|賣出|停售)了?[！!。.~～\s]*$"
)
FIRST_SECTION_TAG_RE = re.compile(
    r"[\[［【]\s*(?:型號|規格|保固|盒裝配件|售價|價格|欲售價格|交易方式|交易地點|連絡方式|聯絡方式|商品照)(?:\s*/[^\]］】]*)?\s*[\]］】]|欲售物品\s*[:：]|欲售價格\s*[:：]"
)

# Phrases where "配件" / "附" / "含" / condition notes describe a device rather than standalone accessories
HARMLESS_ACCESSORY_PHRASES_RE = re.compile(
    r"(?i)(?:原廠)?配件(?:齊全|完整|全新|未拆|都在|俱全|如下|[：:])"
    r"|(?:盒裝|全|無|缺|附|含)配件"
    r"|(?:附|含)(?:電子)?(?:發票|購證|購買證明|圖|照)"
    r"|(?:免運|含運|不含運|無線充電盒版?)"
    r"|(?:已貼|有貼|貼有|已重貼|重貼|貼上|貼好|螢幕貼有?|背貼有?|鏡頭貼有?|平常(?:使用)?都裝|一直(?:都)?裝|皆有?裝|全程(?:使用|都)?裝|有裝|裝有)\s*(?:全新|原廠|副廠|滿版|抗藍光|防窺|霧面|亮面|imos|hoda|閃魔|犀牛盾|casetify|惡魔|uag)?\s*(?:螢幕|鏡頭)?(?:保護貼|玻璃貼|保貼|鋼化膜|類紙膜|水凝膜|鏡頭貼|鏡頭保護蓋|保護蓋|保護殼|手機殼|保護套|防摔殼)"
)

COMPATIBILITY_RE = re.compile(
    r"(?i)適用於|適用|專用|相容|for\s+(?:i\s*pad|i\s*phone|ipda)"
    r"|(?:ipad|iphone|pro|mini)\s*(?:m[1-5]|a\d+|\d+(?:\.\d+)?吋|\d+(?:g|gb|tb)|[4-8])?\s*用\s*(?:巧控|聰穎|保護|keyboard|pencil|folio|殼|套|貼)"
)

BUNDLE_CONNECTOR_RE = re.compile(
    r"(?i)[+＋]|合售|合購|搭售|整組|全套|不拆賣|不拆售|不分售|一起帶|一起售|加購|加贈|贈送|附贈|包含|內附|另附|隨附|多附|多送|再送|加送"
    r"|(?<![不無])(?:送|贈|附|含|帶)\s*(?:全新|原廠|副廠|apple|rhinoshield|犀牛盾|casetify|magsafe|保護|鋼化|玻璃|類紙|聰穎|巧控|殼|套|貼|膜|筆|pencil|鍵盤|雙面夾|充電|傳輸|線|頭|支架)"
    r"|(?:64|128|256|512)\s*g[b]?\b[^\n\r]{0,20}(?:[&＆和及與跟])\s*(?:apple|pencil|巧控|聰穎|鍵盤|保護|殼|套|貼|筆)"
    r"|(?:wifi|wi-fi|lte|5g|插卡版)\s*(?:[&＆和及與跟])\s*(?:apple|pencil|巧控|聰穎|鍵盤|保護|殼|套|貼|筆)"
)

ACCESSORY_REGEX = re.compile(
    r"(?i)(?:" + "|".join(
        rf"(?<![a-zA-Z]){re.escape(kw)}(?![a-zA-Z])" if kw.isascii() and len(kw) <= 4 else re.escape(kw)
        for kw in sorted(ACCESSORY_KEYWORDS, key=len, reverse=True)
    ) + r")"
)

CLEAN_TEMPLATE_PATTERNS = [
    re.compile(r"不得超過台灣官方定價[。.]?", re.IGNORECASE),
    re.compile(r"售出後修改價格至不可視者水桶(?:並劣退)?[。.]?", re.IGNORECASE),
    re.compile(r"可憑商品序號至\s*Apple\s*官網查詢\s*(?:https?://\S+)?[。.]?", re.IGNORECASE),
    re.compile(r"詳述有什麼或缺少什麼配件[。.]?", re.IGNORECASE),
    re.compile(r"5001元以上的商品只可面交或透過第三方代收平台交易[，,]不可先收款後寄送[。.]?", re.IGNORECASE),
    re.compile(r"所有商品皆需附實物照[^\n\r]*", re.IGNORECASE),
    re.compile(r"且每一張照片皆需與清晰易見[^\n\r]*", re.IGNORECASE),
    re.compile(r"違反者[，,]\s*刪文並水桶[^\n\r]*", re.IGNORECASE),
    re.compile(r"\*\[[0-9;]*m", re.IGNORECASE),
]

SCREEN_SIZE_RE = re.compile(r'(?i)(?:8\.[3-9]|7\.9)\s*(?:吋|inch|英吋|"|″|代)?|\b8\s*(?:吋|inch|英吋|"|″)')
IPAD_MINI_8_RE = re.compile(
    r'(?i)(?:mini(?:\s*(?:wifi|lte|5g))?\s*8(?![.\d]|吋|inch|英吋|"|″)|mini\s*第?\s*8\s*代|mini\s*八代|8th\s*gen'
    r'|mini\s*\(?\s*a20(?:\s*pro)?\b|\ba20(?:\s*pro)?\b'
    r'|mini\s*\(?\s*a18(?:\s*pro)?\b|\ba18\s*pro\b)'
)
IPAD_MINI_7_RE = re.compile(r"(?i)(?:mini(?:\s*(?:wifi|lte|5g))?\s*7(?:th)?(?!\d)|mini\s*第?\s*7\s*代|mini\s*七代|7th\s*gen|mini\s*\(?\s*a17|\ba17\s*(?:pro)?\b)")
IPAD_MINI_6_RE = re.compile(r"(?i)(?:mini(?:\s*(?:wifi|lte|5g))?\s*6(?:th)?(?!\d)|mini\s*第?\s*6\s*代|mini\s*六代|6th\s*gen)")
IPAD_MINI_5_RE = re.compile(r"(?i)(?:mini(?:\s*(?:wifi|lte|5g))?\s*5(?:th)?(?!\d)|mini\s*第?\s*5\s*代|mini\s*五代|5th\s*gen)")
IPAD_MINI_4_RE = re.compile(r"(?i)(?:mini(?:\s*(?:wifi|lte|5g))?\s*4(?:th)?(?!\d)|mini\s*第?\s*4\s*代|mini\s*四代|4th\s*gen)")
CELLULAR_RE = re.compile(r"(?i)\b(?:5g|4g|lte|cellular|esim)\b|行動網路|插卡|電信版")

CIRCLED_ITEM_MAP = {
    "①": "1", "②": "2", "③": "3", "④": "4", "⑤": "5",
    "❶": "1", "❷": "2", "❸": "3", "❹": "4", "❺": "5",
    "一": "1", "二": "2", "三": "3",
}
MARKER_ONLY_RE = re.compile(r"^[\(（]?([0-9A-Za-z①-⑤❶-❺一二三]+)[\)）\.、\-]$")
INLINE_MARKER_RE = re.compile(r"^(?:[\(（]?([0-9A-Za-z①-⑤❶-❺]+)[\)）\.、\s\-]+|([一二三])[\.、\)）\-]+\s*)(.*)$")
DOTTED_PRICE_LINE_RE = re.compile(r"^\d{1,2}\.\d{3,4}$")

MSRP_CLAUSE_RE = re.compile(
    r"(?:原價|官方定價|官網價?|定價|市價|原購入價格?|購入價)\s*[:：=]?\s*(?:NT\$?|NTD|\$)?\s*[\d,]+(?:\.\d+)?\s*[萬kK元]?",
    re.IGNORECASE,
)
WAN_PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*萬(?:\s*(\d{1,4}))?")
K_PRICE_RE = re.compile(r"(?<![a-zA-Z\d])(\d{2,3})\s*k\b", re.IGNORECASE)
DOTTED_PRICE_RE = re.compile(r"(?<!\d)([1-9])\.(\d{3,4})(?!\d)")
BUNDLE_TITLE_PRICE_RE = re.compile(r"合售|合購|搭售|不拆售|不拆賣|不分售|整組|全套|一起帶|一起售|組合價|多件優惠")
PRICE_DROP_WORDS = ("降", "改", "調降", "->", "-》", "→", "➡", "變成")
PRICE_ARROW_RE = re.compile(
    r"(?:\d[\d,]*|元|萬|k|K)\s*(?:-->|->|-》|→|➡|=>|={1,2}>|>{1,3}|＞{1,3})\s*(?:NT\$?|NTD|\$)?\s*(?:\d[\d,]{2,}|\d+(?:\.\d+)?\s*[萬kK])"
)
INLINE_DROP_RE = re.compile(
    r"(?<!會再)(?<!會)(?<!不)(?:降價|降售|降至|降為|調降|直降|大降|現降|已降|自降|降到|降成|降賣|降\d|調整售價|以調整售價|已調整售價)"
    r"|(?<![a-zA-Z])改售|改賣|改為\s*(?:NT\$?|NTD|\$)?\s*\d"
    r"|[\(（]\s*原\s*(?:NT\$?|NTD|\$)?\s*\d"
    r"|原欲售|原售價|原賣|原售"
)
CONDITIONAL_DISCOUNT_WORDS = ("配合", "面交", "自取", "今明", "今日", "不要贈品", "不含", "折", "減")

# Realistic minimum price thresholds to prevent accessory prices from leaking into device stats.
GLOBAL_MIN_PRICE = 3000
MIN_SERIES_PRICE = {
    "iPhone 18": 25000,
    "iPhone 17": 15000,
    "iPhone 16": 12000,
    "iPhone 15": 8000,
    "iPhone 14": 5500,
    "iPhone 13": 3500,
    "iPad mini 8": 10000,
    "iPad mini 7": 8000,
    "iPad mini 6": 4500,
    "iPad mini 5": 2500,
    "iPad mini 4": 1500,
    "iPad Pro": 5000,
}

NON_LOCATION_TOKENS = {
    "售出", "已售出", "已售", "賣出", "已賣出", "停售", "已停售", "洽中", "暫售",
    "iphone", "ipad", "ipda", "apple", "二手", "全新", "台灣", "公司貨", "pro", "mini", "air",
    "mac", "macbook", "watch", "airpods", "pencil", "聰穎", "巧控",
    "magic", "smart", "combo", "trackpad", "keyboard", "folio", "uag",
    "moshi", "casetify", "logitech", "switcheasy", "vxtra", "spigen",
}

KNOWN_LOCATION_PREFIX_RE = re.compile(
    r"^(雙北|大台北|北北基|北桃|台北|臺北|新北|桃園|中壢|新竹|竹北|竹苗|苗栗|台中|臺中|彰化|雲彰|南投|雲林|嘉義|台南|臺南|高雄|高屏|屏東|宜蘭|花蓮|台東|臺東|澎湖|金門|基隆|全國|全台|全省|北部|中部|南部|東部|林口|板橋|永和|中和|新店|三重|蘆洲|汐止|淡水|內湖|南港|劍潭|豐原|員林|斗六|大甲|頭份)"
)

APPLE_PENCIL_THIRD_PARTY_RE = re.compile(
    r"(?i)(?:副廠|外廠|他牌|第三方(?:蘋果)?|penoval|adono?it|novaplus|nova\s*plus|adam\s*pen|baseus|倍思|wiwu|goojodoq|momax)"
)
APPLE_PENCIL_THIRD_PARTY_CLAUSE_RE = re.compile(
    r"(?i)(?:副廠|外廠|他牌|第三方(?:蘋果)?|penoval|adono?it|novaplus|nova\s*plus|adam\s*pen|baseus|倍思|wiwu|goojodoq|momax)[^\n\r，。,.+＋/／]{0,30}?(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|觸控筆|手寫筆|電容筆|筆)"
)
APPLE_PENCIL_NEGATION_RE = re.compile(
    r"(?i)(?:不含|沒有\s*(?:附|含|送)?|無附|沒附|不附|未附|未含|缺|不送)\s*(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|觸控筆|手寫筆|電容筆|筆)"
    r"|(?<![a-zA-Z])無筆(?![身頭尖跡劃畫])"
    r"|(?:單賣|單售|只賣|只售)\s*(?:ipad|平板|主機|單機)"
)
APPLE_PENCIL_PEN_SOLD_RE = re.compile(r"(?<![a-zA-Z])筆\s*(?:已|已經)?(?:售出|賣出|停售)")
APPLE_PENCIL_OPTIONAL_RE = re.compile(
    r"(?i)可(?:以)?(?:\s*(?:NT\$?|NTD|\$)?\s*[\d,]+)?\s*加購[^\n\r，。,.]{0,25}?(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|觸控筆|手寫筆|電容筆|筆)"
    r"|(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|觸控筆|手寫筆|電容筆|筆)[^\n\r，。,.]{0,25}?(?:可\s*(?:[\d,]+\s*)?加購|可另購|可另售|另計)"
    r"|(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|觸控筆|手寫筆|電容筆|筆)[^\n\r，。,.]{0,30}?有需要的話\s*[+＋]\s*\d+"
)
APPLE_PENCIL_NOISE_RE = re.compile(
    r"(?i)筆電|筆記本|筆記型|筆記|筆誤|筆直|紙筆|這筆|一筆|幾筆"
    r"|(?:僅|只有|只留)\s*(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|筆)(?:的)?(?:空盒|紙盒|外盒|盒子)"
    r"|(?:替換)?筆[頭尖](?:組)?|筆套|筆槽|可放(?:觸控)?筆|放(?:觸控)?筆|裝(?:觸控)?筆|收納(?:觸控)?筆"
    r"|(?:吸附|磁吸)\s*(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|筆)[^\n\r，。,.]{0,20}?(?:痕跡|掉漆|刮痕|印|處|地方)"
    r"|(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|筆)\s*(?:磁吸|吸附|充電)(?:的)?(?:地方|處)[^\n\r，。,.]{0,20}?(?:痕跡|掉漆|刮痕|印)"
    r"|不支援[^\n\r，。,.]{0,20}?(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l|筆)"
    r"|(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l)\s*(?:lightening|lightning)?\s*轉接(?:器|頭)"
    r"|(?:apple\s*)?(?:p[ae]nc[ei]{1,2}l)\s*(?:\d|一代|二代)?\s*(?:矽膠)?(?:保護套|筆套|保護殼)"
)
APPLE_PENCIL_VARIANT_PATTERNS = (
    (
        "Apple Pencil Pro",
        re.compile(
            r"(?i)(?<![a-z])(?:app(?:le|el)\s*)?(?:p[ae]nc[ei]{1,2}l|pen)\s*pro\b"
            r"|(?<![a-z])pro\s*筆(?![電記頭尖套槽])"
        ),
    ),
    (
        "Apple Pencil (USB-C)",
        re.compile(
            r"(?i)(?<![a-z])(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l\s*[\(（\[【]?\s*(?:usb[\s\-]?c|usbc|type[\s\-]?c)\s*[\)）\]】]?"
            r"|(?:usb[\s\-]?c|usbc|type[\s\-]?c)\s*(?:充電的?)?\s*(?:原廠\s*)?(?:app(?:le|el)\s*)?(?:p[ae]nc[ei]{1,2}l|筆)(?![電記頭尖套槽])"
        ),
    ),
    (
        "Apple Pencil 2",
        re.compile(
            r"(?i)(?<![a-z])(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l\s*[\(（\[【]?\s*(?:第?\s*[2二]\s*代|2nd(?:\s*gen(?:eration)?)?|ii(?![a-z])|2(?![.\d支個隻]))\s*[\)）\]】]?"
            r"|(?:第?\s*[2二]\s*代)\s*(?:的)?\s*(?:app(?:le|el)\s*)?(?:p[ae]nc[ei]{1,2}l|筆)(?![電記頭尖套槽])"
        ),
    ),
    (
        "Apple Pencil 1",
        re.compile(
            r"(?i)(?<![a-z])(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l\s*[\(（\[【]?\s*(?:第?\s*[1一]\s*代|1st(?:\s*gen(?:eration)?)?|1(?![.\d支個隻]))\s*[\)）\]】]?"
            r"|(?:第?\s*[1一]\s*代)\s*(?:的)?\s*(?:app(?:le|el)\s*)?(?:p[ae]nc[ei]{1,2}l|筆)(?![電記頭尖套槽])"
        ),
    ),
)
APPLE_PENCIL_GENERIC_RE = re.compile(
    r"(?i)(?<![a-z])(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l\b"
    r"|(?:含|附|贈|送|帶|隨附|內附|另附|多附|多送|再送|附贈|加贈)\s*(?:原廠\s*)?(?:app(?:le|el)\s*)?筆(?![電記誤直頭尖套槽盒紙])"
    r"|[+＋&＆和及與跟、]\s*(?:原廠\s*)?筆(?![電記誤直頭尖套槽盒紙])"
    r"|(?:平板|單機|機子本身)\s*(?:[+＋&＆和及與跟])\s*筆(?![電記誤直頭尖套槽盒紙])"
    r"|原廠\s*(?:app(?:le|el)\s*)?筆(?![電記誤直頭尖套槽盒紙])"
)


def normalize_device_text(text):
    """Normalize common spacing and spelling typos for Apple devices."""
    if not text:
        return ""
    norm = re.sub(r"(?i)(?:i\s*pad|ipda)\s*(?:mini|mimi)", "ipad mini", text)
    norm = re.sub(r"(?i)(?:i\s*pad|ipda)\s*pro", "ipad pro", norm)
    norm = re.sub(r"(?i)\bi\s*p(?:hone|ohne|ohone)\b", "iphone", norm)
    norm = re.sub(r"(?i)\bi\s*phone(?=\d)", "iphone", norm)
    return norm


def _strip_harmless_accessory_phrases(text):
    return HARMLESS_ACCESSORY_PHRASES_RE.sub(" ", text)


def classify_accessory_text(text):
    """
    Classify a short listing text (title, model, or spec) into:
    - 'none': no accessory keywords found
    - 'bundle': device sold together with an accessory (e.g. 'iPad mini 8 + Pencil')
    - 'accessory_only': standalone accessory or compatibility listing (e.g. 'iPad mini 8 聰穎雙面夾')
    """
    if not text:
        return "none"

    norm = normalize_device_text(text).lower()
    clean = SALES_TAG_RE.sub("", norm).strip()
    clean_no_harmless = _strip_harmless_accessory_phrases(clean)

    if not ACCESSORY_REGEX.search(clean_no_harmless):
        return "none"

    # Explicit compatibility wording ("適用於 iPad mini 8", "iPad Pro 用巧控鍵盤") is always accessory-only
    # unless a multi-line device block starts with a clean standalone device line.
    lines = [l.strip() for l in clean_no_harmless.splitlines() if l.strip()]
    if len(lines) > 1:
        first_line = lines[0]
        first_has_device = bool(re.search(r"(?<![a-zA-Z])(?:ipad\s*(?:mini|pro)|iphone)(?![a-zA-Z])", first_line))
        first_is_clean = not ACCESSORY_REGEX.search(first_line) and not COMPATIBILITY_RE.search(first_line)
        if first_has_device and first_is_clean:
            return "bundle"

    if COMPATIBILITY_RE.search(clean_no_harmless):
        return "accessory_only"

    if BUNDLE_CONNECTOR_RE.search(clean_no_harmless):
        return "bundle"

    return "accessory_only"


def is_pure_accessory_title(title):
    """Return True if the post title clearly describes only accessories (not a device or multi-item mix)."""
    if not title:
        return False

    clean_t = SALES_TAG_RE.sub("", normalize_device_text(title).lower()).strip()

    # Check multi-item slash/pipe titles: only reject at title stage if all segments are accessories
    # or the segments after '/' are merely device/chip modifiers for the trailing accessory
    # (e.g., "iPad Pro M4/M5 11吋 巧控鍵盤", "iPad mini 6/7 smart folio").
    segments = [s.strip() for s in re.split(r"[/／|｜、]+", clean_t) if s.strip()]
    if len(segments) >= 2:
        has_device_seg = any(
            re.search(r"(?<![a-zA-Z])(?:ipad\s*(?:mini|pro)|iphone)(?![a-zA-Z])", seg)
            and not ACCESSORY_REGEX.search(_strip_harmless_accessory_phrases(seg))
            for seg in segments
        )
        has_leading_acc_seg = any(
            ACCESSORY_REGEX.match(_strip_harmless_accessory_phrases(seg))
            for seg in segments
        )
        if has_device_seg and has_leading_acc_seg:
            return False

        trailing_seg = _strip_harmless_accessory_phrases(segments[-1])
        if re.search(r"(?<![a-zA-Z])(?:ipad\s*(?:mini|pro)|iphone)(?![a-zA-Z])", trailing_seg) and not ACCESSORY_REGEX.search(trailing_seg):
            return False

    status = classify_accessory_text(clean_t)
    if status == "accessory_only":
        return True

    title_no_brackets = re.sub(r"\(.*?\)|（.*?）|\[.*?\]|【.*?】|\s+", " ", clean_t).strip()
    if re.search(
        r"(?:手機殼|保護殼|防摔殼|透明殼|聰穎殼|聰穎雙面夾|雙面夾|極薄殼|原廠殼|矽膠殼|織紋殼|巧控鍵盤|smart\s*folio|magic\s*keyboard|鋼化膜|保護貼|玻璃貼|保貼|鏡頭貼|鏡頭膜|保護套|皮套|殼貼)$",
        title_no_brackets,
    ) and not BUNDLE_CONNECTOR_RE.search(clean_t):
        return True

    return False


def is_accessory_item(item_model_str, item_spec_str, title, price=None, is_multi_item=False, price_checked=False):
    """Return True if a candidate item is an accessory rather than a phone/tablet."""
    model_status = classify_accessory_text(item_model_str)
    if model_status == "accessory_only":
        return True

    norm_model = normalize_device_text(item_model_str).lower()
    model_names_target_device = bool(re.search(r"(?<![a-zA-Z])(?:ipad\s*(?:mini|pro)|iphone)(?![a-zA-Z])", norm_model))

    spec_status = classify_accessory_text(item_spec_str)
    # Only let spec_status reject if model_str did not already cleanly name a target device
    if spec_status == "accessory_only" and model_status != "bundle" and not (model_names_target_device and model_status == "none"):
        return True

    if not is_multi_item:
        title_status = classify_accessory_text(title)
        if title_status == "accessory_only":
            return True
        if price_checked and price is None and (model_status != "none" or title_status != "none"):
            if model_status != "bundle" and title_status != "bundle":
                return True

    return False


def clean_text(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def clean_block_template(text):
    if not text:
        return ""
    cleaned = text
    for pat in CLEAN_TEMPLATE_PATTERNS:
        cleaned = pat.sub("", cleaned)
    lines = [l.strip() for l in cleaned.split("\n") if l.strip()]
    return "\n".join(lines)


def extract_block(tag, next_tags, text):
    open_b = r"[\[［【]"
    close_b = r"[\]］】]"
    pat = rf"{open_b}\s*{tag}\s*{close_b}\s*[:：]?\s*(.*?)(?={open_b}\s*(?:" + "|".join(next_tags) + rf")\s*{close_b}|\Z)"
    m = re.search(pat, text, re.DOTALL)
    return m.group(1).strip() if m else ""


def split_items_flexibly(block_text):
    """
    Split a structured PTT section (e.g. [型號], [規格], [售價]) into keyed items.
    Keeps full multi-line descriptions attached to their numbered marker so accessories
    or compatibility notes on adjacent lines are preserved.
    """
    if not block_text:
        return {}
    lines = [l.strip() for l in block_text.split("\n") if l.strip()]
    items = {}
    current_key = None

    for line in lines:
        if DOTTED_PRICE_LINE_RE.fullmatch(line):
            # A dotted PTT price like "1.8500" is price text, unless we are collecting a standalone marker
            if current_key and current_key in items and not items[current_key]:
                items[current_key] = line
            elif not items:
                continue
            else:
                continue

        marker_only = MARKER_ONLY_RE.match(line)
        if marker_only:
            raw_key = marker_only.group(1).strip()
            norm_key = CIRCLED_ITEM_MAP.get(raw_key, raw_key.upper())
            if len(norm_key) <= 2:
                current_key = norm_key
                items.setdefault(current_key, "")
                continue

        inline_m = INLINE_MARKER_RE.match(line)
        if inline_m:
            raw_key = (inline_m.group(1) or inline_m.group(2)).strip()
            norm_key = CIRCLED_ITEM_MAP.get(raw_key, raw_key.upper())
            if len(norm_key) <= 2:
                current_key = norm_key
                val = inline_m.group(3).strip()
                items[current_key] = f"{items[current_key]} {val}".strip() if items.get(current_key) else val
                continue

        if line and line[0] in CIRCLED_ITEM_MAP:
            current_key = CIRCLED_ITEM_MAP[line[0]]
            val = line[1:].strip()
            items[current_key] = val
            continue

        if current_key is not None:
            items[current_key] = f"{items[current_key]} {line}".strip() if items.get(current_key) else line

    # Drop empty marker entries if no content lines followed
    items = {k: v for k, v in items.items() if v}

    if len(items) <= 1 and re.search(r"\b1[\.、\)]\s*.*?\b2[\.、\)]\s*", block_text):
        inline = re.findall(
            r"(?:^|\s)[\(（]?([0-9A-Za-z]+)[\)）\.、\-]\s*([^\n\r]+?)(?=(?:\s+[\(（]?[0-9A-Za-z]+[\)）\.、\-]|\Z))",
            block_text,
        )
        for num_tag, val in inline:
            items[num_tag.upper()] = val.strip()

    # Fallback: unnumbered lines where each line independently names a device (excluding compatibility notes)
    if len(items) <= 1 and len(lines) >= 2:
        device_lines = [
            l for l in lines
            if re.search(r"(?i)iphone|ipad|ipda", l)
            and not COMPATIBILITY_RE.search(l)
            and not re.search(r"序號|名稱|相容", l)
            and classify_accessory_text(l) != "accessory_only"
        ]
        if len(device_lines) >= 2:
            items = {str(idx): dl for idx, dl in enumerate(device_lines, 1)}

    return items


def _strip_sold_false_positives(text):
    """Remove negated, conditional, policy, and reason-for-selling clauses before sold-status matching."""
    if not text:
        return ""
    cleaned = text.replace("暫售出", "暫售")
    # Negated sale phrases (e.g. 未售出, 尚未售出, 還沒售出, 久沒售出, 未賣出, 未售)
    cleaned = re.sub(r"(?:尚未|還沒|還?沒|未|不)(?:已)?(?:售出|賣出|停售|售)", "", cleaned)
    # Conditional / after-sale policy phrases (e.g. 若售出..., 售出後..., 售出不退...)
    cleaned = re.sub(r"(?:若|如|倘若|假設|萬一)\s*(?:已|已經)?(?:售出|賣出)[^\n\r，。,.]*", "", cleaned)
    cleaned = re.sub(
        r"(?<![已己])(?:售出|賣出)(?:後|前|時|即|概|不退|恕不|會|將|了嗎|嗎)[^\n\r，。,.]*",
        "",
        cleaned,
    )
    # Reason-for-selling phrases (e.g. 換機故售出, 所以售出, 誠心售出)
    cleaned = re.sub(r"(?:故|所以|因此|誠心|忍痛|打算|決定|想要|欲|準備|預計)\s*(?:將其?|其)?(?:售出|賣出)", "", cleaned)
    return cleaned


def _detect_title_status(title):
    """Return sale status ('已售出'|'暫售'|'洽中'|'販售中') detected solely from a title."""
    if not title:
        return "販售中"
    clean = _strip_sold_false_positives(SALES_TAG_RE.sub("", title)).strip()
    for status_label, keywords, bracketed_re in TITLE_STATUS_RULES:
        if any(kw in clean for kw in keywords) or bracketed_re.search(clean):
            return status_label
    return "販售中"


def _max_status(*statuses):
    return max(statuses, key=lambda s: STATUS_RANK.get(s, 0))


def _detect_text_status(text, is_item_field=False):
    """Detect sold/reserved/pending status from a body or item-field text snippet."""
    if not text:
        return "販售中"
    clean = _strip_sold_false_positives(clean_block_template(text))
    if not clean:
        return "販售中"
    is_sold = (
        any(kw in clean for kw in EXPLICIT_BODY_SOLD_KEYWORDS)
        or bool(BRACKETED_SOLD_RE.search(clean))
        or bool(STANDALONE_BODY_SOLD_RE.search(clean))
        or bool(SECTION_SOLD_RE.search(clean))
        or bool(TAGGED_FIELD_TRAILING_SOLD_RE.search(clean))
        or (is_item_field and bool(TRAILING_ITEM_SOLD_RE.search(clean)))
    )
    if is_sold:
        return "已售出"
    if any(kw in clean for kw in RESERVED_KEYWORDS):
        return "暫售"
    if any(kw in clean for kw in PENDING_KEYWORDS):
        return "洽中"
    return "販售中"


def _detect_post_wide_body_status(body_text):
    """Detect post-wide body markers in multi-item articles without leaking item-specific statuses."""
    if not body_text:
        return "販售中"
    main_body = body_text.split("★請再次確認")[0]
    clean_body = _strip_sold_false_positives(clean_block_template(main_body))
    if not clean_body:
        return "販售中"

    preamble = FIRST_SECTION_TAG_RE.split(clean_body, maxsplit=1)[0]
    preamble_status = _detect_text_status(preamble, is_item_field=False)

    if (
        any(kw in clean_body for kw in POST_WIDE_SOLD_KEYWORDS)
        or DECORATED_BODY_SOLD_RE.search(clean_body)
        or POST_WIDE_SECTION_SOLD_RE.search(clean_body)
    ):
        body_global = "已售出"
    elif (
        any(kw in clean_body for kw in POST_WIDE_RESERVED_KEYWORDS)
        or DECORATED_BODY_RESERVED_RE.search(clean_body)
        or STANDALONE_BODY_RESERVED_RE.search(preamble)
    ):
        body_global = "暫售"
    elif (
        any(kw in clean_body for kw in POST_WIDE_PENDING_KEYWORDS)
        or DECORATED_BODY_PENDING_RE.search(clean_body)
        or STANDALONE_BODY_PENDING_RE.search(preamble)
    ):
        body_global = "洽中"
    else:
        body_global = "販售中"

    return _max_status(preamble_status, body_global)


def check_sold_status(
    title,
    body_text,
    price_str,
    push_status=None,
    is_multi_item=False,
    model_str="",
    spec_str="",
):
    title_status = _detect_title_status(title)
    sold_in_title = 1 if title_status == "已售出" else 0

    item_parts = [part for part in (model_str, spec_str, price_str) if part]
    item_status = _detect_text_status("\n".join(item_parts), is_item_field=True)

    if is_multi_item:
        body_status = _detect_post_wide_body_status(body_text)
    else:
        main_body = body_text.split("★請再次確認")[0] if body_text else ""
        body_status = _detect_text_status(main_body, is_item_field=False)

    status = _max_status(title_status, item_status, body_status)
    sold_in_body = 1 if (item_status == "已售出" or body_status == "已售出") else 0

    if push_status:
        if push_status == "已售出":
            status = "已售出"
            sold_in_body = 1
        elif push_status == "販售中":
            # Only let a negative/resume push set 販售中 when title/body are still active;
            # older 未售出 pushes must not clobber a newer 暫售/洽中 title or body status.
            if status == "販售中":
                status = "販售中"
        elif STATUS_RANK.get(push_status, 0) > STATUS_RANK.get(status, 0):
            status = push_status

    return status, sold_in_title, sold_in_body


def parse_price_candidates(text, min_val=None):
    """Extract plausible numeric NTD prices from text. Defaults to >= GLOBAL_MIN_PRICE."""
    candidates = []
    if not text:
        return candidates
    floor = GLOBAL_MIN_PRICE if min_val is None else min_val

    for wm in WAN_PRICE_RE.finditer(text):
        base = float(wm.group(1)) * 10000
        extra_s = wm.group(2)
        if extra_s:
            mult = 10 ** (4 - len(extra_s)) if len(extra_s) < 4 else 1
            val = int(base + int(extra_s) * mult)
        else:
            val = int(round(base))
        if floor <= val <= 100000:
            candidates.append(val)

    for km in K_PRICE_RE.finditer(text):
        val = int(km.group(1)) * 1000
        if floor <= val <= 100000:
            candidates.append(val)

    # PTT often joins a numbered item and its price as "1.8500"; strip leading item index.
    for dm in DOTTED_PRICE_RE.finditer(text):
        val = int(dm.group(2))
        if floor <= val <= 100000:
            candidates.append(val)

    standard_price_text = DOTTED_PRICE_RE.sub(" ", text)
    for rn in re.findall(r"(\d[\d,]{2,6})", standard_price_text):
        clean_num = int(rn.replace(",", ""))
        if floor <= clean_num <= 100000:
            candidates.append(clean_num)

    return candidates


def _strip_msrp_if_selling_price_remains(text):
    """Remove MSRP reference amounts (e.g. '原價44900') when an actual selling price still remains."""
    if not text or not MSRP_CLAUSE_RE.search(text):
        return text
    stripped = MSRP_CLAUSE_RE.sub(" ", text)
    if parse_price_candidates(stripped):
        return stripped
    return text


def _is_genuine_inline_drop(effective_text, distinct):
    """Return True when distinct prices represent an edited price drop rather than multi-item/capacity/MSRP noise."""
    if len(distinct) < 2:
        return False
    if (min(distinct) / max(distinct)) < 0.60:
        return False

    has_arrow = bool(PRICE_ARROW_RE.search(effective_text))
    has_drop_kw = bool(INLINE_DROP_RE.search(effective_text))
    if not (has_arrow or has_drop_kw):
        return False

    if not has_arrow:
        if re.search(r"(?:^|\s)[12][\.、\)]", effective_text):
            return False
        cap_matches = {cap for pat, cap in CAPACITY_PATTERNS if pat.search(effective_text)}
        if len(cap_matches) >= 2:
            return False
        if len(re.findall(r"[:：]\s*(?:NT\$?|NTD|\$)?\s*\d", effective_text)) >= 2:
            return False
        if (
            BUNDLE_TITLE_PRICE_RE.search(effective_text)
            and distinct[0] < max(distinct)
            and not re.search(r"[\(（]\s*原|原欲售|原售價|原賣|原售", effective_text)
        ):
            return False

    return True


def extract_price_details(price_str, body_text, series=None, allow_body_fallback=True):
    """
    Extract (resolved_price, distinct_candidates, is_conditional_or_drop,
             had_sub_threshold_price, inline_prev_price, inline_initial_price).
    """
    source_text = price_str or ""
    if not parse_price_candidates(source_text, min_val=100) and allow_body_fallback and body_text:
        match = re.search(r"[\[［【]?\s*(?:售價|價格|欲售價格)\s*[\]］】]?\s*[:：]?\s*([^\n\r]+(?:\n[^\n\r]+)?)", body_text)
        if match:
            source_text = match.group(1)

    min_thresh = MIN_SERIES_PRICE.get(series, GLOBAL_MIN_PRICE)
    effective_text = _strip_msrp_if_selling_price_remains(source_text)
    low_candidates = parse_price_candidates(effective_text, min_val=100)
    series_candidates = parse_price_candidates(effective_text, min_val=min_thresh)

    if not series_candidates:
        return None, [], False, bool(low_candidates), None, None

    distinct = list(dict.fromkeys(series_candidates))
    is_genuine_drop = _is_genuine_inline_drop(effective_text, distinct)
    is_cond_discount = (
        any(w in effective_text for w in CONDITIONAL_DISCOUNT_WORDS)
        and not any(sep in effective_text for sep in ("/", "／"))
        and not re.search(r"各|合售|合購|兩件|兩支|\b1[\.、\)]|\b2[\.、\)]", effective_text)
        and len(distinct) >= 2
        and (min(distinct) / max(distinct)) >= 0.80
    )

    if len(distinct) >= 2:
        if is_genuine_drop or is_cond_discount:
            resolved_price = min(distinct)
            inline_prev_price = None
            inline_initial_price = None
            if is_genuine_drop:
                higher = sorted(p for p in distinct if p > resolved_price)
                if higher:
                    inline_prev_price = higher[0]
                    inline_initial_price = higher[-1]
            return resolved_price, distinct, True, False, inline_prev_price, inline_initial_price
        return series_candidates[0], distinct, False, False, None, None

    return series_candidates[0], distinct, False, False, None, None


def extract_prices(price_str, body_text, series=None, allow_body_fallback=True):
    """
    Extract (resolved_price, distinct_candidates, is_conditional_or_drop, had_sub_threshold_price).
    """
    return extract_price_details(price_str, body_text, series=series, allow_body_fallback=allow_body_fallback)[:4]


def extract_battery(text):
    if not text:
        return None
    m = re.search(r"電池(?:健康度)?\s*[:：]?\s*(\d{2,3})\s*%", text)
    if m:
        val = int(m.group(1))
        if 50 <= val <= 100:
            return val
    return None


def extract_warranty(text, default_warranty="已過保"):
    if not text:
        return default_warranty
    m = re.search(r"\[保固(?:日期|狀態)?\]\s*[:：]?\s*([^\n\r<]{2,60})", text)
    target = m.group(1).strip() if m else text

    if re.search(r"(?i)apple\s*care\s*\+?|\bac\+\b", target) or re.search(r"(?i)apple\s*care\s*\+?|\bac\+\b", text):
        return "AppleCare+"
    if re.search(r"未開通|開通後|尚未開通|啟用後|拆封後|連網後|聯網後|全新.*一年|全新未拆", target):
        return "全新/未開通"
    if re.search(r"過保|已過保|無保", target):
        return "已過保"

    dm = re.search(r"(202[4-8])[年/.-](\d{1,2})[月/.-]?(\d{1,2})?", target)
    if dm:
        y, m_val, d = dm.group(1), dm.group(2).zfill(2), (dm.group(3) or "01").zfill(2)
        date_str = f"{y}-{m_val}-{d}"
        if date_str >= datetime.date.today().isoformat():
            return f"保內 ({y}/{m_val})"
        return "已過保"

    if re.search(r"保固中|原廠保|原廠保固", target):
        return "原廠保內"
    return default_warranty


def extract_location(title, body_text):
    if not title:
        return "全國"
    m = re.search(r"[\[【]販售(?:/([^\s\[\]【】]+))?[\]】]", title)
    if m and m.group(1):
        loc = m.group(1).strip()
        if len(loc) <= 8 and not any(tok in loc.lower() for tok in NON_LOCATION_TOKENS):
            return loc
    cleaned_title = re.sub(
        r"^(?:[\(（\[［【]?(?:已售出|已售|售出|已賣出|賣出|已停售|停售|暫售|已暫售|已預訂|已預定|洽中)[\)）\]］】]?[\s\-/]*|[\(（\[［【]\s*(?:售|暫|洽)\s*[\)）\]］】][\s\-/]*|\[\s*販售[^\]]*\]|【\s*販售[^】]*】|\s)+",
        "",
        title,
    ).strip()
    km = KNOWN_LOCATION_PREFIX_RE.match(cleaned_title)
    if km:
        return km.group(1)
    first_tok = cleaned_title.split()[0].strip() if cleaned_title.split() else ""
    if first_tok and len(first_tok) <= 6 and not any(tok in first_tok.lower() for tok in NON_LOCATION_TOKENS):
        return first_tok
    return "全國"


def extract_author_pushes(soup, author):
    author_id = ""
    if author:
        clean_id = re.sub(r"\(.*?\)", "", author).strip()
        if clean_id and clean_id != "-":
            author_id = clean_id.split()[0].lower()

    if not author_id:
        for meta in soup.find_all("div", class_="article-metaline"):
            tag = meta.find("span", class_="article-meta-tag")
            val = meta.find("span", class_="article-meta-value")
            if tag and val and "作者" in tag.text:
                clean_id = re.sub(r"\(.*?\)", "", val.text).strip()
                if clean_id:
                    author_id = clean_id.split()[0].lower()
                break

    if not author_id:
        return []

    author_pushes = []
    for push in soup.find_all("div", class_="push"):
        uid_el = push.find("span", class_="push-userid")
        cnt_el = push.find("span", class_="push-content")
        if not uid_el or not cnt_el:
            continue
        uid = uid_el.text.strip().rstrip(":").strip().lower()
        if uid == author_id:
            cnt = re.sub(r"^[:：\s]+", "", cnt_el.text).strip()
            if cnt:
                author_pushes.append(cnt)

    return author_pushes


def determine_push_status(author_pushes, item_key=None):
    if not author_pushes:
        return None
    current_status = None
    status_pat = r"(?:已?售出|已售|已?賣出|已?停售|洽中|已?暫售|已?收[訂定]|續[賣售])"
    for cnt in author_pushes:
        target_cnt = cnt
        if item_key:
            other_keys = [str(k) for k in range(1, 10) if str(k) != str(item_key)]
            item_ref_re = re.compile(
                rf"(?:^|\b){item_key}(?:[\.、,&＆]\s*[1-9](?!\d))*[\.、\s\-:]*({status_pat})"
            )
            if any(
                re.search(rf"(?:^|\b){k}(?:[\.、,&＆]\s*[1-9](?!\d))*[\.、\s\-:]*{status_pat}", cnt)
                for k in other_keys
            ):
                m_item = item_ref_re.search(cnt)
                if not m_item:
                    continue
                target_cnt = m_item.group(1)

        if any(resume in target_cnt for resume in [
            "買家棄單", "被放鳥", "放棄購買", "繼續販售", "繼續賣", "重新釋出", "續賣", "續售",
        ]):
            current_status = "販售中"
            continue

        clean_cnt = _strip_sold_false_positives(target_cnt)
        clean_cnt = re.sub(r"[不未沒]收[訂定]", "", clean_cnt)
        cnt_lower = clean_cnt.lower()

        if any(kw in clean_cnt for kw in [
            "已售出", "已售", "售出", "賣出", "已賣出", "已讓出", "讓出", "停售", "已停售",
            "感謝本版", "感謝版", "面交完成", "已面交",
        ]) or any(kw in cnt_lower for kw in ["感謝macshop", "感謝ptt"]):
            current_status = "已售出"
        elif any(kw in clean_cnt for kw in [
            "暫售", "已暫售", "保留中", "暫保留", "已預訂", "預訂中", "已預定", "預定中",
            "已暫訂", "暫訂", "已暫定", "暫定", "收訂", "已收訂", "收定", "已收定",
        ]):
            current_status = "暫售"
        elif any(kw in clean_cnt for kw in ["洽中", "已洽中", "恰中", "面交中", "來信眾多洽中"]):
            current_status = "洽中"
        elif any(neg in target_cnt for neg in [
            "未售出", "尚未售出", "還沒售出", "未售",
            "未賣出", "尚未賣出", "還沒賣出",
            "釋出",
        ]):
            current_status = "販售中"

    return current_status


def _normalize_pencil_text(text):
    """Strip URLs, PTT boilerplate, and soft lowercase ASCII line-wraps for Pencil matching."""
    if not text:
        return ""
    cleaned = text.split("★請再次確認")[0]
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = clean_block_template(cleaned)
    cleaned = re.sub(r"([a-z])\n([a-z])", r"\1\2", cleaned)
    return cleaned


def _price_excludes_apple_pencil(item_price_str, price):
    """Return True if the extracted item price clearly corresponds to the bare iPad without Pencil."""
    if not item_price_str:
        return False
    price_clean = _normalize_pencil_text(item_price_str)
    if not price_clean:
        return False

    # Check if price explicitly sits on an "不含筆 / 不含Pencil" line
    if price is not None:
        for line in price_clean.splitlines():
            if re.search(r"(?i)不含[^\n\r]*?(?:p[ae]nc[ei]{1,2}l|筆)", line):
                line_prices = parse_price_candidates(line, min_val=100)
                if price in line_prices:
                    return True

        # Check if a higher bundle price is explicitly offered (e.g. "iPad 4000 / 筆 1300 / 合售 5000")
        bundle_matches = re.finditer(
            r"(?i)(?:合售|合購|一起買?|兩件合售|兩者一起|全部一起|含(?:第?[一二12]代|pro)?筆|含\s*(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l)[^\n\r\d]{0,15}(?:NT\$?|NTD|\$)?\s*([\d,]{3,6})",
            price_clean,
        )
        for bm in bundle_matches:
            bundle_val = int(bm.group(1).replace(",", ""))
            if bundle_val > price:
                return True

    # Check if Pencil has its own standalone price line (excluding "單買筆" / "原價" notes)
    for line in price_clean.splitlines():
        if re.search(r"單(?:買|售|購)筆|原價|官方定價|官網價", line):
            continue
        has_pencil = bool(re.search(r"(?i)(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l|(?<![一二12]代)\b筆\b|(?<!\S)筆\s*[:：=\d]", line))
        has_ipad = bool(re.search(r"(?i)ipad|平板|合售|合購|一起|不拆", line))
        if has_pencil and not has_ipad:
            pencil_prices = parse_price_candidates(line, min_val=100)
            if pencil_prices and (price is None or price not in pencil_prices):
                return True
        # Handle single-line split prices like "iPad mini 6 $7500 + Apple Pencil $1700"
        if has_pencil and price is not None and not re.search(r"單(?:買|售|購)筆", line):
            sep_m = re.search(
                r"(?i)(?:app(?:le|el)\s*)?(?:p[ae]nc[ei]{1,2}l(?:\s*(?:pro|usb[\s\-]?c|[12]))?|(?<![含附贈送帶])[12一二]?代?筆)\s*[:：=\s]\s*(?:NT\$?|NTD|\$)?\s*([\d,]{3,5})",
                line,
            )
            if sep_m:
                sep_val = int(sep_m.group(1).replace(",", ""))
                if 500 <= sep_val < price and sep_val < 6000:
                    return True

    return False


def _filter_unsplit_numbered_section(section_text):
    """When a non-multi post has numbered items in a section, keep only the iPad mini item(s)."""
    if not section_text:
        return ""
    sub_items = split_items_flexibly(section_text)
    if len(sub_items) <= 1:
        return section_text
    mini_vals = [v for v in sub_items.values() if re.search(r"(?i)ipad\s*mini|mini\s*[4-8]", normalize_device_text(v))]
    return "\n".join(mini_vals) if mini_vals else ""


def detect_ipad_mini_apple_pencil(
    title,
    item_model_str,
    item_spec_str,
    item_price_str,
    body_text,
    item_box_str="",
    is_multi_item=False,
    price=None,
    status="販售中",
):
    """
    Detect whether an iPad mini item includes a genuine Apple Pencil.
    Returns (has_apple_pencil: bool, apple_pencil: str | None).
    """
    if _price_excludes_apple_pencil(item_price_str, price):
        return False, None

    if is_multi_item:
        primary_parts = [item_model_str, item_spec_str, item_box_str, item_price_str]
        scoped_raw = "\n".join(_normalize_pencil_text(p) for p in primary_parts if p)
    else:
        clean_title = SALES_TAG_RE.sub("", title or "").strip()
        price_items = split_items_flexibly(item_price_str)
        effective_spec = _filter_unsplit_numbered_section(item_spec_str) if len(price_items) >= 2 else item_spec_str
        effective_box = _filter_unsplit_numbered_section(item_box_str) if len(price_items) >= 2 else item_box_str
        primary_parts = [clean_title, item_model_str, effective_spec, effective_box, item_price_str]
        primary_raw = "\n".join(_normalize_pencil_text(p) for p in primary_parts if p)
        if len(price_items) >= 2:
            scoped_raw = primary_raw
        else:
            body_clean = _normalize_pencil_text(body_text)
            scoped_raw = f"{primary_raw}\n{body_clean}".strip() if body_clean else primary_raw

    if not scoped_raw:
        return False, None

    # Ignore an "不含Pencil $X" clause when a higher bundle price actually matched `price`
    effective_for_neg = scoped_raw
    if price is not None and item_price_str:
        has_matching_bundle_line = any(
            re.search(r"(?i)(?<!不)含[^\n\r]*?(?:p[ae]nc[ei]l|筆)", ln)
            and price in parse_price_candidates(ln, min_val=100)
            for ln in _normalize_pencil_text(item_price_str).splitlines()
        )
        if has_matching_bundle_line:
            effective_for_neg = "\n".join(
                ln for ln in scoped_raw.splitlines()
                if not re.search(r"(?i)不含[^\n\r]*?(?:p[ae]nc[ei]l|筆)", ln)
            )

    if APPLE_PENCIL_NEGATION_RE.search(effective_for_neg):
        return False, None
    for pm in APPLE_PENCIL_PEN_SOLD_RE.finditer(effective_for_neg):
        prefix = effective_for_neg[max(0, pm.start() - 4):pm.start()]
        if status == "已售出" and re.search(r"[+＋&＆和及與跟]\s*$", prefix):
            continue
        return False, None
    if APPLE_PENCIL_OPTIONAL_RE.search(effective_for_neg):
        return False, None
    if status != "已售出" and re.search(r"(?i)(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l[^\n\r]{0,20}?(?:已|已經)?(?:售出|賣出|停售)", effective_for_neg):
        return False, None
    if re.search(r"(?i)(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l[^\n\r]{0,20}?\d{3,5}[^\n\r]{0,10}?(?:已?售出|已?售|已賣出)", effective_for_neg):
        return False, None

    # Strip noise (non-stylus "筆" compounds, case slots, wear notes, adapters) & third-party styluses
    cleaned = APPLE_PENCIL_NOISE_RE.sub(" ", effective_for_neg)
    has_third_party = bool(APPLE_PENCIL_THIRD_PARTY_RE.search(cleaned))
    cleaned = APPLE_PENCIL_THIRD_PARTY_CLAUSE_RE.sub(" ", cleaned)

    # Check if an explicit Apple Pencil mention remains after stripping third-party clauses
    has_explicit_apple_pencil = bool(
        re.search(r"(?i)(?:app(?:le|el)\s*)?p[ae]nc[ei]{1,2}l|\bapple\s*pen\s*pro\b|原廠[^\n\r，。,.]{0,10}筆", cleaned)
    )
    if has_third_party and not has_explicit_apple_pencil:
        return False, None

    for variant_label, pat in APPLE_PENCIL_VARIANT_PATTERNS:
        if pat.search(cleaned):
            return True, variant_label

    if APPLE_PENCIL_GENERIC_RE.search(cleaned):
        return True, None

    return False, None


def _detect_capacity(text):
    for pat, cap in CAPACITY_PATTERNS:
        if pat.search(text):
            return cap, True
    return "未標示", False


def parse_single_phone(
    item_model_str,
    item_spec_str,
    item_price_str,
    title,
    body_text,
    article_id,
    url,
    timestamp,
    date_str,
    location,
    battery,
    is_multi_item=False,
    push_status=None,
    warranty=None,
    item_box_str="",
    is_single_price_bundle=False,
):
    """
    Parse a single candidate listing item into a normalized device record
    (supported: iPhone 13-18, iPad mini 4-8, iPad Pro), or return None if invalid/accessory.
    """
    raw_text_to_check = f"{item_model_str} {item_spec_str}" if is_multi_item else f"{title} {item_model_str} {item_spec_str}"
    normalized_text = normalize_device_text(raw_text_to_check).lower()
    normalized_model_only = normalize_device_text(item_model_str).lower()
    normalized_title = normalize_device_text(title).lower()

    # Early accessory rejection before device classification
    if is_accessory_item(item_model_str, item_spec_str, title, price=None, is_multi_item=is_multi_item, price_checked=False):
        return None

    capacity_explicit = False
    quality_flags = []
    text_for_cap = f"{item_model_str} {item_spec_str}" if is_multi_item else f"{item_model_str} {item_spec_str} {title}"

    # Check if this is clearly a non-target Apple device (Mac / Watch / AirPods / HomePod / iPad Air)
    # when item_model_str does not name an iPhone or iPad Pro/mini.
    has_non_target_only = (
        re.search(r"(?<![a-zA-Z])(?:macbook|mac\s*mini|mac\s*studio|mac\s*pro|imac|apple\s*watch|airpods|homepod|ipad\s*air)(?![a-zA-Z])", normalized_model_only)
        and not re.search(r"(?<![a-zA-Z])(?:iphone|ipad\s*pro|ipad\s*mini)(?![a-zA-Z])", normalized_model_only)
    )
    if has_non_target_only:
        return None

    # Allow bare "mini 8" / "mini8" in multi-item posts if the title mentions iPad and item is not Mac/HomePod/iPhone
    allow_bare_mini = (
        "ipad" in normalized_title
        and not re.search(r"(?<![a-zA-Z])(?:mac|homepod|iphone|ipad\s*air|ipad\s*pro)(?![a-zA-Z])", normalized_text)
        and bool(re.search(r"(?<![a-zA-Z])mini\s*[4-8]\b", normalized_text))
    )

    # 1. iPad Pro (strictly isolated to normalized_text so multi-item titles never hijack other items)
    if re.search(r"(?<![a-zA-Z])ipad\s*pro\b", normalized_text):
        device_type = "ipad_pro"
        found_series = "iPad Pro"
        size_match = re.search(r'(?i)(11|12\.9|13)\s*(?:吋|inch|英吋|")?', normalized_text)
        size = f"{size_match.group(1)}-inch" if size_match else "尺寸未明"
        chip_match = re.search(r"(?i)\b(M[1-5])\b", normalized_text)
        chip = chip_match.group(1).upper() if chip_match else "世代未明"
        if not chip_match:
            quality_flags.append("世代未辨識")
        if not size_match:
            quality_flags.append("尺寸未辨識")
        is_cellular = bool(CELLULAR_RE.search(normalized_text))
        full_model = f"iPad Pro {size} {chip} ({'Cellular' if is_cellular else 'WiFi'})"
        capacity, capacity_explicit = _detect_capacity(text_for_cap)

    # 2. iPad mini
    elif "ipad mini" in normalized_text or allow_bare_mini:
        device_type = "ipad_mini"
        found_series = None

        # Strip screen size mentions (e.g., 8.3吋 / 8吋 / 7.9吋) so they never match mini 8 / mini 7
        text_for_mini_series = SCREEN_SIZE_RE.sub(" ", normalized_text)

        if IPAD_MINI_8_RE.search(text_for_mini_series):
            found_series = "iPad mini 8"
        elif IPAD_MINI_7_RE.search(text_for_mini_series):
            found_series = "iPad mini 7"
        elif IPAD_MINI_6_RE.search(text_for_mini_series):
            found_series = "iPad mini 6"
        elif IPAD_MINI_5_RE.search(text_for_mini_series):
            found_series = "iPad mini 5"
        elif IPAD_MINI_4_RE.search(text_for_mini_series):
            found_series = "iPad mini 4"
        else:
            return None

        connectivity = "Cellular" if CELLULAR_RE.search(normalized_text) else "WiFi"
        full_model = f"{found_series} ({connectivity})"
        capacity, capacity_explicit = _detect_capacity(text_for_cap)

    # 3. iPhone 13-18
    else:
        device_type = "iphone"
        found_series = None
        model_search_scope = normalized_text
        for s_num in ("18", "17", "16", "15", "14", "13"):
            pattern = rf"(?i)iphone\s*{s_num}(?!\d)|\bi{s_num}(?!\d)"
            if re.search(pattern, model_search_scope):
                found_series = f"iPhone {s_num}"
                break
        if not found_series:
            return None

        submodel = "標準版"
        valid_subs = SERIES_VALID_SUBMODELS.get(found_series, [("Pro Max", r"(?i)pro\s*max"), ("Pro", r"(?i)pro")])
        for name, pat in valid_subs:
            if re.search(pat, model_search_scope):
                submodel = name
                break
        full_model = f"{found_series} {submodel}".replace(" 標準版", "")
        capacity, capacity_explicit = _detect_capacity(text_for_cap)

    # Validate capacity against Apple's official released configs
    valid_caps = None if device_type == "ipad_pro" else VALID_MODEL_CAPACITIES.get(full_model)
    if not valid_caps and device_type != "ipad_pro":
        return None

    if valid_caps and capacity_explicit and capacity not in valid_caps:
        quality_flags.append("容量規格不符")
        found_valid = None
        for pat, cap in CAPACITY_PATTERNS:
            if cap in valid_caps and pat.search(text_for_cap):
                found_valid = cap
                break
        capacity = found_valid or "未標示"

    # Status and price extraction
    status, sold_in_title, sold_in_body = check_sold_status(
        title,
        body_text,
        item_price_str,
        push_status=push_status,
        is_multi_item=is_multi_item,
        model_str=item_model_str,
        spec_str=item_spec_str,
    )
    (
        price,
        distinct_candidates,
        is_drop_or_discount,
        had_sub_threshold_price,
        inline_prev_price,
        inline_initial_price,
    ) = extract_price_details(
        item_price_str,
        body_text,
        series=found_series,
        allow_body_fallback=not is_multi_item,
    )

    # Reject items whose only listed prices are below realistic device thresholds (likely accessories or junk parts)
    if price is None and had_sub_threshold_price:
        return None

    if not capacity_explicit:
        quality_flags.append("容量未明確標示")
    if price is None:
        quality_flags.append("價格未辨識")
    if len(distinct_candidates) > 1 and not is_drop_or_discount:
        quality_flags.append("價格欄含多個金額")
    bundle_check_text = f"{title} {item_price_str}" if not is_multi_item else f"{item_model_str} {item_price_str}"
    if BUNDLE_TITLE_PRICE_RE.search(bundle_check_text):
        quality_flags.append("疑似合售")

    flag_penalties = {
        "世代未辨識": 15,
        "尺寸未辨識": 10,
        "容量未明確標示": 15,
        "價格未辨識": 35,
        "價格欄含多個金額": 25,
        "疑似合售": 25,
    }
    quality_score = max(0, 100 - sum(flag_penalties.get(flag, 0) for flag in quality_flags))

    if is_accessory_item(item_model_str, item_spec_str, title, price=price, is_multi_item=is_multi_item, price_checked=True):
        return None

    cleaned_price_str = clean_block_template(item_price_str)
    if price is None and status == "已售出":
        raw_price_str = cleaned_price_str or "售出未留價格"
    else:
        raw_price_str = cleaned_price_str

    resolved_warranty = warranty or ("-" if found_series == "iPad mini 8" else "已過保")

    if device_type == "ipad_mini":
        has_apple_pencil, apple_pencil = detect_ipad_mini_apple_pencil(
            title=title,
            item_model_str=item_model_str,
            item_spec_str=item_spec_str,
            item_price_str=item_price_str,
            body_text=body_text,
            item_box_str=item_box_str,
            is_multi_item=is_multi_item and not is_single_price_bundle,
            price=price,
            status=status,
        )
    else:
        has_apple_pencil, apple_pencil = False, None

    return {
        "article_id": article_id,
        "device_type": device_type,
        "series": found_series,
        "model": full_model,
        "capacity": capacity,
        "price": price,
        "status": status,
        "sold_in_title": sold_in_title,
        "sold_in_body": sold_in_body,
        "location": location,
        "battery": battery,
        "warranty": resolved_warranty,
        "date_str": date_str,
        "timestamp": timestamp,
        "url": url,
        "title": clean_text(title),
        "raw_price_str": clean_text(raw_price_str),
        "quality_score": quality_score,
        "quality_flags": json.dumps(quality_flags, ensure_ascii=False),
        "inline_prev_price": inline_prev_price,
        "inline_initial_price": inline_initial_price,
        "has_apple_pencil": has_apple_pencil,
        "apple_pencil": apple_pencil,
    }


def _title_status_rank(title):
    """Return status precedence rank (已售出=3 > 暫售=2 > 洽中=1 > 販售中=0) for a title."""
    return STATUS_RANK[_detect_title_status(title)]


def parse_article_html(article_id, url, title, author, timestamp, raw_html):
    if not raw_html:
        return []
    soup = BeautifulSoup(raw_html, "lxml")
    main = soup.find("div", id="main-content")
    if not main:
        return []

    date_str = datetime.datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")

    html_title = None
    for meta in soup.find_all("div", class_="article-metaline"):
        tag = meta.find("span", class_="article-meta-tag")
        val = meta.find("span", class_="article-meta-value")
        if tag and val and "標題" in tag.text:
            t_val = val.text.strip()
            if t_val:
                html_title = t_val
            break

    author_pushes = extract_author_pushes(soup, author)

    # Remove metaline header and push divs before reading body_text so html_title/author
    # cannot bleed into body_text and line 1 keeps its start boundary for standalone markers.
    for el in main.find_all("div", class_=["article-metaline", "article-metaline-right", "push"]):
        el.decompose()

    body_text = main.text
    body_text = re.sub(r"(?i)sent from.*?on my iphone[^\n\r]*", "", body_text)
    body_text = re.sub(r"(?i)sent from[^\n\r]+", "", body_text)
    body_text = re.sub(r"※\s*發信站:.*", "", body_text, flags=re.DOTALL)

    list_title = title or ""
    html_title_str = html_title or ""
    has_sales_tag = bool(SALES_TAG_RE.search(list_title) or SALES_TAG_RE.search(html_title_str))
    if not has_sales_tag:
        has_other_board_tag = bool(
            OTHER_BOARD_TAG_RE.search(list_title) or OTHER_BOARD_TAG_RE.search(html_title_str)
        )
        has_status_title = _title_status_rank(list_title) > 0 or _title_status_rank(html_title_str) > 0
        has_sale_body_blocks = bool(
            SALE_BODY_MODEL_TAG_RE.search(body_text) and SALE_BODY_PRICE_TAG_RE.search(body_text)
        )
        if has_other_board_tag or not (has_status_title or has_sale_body_blocks):
            return []

    valid_list = bool(list_title and SALES_TAG_RE.sub("", list_title).strip())
    valid_html = bool(html_title_str and SALES_TAG_RE.sub("", html_title_str).strip())

    # PTT Shift+T updates the board/search list title without changing the article's
    # internal metaline title, while body edits (E) may update html_title.
    # Use whichever title has a higher status rank; on equal rank, prefer html_title
    # so Shift+T list-title truncation (~40 chars) does not drop trailing details.
    if valid_list and valid_html:
        if _title_status_rank(list_title) > _title_status_rank(html_title_str):
            title = list_title
        else:
            title = html_title_str
    elif valid_html:
        title = html_title_str
    elif valid_list:
        title = list_title
    else:
        title = list_title or html_title_str or ""

    if is_pure_accessory_title(title):
        return []

    location = extract_location(title, body_text)
    body_battery = extract_battery(body_text)
    warranty = extract_warranty(body_text, default_warranty=None)

    model_block = clean_block_template(extract_block("型號", ["規格", "保固", "售價", "價格"], body_text))
    spec_block = clean_block_template(extract_block("規格", ["保固", "盒裝配件", "售價", "價格"], body_text))
    box_acc_block = clean_block_template(
        extract_block(
            r"(?:盒裝配件|盒裝|配件)",
            ["售價", "價格", "欲售價格", "交易方式/地點", "交易方式", "交易地點", "連絡方式", "商品照/補充說明"],
            body_text,
        )
    )
    price_block = clean_block_template(
        extract_block(r"(?:售價|價格|欲售價格)", ["交易方式/地點", "交易方式", "交易地點", "連絡方式", "商品照/補充說明"], body_text)
    )

    # Fallback for older "欲售物品：" / "欲售價格：" format
    if not model_block:
        m_alt = re.search(r"欲售物品\s*[:：]\s*([^\n\r]+)", body_text)
        if m_alt:
            model_block = m_alt.group(1).strip()
    if not price_block:
        p_alt = re.search(r"欲售價格\s*[:：]\s*([^\n\r]+)", body_text)
        if p_alt:
            price_block = p_alt.group(1).strip()

    model_items = split_items_flexibly(model_block)
    spec_items = split_items_flexibly(spec_block)
    box_acc_items = split_items_flexibly(box_acc_block)
    price_items = split_items_flexibly(price_block)
    p_lines = [l.strip() for l in price_block.split("\n") if l.strip()] if price_block else []

    results = []

    # Guard against unnumbered model lines splitting a single-price post into duplicates
    has_numbered_models = bool(re.search(r"(?m)^[\(（]?[0-9A-Za-z①-⑤❶-❺一二三][\)）\.、\s\-]", model_block))
    is_multi_post = len(model_items) > 1 and (has_numbered_models or len(price_items) > 1 or len(p_lines) > 1)

    if is_multi_post:
        shared_spec = spec_block if (not spec_items and spec_block and len(spec_block.splitlines()) == 1) else ""
        non_accessory_model_count = sum(
            1 for m_val in model_items.values()
            if classify_accessory_text(m_val) != "accessory_only"
            and bool(re.search(r"(?<![a-zA-Z])(?:ipad|ipda|iphone|mini\s*[4-8])(?![a-zA-Z])", normalize_device_text(m_val)))
        )
        is_single_price_bundle = (
            len(price_items) <= 1
            and len(parse_price_candidates(price_block, min_val=100)) <= 1
            and non_accessory_model_count <= 1
        )
        mini_model_count = sum(
            1 for m_val in model_items.values()
            if re.search(r"(?i)ipad\s*mini|mini\s*[4-8]", normalize_device_text(m_val))
            and classify_accessory_text(m_val) != "accessory_only"
        )
        mini_box_lines = ""
        if not box_acc_items and box_acc_block and mini_model_count == 1:
            mini_box_lines = "\n".join(
                ln for ln in box_acc_block.splitlines()
                if re.search(r"(?i)ipad\s*mini", normalize_device_text(ln))
            )
        for idx, (k, m_val) in enumerate(model_items.items()):
            s_val = spec_items.get(k, shared_spec)
            b_val = box_acc_items.get(k, "")
            if not b_val and mini_box_lines and re.search(r"(?i)ipad\s*mini|mini\s*[4-8]", normalize_device_text(m_val)):
                b_val = mini_box_lines
            p_val = price_items.get(k, "")
            if not p_val and not price_items and idx < len(p_lines):
                p_val = p_lines[idx]
            item_push_status = determine_push_status(author_pushes, item_key=k)
            item_battery = extract_battery(f"{m_val} {s_val}")
            parsed = parse_single_phone(
                item_model_str=m_val,
                item_spec_str=s_val,
                item_price_str=p_val,
                title=title,
                body_text=body_text,
                article_id=article_id,
                url=url,
                timestamp=timestamp,
                date_str=date_str,
                location=location,
                battery=item_battery,
                is_multi_item=True,
                push_status=item_push_status,
                warranty=warranty,
                item_box_str=b_val if not is_single_price_bundle else box_acc_block,
                is_single_price_bundle=is_single_price_bundle,
            )
            if parsed:
                parsed["item_index"] = len(results) + 1
                results.append(parsed)
        return results

    # Single-item post
    item_push_status = determine_push_status(author_pushes, item_key=None)
    parsed = parse_single_phone(
        item_model_str=model_block,
        item_spec_str=spec_block,
        item_price_str=price_block,
        title=title,
        body_text=body_text,
        article_id=article_id,
        url=url,
        timestamp=timestamp,
        date_str=date_str,
        location=location,
        battery=body_battery,
        is_multi_item=False,
        push_status=item_push_status,
        warranty=warranty,
        item_box_str=box_acc_block,
    )
    if parsed:
        parsed["item_index"] = 1
        results.append(parsed)

    return results
