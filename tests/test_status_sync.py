import json
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analyzer
import crawler
import database


def make_article_html(title, body, author="seller01 (test)"):
    return (
        '<html><body><div id="main-content">'
        '<div class="article-metaline"><span class="article-meta-tag">作者</span>'
        f'<span class="article-meta-value">{author}</span></div>'
        '<div class="article-metaline"><span class="article-meta-tag">標題</span>'
        f'<span class="article-meta-value">{title}</span></div>'
        f'{body}\n</div></body></html>'
    )


def make_board_index_html(entries, pinned_entries=None, prev_href=None, next_disabled=True):
    prev_html = (
        f'<a class="btn wide" href="{prev_href}">‹ 上頁</a>'
        if prev_href
        else '<a class="btn wide disabled">‹ 上頁</a>'
    )
    next_html = (
        '<a class="btn wide disabled">下頁 ›</a>'
        if next_disabled
        else '<a class="btn wide" href="/bbs/MacShop/index4006.html">下頁 ›</a>'
    )

    def render_ent(ent):
        if ent.get("deleted"):
            return (
                '<div class="r-ent">'
                f'<div class="title">{ent["title"]}</div>'
                '<div class="meta"><div class="author">-</div><div class="date">12/14</div></div>'
                '</div>'
            )
        return (
            '<div class="r-ent">'
            f'<div class="title"><a href="{ent["href"]}">{ent["title"]}</a></div>'
            f'<div class="meta"><div class="author">{ent.get("author", "seller")}</div>'
            f'<div class="date">{ent.get("date", "12/14")}</div></div>'
            '</div>'
        )

    rows_html = "\n".join(render_ent(e) for e in entries)
    sep_html = ""
    if pinned_entries:
        sep_html = '<div class="r-list-sep"></div>\n' + "\n".join(render_ent(e) for e in pinned_entries)

    return (
        '<html><body>'
        f'<div class="btn-group btn-group-paging">{prev_html}{next_html}</div>'
        f'<div class="r-list-container action-bar-margin bbs-screen">{rows_html}\n{sep_html}</div>'
        '</body></html>'
    )


class FakeResponse:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


class FakeSession:
    def __init__(self, routes):
        self.routes = routes
        self.requested_urls = []

    def get(self, url, timeout=10):
        self.requested_urls.append(url)
        val = self.routes.get(url)
        if val is None:
            return FakeResponse(404, "")
        if isinstance(val, tuple):
            return FakeResponse(val[0], val[1])
        return FakeResponse(200, val)


class TempDbTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_patcher = patch.multiple(
            database,
            DB_DIR=self.tmpdir.name,
            DB_PATH=os.path.join(self.tmpdir.name, "test_macshop.db"),
        )
        self.analyzer_patcher = patch.multiple(
            analyzer,
            JSON_PATH=os.path.join(self.tmpdir.name, "iphone_data.json"),
            JS_EXPORT_PATHS=[
                os.path.join(self.tmpdir.name, "data_iphone_data.js"),
                os.path.join(self.tmpdir.name, "web_iphone_data.js"),
            ],
        )
        self.db_patcher.start()
        self.analyzer_patcher.start()
        database.init_db()

    def tearDown(self):
        self.analyzer_patcher.stop()
        self.db_patcher.stop()
        self.tmpdir.cleanup()

    def _insert_raw_article(self, article_id, title, raw_html, timestamp, is_parsed=1):
        url = f"https://www.ptt.cc/bbs/MacShop/{article_id}.html"
        database.save_raw_article(
            article_id=article_id,
            url=url,
            query_keyword="iPad mini 7",
            title=title,
            author="seller01",
            timestamp=timestamp,
            raw_html=raw_html,
        )
        if is_parsed:
            database.mark_articles_as_parsed([article_id])
        return url


class TestDatabaseTitleSyncAndCleanup(TempDbTestCase):
    def test_batch_update_list_titles_resets_is_parsed_only_on_change(self):
        now = int(time.time())
        aid1 = f"M.{now - 100}.A.101"
        aid2 = f"M.{now - 200}.A.102"
        html = make_article_html("[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[售價] 30000")
        self._insert_raw_article(aid1, "[販售] 台北 iPhone 16 Pro 256G", html, now - 100, is_parsed=1)
        self._insert_raw_article(aid2, "[販售] 台北 iPad mini 7 128G", html, now - 200, is_parsed=1)

        # Unchanged title, missing article, and empty title should not mark rows unparsed
        changed = database.batch_update_list_titles([
            (aid1, "[販售] 台北 iPhone 16 Pro 256G"),
            ("M.9999999999.A.999", "[販售] 不存在"),
            (aid2, ""),
        ])
        self.assertEqual(changed, 0)

        # Mapping input with actual Shift+T change updates title and resets is_parsed = 0
        changed = database.batch_update_list_titles({
            aid1: "[已售出] 台北 iPhone 16 Pro 256G",
            aid2: "[販售] 台北 iPad mini 7 128G",
        })
        self.assertEqual(changed, 1)

        conn = database.get_connection()
        row1 = conn.execute("SELECT title, is_parsed FROM raw_articles WHERE article_id = ?", (aid1,)).fetchone()
        row2 = conn.execute("SELECT title, is_parsed FROM raw_articles WHERE article_id = ?", (aid2,)).fetchone()
        conn.close()

        self.assertEqual(row1["title"], "[已售出] 台北 iPhone 16 Pro 256G")
        self.assertEqual(row1["is_parsed"], 0)
        self.assertEqual(row2["title"], "[販售] 台北 iPad mini 7 128G")
        self.assertEqual(row2["is_parsed"], 1)

    def test_analyzer_clears_stale_parsed_items_when_reparse_returns_empty(self):
        now = int(time.time())
        aid_deleted = f"M.{now - 300}.A.201"
        aid_accessory = f"M.{now - 200}.A.202"
        aid_keep = f"M.{now - 100}.A.203"

        html_sale = make_article_html(
            "[販售] 台北 iPad mini 7 256G",
            "[型號] iPad mini 7\n[規格] WiFi 256G\n[售價] 17000",
        )
        self._insert_raw_article(aid_deleted, "[販售] 台北 iPad mini 7 256G", html_sale, now - 300, is_parsed=0)
        self._insert_raw_article(aid_accessory, "[販售] 台中 iPad mini 7 128G", html_sale, now - 200, is_parsed=0)
        self._insert_raw_article(aid_keep, "[販售] 高雄 iPhone 16 Pro 256G", make_article_html(
            "[販售] 高雄 iPhone 16 Pro 256G",
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 31000",
        ), now - 100, is_parsed=0)

        data_before = analyzer.analyze(force_reparse=False)
        self.assertEqual({it["id"] for it in data_before["items"]}, {aid_deleted, aid_accessory, aid_keep})

        # Simulate 404 deletion for aid_deleted and body/title edit to pure accessory for aid_accessory
        html_accessory = make_article_html(
            "[販售] 台中 iPad mini 7 保護殼",
            "[型號] iPad mini 7 保護殼\n[售價] 500",
        )
        database.batch_update_raw_html([
            (aid_deleted, "", None),
            (aid_accessory, html_accessory, "[販售] 台中 iPad mini 7 保護殼"),
        ])

        data_after = analyzer.analyze(force_reparse=False)
        remaining_ids = [it["id"] for it in data_after["items"]]
        self.assertEqual(remaining_ids, [aid_keep])

        # Also verify DB rows and exported JSON match
        db_items = database.get_all_parsed_items()
        self.assertEqual([r["article_id"] for r in db_items], [aid_keep])
        with open(analyzer.JSON_PATH, "r", encoding="utf-8") as f:
            exported = json.load(f)
        self.assertEqual([it["id"] for it in exported["items"]], [aid_keep])

        # Both empty-reparse articles should still be marked is_parsed=1 so they aren't reparsed in a loop
        self.assertEqual(database.get_unparsed_raw_articles(), [])

    def test_preexisting_empty_raw_html_with_stale_parsed_items_is_cleaned(self):
        now = int(time.time())
        aid = f"M.{now - 500}.A.204"
        html_sale = make_article_html(
            "[販售] 台北 iPhone 16 Pro 256G",
            "[型號] iPhone 16 Pro\n[規格] 256G\n[售價] 31000",
        )
        self._insert_raw_article(aid, "[販售] 台北 iPhone 16 Pro 256G", html_sale, now - 500, is_parsed=0)
        analyzer.analyze(force_reparse=False)

        # Simulate legacy broken DB state: raw_html already '' and is_parsed=1, but parsed_items still present
        conn = database.get_connection()
        conn.execute("UPDATE raw_articles SET raw_html = '', is_parsed = 1 WHERE article_id = ?", (aid,))
        conn.commit()
        conn.close()

        changed = database.batch_update_raw_html([(aid, "", None)])
        self.assertEqual(changed, 1)

        data = analyzer.analyze(force_reparse=False)
        self.assertEqual(data["items"], [])
        self.assertEqual(database.get_all_parsed_items(), [])


class TestBoardIndexScanAndRefresh(TempDbTestCase):
    def test_parse_board_index_ignores_pinned_entries_below_separator(self):
        html = make_board_index_html(
            entries=[
                {"href": "/bbs/MacShop/M.1797200000.A.111.html", "title": "[販售] 台北 iPhone 16 128G"},
                {"deleted": True, "title": "(本文已被刪除) [someone]"},
            ],
            pinned_entries=[
                {"href": "/bbs/MacShop/M.1700000000.A.999.html", "title": "[公告] 舊置底公告"},
            ],
            prev_href="/bbs/MacShop/index4005.html",
        )
        entries, prev_url = crawler.parse_board_index_page(html)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["article_id"], "M.1797200000.A.111")
        self.assertEqual(prev_url, "https://www.ptt.cc/bbs/MacShop/index4005.html")

    def test_refresh_scans_board_index_respecting_sep_and_syncs_shift_t_and_404(self):
        now = int(time.time())
        ts_recent = now - 5 * 86400
        ts_deleted = now - 4 * 86400
        ts_boundary = now - 31 * 86400 - 3600  # older than cutoff_ts (30d) - 86400
        ts_too_old = now - 40 * 86400

        aid_shift_t = f"M.{ts_recent}.A.368"
        aid_deleted = f"M.{ts_deleted}.A.87C"
        aid_pinned = f"M.{now - 200 * 86400}.A.52C"

        # Original HTML on PTT still has '[販售]' without '(售出)'
        html_shift_t = make_article_html(
            "[販售] 台北 iPad mini 7 256GB A17 pro",
            "[型號] iPad mini 7\n[規格] WiFi 256G\n[售價] 17000",
        )
        html_deleted = make_article_html(
            "[販售] 台北 iPhone 17 Pro 256G",
            "[型號] iPhone 17 Pro\n[規格] 256G\n[售價] 36000",
        )

        url_shift_t = self._insert_raw_article(
            aid_shift_t, "[販售] 台北 iPad mini 7 256GB A17 pro", html_shift_t, ts_recent, is_parsed=0
        )
        url_deleted = self._insert_raw_article(
            aid_deleted, "[販售] 台北 iPhone 17 Pro 256G", html_deleted, ts_deleted, is_parsed=0
        )
        analyzer.analyze(force_reparse=False)

        # Page index.html has pinned post below .r-list-sep with 200-day-old timestamp;
        # scan MUST NOT stop at index.html because of the pinned entry.
        page_latest = make_board_index_html(
            entries=[
                {"href": f"/bbs/MacShop/M.{now - 100}.A.001.html", "title": "[販售] 未快取文章"},
            ],
            pinned_entries=[
                {"href": f"/bbs/MacShop/{aid_pinned}.html", "title": "[公告] 置底檢舉區"},
            ],
            prev_href="/bbs/MacShop/index4005.html",
        )
        page_4005 = make_board_index_html(
            entries=[
                {"href": f"/bbs/MacShop/{aid_shift_t}.html", "title": "[販售] 台北 iPad mini 7 256GB A17 pro(售出)"},
                {"deleted": True, "title": "(本文已被刪除) [seller01]"},
            ],
            prev_href="/bbs/MacShop/index4004.html",
        )
        page_4004 = make_board_index_html(
            entries=[
                {"href": f"/bbs/MacShop/M.{ts_boundary}.A.002.html", "title": "[販售] 超出天數門檻文章"},
            ],
            prev_href="/bbs/MacShop/index4003.html",
        )
        page_4003 = make_board_index_html(
            entries=[
                {"href": f"/bbs/MacShop/M.{ts_too_old}.A.003.html", "title": "[販售] 不應被掃描到的頁"},
            ],
            prev_href=None,
        )

        session = FakeSession({
            crawler.BOARD_INDEX_URL: page_latest,
            "https://www.ptt.cc/bbs/MacShop/index4005.html": page_4005,
            "https://www.ptt.cc/bbs/MacShop/index4004.html": page_4004,
            "https://www.ptt.cc/bbs/MacShop/index4003.html": page_4003,
            url_shift_t: (200, html_shift_t),  # HTML metaline still unchanged!
            url_deleted: (404, ""),            # Deleted on PTT -> 404
        })

        with patch.object(crawler, "create_session", return_value=session):
            refreshed = crawler.refresh_stale_statuses(max_age_days=30, max_workers=2)

        self.assertEqual(refreshed, 2)
        # Verify stop condition: index4004 was visited, index4003 was NOT visited
        self.assertIn("https://www.ptt.cc/bbs/MacShop/index4004.html", session.requested_urls)
        self.assertNotIn("https://www.ptt.cc/bbs/MacShop/index4003.html", session.requested_urls)

        # Verify Shift+T title survived HTML refresh (title=None) and 404 cleared raw_html
        conn = database.get_connection()
        row_shift = conn.execute("SELECT title, is_parsed FROM raw_articles WHERE article_id = ?", (aid_shift_t,)).fetchone()
        row_del = conn.execute("SELECT raw_html, is_parsed FROM raw_articles WHERE article_id = ?", (aid_deleted,)).fetchone()
        conn.close()
        self.assertEqual(row_shift["title"], "[販售] 台北 iPad mini 7 256GB A17 pro(售出)")
        self.assertEqual(row_shift["is_parsed"], 0)
        self.assertEqual(row_del["raw_html"], "")
        self.assertEqual(row_del["is_parsed"], 0)

        # Re-analyze: aid_shift_t becomes 已售出 and aid_deleted is removed from parsed_items
        data = analyzer.analyze(force_reparse=False)
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["items"][0]["id"], aid_shift_t)
        self.assertEqual(data["items"][0]["status"], "已售出")

    def test_crawl_series_syncs_cached_title_updates_without_refetching(self):
        now = int(time.time())
        aid = f"M.{now - 3600}.A.777"
        html = make_article_html("[販售] 台北 iPhone 16 Pro 256G", "[型號] iPhone 16 Pro\n[售價] 30000")
        self._insert_raw_article(aid, "[販售] 台北 iPhone 16 Pro 256G", html, now - 3600, is_parsed=1)

        search_html = make_board_index_html(
            entries=[
                {"href": f"/bbs/MacShop/{aid}.html", "title": "[販售] 台北 iPhone 16 Pro 256G (暫售)"},
            ]
        )

        with patch.object(crawler, "fetch_search_page", side_effect=[search_html, None]), \
             patch.object(crawler, "fetch_article_html") as mock_fetch_article, \
             patch("crawler.time.sleep", return_value=None):
            crawler.crawl_series("iPhone 16", days=3, max_pages=2, full_scan=False)

        mock_fetch_article.assert_not_called()
        conn = database.get_connection()
        row = conn.execute("SELECT title, is_parsed FROM raw_articles WHERE article_id = ?", (aid,)).fetchone()
        conn.close()
        self.assertEqual(row["title"], "[販售] 台北 iPhone 16 Pro 256G (暫售)")
        self.assertEqual(row["is_parsed"], 0)

    def test_fetch_article_html_404_vs_transient_error(self):
        session = FakeSession({
            "https://www.ptt.cc/bbs/MacShop/M.1.A.1.html": (404, "Not Found"),
            "https://www.ptt.cc/bbs/MacShop/M.2.A.2.html": (503, "Service Unavailable"),
        })
        with patch("crawler.time.sleep", return_value=None):
            self.assertEqual(crawler.fetch_article_html(session, "https://www.ptt.cc/bbs/MacShop/M.1.A.1.html"), "")
            self.assertIsNone(crawler.fetch_article_html(session, "https://www.ptt.cc/bbs/MacShop/M.2.A.2.html"))

    def test_board_index_syncs_replaced_sales_tag_even_when_stale_is_empty(self):
        now = int(time.time())
        ts = now - 2 * 86400
        aid = f"M.{ts}.A.8CE"
        html = make_article_html("[販售] 雙北 iPhone 16 Pro 512GB 白", "[型號] iPhone 16 Pro\n[售價] 34000")
        self._insert_raw_article(aid, "[販售] 雙北 iPhone 16 Pro 512GB 白", html, ts, is_parsed=1)

        page_latest = make_board_index_html(
            entries=[
                {"href": f"/bbs/MacShop/{aid}.html", "title": "[已售出] 雙北 iPhone 16 Pro 512GB 白"},
            ],
            prev_href=None,
        )
        session = FakeSession({crawler.BOARD_INDEX_URL: page_latest})
        with patch.object(crawler, "create_session", return_value=session):
            refreshed = crawler.refresh_stale_statuses(max_age_days=30, max_workers=2)

        self.assertEqual(refreshed, 0)
        conn = database.get_connection()
        row = conn.execute("SELECT title, is_parsed FROM raw_articles WHERE article_id = ?", (aid,)).fetchone()
        conn.close()
        self.assertEqual(row["title"], "[已售出] 雙北 iPhone 16 Pro 512GB 白")
        self.assertEqual(row["is_parsed"], 0)


if __name__ == "__main__":
    unittest.main()
