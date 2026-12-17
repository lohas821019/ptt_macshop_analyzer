import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analyzer
import database
import parser


def make_ptt_html(title, body, author="seller01 (test)", pushes=None):
    push_html = ""
    for uid, cnt in (pushes or []):
        push_html += (
            f'<div class="push"><span class="push-tag">→ </span>'
            f'<span class="push-userid">{uid}</span>'
            f'<span class="push-content">: {cnt}</span></div>'
        )
    return (
        f'<html><body><div id="main-content">'
        f'<div class="article-metaline"><span class="article-meta-tag">作者</span>'
        f'<span class="article-meta-value">{author}</span></div>'
        f'<div class="article-metaline"><span class="article-meta-tag">標題</span>'
        f'<span class="article-meta-value">{title}</span></div>'
        f'{body}\n{push_html}</div></body></html>'
    )


class TestParserAccessoryAndModels(unittest.TestCase):
    TS = 1795962448
    URL = "https://www.ptt.cc/bbs/MacShop/M.1795962448.A.001.html"

    def parse(self, title, body, aid="M.TEST.A.001", pushes=None):
        html = make_ptt_html(title, body, pushes=pushes)
        return parser.parse_article_html(aid, self.URL, title, "seller01", self.TS, html)

    def test_rejects_ipad_mini_8_accessories_including_typos(self):
        accessory_cases = [
            ("[販售] 全台 iPad mini 8 聰穎雙面夾海軍藍", "[型號] MKR44FE/A\n[規格] 聰穎雙面夾，適用於 iPad mini (A20 Pro) - 海軍藍色\n[售價] $2,000"),
            ("[販售] 台北 ipdamini8 Smart Folio 保護殼", "[型號] ipdamini8 聰穎雙面夾\n[規格] 海軍藍\n[售價] 1500"),
            ("[販售] 桃園 ipda mini 8 保護貼 鋼化膜", "[型號] ipda mini 8 玻璃保護貼\n[售價] 500"),
            ("[販售] 新竹 mini8 Apple Pencil Pro", "[型號] Apple Pencil Pro\n[規格] 適用 iPad mini 8\n[售價] 3200"),
            ("[販售] 台中 mini 8 巧控鍵盤 轉接頭 充電線", "[型號] iPad mini 8 配件組\n[售價] 3500"),
            ("[販售] 高雄 ipad mini 8 原廠配件 充電頭", "[型號] 原廠充電器+充電線\n[售價] 1200"),
            ("[販售] 雙北 二手 iPad mini 8.3吋 保護套", "[型號] SwitchEasy iPad mini 8.3吋 保護套\n[規格] 8.3吋, 支援iPad mini 6/7\n[售價] 300"),
            ("[販售] 全國 iPad mini 8 128G 專用保護殼", "[型號] iPad mini 8 專用防摔殼\n[售價] 800"),
        ]
        for title, body in accessory_cases:
            with self.subTest(title=title):
                self.assertEqual(self.parse(title, body), [], f"Should reject accessory: {title}")

    def test_keeps_legitimate_ipad_mini_8_variants(self):
        valid_cases = [
            ("[販售] 台中 iPad mini 8 WiFi 128g 星光", "[型號] ipad mini 8\n[規格] 128g wifi\n[售價] 20500", "iPad mini 8 (WiFi)", "128G", 20500),
            ("[販售] 雙北 ipdamini8 256G LTE", "[型號] ipdamini8\n[規格] 256G LTE\n[售價] 28000", "iPad mini 8 (Cellular)", "256G", 28000),
            ("[販售] 台中 iPad mini 128 A20", "[型號] iPad mini (A20 Pro) 2026 Wi-Fi\n[規格] 128GB / Wi-Fi\n[售價] 20800", "iPad mini 8 (WiFi)", "128G", 20800),
            ("[販售] 雙北 ipad mini a20 pro 256gb LTE", "[型號] ipad mini a20 pro\n[規格] 午夜色 256gb LTE\n[售價] 30000 配合時間地點-500", "iPad mini 8 (Cellular)", "256G", 30000),
            ("[販售] 宜蘭 iPad mini 8 黑/128/WIFI", "[型號] iPad mini 8 黑色 128G WIFI\n[規格] WIFI 128G\n[盒裝配件] 含原廠保護殼不拆賣\n[售價] 20000", "iPad mini 8 (WiFi)", "128G", 20000),
            ("[販售] 台北 iPad mini 8 128G (已售出)", "[型號] iPad mini 8 WiFi 128G\n[售價] 已售出", "iPad mini 8 (WiFi)", "128G", None),
        ]
        for title, body, exp_model, exp_cap, exp_price in valid_cases:
            with self.subTest(title=title):
                res = self.parse(title, body)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["series"], "iPad mini 8")
                self.assertEqual(res[0]["model"], exp_model)
                self.assertEqual(res[0]["capacity"], exp_cap)
                self.assertEqual(res[0]["price"], exp_price)

    def test_rejects_other_model_accessories_and_keeps_bundles(self):
        # Pure iPad Pro / iPhone accessories must be rejected
        self.assertEqual(
            self.parse("[販售] 台南 iPad Pro M4/M5 11吋 巧控鍵盤 黑色", "[型號] 巧控鍵盤\n[售價] 7000"),
            [],
        )
        self.assertEqual(
            self.parse("[販售] 桃園 iPad Pro 用巧控鍵盤/Pencil Pro", "[型號] 1.\nApple 巧控鍵盤 A2974\n13 吋 iPad Pro M4適用\n2.\nApple Pencil Pro\n[售價] 1.6500\n2.3000"),
            [],
        )
        self.assertEqual(
            self.parse("[販售] 台中 全新iPad mini 7保護殼/iphone17", "[型號] 1.全新未拆封ipad mini 6/7原廠聰穎保護殼\n2.全新已拆封 casetify iphone 17手機殼\n[售價] 1.900\n2.700"),
            [],
        )

        # Legitimate device with bundled accessories or condition note must be kept
        bundle_res = self.parse(
            "[販售] 台北 iPad mini A17 Pro 256g+Pencil+殼",
            "[型號] iPad mini 7（A17 Pro) 256g wifi 太空灰 x 1\nApple Pencil Pro x 1\nUAG CASE x1\n[售價] 整組不拆售 19000元",
        )
        self.assertEqual(len(bundle_res), 1)
        self.assertEqual(bundle_res[0]["series"], "iPad mini 7")
        self.assertEqual(bundle_res[0]["price"], 19000)

        cond_res = self.parse(
            "[販售] 台南 iPhone 15 pro 256G 鈦",
            "[型號] iPhone 15 pro 256G 原鈦色\n[規格] 256G 原鈦色\n已重貼全新imos螢幕保護貼\n[售價] 27000",
        )
        self.assertEqual(len(cond_res), 1)
        self.assertEqual(cond_res[0]["model"], "iPhone 15 Pro")
        self.assertEqual(cond_res[0]["price"], 27000)

    def test_multi_item_cross_device_isolation(self):
        res = self.parse(
            "[販售] 全國 macbook mac mini ipad pro / mini",
            "[型號]\n1.ipad pro 11吋 m5 512G 銀\n2.ipad mini 7 512g 紫\n3.macbook pro m5 1Tb\n4.mac mini m2 256gb\n"
            "[規格]\n1.512Gb 銀\n2.512Gb 紫\n3.1tb\n4.256gb\n"
            "[售價]\n1.39000\n2.27500\n3.74900\n4.10000",
        )
        self.assertEqual(len(res), 2)
        self.assertEqual(res[0]["model"], "iPad Pro 11-inch M5 (WiFi)")
        self.assertEqual(res[0]["price"], 39000)
        self.assertEqual(res[1]["model"], "iPad mini 7 (WiFi)")
        self.assertEqual(res[1]["capacity"], "512G")
        self.assertEqual(res[1]["price"], 27500)

        mixed_acc = self.parse(
            "[販售] 全國 iPad mini 7/保護殼/Apple Pencil 2",
            "[型號]\n1.\nIPad mini 7 128g WiFi 太空灰\n贈送一個全新保護貼\n2.\nIPad mini 7 原廠聰穎雙面夾\n3.\nApple Pencil 2\n"
            "[售價]\n1.11500\n2.1000\n3.1600",
        )
        self.assertEqual(len(mixed_acc), 1)
        self.assertEqual(mixed_acc[0]["series"], "iPad mini 7")
        self.assertEqual(mixed_acc[0]["price"], 11500)

    def test_price_msrp_and_conditional_discount(self):
        res_cond = self.parse(
            "[販售] IPad mini 8 128g 太空灰",
            "[型號] iPad mini 8 太空灰\n[規格] 128G\n[售價] 21500\n配合地點板橋面交 21000",
        )
        self.assertEqual(len(res_cond), 1)
        self.assertEqual(res_cond[0]["price"], 21000)
        self.assertEqual(res_cond[0]["location"], "全國")
        self.assertEqual(json.loads(res_cond[0]["quality_flags"]), [])

        res_msrp = self.parse(
            "[販售] 高雄 iPhone 16 Pro Max 256G",
            "[型號] iPhone 16 Pro Max\n[規格] 256G\n[售價] 41500/支 原價：44900",
        )
        self.assertEqual(len(res_msrp), 1)
        self.assertEqual(res_msrp[0]["price"], 41500)
        self.assertIsNone(res_msrp[0]["inline_prev_price"])
        self.assertEqual(json.loads(res_msrp[0]["quality_flags"]), [])

    def test_inline_price_drop_extraction_and_false_positive_guards(self):
        drop_cases = [
            ("26,500 降價26000", 26000, 26500, 26500),
            ("$14,000>$12,500", 12500, 14000, 14000),
            ("18,900 > 17,900 > 再降為 16,900", 16900, 17900, 18900),
            ("24000->22500->21500（已售出）", 21500, 22500, 24000),
            ("21000（原22000降價）", 21000, 22000, 22000),
            ("原價44,900→41,000->40,500-》40,000", 40000, 40500, 41000),
            ("22000 11/03以調整售價20000", 20000, 22000, 22000),
        ]
        for raw_price, exp_price, exp_prev, exp_init in drop_cases:
            with self.subTest(raw_price=raw_price):
                res = self.parse(
                    "[販售] 台北 iPhone 16 Pro 256G",
                    f"[型號] iPhone 16 Pro\n[規格] 256G\n[售價] {raw_price}",
                )
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["price"], exp_price)
                self.assertEqual(res[0]["inline_prev_price"], exp_prev)
                self.assertEqual(res[0]["inline_initial_price"], exp_init)
                self.assertNotIn("價格欄含多個金額", json.loads(res[0]["quality_flags"]))

        non_drop_cases = [
            ("21500\n配合地點板橋面交 21000", 21000),
            ("256GB: $22000 512GB: $26000", 22000),
            ("購入價格：39,400 欲售價格：28,000", 39400),
            ("18000，可議 原價21900，直營店舊換新17500購入", 18000),
            ("26800 （$26500>>12/29前完成交易)", 26800),
            ("三重自取NT$46500，不議價未售出會降價。 其他面交NT$47000。", 46500),
            ("iPhone 16 Pro: NT$33000 AirPods 3: NT$ 3500 合售: NT$36000 請勿議價，賣不出會再降價", 33000),
            ("iPhone 16 Pro : 30000 保護殼 ：6500 合售：35000 已降價 暫不議價", 30000),
        ]
        for raw_price, exp_price in non_drop_cases:
            with self.subTest(raw_price=raw_price):
                res = self.parse(
                    "[販售] 台北 iPhone 16 Pro 256G",
                    f"[型號] iPhone 16 Pro\n[規格] 256G\n[售價] {raw_price}",
                )
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["price"], exp_price)
                self.assertIsNone(res[0]["inline_prev_price"])
                self.assertIsNone(res[0]["inline_initial_price"])


class TestAnalyzerStats(unittest.TestCase):
    def test_ipad_mini_threshold_and_outlier_flagging(self):
        items = [
            {
                "article_id": f"M.100.A.{i:03d}",
                "device_type": "ipad_mini",
                "series": "iPad mini 4",
                "model": "iPad mini 4 (WiFi)",
                "capacity": "32G",
                "price": 2000,
                "status": "已售出",
                "date_str": "2026-11-01",
                "quality_score": 100,
                "quality_flags": "[]",
            }
            for i in range(8)
        ]
        items.append({
            "article_id": "M.100.A.999",
            "device_type": "ipad_mini",
            "series": "iPad mini 4",
            "model": "iPad mini 4 (WiFi)",
            "capacity": "32G",
            "price": 9000,
            "status": "已售出",
            "date_str": "2026-11-02",
            "quality_score": 100,
            "quality_flags": "[]",
        })
        analyzer.flag_price_outliers(items)
        self.assertTrue(items[0]["market_eligible"])
        self.assertFalse(items[-1]["market_eligible"])
        self.assertIn("價格疑似離群", items[-1]["_flags_list"])

        cat = analyzer.analyze_category_data(
            items,
            ["iPad mini 8", "iPad mini 7", "iPad mini 6", "iPad mini 5", "iPad mini 4"],
            ["16G", "32G", "64G", "128G", "256G", "512G", "1TB", "未標示"],
        )
        self.assertEqual(cat["summary"]["items_with_price"], 8)
        self.assertEqual(cat["grouped_stats"][0]["sold_stats"]["median"], 2000)

    def test_preserves_list_title_status_from_shift_t_edit(self):
        html = make_ptt_html(
            "[販售] 雙北 iPad mini 7 128G 太空灰",
            "[型號] iPad mini 7\n[規格] WiFi 128G\n[售價] 12000",
        )
        res = parser.parse_article_html(
            "M.1797080704.A.723",
            "https://www.ptt.cc/bbs/MacShop/M.1797080704.A.723.html",
            "[販售] 雙北 iPad mini 7 128G 太空灰（暫售）",
            "jiro1024",
            1797080704,
            html,
        )
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["status"], "暫售")
        self.assertEqual(res[0]["title"], "[販售] 雙北 iPad mini 7 128G 太空灰（暫售）")

    def test_prefers_html_title_when_body_edit_adds_sold_status(self):
        html = make_ptt_html(
            "[販售] 雙北 iPad mini 7 128G 太空灰 (已售出)",
            "[型號] iPad mini 7\n[規格] WiFi 128G\n[售價] 12000",
        )
        res = parser.parse_article_html(
            "M.TEST.A.002",
            "https://www.ptt.cc/bbs/MacShop/M.TEST.A.002.html",
            "[販售] 雙北 iPad mini 7 128G 太空灰",
            "seller01",
            1797080704,
            html,
        )
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["status"], "已售出")
        self.assertEqual(res[0]["title"], "[販售] 雙北 iPad mini 7 128G 太空灰 (已售出)")


class TestParserStatusSync(unittest.TestCase):
    TS = 1796821412
    URL = "https://www.ptt.cc/bbs/MacShop/M.1796821412.A.368.html"

    def parse_with_titles(self, list_title, html_title, body, aid="M.STATUS.A.001", pushes=None):
        html = make_ptt_html(html_title, body, pushes=pushes)
        return parser.parse_article_html(aid, self.URL, list_title, "seller01", self.TS, html)

    def test_equal_rank_prefers_non_truncated_html_title(self):
        html_title = "[販售] 台北 iPad mini 6 64GB WiFi 太空灰+Apple Pencil 2"
        list_title = "[販售] 台北 iPad mini 6 64GB WiFi 太空灰+App"
        res = self.parse_with_titles(
            list_title,
            html_title,
            "[型號] iPad mini 6\n[規格] 64GB WiFi\n[售價] 10000",
        )
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["status"], "販售中")
        self.assertEqual(res[0]["title"], html_title)

        sold_html = "[販售] 台北 iPhone 16 Pro 256G 沙漠金 (已售出)"
        sold_list = "[販售] 台北 iPhone 16 Pro 256G 砂漠金 (已售"
        sold_res = self.parse_with_titles(
            sold_list,
            sold_html,
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000",
        )
        self.assertEqual(len(sold_res), 1)
        self.assertEqual(sold_res[0]["status"], "已售出")
        self.assertEqual(sold_res[0]["title"], sold_html)

    def test_shift_t_higher_rank_wins_even_when_truncated(self):
        res = self.parse_with_titles(
            "[販售] 台北 iPhone 17 256G 白(售",
            "[販售] 台北 iPhone 17 256G 白色",
            "[型號] iPhone 17\n[規格] 256G\n[售價] 27000",
        )
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["status"], "已售出")

    def test_shift_t_closed_bracket_single_char_and_reserved_titles(self):
        cases = [
            ("[販售] iPhone 18 pro max 勃根地紅 （售）", "[販售] iPhone 18 pro max 勃根地紅 256G", "[型號] iPhone 18 Pro Max\n[規格] 256G\n[售價] 38000", "已售出", "全國"),
            ("[販售] 高雄 臺中 iPhone 18 pro 256g 藍(售)", "[販售] 高雄 臺中 iPhone 18 pro 256g 藍", "[型號] iPhone 18 Pro\n[規格] 256G\n[售價] 33000", "已售出", "高雄"),
            ("[販售] （售）全國 iPhone 16 Pro 256G", "[販售] 全國 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000", "已售出", "全國"),
            ("[售] 雙北 iPhone 16 Pro 256G", "[販售] 雙北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000", "已售出", "雙北"),
            ("[販售] 台北 iPhone 16 Pro 256G（暫）", "[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000", "暫售", "台北"),
            ("[販售] 台北 iPhone 16 Pro 256G(洽)", "[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000", "洽中", "台北"),
            ("[販售] 高雄 iPhone 16 Pro 256G (已預訂)", "[販售] 高雄 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000", "暫售", "高雄"),
            ("[販售] 售台中 二手 iPhone 14 Pro 256G 黑", "[販售] 售台中 二手 iPhone 14 Pro 256G 黑", "[型號] iPhone 14 Pro\n[規格] 256G\n[售價] 15000", "販售中", "全國"),
            ("[販售] 台北 iPhone 16 Pro 256G 拆售", "[販售] 台北 iPhone 16 Pro 256G 拆售", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000", "販售中", "台北"),
        ]
        for list_title, html_title, body, expected_status, expected_loc in cases:
            with self.subTest(list_title=list_title):
                res = self.parse_with_titles(list_title, html_title, body)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["status"], expected_status)
                if expected_status != "販售中":
                    self.assertEqual(res[0]["location"], expected_loc)

    def test_keeps_non_sales_tag_listings_with_status_or_sale_body_and_drops_other_board_tags(self):
        sold_no_tag = self.parse_with_titles(
            "[已售出] 雙北 iPhone 16 Pro 512GB 白",
            "[已售出] 雙北 iPhone 16 Pro 512GB 白",
            "[型號] iPhone 16 pro 512GB 白\n[售價] $25,000",
        )
        self.assertEqual(len(sold_no_tag), 1)
        self.assertEqual(sold_no_tag[0]["status"], "已售出")
        self.assertEqual(sold_no_tag[0]["model"], "iPhone 16 Pro")
        self.assertEqual(sold_no_tag[0]["capacity"], "512G")
        self.assertEqual(sold_no_tag[0]["location"], "雙北")

        no_tag_with_blocks = self.parse_with_titles(
            "竹北 全新 iPhone 17 Pro Max 512GB",
            "竹北 全新 iPhone 17 Pro Max 512GB",
            "[型號] iPhone 17 Pro Max 512G\n[售價] 44900",
        )
        self.assertEqual(len(no_tag_with_blocks), 1)
        self.assertEqual(no_tag_with_blocks[0]["status"], "販售中")

        for tag in ("[徵求]", "[公告]", "[問題]", "[討論]", "[心得]", "[情報]", "[新聞]"):
            with self.subTest(tag=tag):
                res = self.parse_with_titles(
                    f"{tag} 台北 iPhone 16 Pro 256G (洽中)",
                    f"{tag} 台北 iPhone 16 Pro 256G (洽中)",
                    "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 22000",
                )
                self.assertEqual(res, [])

    def test_body_sold_markers_and_false_positive_guards(self):
        decorated = self.parse_with_titles(
            "[販售] 全國 iPhone 13 Pro 128GB",
            "[販售] 全國 iPhone 13 Pro 128GB",
            "==== 售出 ====\n[型號] iPhone 13 Pro\n[規格] 128GB\n[售價] $7,000",
        )
        self.assertEqual(len(decorated), 1)
        self.assertEqual(decorated[0]["status"], "已售出")
        self.assertEqual(decorated[0]["sold_in_body"], 1)

        sold_variants = [
            "[型號] iPhone 15 128G\n[售價] NT$12,000 已賣出",
            "[型號] iPhone 17 Pro Max 256G\n[售價] 39200 [停售]",
            "[型號] iPhone 18 Pro Max 256G\n[售價]售出了",
        ]
        for body in sold_variants:
            with self.subTest(body=body):
                res = self.parse_with_titles("[販售] 雙北 iPhone", "[販售] 雙北 iPhone", body)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["status"], "已售出")

        false_positive_cases = [
            (
                "[販售] 雙北 iPhone 16 Pro 256G",
                "[型號] iPhone 16 Pro 256G\n[售價] 18800（未售出，售出會改）\n"
                "[商品照/補充說明] 換機故售出，售出後不退換，賣出後標題會更改為「售出」，請問賣出了嗎",
            ),
            (
                "[販售] 台北 iPhone 16 Pro 128G 未售出",
                "[型號] iPhone 16 Pro 128G\n[售價] 27500 未售出",
            ),
        ]
        for title, body in false_positive_cases:
            with self.subTest(title=title):
                res = self.parse_with_titles(title, title, body)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["status"], "販售中")

    def test_multi_item_scoping_and_post_wide_markers(self):
        scoped = self.parse_with_titles(
            "[販售] 苗栗 iPhone 15 128G / iPhone 16 256G",
            "[販售] 苗栗 iPhone 15 128G / iPhone 16 256G",
            "[型號]\n1. iPhone 15\n2. iPhone 16 （此項售出）\n"
            "[規格]\n1. 128G\n2. 256G\n"
            "[售價]\n1. 10500\n2. 21000",
        )
        self.assertEqual(len(scoped), 2)
        self.assertEqual(scoped[0]["status"], "販售中")
        self.assertEqual(scoped[1]["status"], "已售出")

        # Non-target item's 停售/暫售 must not leak onto target item
        no_leak_non_target = self.parse_with_titles(
            "[販售] 台南 iPad Pro M5 / Macbook Pro",
            "[販售] 台南 iPad Pro M5 / Macbook Pro",
            "[型號]\n1. iPad Pro\n2. Macbook Pro 停售\n"
            "[規格]\n1. 13吋 M5 256G Wi-Fi\n2. 14吋 M5 1TB 停售\n"
            "[售價]\n1. 45000\n2. 50000 停售",
        )
        self.assertEqual(len(no_leak_non_target), 1)
        self.assertEqual(no_leak_non_target[0]["status"], "販售中")

        # Post-wide body markers still mark all items sold
        for marker_body in (
            "==== 售出 ====\n[型號]\n1. iPhone 15 128G\n2. iPhone 16 256G\n[售價]\n1. 10500\n2. 21000",
            "[型號]\n1. iPhone 15 128G\n2. iPhone 16 256G\n[售價]\n1. 10500\n2. 21000\n[商品照/補充說明]\n感謝平台，全部售出",
        ):
            with self.subTest(marker_body=marker_body):
                all_sold = self.parse_with_titles(
                    "[販售] 雙北 iPhone 15 / 16",
                    "[販售] 雙北 iPhone 15 / 16",
                    marker_body,
                )
                self.assertEqual([item["status"] for item in all_sold], ["已售出", "已售出"])

    def test_push_status_keywords_and_precedence(self):
        for push_kw in ("收訂", "已收訂", "收定", "已收定"):
            with self.subTest(push_kw=push_kw):
                self.assertEqual(parser.determine_push_status([push_kw]), "暫售")

        self.assertIsNone(parser.determine_push_status(["不收訂金 面交為主"]))
        self.assertEqual(parser.determine_push_status(["收訂", "被放鳥 續賣"]), "販售中")
        self.assertEqual(parser.determine_push_status(["已暫訂", "續售"]), "販售中")
        self.assertEqual(parser.determine_push_status(["已暫訂，未售出會再一一詢問"]), "暫售")

        # Multi-item push scoping
        self.assertEqual(parser.determine_push_status(["1.已售出 2.收訂"], item_key="1"), "已售出")
        self.assertEqual(parser.determine_push_status(["1.已售出 2.收訂"], item_key="2"), "暫售")

        # Older 未售出 push must not clobber newer 暫售 or 洽中 from title/body
        for status_tag, expected in (("（暫售）", "暫售"), ("（洽中）", "洽中")):
            with self.subTest(status_tag=status_tag):
                res = self.parse_with_titles(
                    f"[販售] 桃園 iPhone 14 Pro 128G {status_tag}",
                    "[販售] 桃園 iPhone 14 Pro 128G",
                    "[型號] iPhone 14 Pro\n[規格] 128G\n[售價] 9500",
                    pushes=[("seller01", "未售出 來信請直接約時間")],
                )
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["status"], expected)

        # 收訂 push upgrades active listing to 暫售; 續賣 keeps active listing 販售中
        reserved_by_push = self.parse_with_titles(
            "[販售] 桃園 iPhone 14 Pro 128G",
            "[販售] 桃園 iPhone 14 Pro 128G",
            "[型號] iPhone 14 Pro\n[規格] 128G\n[售價] 9500",
            pushes=[("seller01", "收訂")],
        )
        self.assertEqual(reserved_by_push[0]["status"], "暫售")

        resumed_by_push = self.parse_with_titles(
            "[販售] 台北 iPad mini 6 64GB",
            "[販售] 台北 iPad mini 6 64GB",
            "[型號] iPad mini 6\n[規格] 64GB WiFi\n[售價] 10000",
            pushes=[("seller01", "收訂"), ("seller01", "被放鳥 續賣")],
        )
        self.assertEqual(resumed_by_push[0]["status"], "販售中")


class TestPriceChangeFieldsAndHistory(unittest.TestCase):
    TS = 1795962448

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "macshop.db")
        self.json_path = os.path.join(self.tmp_dir.name, "iphone_data.json")
        self.data_js_path = os.path.join(self.tmp_dir.name, "data", "iphone_data.js")
        self.web_js_path = os.path.join(self.tmp_dir.name, "web", "iphone_data.js")
        self.patchers = [
            mock.patch.object(database, "DB_DIR", self.tmp_dir.name),
            mock.patch.object(database, "DB_PATH", self.db_path),
            mock.patch.object(analyzer, "JSON_PATH", self.json_path),
            mock.patch.object(analyzer, "JS_EXPORT_PATHS", [self.data_js_path, self.web_js_path]),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()
        self.tmp_dir.cleanup()

    def _make_item(self, aid, price, status="販售中", item_index=1, series="iPhone 16", model="iPhone 16 Pro", capacity="256G", raw_price=None, inline_prev=None, inline_init=None):
        return {
            "article_id": aid,
            "device_type": "iphone",
            "series": series,
            "model": model,
            "capacity": capacity,
            "price": price,
            "status": status,
            "sold_in_title": 0,
            "sold_in_body": 1 if status == "已售出" else 0,
            "location": "台北",
            "battery": 95,
            "warranty": "已過保",
            "date_str": "2026-12-01",
            "timestamp": self.TS,
            "url": f"https://www.ptt.cc/bbs/MacShop/{aid}.html",
            "title": f"[販售] 台北 {model} {capacity}",
            "raw_price_str": raw_price or str(price),
            "quality_score": 100,
            "quality_flags": "[]",
            "item_index": item_index,
            "inline_prev_price": inline_prev,
            "inline_initial_price": inline_init,
        }

    def test_build_price_change_fields_contract(self):
        # 1. No price change
        self.assertEqual(
            analyzer._build_price_change_fields({"price": 20000, "initial_price": 20000}),
            {},
        )
        # 2. Inline drop (2-step and 3-step)
        self.assertEqual(
            analyzer._build_price_change_fields({
                "price": 26000,
                "initial_price": 26000,
                "prev_price": None,
                "inline_prev_price": 26500,
                "inline_initial_price": 26500,
            }),
            {
                "prev_price": 26500,
                "initial_price": 26500,
                "price_change": -500,
                "price_change_type": "inline_drop",
            },
        )
        self.assertEqual(
            analyzer._build_price_change_fields({
                "price": 21500,
                "initial_price": 21500,
                "prev_price": None,
                "inline_prev_price": 22500,
                "inline_initial_price": 24000,
            }),
            {
                "prev_price": 22500,
                "initial_price": 24000,
                "price_change": -1000,
                "price_change_type": "inline_drop",
            },
        )
        # 3. DB history takes precedence over inline drop
        self.assertEqual(
            analyzer._build_price_change_fields({
                "price": 25000,
                "initial_price": 27000,
                "prev_price": 26000,
                "inline_prev_price": 26000,
            }),
            {
                "prev_price": 26000,
                "initial_price": 27000,
                "price_change": -1000,
                "price_change_type": "db_history",
            },
        )
        # 4. DB round-trip falls back initial_price to prev_price when initial == price
        self.assertEqual(
            analyzer._build_price_change_fields({
                "price": 26000,
                "initial_price": 26000,
                "prev_price": 25000,
            }),
            {
                "prev_price": 25000,
                "initial_price": 25000,
                "price_change": 1000,
                "price_change_type": "db_history",
            },
        )
        # 5. Unpriced item omits price-change fields
        self.assertEqual(
            analyzer._build_price_change_fields({"price": None, "prev_price": 25000}),
            {},
        )

    def test_migration_preserves_legacy_rows_and_tracks_recrawl_history(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE raw_articles (
                article_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                query_keyword TEXT,
                title TEXT,
                author TEXT,
                timestamp INTEGER,
                raw_html TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_parsed INTEGER DEFAULT 1
            )
        """)
        conn.execute("""
            CREATE TABLE parsed_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id TEXT NOT NULL,
                device_type TEXT NOT NULL DEFAULT 'iphone',
                series TEXT NOT NULL,
                model TEXT NOT NULL,
                capacity TEXT NOT NULL,
                price INTEGER,
                status TEXT NOT NULL,
                sold_in_title INTEGER DEFAULT 0,
                sold_in_body INTEGER DEFAULT 0,
                location TEXT,
                battery INTEGER,
                date_str TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                raw_price_str TEXT,
                quality_score INTEGER,
                quality_flags TEXT,
                warranty TEXT DEFAULT '已過保'
            )
        """)
        conn.execute("""
            INSERT INTO parsed_items
            (article_id, device_type, series, model, capacity, price, status, date_str, timestamp, url, title, raw_price_str)
            VALUES ('M.OLD.A.001', 'iphone', 'iPhone 16', 'iPhone 16 Pro', '256G', 28000, '販售中', '2026-12-01', ?, 'https://example.com', 'legacy', '28000')
        """, (self.TS,))
        conn.commit()
        conn.close()

        database.init_db()
        rows = database.get_all_parsed_items()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["price"], 28000)
        self.assertIsNone(rows[0]["prev_price"])

        # Re-crawl #1: price drops 28000 -> 26500
        database.save_parsed_items([self._make_item("M.OLD.A.001", 26500, status="販售中")])
        rows = database.get_all_parsed_items()
        self.assertEqual(rows[0]["price"], 26500)
        self.assertEqual(rows[0]["prev_price"], 28000)
        self.assertEqual(rows[0]["initial_price"], 28000)
        self.assertIsNotNone(rows[0]["price_changed_at"])

        # Re-crawl #2: status changes to 已售出, price stays 26500 -> prev_price & initial_price preserved!
        database.save_parsed_items([self._make_item("M.OLD.A.001", 26500, status="已售出")])
        rows = database.get_all_parsed_items()
        self.assertEqual(rows[0]["status"], "已售出")
        self.assertEqual(rows[0]["price"], 26500)
        self.assertEqual(rows[0]["prev_price"], 28000)
        self.assertEqual(rows[0]["initial_price"], 28000)

        # Re-crawl #3: another drop 26500 -> 25000 -> initial_price stays 28000, prev_price becomes 26500
        database.save_parsed_items([self._make_item("M.OLD.A.001", 25000, status="販售中")])
        rows = database.get_all_parsed_items()
        self.assertEqual(rows[0]["price"], 25000)
        self.assertEqual(rows[0]["prev_price"], 26500)
        self.assertEqual(rows[0]["initial_price"], 28000)

    def test_multi_item_history_and_analyzer_export(self):
        database.init_db()

        aid1 = "M.HIST.A.001"
        database.save_raw_article(
            aid1, f"https://www.ptt.cc/bbs/MacShop/{aid1}.html", "iPhone 16",
            "[販售] 台北 iPhone 16 Pro 256G", "seller01", self.TS,
            make_ptt_html("[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 27000"),
        )
        aid2 = "M.INL.A.002"
        database.save_raw_article(
            aid2, f"https://www.ptt.cc/bbs/MacShop/{aid2}.html", "iPhone 16",
            "[販售] 台北 iPhone 16 Pro 256G", "seller02", self.TS - 10,
            make_ptt_html("[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 26,500 降價26000"),
        )
        aid3 = "M.STBL.A.003"
        database.save_raw_article(
            aid3, f"https://www.ptt.cc/bbs/MacShop/{aid3}.html", "iPhone 16",
            "[販售] 台北 iPhone 16 Pro 256G", "seller03", self.TS - 20,
            make_ptt_html("[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 25000"),
        )
        aid4 = "M.MULT.A.004"
        database.save_raw_article(
            aid4, f"https://www.ptt.cc/bbs/MacShop/{aid4}.html", "iPhone 16",
            "[販售] 台北 iPhone 16 / 15", "seller04", self.TS - 30,
            make_ptt_html(
                "[販售] 台北 iPhone 16 / 15",
                "[型號]\n1. iPhone 16 Pro\n2. iPhone 15\n[規格]\n1. 256G\n2. 128G\n[售價]\n1. 30000\n2. 18000",
            ),
        )

        analyzer.analyze()

        # Simulate crawler refresh changing Article 1 from 27000 -> 25500 and Article 4 item 1 from 30000 -> 28500
        database.update_raw_html(
            aid1,
            make_ptt_html("[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 25500"),
            "[販售] 台北 iPhone 16 Pro 256G",
        )
        database.update_raw_html(
            aid4,
            make_ptt_html(
                "[販售] 台北 iPhone 16 / 15",
                "[型號]\n1. iPhone 16 Pro\n2. iPhone 15\n[規格]\n1. 256G\n2. 128G\n[售價]\n1. 28500\n2. 18000",
            ),
            "[販售] 台北 iPhone 16 / 15",
        )
        output = analyzer.analyze()

        # Force reparse must preserve DB history on Article 1 and Article 4!
        output_reparsed = analyzer.analyze(force_reparse=True)

        for ds in (output, output_reparsed):
            by_id = {it["id"]: it for it in ds["items"] if "item_index" not in it}
            multi_items = [it for it in ds["items"] if it["id"] == aid4]
            self.assertEqual(len(multi_items), 2)
            self.assertEqual(multi_items[0]["item_index"], "1/2")
            self.assertEqual(multi_items[0]["price"], 28500)
            self.assertEqual(multi_items[0]["prev_price"], 30000)
            self.assertEqual(multi_items[0]["initial_price"], 30000)
            self.assertEqual(multi_items[0]["price_change"], -1500)
            self.assertEqual(multi_items[0]["price_change_type"], "db_history")
            self.assertEqual(multi_items[1]["item_index"], "2/2")
            self.assertEqual(multi_items[1]["price"], 18000)
            self.assertNotIn("prev_price", multi_items[1])

            self.assertEqual(by_id[aid1]["price"], 25500)
            self.assertEqual(by_id[aid1]["prev_price"], 27000)
            self.assertEqual(by_id[aid1]["initial_price"], 27000)
            self.assertEqual(by_id[aid1]["price_change"], -1500)
            self.assertEqual(by_id[aid1]["price_change_type"], "db_history")

            self.assertEqual(by_id[aid2]["price"], 26000)
            self.assertEqual(by_id[aid2]["prev_price"], 26500)
            self.assertEqual(by_id[aid2]["initial_price"], 26500)
            self.assertEqual(by_id[aid2]["price_change"], -500)
            self.assertEqual(by_id[aid2]["price_change_type"], "inline_drop")

            self.assertEqual(by_id[aid3]["price"], 25000)
            self.assertNotIn("prev_price", by_id[aid3])
            self.assertNotIn("initial_price", by_id[aid3])
            self.assertNotIn("price_change", by_id[aid3])
            self.assertNotIn("price_change_type", by_id[aid3])

        # Verify exported JSON and JS files contain the same price-change fields
        with open(self.json_path, encoding="utf-8") as f:
            exported_json = json.load(f)
        json_by_id = {it["id"]: it for it in exported_json["items"] if "item_index" not in it}
        self.assertEqual(json_by_id[aid1]["price_change_type"], "db_history")
        self.assertEqual(json_by_id[aid2]["price_change_type"], "inline_drop")
        with open(self.web_js_path, encoding="utf-8") as f:
            js_text = f.read()
        self.assertTrue(js_text.startswith("window.IPHONE_DATA = "))
        js_obj = json.loads(js_text[len("window.IPHONE_DATA = "):-1])
        self.assertEqual(len(js_obj["items"]), 5)


class TestIpadMiniApplePencilDetection(unittest.TestCase):
    TS = 1795962448
    URL = "https://www.ptt.cc/bbs/MacShop/M.1795962448.A.001.html"

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "macshop.db")
        self.json_path = os.path.join(self.tmp_dir.name, "iphone_data.json")
        self.data_js_path = os.path.join(self.tmp_dir.name, "data", "iphone_data.js")
        self.web_js_path = os.path.join(self.tmp_dir.name, "web", "iphone_data.js")
        self.patchers = [
            mock.patch.object(database, "DB_DIR", self.tmp_dir.name),
            mock.patch.object(database, "DB_PATH", self.db_path),
            mock.patch.object(analyzer, "JSON_PATH", self.json_path),
            mock.patch.object(analyzer, "JS_EXPORT_PATHS", [self.data_js_path, self.web_js_path]),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()
        self.tmp_dir.cleanup()

    def parse(self, title, body, aid="M.PENCIL.A.001"):
        html = make_ptt_html(title, body)
        return parser.parse_article_html(aid, self.URL, title, "seller01", self.TS, html)

    def test_detects_apple_pencil_variants_and_generic_bundles(self):
        cases = [
            (
                "[販售] 雙北 iPad mini 7 WiFi 128G + Pencil Pro",
                "[型號] iPad mini 7 + Apple Pencil Pro\n[規格] 128G WiFi\n[售價] 17000",
                "Apple Pencil Pro",
            ),
            (
                "[販售] 頭份 (已售出)IPad mini7 wifi128g+applepen pro",
                "[型號] iPad mini 7+applepen pro\n[規格] 128 wifi\n[售價] 15000",
                "Apple Pencil Pro",
            ),
            (
                "[販售] 台南 iPad mini 6 64G + Apple Pencil 2",
                "[型號] iPad mini 6\n[規格] 64G WiFi\n[售價] 9000",
                "Apple Pencil 2",
            ),
            (
                "[販售] 竹北 Ipad mini 6 256g 灰 WiFi版 含 2代筆",
                "[型號]\n1. iPad mini 6 256G\n2. Apple Pencil 【第 2 代】無盒\n[規格] WiFi 256G\n[售價] 10000",
                "Apple Pencil 2",
            ),
            (
                "[販售] 雙北 iPad mini 6 256G 太空灰& Apple Pencil 2",
                "[型號]\n1. iPad mini 6\n2. Apple Pencil 第2代\n1+2 合賣不拆賣\n[規格] WiFi 256G\n[售價] $9500",
                "Apple Pencil 2",
            ),
            (
                "[販售] 桃園 iPad mini 6 64GB WiFi + 筆 已售出",
                "[型號]\niPad mini (6th generation) WiFi\nApple Pencil 2 A2051\n[規格] 64GB\n[售價]\n三件合在一起賣\n$9000 已售出",
                "Apple Pencil 2",
            ),
            (
                "[販售] 雙北 iPad mini 5 64g+apple pencil 1",
                "[型號] iPad mini 5 64g+apple pencil 1\n[規格] 64g\n[售價] 6000",
                "Apple Pencil 1",
            ),
            (
                "[販售] 台北 iPad mini 5 + pencil 一代筆",
                "[型號] iPad mini 5 WiFi 64G\n[盒裝配件] 含 Apple Pencil 一代\n[售價] 4500",
                "Apple Pencil 1",
            ),
            (
                "[販售] 台北 iPad mini 7 128G+ Pencil USB-C",
                "[型號] iPad mini 7 128G+ Pencil USB-C\n[售價] 13000",
                "Apple Pencil (USB-C)",
            ),
            (
                "[販售] 台北 iPad mini 7 128G 星光色",
                "[型號] iPad mini 7 128G\n[規格] 128G WiFi\n[售價] 16000\n[商品照/補充說明] 買了typec充電的原廠筆一併附上",
                None,  # Note: wait - typec充電的原廠筆 matches USB-C! Let's assert exact canonical label
            ),
            (
                "[販售] 全國 iPad mini 5 64G +筆",
                "[型號] iPad mini 5 + Apple pencil\n[規格] 64G\n[售價] 5000 含筆",
                None,
            ),
            (
                "[販售] 台北 iPad mini 6 64G",
                "[型號] iPad mini 6\n[規格] 64G WiFi\n[盒裝配件] 盒裝齊全、筆、保護殼\n[售價] 9000",
                None,
            ),
            (
                "[販售] 台北 iPad mini6 wifi 256G 星光+筆",
                "[型號] iPad mini 6 256G + apple pencil\n[規格] 256G WiFi\n[售價]\n13200\n(單買筆1800)",
                None,
            ),
        ]
        # Replace the typec case expected label accurately
        cases[9] = (
            "[販售] 台北 iPad mini 7 128G 星光色",
            "[型號] iPad mini 7 128G\n[規格] 128G WiFi\n[售價] 16000\n[商品照/補充說明] 買了typec充電的原廠筆一併附上",
            "Apple Pencil (USB-C)",
        )
        for title, body, expected_variant in cases:
            with self.subTest(title=title):
                res = self.parse(title, body)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["device_type"], "ipad_mini")
                self.assertTrue(res[0]["has_apple_pencil"], f"Expected True for {title}")
                self.assertEqual(res[0]["apple_pencil"], expected_variant)

    def test_avoids_false_positives_negations_addons_third_party_and_noise(self):
        negative_cases = [
            # Explicit negations
            ("[販售] 台北 iPad mini 6 64G 太空灰", "[型號] iPad mini 6\n[規格] 64G WiFi\n[盒裝配件] 附皮套 透明保護殼（無筆）\n[售價] 8000"),
            ("[販售] 台北 iPad mini 7 128G", "[型號] iPad mini 7\n[規格] 128G WiFi\n[售價] 12500 不含筆"),
            ("[販售] 桃園 iPad mini 6 64G", "[型號] iPad mini 6\n[規格] 64G WiFi\n[盒裝配件] 缺筆與充電線\n[售價] 7500"),
            ("[販售] 台北 iPad mini 5 64G", "[型號] iPad mini 5 + Apple Pencil 1（筆已售出）\n[規格] 64G\n[售價] iPad 4500 / 筆已售出"),
            # Optional add-on
            ("[販售] 全國 iPad mini 7 128G", "[型號] iPad mini 7\n[規格] 128G WiFi\n[售價] 14000\n可3750加購Apple Pencil Pro"),
            ("[販售] 售出 iPad mini 5 WiFi 64G", "[型號] iPad mini 5\n[規格] 64G\n[售價] $4,800（含一代筆6,000）\n[商品照/補充說明] 沒有附筆，一代筆可另售1200。"),
            # Split pricing where extracted price is bare iPad
            ("[販售] 全國 iPad mini 7 WiFi + Apple Pencil", "[型號]\n1. iPad mini 7 128G\n2. Apple Pencil Pro\n[售價]\n不含Pencil Pro 送UAG支架保護殼，$19900\n含Pencil Pro 送UAG支架保護殼，$22900"),
            ("[販售] 雙北 iPad mini 7 WiFi + Apple Pencil Pro", "[型號] iPad mini 7 WiFi + Apple Pencil Pro\n[規格] 128G\n[售價] 17000/3000 合購18500"),
            ("[販售] 台中 iPad mini 5 WiFi 64G + Apple Pencil", "[型號] iPad mini 5 WiFi + Apple Pencil 1\n[規格] 64G\n[售價] iPad 4000 / 筆 1300 / 兩件合售 5000"),
            # Noise / condition / case / box-only / PTT template
            ("[販售] 台北 iPad mini 7 128G", "[型號] iPad mini 7\n[規格] 128G\n[盒裝配件] 保護殼(有筆槽)，可放筆\n[售價] 13000\n[商品照/補充說明] 吸附Apple Pencil 的正常使用痕跡，平時寫筆記用，每一張照片皆需與清晰易見的實體紙筆手寫 PTT ID一起入鏡"),
            ("[販售] 台北 iPad mini 6 64G", "[型號] iPad mini 6\n[規格] 64G\n[盒裝配件] 盒子遺失僅筆的紙盒有留\n[售價] 9000"),
            ("[販售] 台中 iPad mini 6 256G", "[型號] iPad mini 6\n[規格] 256G\n[售價] 10000\n[商品照/補充說明] mini 6代不支援新購入的Pencil Pro 所以售出"),
            # Third-party styluses
            ("[販售] 雙北 林口 iPad mini 6 + 副廠pencil", "[型號] iPad mini 6\n[規格] 64G\n[售價] 9000"),
            ("[販售] 基隆 二手iPad mini5 64G 含筆", "[型號] iPad mini 5代 + Adonit Note +\n[規格] 64G\n[盒裝配件] 平板，充電線，Adonit Note +\n[售價] 4500"),
            ("[販售] 雙北 iPad mini 6 64G", "[型號] iPad mini 6\n[規格] 64G\n[盒裝配件] 附一支 penova\nl ax 筆\n[售價] 8200"),
        ]
        for title, body in negative_cases:
            with self.subTest(title=title):
                res = self.parse(title, body)
                self.assertEqual(len(res), 1)
                self.assertEqual(res[0]["device_type"], "ipad_mini")
                self.assertFalse(res[0]["has_apple_pencil"], f"Unexpected True for {title}")
                self.assertIsNone(res[0]["apple_pencil"])

        # Standalone Pencil post must still be rejected
        self.assertEqual(
            self.parse("[販售] 新竹 mini8 Apple Pencil Pro", "[型號] Apple Pencil Pro\n[規格] 適用 iPad mini 8\n[售價] 3200"),
            [],
        )

    def test_multi_item_scoping_and_non_mini_exclusion(self):
        # Multi-item post: iPad mini 7 + separate Apple Pencil Pro item -> iPad mini has_apple_pencil=False
        multi_separate = self.parse(
            "[販售] 桃園 iPad mini 7/iPad Air M2/pencil",
            "[型號]\n1. iPad mini 7 128GB\n2. iPad Air M2 11吋 128GB\n3. Apple Pencil Pro\n[售價]\n1. 14000\n2. 12500\n3. 3000",
        )
        self.assertEqual(len(multi_separate), 1)
        self.assertEqual(multi_separate[0]["series"], "iPad mini 7")
        self.assertFalse(multi_separate[0]["has_apple_pencil"])
        self.assertIsNone(multi_separate[0]["apple_pencil"])

        # Multi-item post: item 1 has Pencil 2, item 2 does not
        multi_partial = self.parse(
            "[販售] 高雄 iPad mini 6/7 LTE",
            "[型號]\n1. iPad mini 6 64G LTE + pencil2\n2. iPad mini 7 256G LTE\n[售價]\n1. 9500\n2. 16000",
        )
        self.assertEqual(len(multi_partial), 2)
        self.assertTrue(multi_partial[0]["has_apple_pencil"])
        self.assertEqual(multi_partial[0]["apple_pencil"], "Apple Pencil 2")
        self.assertFalse(multi_partial[1]["has_apple_pencil"])
        self.assertIsNone(multi_partial[1]["apple_pencil"])

        # iPad Pro bundle should keep has_apple_pencil=False per ipad_mini scope
        ipad_pro = self.parse(
            "[販售] 台北 iPad Pro 11吋 M4 256G + Apple Pencil Pro",
            "[型號] iPad Pro 11吋 M4 256G + Apple Pencil Pro\n[售價] 32000",
        )
        self.assertEqual(len(ipad_pro), 1)
        self.assertEqual(ipad_pro[0]["device_type"], "ipad_pro")
        self.assertFalse(ipad_pro[0]["has_apple_pencil"])
        self.assertIsNone(ipad_pro[0]["apple_pencil"])

    def test_db_persistence_and_analyzer_export_with_apple_pencil(self):
        database.init_db()
        database.save_raw_article(
            "M.MINI.A.001",
            "https://www.ptt.cc/bbs/MacShop/M.MINI.A.001.html",
            "iPad mini",
            "[販售] 台北 iPad mini 7 128G + Apple Pencil Pro",
            "seller01",
            self.TS,
            make_ptt_html(
                "[販售] 台北 iPad mini 7 128G + Apple Pencil Pro",
                "[型號] iPad mini 7 + Apple Pencil Pro\n[規格] 128G WiFi\n[售價] 17000",
            ),
        )
        database.save_raw_article(
            "M.MINI.A.002",
            "https://www.ptt.cc/bbs/MacShop/M.MINI.A.002.html",
            "iPad mini",
            "[販售] 台北 iPad mini 7 128G",
            "seller02",
            self.TS - 10,
            make_ptt_html(
                "[販售] 台北 iPad mini 7 128G",
                "[型號] iPad mini 7\n[規格] 128G WiFi\n[售價] 13000 不含筆",
            ),
        )

        output = analyzer.analyze()
        by_id = {it["id"]: it for it in output["items"]}
        self.assertIs(by_id["M.MINI.A.001"]["has_apple_pencil"], True)
        self.assertEqual(by_id["M.MINI.A.001"]["apple_pencil"], "Apple Pencil Pro")
        self.assertIs(by_id["M.MINI.A.002"]["has_apple_pencil"], False)
        self.assertIsNone(by_id["M.MINI.A.002"]["apple_pencil"])

        # Force reparse preserves fields in exported JSON and JS
        reparsed = analyzer.analyze(force_reparse=True)
        by_id_reparsed = {it["id"]: it for it in reparsed["items"]}
        self.assertIs(by_id_reparsed["M.MINI.A.001"]["has_apple_pencil"], True)
        self.assertEqual(by_id_reparsed["M.MINI.A.001"]["apple_pencil"], "Apple Pencil Pro")
        self.assertIs(by_id_reparsed["M.MINI.A.002"]["has_apple_pencil"], False)
        self.assertIsNone(by_id_reparsed["M.MINI.A.002"]["apple_pencil"])

        with open(self.json_path, encoding="utf-8") as f:
            exported = json.load(f)
        json_by_id = {it["id"]: it for it in exported["items"]}
        self.assertIs(json_by_id["M.MINI.A.001"]["has_apple_pencil"], True)
        self.assertEqual(json_by_id["M.MINI.A.001"]["apple_pencil"], "Apple Pencil Pro")


class TestSameAuthorRepostChains(unittest.TestCase):
    TS = 1790000000

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "macshop.db")
        self.json_path = os.path.join(self.tmp_dir.name, "iphone_data.json")
        self.data_js_path = os.path.join(self.tmp_dir.name, "data", "iphone_data.js")
        self.web_js_path = os.path.join(self.tmp_dir.name, "web", "iphone_data.js")
        self.patchers = [
            mock.patch.object(database, "DB_DIR", self.tmp_dir.name),
            mock.patch.object(database, "DB_PATH", self.db_path),
            mock.patch.object(analyzer, "JSON_PATH", self.json_path),
            mock.patch.object(analyzer, "JS_EXPORT_PATHS", [self.data_js_path, self.web_js_path]),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()
        self.tmp_dir.cleanup()

    def _save_post(self, aid, author, ts, title, body, keyword="iPhone 16"):
        database.save_raw_article(
            aid,
            f"https://www.ptt.cc/bbs/MacShop/{aid}.html",
            keyword,
            title,
            author,
            ts,
            make_ptt_html(title, body, author=author),
        )

    def test_repost_chain_export_same_price_price_change_and_inline_coexistence(self):
        database.init_db()
        day = 86400

        # 3-post chain by same author (different nickname formatting) with same-price repost then drop + inline edit
        self._save_post(
            "M.REP.A.001", "SellerOne (NickA)", self.TS,
            "[販售] 台北 iPhone 16 Pro 256G 黑",
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 30000",
        )
        self._save_post(
            "M.REP.A.002", "sellerone", self.TS + 10 * day,
            "[販售] 台北 iPhone 16 Pro 256G 黑",
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 30000",
        )
        self._save_post(
            "M.REP.A.003", "SellerOne (NickB)", self.TS + 22 * day,
            "[販售] 台北 iPhone 16 Pro 256G 黑 (已售出)",
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 29000 -> 28000",
        )

        # Standalone item by different author
        self._save_post(
            "M.SOLO.A.001", "OtherUser", self.TS + 5 * day,
            "[販售] 台北 iPhone 16 Pro 256G 白",
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 29500",
        )

        output = analyzer.analyze()
        by_id = {it["id"]: it for it in output["items"]}

        p1, p2, p3 = by_id["M.REP.A.001"], by_id["M.REP.A.002"], by_id["M.REP.A.003"]
        solo = by_id["M.SOLO.A.001"]

        # Standalone post omits repost_* fields
        self.assertNotIn("repost_count", solo)
        self.assertNotIn("repost_total", solo)
        self.assertNotIn("repost_price_change", solo)

        # Chain item 1
        self.assertEqual(p1["repost_count"], 1)
        self.assertEqual(p1["repost_total"], 3)
        self.assertIsNone(p1["repost_prev_id"])
        self.assertIsNone(p1["repost_prev_date"])
        self.assertIsNone(p1["repost_prev_price"])
        self.assertEqual(p1["repost_initial_price"], 30000)
        self.assertIsNone(p1["repost_price_change"])

        # Chain item 2 (same-price repost)
        self.assertEqual(p2["repost_count"], 2)
        self.assertEqual(p2["repost_total"], 3)
        self.assertEqual(p2["repost_prev_id"], "M.REP.A.001")
        self.assertEqual(p2["repost_prev_date"], p1["date"])
        self.assertEqual(p2["repost_prev_price"], 30000)
        self.assertEqual(p2["repost_initial_price"], 30000)
        self.assertEqual(p2["repost_price_change"], 0)

        # Chain item 3 (repost drop AND inline drop coexist independently)
        self.assertEqual(p3["repost_count"], 3)
        self.assertEqual(p3["repost_total"], 3)
        self.assertEqual(p3["repost_prev_id"], "M.REP.A.002")
        self.assertEqual(p3["repost_prev_date"], p2["date"])
        self.assertEqual(p3["repost_prev_price"], 30000)
        self.assertEqual(p3["repost_initial_price"], 30000)
        self.assertEqual(p3["repost_price_change"], -2000)
        self.assertEqual(p3["price_change_type"], "inline_drop")
        self.assertEqual(p3["price_change"], -1000)
        self.assertEqual(p3["prev_price"], 29000)

    def test_repost_chain_false_positive_guards(self):
        day = 86400
        base_items = [
            # 1. Sold post breaks chain; subsequent 2 posts form their own 2-post chain
            {"id": 1, "article_id": "M.S.1", "author": "u_sold", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 18000, "status": "已售出", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            {"id": 2, "article_id": "M.S.2", "author": "u_sold", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 17000, "status": "販售中", "timestamp": self.TS + 15 * day, "date_str": "2026-10-05", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            {"id": 3, "article_id": "M.S.3", "author": "u_sold", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 16500, "status": "販售中", "timestamp": self.TS + 25 * day, "date_str": "2026-10-15", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            # 2. > 90 day gap breaks chain
            {"id": 4, "article_id": "M.G.1", "author": "u_gap", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 18000, "status": "販售中", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            {"id": 5, "article_id": "M.G.2", "author": "u_gap", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 16000, "status": "販售中", "timestamp": self.TS + 95 * day, "date_str": "2026-12-24", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            # 3. iPad mini has_apple_pencil mismatch breaks chain
            {"id": 6, "article_id": "M.P.1", "author": "u_pen", "device_type": "ipad_mini", "model": "iPad mini 6 (WiFi)", "capacity": "64G", "price": 10000, "status": "販售中", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] iPad mini 6 64G + Pencil 2", "warranty": "已過保", "has_apple_pencil": True, "apple_pencil": "Apple Pencil 2"},
            {"id": 7, "article_id": "M.P.2", "author": "u_pen", "device_type": "ipad_mini", "model": "iPad mini 6 (WiFi)", "capacity": "64G", "price": 8000, "status": "販售中", "timestamp": self.TS + 12 * day, "date_str": "2026-10-02", "title": "[販售] iPad mini 6 64G", "warranty": "已過保", "has_apple_pencil": False, "apple_pencil": None},
            # 4. Brand-new vs used breaks chain
            {"id": 8, "article_id": "M.C.1", "author": "u_cond", "device_type": "iphone", "model": "iPhone 16 Pro", "capacity": "256G", "price": 36000, "status": "販售中", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] 全新 iPhone 16 Pro 256G", "warranty": "全新/未開通"},
            {"id": 9, "article_id": "M.C.2", "author": "u_cond", "device_type": "iphone", "model": "iPhone 16 Pro", "capacity": "256G", "price": 33000, "status": "販售中", "timestamp": self.TS + 10 * day, "date_str": "2026-09-30", "title": "[販售] 二手 iPhone 16 Pro 256G", "warranty": "原廠保內"},
            # 5. Conflicting color in title breaks chain (including 沙漠金 vs 黑)
            {"id": 10, "article_id": "M.K.1", "author": "u_col", "device_type": "iphone", "model": "iPhone 16 Pro", "capacity": "256G", "price": 35000, "status": "販售中", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] 台中 iPhone 16 Pro 256G 黑色", "warranty": "已過保"},
            {"id": 11, "article_id": "M.K.2", "author": "u_col", "device_type": "iphone", "model": "iPhone 16 Pro", "capacity": "256G", "price": 35500, "status": "販售中", "timestamp": self.TS + 15 * day, "date_str": "2026-10-05", "title": "[販售] 台中 iPhone 16 Pro 256G 沙漠金", "warranty": "已過保"},
            # 6. Missing / empty author does not link
            {"id": 12, "article_id": "M.N.1", "author": None, "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 18000, "status": "販售中", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            {"id": 13, "article_id": "M.N.2", "author": "", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 17000, "status": "販售中", "timestamp": self.TS + 10 * day, "date_str": "2026-09-30", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            # 7. Rapid <1h duplicate at identical price is not linked
            {"id": 14, "article_id": "M.D.1", "author": "u_dup", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 18000, "status": "販售中", "timestamp": self.TS, "date_str": "2026-09-20", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
            {"id": 15, "article_id": "M.D.2", "author": "u_dup", "device_type": "iphone", "model": "iPhone 15", "capacity": "128G", "price": 18000, "status": "販售中", "timestamp": self.TS + 600, "date_str": "2026-09-20", "title": "[販售] iPhone 15 128G", "warranty": "已過保"},
        ]

        analyzer.annotate_repost_chains(base_items)
        by_aid = {it["article_id"]: it for it in base_items}

        # Sold post isolated; subsequent 2 posts linked
        self.assertNotIn("_repost_fields", by_aid["M.S.1"])
        self.assertEqual(by_aid["M.S.2"]["_repost_fields"]["repost_count"], 1)
        self.assertEqual(by_aid["M.S.2"]["_repost_fields"]["repost_total"], 2)
        self.assertEqual(by_aid["M.S.3"]["_repost_fields"]["repost_count"], 2)
        self.assertEqual(by_aid["M.S.3"]["_repost_fields"]["repost_price_change"], -500)

        # All other broken pairs stay standalone
        for aid in ("M.G.1", "M.G.2", "M.P.1", "M.P.2", "M.C.1", "M.C.2", "M.K.1", "M.K.2", "M.N.1", "M.N.2", "M.D.1", "M.D.2"):
            self.assertNotIn("_repost_fields", by_aid[aid], f"{aid} should not be linked into a repost chain")


if __name__ == "__main__":
    unittest.main()
