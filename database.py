import sqlite3
import os
import threading
import time
from collections import defaultdict

DB_DIR = os.path.join(os.path.dirname(__file__), "data")
DB_PATH = os.path.join(DB_DIR, "macshop.db")
_WRITE_LOCK = threading.Lock()

def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=30000;")
    
    # Raw articles cache
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS raw_articles (
            article_id TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            query_keyword TEXT,
            title TEXT,
            author TEXT,
            timestamp INTEGER,
            raw_html TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_raw_timestamp ON raw_articles(timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_raw_keyword ON raw_articles(query_keyword)")

    # Parsed phone/tablet records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS parsed_items (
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
            warranty TEXT DEFAULT '已過保',
            item_index INTEGER,
            initial_price INTEGER,
            prev_price INTEGER,
            price_changed_at INTEGER,
            inline_prev_price INTEGER,
            inline_initial_price INTEGER,
            has_apple_pencil INTEGER DEFAULT 0,
            apple_pencil TEXT,
            FOREIGN KEY(article_id) REFERENCES raw_articles(article_id)
        )
    """)
    # Migration: check if device_type, warranty, quality, price-history, and apple_pencil columns exist
    cursor.execute("PRAGMA table_info(parsed_items)")
    cols = [row[1] for row in cursor.fetchall()]
    if "device_type" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN device_type TEXT NOT NULL DEFAULT 'iphone'")
    if "warranty" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN warranty TEXT DEFAULT '已過保'")
    if "quality_score" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN quality_score INTEGER")
    if "quality_flags" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN quality_flags TEXT")
    if "item_index" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN item_index INTEGER")
    if "initial_price" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN initial_price INTEGER")
    if "prev_price" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN prev_price INTEGER")
    if "price_changed_at" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN price_changed_at INTEGER")
    if "inline_prev_price" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN inline_prev_price INTEGER")
    if "inline_initial_price" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN inline_initial_price INTEGER")
    if "has_apple_pencil" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN has_apple_pencil INTEGER DEFAULT 0")
    if "apple_pencil" not in cols:
        cursor.execute("ALTER TABLE parsed_items ADD COLUMN apple_pencil TEXT")

    # Migration: check if is_parsed column exists in raw_articles
    cursor.execute("PRAGMA table_info(raw_articles)")
    raw_cols = [row[1] for row in cursor.fetchall()]
    if "is_parsed" not in raw_cols:
        cursor.execute("ALTER TABLE raw_articles ADD COLUMN is_parsed INTEGER DEFAULT 0")
        cursor.execute("UPDATE raw_articles SET is_parsed = 1")

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_raw_is_parsed ON raw_articles(is_parsed)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_device ON parsed_items(device_type)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_series ON parsed_items(series)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_model ON parsed_items(model)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_capacity ON parsed_items(capacity)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_status ON parsed_items(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_timestamp ON parsed_items(timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_parsed_date ON parsed_items(date_str)")

    conn.commit()
    conn.close()

def save_raw_article(article_id, url, query_keyword, title, author, timestamp, raw_html):
    with _WRITE_LOCK:
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO raw_articles
                (article_id, url, query_keyword, title, author, timestamp, raw_html, is_parsed)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """, (article_id, url, query_keyword, title, author, timestamp, raw_html))
            conn.commit()
        finally:
            conn.close()

def get_existing_article_ids():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT article_id FROM raw_articles")
    ids = {row[0] for row in cursor.fetchall()}
    conn.close()
    return ids

def clear_parsed_items():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM parsed_items")
        conn.commit()
    finally:
        conn.close()


def clear_parsed_items_for_articles(article_ids):
    """Delete existing parsed_items rows for the given article_ids."""
    unique_ids = list(dict.fromkeys(aid for aid in (article_ids or []) if aid))
    if not unique_ids:
        return 0
    with _WRITE_LOCK:
        conn = get_connection()
        try:
            cursor = conn.cursor()
            deleted = 0
            # Chunk below SQLite's 999-variable limit
            for i in range(0, len(unique_ids), 500):
                chunk = unique_ids[i:i + 500]
                placeholders = ",".join("?" for _ in chunk)
                cursor.execute(
                    f"DELETE FROM parsed_items WHERE article_id IN ({placeholders})",
                    chunk,
                )
                deleted += cursor.rowcount
            conn.commit()
            return deleted
        finally:
            conn.close()

def get_unparsed_raw_articles():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM raw_articles WHERE is_parsed = 0 ORDER BY timestamp ASC")
    rows = cursor.fetchall()
    conn.close()
    return rows

def mark_articles_as_parsed(article_ids):
    if not article_ids:
        return
    conn = get_connection()
    cursor = conn.cursor()
    cursor.executemany("UPDATE raw_articles SET is_parsed = 1 WHERE article_id = ?", [(aid,) for aid in article_ids])
    conn.commit()
    conn.close()

def reset_parsed_status():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE raw_articles SET is_parsed = 0")
    conn.commit()
    conn.close()

def _is_compatible_item(old_row, new_item):
    if old_row["series"] != new_item.get("series"):
        return False
    old_cap = old_row["capacity"]
    new_cap = new_item.get("capacity")
    return old_cap == new_cap or old_cap == "未標示" or new_cap == "未標示"


def _match_existing_items(new_items, old_rows):
    """Match new parsed items of one article to previously saved rows without cross-item mismatches."""
    if not old_rows:
        return [None] * len(new_items)

    if len(old_rows) == 1 and len(new_items) == 1:
        old_row = old_rows[0]
        new_item = new_items[0]
        if old_row["device_type"] == new_item.get("device_type") or old_row["series"] == new_item.get("series"):
            return [old_row]
        return [None]

    old_by_idx = {}
    for pos, row in enumerate(old_rows, start=1):
        idx = row["item_index"] if row["item_index"] is not None else pos
        old_by_idx[idx] = row

    matches = [None] * len(new_items)
    used_old_ids = set()

    for i, new_item in enumerate(new_items):
        idx = new_item.get("item_index") or (i + 1)
        candidate = old_by_idx.get(idx)
        if candidate is not None and candidate["id"] not in used_old_ids and _is_compatible_item(candidate, new_item):
            matches[i] = candidate
            used_old_ids.add(candidate["id"])

    for i, new_item in enumerate(new_items):
        if matches[i] is not None:
            continue
        for candidate in old_rows:
            if candidate["id"] in used_old_ids:
                continue
            if candidate["model"] == new_item.get("model") and _is_compatible_item(candidate, new_item):
                matches[i] = candidate
                used_old_ids.add(candidate["id"])
                break

    return matches


def save_parsed_items(items, record_price_changes=True):
    if not items:
        return
    with _WRITE_LOCK:
        conn = get_connection()
        try:
            cursor = conn.cursor()
            items_by_aid = defaultdict(list)
            for it in items:
                items_by_aid[it["article_id"]].append(it)
            article_ids = list(items_by_aid.keys())

            existing_by_aid = defaultdict(list)
            for i in range(0, len(article_ids), 500):
                chunk = article_ids[i:i + 500]
                placeholders = ",".join("?" for _ in chunk)
                cursor.execute(
                    f"""
                    SELECT id, article_id, device_type, series, model, capacity, price,
                           item_index, initial_price, prev_price, price_changed_at
                    FROM parsed_items
                    WHERE article_id IN ({placeholders})
                    ORDER BY COALESCE(item_index, 0) ASC, id ASC
                    """,
                    chunk,
                )
                for row in cursor.fetchall():
                    existing_by_aid[row["article_id"]].append(row)

            now_ts = int(time.time())
            enriched_items = []
            for aid, new_items in items_by_aid.items():
                matched_old = _match_existing_items(new_items, existing_by_aid.get(aid, []))
                for idx, (new_it, old_row) in enumerate(zip(new_items, matched_old), start=1):
                    item_index = new_it.get("item_index") or idx
                    new_price = new_it.get("price")

                    if old_row is not None:
                        old_price = old_row["price"]
                        old_initial = old_row["initial_price"] if old_row["initial_price"] is not None else old_price
                        old_prev = old_row["prev_price"]
                        old_changed_at = old_row["price_changed_at"]

                        if old_price is not None and new_price is not None and new_price != old_price:
                            if record_price_changes:
                                initial_price = old_initial
                                prev_price = old_price
                                price_changed_at = now_ts
                            elif old_prev is not None:
                                initial_price = old_initial
                                prev_price = old_prev
                                price_changed_at = old_changed_at
                            else:
                                initial_price = new_price
                                prev_price = None
                                price_changed_at = None
                        else:
                            initial_price = old_initial if old_initial is not None else new_price
                            prev_price = old_prev
                            price_changed_at = old_changed_at
                    else:
                        initial_price = new_price
                        prev_price = None
                        price_changed_at = None

                    row_dict = {
                        "article_id": aid,
                        "device_type": new_it.get("device_type", "iphone"),
                        "series": new_it["series"],
                        "model": new_it["model"],
                        "capacity": new_it["capacity"],
                        "price": new_price,
                        "status": new_it["status"],
                        "sold_in_title": new_it.get("sold_in_title", 0),
                        "sold_in_body": new_it.get("sold_in_body", 0),
                        "location": new_it.get("location"),
                        "battery": new_it.get("battery"),
                        "warranty": new_it.get("warranty", "已過保"),
                        "date_str": new_it["date_str"],
                        "timestamp": new_it["timestamp"],
                        "url": new_it["url"],
                        "title": new_it["title"],
                        "raw_price_str": new_it.get("raw_price_str"),
                        "quality_score": new_it.get("quality_score"),
                        "quality_flags": new_it.get("quality_flags"),
                        "item_index": item_index,
                        "initial_price": initial_price,
                        "prev_price": prev_price,
                        "price_changed_at": price_changed_at,
                        "inline_prev_price": new_it.get("inline_prev_price"),
                        "inline_initial_price": new_it.get("inline_initial_price"),
                        "has_apple_pencil": 1 if new_it.get("has_apple_pencil") else 0,
                        "apple_pencil": new_it.get("apple_pencil"),
                    }
                    enriched_items.append(row_dict)

            # Replace existing parsed items for these articles after extracting price history
            cursor.executemany("DELETE FROM parsed_items WHERE article_id = ?", [(aid,) for aid in article_ids])
            cursor.executemany("""
                INSERT INTO parsed_items 
                (article_id, device_type, series, model, capacity, price, status, sold_in_title, sold_in_body, 
                 location, battery, warranty, date_str, timestamp, url, title, raw_price_str,
                 quality_score, quality_flags, item_index, initial_price, prev_price, price_changed_at,
                 inline_prev_price, inline_initial_price, has_apple_pencil, apple_pencil)
                VALUES 
                (:article_id, :device_type, :series, :model, :capacity, :price, :status, :sold_in_title, :sold_in_body,
                 :location, :battery, :warranty, :date_str, :timestamp, :url, :title, :raw_price_str,
                 :quality_score, :quality_flags, :item_index, :initial_price, :prev_price, :price_changed_at,
                 :inline_prev_price, :inline_initial_price, :has_apple_pencil, :apple_pencil)
            """, enriched_items)
            conn.commit()
        finally:
            conn.close()

def get_all_parsed_items():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.*, r.author
        FROM parsed_items p
        LEFT JOIN raw_articles r ON p.article_id = r.article_id
        ORDER BY p.timestamp DESC, COALESCE(p.item_index, 0) ASC, p.id ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_stale_articles(max_age_days=30):
    """
    Returns raw_articles that:
    - Are within the past `max_age_days` days (by timestamp)
    - Have at least one parsed_item with status NOT '已售出'
    These are candidates for re-fetching to detect post-edit status changes
    (e.g., seller edits the body to add '已售出' after initial crawl).
    """
    conn = get_connection()
    cursor = conn.cursor()
    cutoff_ts = int(time.time() - max_age_days * 86400)
    cursor.execute("""
        SELECT DISTINCT r.article_id, r.url, r.query_keyword,
                        r.title, r.author, r.timestamp
        FROM raw_articles r
        INNER JOIN parsed_items p ON r.article_id = p.article_id
        WHERE r.timestamp >= ?
          AND p.status != '已售出'
        ORDER BY r.timestamp DESC
    """, (cutoff_ts,))
    rows = cursor.fetchall()
    conn.close()
    return rows

def update_raw_html(article_id, raw_html, title=None):
    """
    Update the stored HTML (and optionally title) of an existing article and reset
    is_parsed = 0 only if the HTML or title actually changed.
    """
    return batch_update_raw_html([(article_id, raw_html, title)])

def batch_update_raw_html(updates):
    """
    Batch-update stored HTML (and optional title) for existing articles in one
    transaction. Only rows whose HTML or title changed (or empty 404 rows that
    still have stale parsed_items) are reset to is_parsed = 0.
    Each item in `updates` is (article_id, raw_html, title_or_none).
    """
    if not updates:
        return 0
    conn = get_connection()
    try:
        cursor = conn.cursor()
        changed = 0
        for article_id, raw_html, new_title in updates:
            cursor.execute("""
                UPDATE raw_articles
                SET raw_html = ?,
                    title = COALESCE(?, title),
                    is_parsed = 0
                WHERE article_id = ?
                  AND (
                      raw_html IS NOT ?
                      OR (? IS NOT NULL AND title IS NOT ?)
                      OR (? = '' AND EXISTS (
                          SELECT 1 FROM parsed_items p WHERE p.article_id = raw_articles.article_id
                      ))
                  )
            """, (raw_html, new_title, article_id, raw_html, new_title, new_title, raw_html))
            changed += cursor.rowcount
        conn.commit()
        return changed
    finally:
        conn.close()


def batch_update_list_titles(updates):
    """
    Sync list-page titles (e.g., Shift+T edits like '(已售出)' or '（暫售）') for
    already-cached articles and reset is_parsed = 0 when the title actually changed.
    `updates` may be a mapping {article_id: title} or an iterable of (article_id, title).
    """
    if not updates:
        return 0
    items = updates.items() if isinstance(updates, dict) else updates
    conn = get_connection()
    try:
        cursor = conn.cursor()
        changed = 0
        for article_id, new_title in items:
            if not article_id or not new_title:
                continue
            cursor.execute("""
                UPDATE raw_articles
                SET title = ?,
                    is_parsed = 0
                WHERE article_id = ?
                  AND title IS NOT ?
            """, (new_title, article_id, new_title))
            changed += cursor.rowcount
        conn.commit()
        return changed
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized at", DB_PATH)
