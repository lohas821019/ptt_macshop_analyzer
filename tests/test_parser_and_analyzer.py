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


if __name__ == "__main__":
    unittest.main()
