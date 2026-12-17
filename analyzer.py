import datetime
import json
import os
import re
from collections import Counter, defaultdict
import numpy as np
import database
import parser

JSON_PATH = os.path.join(os.path.dirname(__file__), "data", "iphone_data.json")
JS_EXPORT_PATHS = [
    os.path.join(os.path.dirname(__file__), "data", "iphone_data.js"),
    os.path.join(os.path.dirname(__file__), "web", "iphone_data.js"),
]

EXCLUDED_QUALITY_FLAGS = frozenset({
    "價格欄含多個金額",
    "疑似合售",
    "價格疑似離群",
    "容量未明確標示",
    "容量規格不符",
    "世代未辨識",
    "尺寸未辨識",
})

REPOST_MAX_GAP_SECONDS = 90 * 86400
REPOST_RAPID_DUP_SECONDS = 3600

REPOST_COLOR_PATTERNS = (
    ("沙漠金", re.compile(r"沙漠金|沙漠色?鈦(?:金屬)?|沙漠鈦")),
    ("原鈦", re.compile(r"原(?:色)?鈦(?:金屬)?|天然鈦|原鈦|原色(?!鈦)")),
    ("星光", re.compile(r"星光(?:色|銀|白|金)?")),
    ("午夜", re.compile(r"午夜(?:色|黑|暗)?")),
    ("灰", re.compile(r"太空灰|深空灰|灰色?")),
    ("黑", re.compile(r"太空黑|深空黑|曜石黑|墨黑|黑色?鈦(?:金屬)?|鈦黑|黑色?")),
    ("白", re.compile(r"白色?鈦(?:金屬)?|鈦白|銀白|白色?")),
    ("藍", re.compile(r"天峰藍|藍色?鈦(?:金屬)?|鈦藍|冰晶藍|海藍|深藍|淺藍|湛藍|藍色?")),
    ("粉", re.compile(r"粉色?|粉紅")),
    ("紫", re.compile(r"紫色?|薰衣草|淺紫|深紫")),
    ("綠", re.compile(r"綠色?|松嶺青|鼠尾草|湖水綠|薄荷綠")),
    ("銀", re.compile(r"銀色?")),
    ("金", re.compile(r"玫瑰金|香檳金|金色?")),
    ("橘", re.compile(r"宇宙橘|橘色?")),
    ("黃", re.compile(r"黃色?")),
    ("紅", re.compile(r"紅色?")),
)


def calculate_stats(prices):
    if not prices:
        return {
            "count": 0,
            "min": 0,
            "max": 0,
            "avg": 0,
            "median": 0,
            "mode": 0,
            "lowest10_avg": 0,
            "p25": 0,
            "p75": 0,
        }
    arr = np.array(prices)
    median_val = int(round(np.median(arr)))

    counts = Counter(prices)
    max_freq = max(counts.values())
    modes = [val for val, cnt in counts.items() if cnt == max_freq]
    if len(modes) == 1:
        mode_val = modes[0]
    elif max_freq > 1:
        mode_val = int(round(sum(modes) / len(modes) / 100) * 100)
    else:
        mode_val = median_val

    sorted_p = sorted(prices)
    lowest10 = sorted_p[:min(10, len(sorted_p))]
    lowest10_avg = int(round(sum(lowest10) / len(lowest10)))

    return {
        "count": len(prices),
        "min": int(np.min(arr)),
        "max": int(np.max(arr)),
        "avg": int(round(np.mean(arr))),
        "median": median_val,
        "mode": mode_val,
        "lowest10_avg": lowest10_avg,
        "p25": int(round(np.percentile(arr, 25))),
        "p75": int(round(np.percentile(arr, 75))),
    }


def _parse_flags(raw_flags):
    if not raw_flags:
        return []
    if isinstance(raw_flags, list):
        return list(raw_flags)
    try:
        parsed = json.loads(raw_flags)
        return parsed if isinstance(parsed, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


def flag_price_outliers(items):
    """Flag extreme prices within a model/capacity/status group without deleting records."""
    groups = defaultdict(list)
    parsed_flags_by_idx = {}

    for idx, item in enumerate(items):
        flags = _parse_flags(item.get("quality_flags"))
        parsed_flags_by_idx[idx] = flags
        if item.get("price") is not None and "價格欄含多個金額" not in flags and "疑似合售" not in flags:
            groups[(item["device_type"], item["model"], item["capacity"], item["status"])].append((idx, item))

    for group_entries in groups.values():
        if len(group_entries) < 8:
            continue
        prices = np.array([it["price"] for _, it in group_entries], dtype=float)
        q1, q3 = np.percentile(prices, [25, 75])
        spread = q3 - q1
        if spread > 0:
            lower, upper = q1 - 1.5 * spread, q3 + 1.5 * spread
        else:
            median = float(np.median(prices))
            lower, upper = median * 0.7, median * 1.3

        for idx, item in group_entries:
            if item["price"] < lower or item["price"] > upper:
                flags = parsed_flags_by_idx[idx]
                if "價格疑似離群" not in flags:
                    flags.append("價格疑似離群")
                    if item.get("quality_score") is not None:
                        item["quality_score"] = max(0, item["quality_score"] - 25)

    for idx, item in enumerate(items):
        flags = parsed_flags_by_idx[idx]
        item["_flags_list"] = flags
        item["quality_flags"] = json.dumps(flags, ensure_ascii=False)
        item["market_eligible"] = (
            item.get("quality_score") is not None
            and item.get("price") is not None
            and not any(flag in EXCLUDED_QUALITY_FLAGS for flag in flags)
        )


def analyze_category_data(items, series_order, capacity_order):
    min_price_threshold = 1500 if any(it.get("device_type") == "ipad_mini" for it in items) else 3000
    items_with_price = [
        it for it in items
        if it["price"] is not None and it["price"] >= min_price_threshold and it.get("market_eligible", True)
    ]
    sold_items = [it for it in items_with_price if it["status"] == "已售出"]
    reserved_items = [it for it in items_with_price if it["status"] == "暫售"]
    pending_items = [it for it in items_with_price if it["status"] == "洽中"]
    active_items = [it for it in items_with_price if it["status"] == "販售中"]

    earliest_date = min((it["date_str"] for it in items), default="")
    latest_date = max((it["date_str"] for it in items), default="")

    summary = {
        "total_items": len(items),
        "items_with_price": len(items_with_price),
        "sold_count": len(sold_items),
        "reserved_count": len(reserved_items),
        "pending_count": len(pending_items),
        "active_count": len(active_items),
        "sold_ratio": round((len(sold_items) / len(items_with_price) * 100), 1) if items_with_price else 0,
        "earliest_date": earliest_date,
        "latest_date": latest_date,
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    model_cap_groups = {}
    for it in items_with_price:
        key = (it["series"], it["model"], it["capacity"])
        grp = model_cap_groups.get(key)
        if grp is None:
            grp = {
                "sold_prices": [],
                "active_prices": [],
                "all_prices": [],
                "latest_sold": None,
                "latest_active": None,
            }
            model_cap_groups[key] = grp

        grp["all_prices"].append(it["price"])
        if it["status"] == "已售出":
            grp["sold_prices"].append(it["price"])
            prev = grp["latest_sold"]
            if not prev or (it["date_str"], it["article_id"]) > (prev["date"], prev["id"]):
                grp["latest_sold"] = {"price": it["price"], "date": it["date_str"], "id": it["article_id"]}
        elif it["status"] == "販售中":
            grp["active_prices"].append(it["price"])
            prev = grp["latest_active"]
            if not prev or (it["date_str"], it["article_id"]) > (prev["date"], prev["id"]):
                grp["latest_active"] = {"price": it["price"], "date": it["date_str"], "id": it["article_id"]}

    grouped_stats = []
    for (ser, mod, cap), data in model_cap_groups.items():
        sold_stat = calculate_stats(data["sold_prices"])
        active_stat = calculate_stats(data["active_prices"])
        total_stat = calculate_stats(data["all_prices"])
        sold_pct = round(sold_stat["count"] / total_stat["count"] * 100, 1) if total_stat["count"] > 0 else 0

        latest_sold = data["latest_sold"]
        latest_active = data["latest_active"]
        price_diff = None
        if latest_active and latest_sold:
            price_diff = latest_active["price"] - latest_sold["price"]
        elif active_stat["median"] > 0 and sold_stat["median"] > 0:
            price_diff = active_stat["median"] - sold_stat["median"]

        grouped_stats.append({
            "series": ser,
            "model": mod,
            "capacity": cap,
            "total_count": total_stat["count"],
            "sold_count": sold_stat["count"],
            "sold_ratio": sold_pct,
            "sold_stats": sold_stat,
            "active_stats": active_stat,
            "total_stats": total_stat,
            "latest_sold": latest_sold,
            "latest_active": latest_active,
            "price_diff": price_diff,
        })

    series_rank = {s: i for i, s in enumerate(series_order)}
    cap_rank = {c: i for i, c in enumerate(capacity_order)}
    grouped_stats.sort(key=lambda x: (series_rank.get(x["series"], 99), x["model"], cap_rank.get(x["capacity"], 99)))

    # Monthly trends over a continuous 24-month window ending at the latest item month (or today)
    monthly_data = defaultdict(lambda: defaultdict(list))
    for it in sold_items:
        monthly_data[it["date_str"][:7]][it["series"]].append(it["price"])

    if latest_date and len(latest_date) >= 7:
        end_y, end_m = int(latest_date[:4]), int(latest_date[5:7])
    else:
        today = datetime.date.today()
        end_y, end_m = today.year, today.month
    total_end_months = end_y * 12 + (end_m - 1)
    total_start_months = total_end_months - 23
    start_y, start_m = divmod(total_start_months, 12)
    start_m += 1

    continuous_months = []
    cy, cm = start_y, start_m
    while (cy < end_y) or (cy == end_y and cm <= end_m):
        continuous_months.append(f"{cy:04d}-{cm:02d}")
        cm += 1
        if cm > 12:
            cm = 1
            cy += 1

    monthly_trends = {
        "months": continuous_months,
        "series": {
            ser: [
                int(round(np.mean(monthly_data[m][ser]))) if monthly_data.get(m, {}).get(ser) else None
                for m in continuous_months
            ]
            for ser in series_order
        },
    }

    return {
        "summary": summary,
        "grouped_stats": grouped_stats,
        "monthly_trends": monthly_trends,
    }


def _build_price_change_fields(item):
    """Build optional price-change export fields from DB history or inline post edits."""
    price = item.get("price")
    if price is None:
        return {}

    db_prev = item.get("prev_price")
    db_initial = item.get("initial_price")
    inline_prev = item.get("inline_prev_price")
    inline_initial = item.get("inline_initial_price")

    if db_prev is not None and db_prev != price:
        initial_price = db_initial if (db_initial is not None and db_initial != price) else db_prev
        return {
            "prev_price": db_prev,
            "initial_price": initial_price,
            "price_change": price - db_prev,
            "price_change_type": "db_history",
        }

    if inline_prev is not None and inline_prev != price:
        initial_price = (
            db_initial
            if (db_initial is not None and db_initial != price)
            else (inline_initial if (inline_initial is not None and inline_initial != price) else inline_prev)
        )
        return {
            "prev_price": inline_prev,
            "initial_price": initial_price,
            "price_change": price - inline_prev,
            "price_change_type": "inline_drop",
        }

    return {}


def _normalize_author(author):
    """Extract canonical lowercase PTT user ID from an author field."""
    if not author:
        return ""
    user_id = str(author).split("(", 1)[0].strip().lower()
    return "" if user_id in ("", "-") else user_id


def _extract_title_colors(title):
    """Extract canonical color tokens from a listing title for conflict detection."""
    if not title:
        return set()
    cleaned = re.sub(r"金門", " ", str(title))
    found = set()
    for color_name, pat in REPOST_COLOR_PATTERNS:
        if pat.search(cleaned):
            found.add(color_name)
            cleaned = pat.sub(" ", cleaned)
    return found


def _is_brand_new_item(item):
    return ("全新" in (item.get("title") or "")) or (item.get("warranty") == "全新/未開通")


def _should_break_repost_chain(prev, curr):
    """Return True if two consecutive same-author items should NOT be linked as a repost chain."""
    if prev.get("status") == "已售出":
        return True

    prev_ts = prev.get("timestamp") or 0
    curr_ts = curr.get("timestamp") or 0
    gap = curr_ts - prev_ts
    if gap < 0 or gap > REPOST_MAX_GAP_SECONDS:
        return True
    if gap < REPOST_RAPID_DUP_SECONDS and curr.get("price") == prev.get("price"):
        return True

    if _is_brand_new_item(prev) != _is_brand_new_item(curr):
        return True

    if curr.get("device_type") == "ipad_mini":
        if bool(prev.get("has_apple_pencil")) != bool(curr.get("has_apple_pencil")):
            return True
        prev_pen = prev.get("apple_pencil")
        curr_pen = curr.get("apple_pencil")
        if prev_pen and curr_pen and prev_pen != curr_pen:
            return True

    prev_colors = _extract_title_colors(prev.get("title"))
    curr_colors = _extract_title_colors(curr.get("title"))
    if len(prev_colors) == 1 and len(curr_colors) == 1 and prev_colors != curr_colors:
        return True

    return False


def annotate_repost_chains(items):
    """
    Detect chronological same-author repost chains per (author, device_type, model, capacity)
    and attach repost metadata dicts (`_repost_fields`) to items in chains of length >= 2.
    """
    if not items:
        return

    aid_spec_counts = Counter(
        (it.get("article_id"), it.get("device_type"), it.get("model"), it.get("capacity"))
        for it in items
    )

    groups = defaultdict(list)
    for it in items:
        norm_author = _normalize_author(it.get("author"))
        if not norm_author:
            continue
        spec_key = (it.get("article_id"), it.get("device_type"), it.get("model"), it.get("capacity"))
        if aid_spec_counts[spec_key] > 1:
            continue
        groups[(norm_author, it.get("device_type"), it.get("model"), it.get("capacity"))].append(it)

    for group_items in groups.values():
        if len(group_items) < 2:
            continue
        group_items.sort(
            key=lambda x: (
                x.get("timestamp") or 0,
                x.get("article_id") or "",
                x.get("item_index") or 0,
                x.get("id") or 0,
            )
        )

        chains = []
        current_chain = []
        for it in group_items:
            if not current_chain:
                current_chain = [it]
                continue
            if _should_break_repost_chain(current_chain[-1], it):
                if len(current_chain) >= 2:
                    chains.append(current_chain)
                current_chain = [it]
            else:
                current_chain.append(it)
        if len(current_chain) >= 2:
            chains.append(current_chain)

        for chain in chains:
            total = len(chain)
            initial_price = None
            for idx, it in enumerate(chain, start=1):
                curr_price = it.get("price")
                if initial_price is None and curr_price is not None:
                    initial_price = curr_price
                if idx == 1:
                    it["_repost_fields"] = {
                        "repost_count": 1,
                        "repost_total": total,
                        "repost_prev_id": None,
                        "repost_prev_date": None,
                        "repost_prev_price": None,
                        "repost_initial_price": initial_price,
                        "repost_price_change": None,
                    }
                else:
                    prev_it = chain[idx - 2]
                    prev_price = prev_it.get("price")
                    price_diff = (
                        curr_price - prev_price
                        if (curr_price is not None and prev_price is not None)
                        else None
                    )
                    it["_repost_fields"] = {
                        "repost_count": idx,
                        "repost_total": total,
                        "repost_prev_id": prev_it.get("article_id"),
                        "repost_prev_date": prev_it.get("date_str"),
                        "repost_prev_price": prev_price,
                        "repost_initial_price": initial_price,
                        "repost_price_change": price_diff,
                    }


def analyze(force_reparse=False):
    database.init_db()

    if force_reparse:
        print("[*] Force re-parse requested. Resetting parse flags (preserving price history)...")
        database.reset_parsed_status()

    unparsed_rows = database.get_unparsed_raw_articles()
    if unparsed_rows:
        total_unparsed = len(unparsed_rows)
        print(f"[*] Incrementally parsing {total_unparsed} new raw articles...")
        batch_size = 1000
        total_saved = 0
        for i in range(0, total_unparsed, batch_size):
            chunk = unparsed_rows[i:i + batch_size]
            batch_items = []
            batch_aids = []
            aids_with_items = set()
            for r in chunk:
                items = parser.parse_article_html(
                    article_id=r["article_id"],
                    url=r["url"],
                    title=r["title"],
                    author=r["author"],
                    timestamp=r["timestamp"],
                    raw_html=r["raw_html"],
                )
                if items:
                    batch_items.extend(items)
                    aids_with_items.add(r["article_id"])
                batch_aids.append(r["article_id"])

            empty_aids = [aid for aid in batch_aids if aid not in aids_with_items]
            if empty_aids:
                database.clear_parsed_items_for_articles(empty_aids)
            if batch_items:
                database.save_parsed_items(batch_items, record_price_changes=not force_reparse)
                total_saved += len(batch_items)
            database.mark_articles_as_parsed(batch_aids)
            processed = min(i + batch_size, total_unparsed)
            print(f"[*] Parsed {processed}/{total_unparsed} articles ({total_saved} items saved)...")
        print(f"[OK] Parsed and saved {total_saved} valid items in total.")
    else:
        print("[*] All raw articles already parsed in local database. Loading cached records...")

    all_rows = database.get_all_parsed_items()
    all_items = [dict(r) for r in all_rows]
    flag_price_outliers(all_items)
    annotate_repost_chains(all_items)
    print(f"[*] Total valid parsed items in database: {len(all_items)}")

    iphone_items = [it for it in all_items if it["device_type"] == "iphone"]
    ipad_items = [it for it in all_items if it["device_type"] == "ipad_mini"]
    ipad_pro_items = [it for it in all_items if it["device_type"] == "ipad_pro"]

    iphone_data = analyze_category_data(
        iphone_items,
        ["iPhone 18", "iPhone 17", "iPhone 16", "iPhone 15", "iPhone 14", "iPhone 13"],
        ["128G", "256G", "512G", "1TB", "2TB", "64G", "未標示"],
    )
    iphone_data["summary"]["total_articles"] = len({it["article_id"] for it in iphone_items})

    ipad_data = analyze_category_data(
        ipad_items,
        ["iPad mini 8", "iPad mini 7", "iPad mini 6", "iPad mini 5", "iPad mini 4"],
        ["16G", "32G", "64G", "128G", "256G", "512G", "1TB", "未標示"],
    )
    ipad_data["summary"]["total_articles"] = len({it["article_id"] for it in ipad_items})

    ipad_pro_data = analyze_category_data(
        ipad_pro_items,
        ["iPad Pro"],
        ["64G", "128G", "256G", "512G", "1TB", "2TB", "未標示"],
    )
    ipad_pro_data["summary"]["total_articles"] = len({it["article_id"] for it in ipad_pro_items})

    article_item_counts = Counter(it["article_id"] for it in all_items)
    article_item_seen = defaultdict(int)
    table_items = []
    for it in all_items:
        aid = it["article_id"]
        article_item_seen[aid] += 1
        has_pencil = bool(it.get("has_apple_pencil")) and it.get("device_type") == "ipad_mini"
        entry = {
            "id": aid,
            "device_type": it["device_type"],
            "series": it["series"],
            "model": it["model"],
            "capacity": it["capacity"],
            "price": it["price"],
            "status": it["status"],
            "location": it["location"],
            "battery": it["battery"],
            "warranty": it["warranty"] if it.get("warranty") else ("-" if it["series"] == "iPad mini 8" else "已過保"),
            "date": it["date_str"],
            "title": it["title"],
            "raw_price": it["raw_price_str"],
            "quality_score": it.get("quality_score"),
            "quality_flags": it.get("_flags_list") if "_flags_list" in it else _parse_flags(it.get("quality_flags")),
            "market_eligible": it.get("market_eligible", True),
            "has_apple_pencil": has_pencil,
            "apple_pencil": (it.get("apple_pencil") or None) if has_pencil else None,
        }
        if article_item_counts[aid] > 1:
            entry["item_index"] = f"{article_item_seen[aid]}/{article_item_counts[aid]}"
        entry.update(_build_price_change_fields(it))
        if "_repost_fields" in it:
            entry.update(it["_repost_fields"])
        table_items.append(entry)

    output_data = {
        "categories": {
            "iphone": iphone_data,
            "ipad_mini": ipad_data,
            "ipad_pro": ipad_pro_data,
        },
        "summary": iphone_data["summary"],
        "grouped_stats": iphone_data["grouped_stats"],
        "monthly_trends": iphone_data["monthly_trends"],
        "items": table_items,
    }

    os.makedirs(os.path.dirname(JSON_PATH), exist_ok=True)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    js_content = f"window.IPHONE_DATA = {json.dumps(output_data, ensure_ascii=False)};"
    for js_path in JS_EXPORT_PATHS:
        os.makedirs(os.path.dirname(js_path), exist_ok=True)
        with open(js_path, "w", encoding="utf-8") as f:
            f.write(js_content)

    print(f"[OK] Analysis complete! Data exported to: {JSON_PATH}")
    return output_data


if __name__ == "__main__":
    import sys
    force = "--reparse" in sys.argv
    analyze(force_reparse=force)
