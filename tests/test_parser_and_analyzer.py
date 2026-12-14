import json
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analyzer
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
        self.assertEqual(json.loads(res_msrp[0]["quality_flags"]), [])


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


if __name__ == "__main__":
    unittest.main()
