import requests
import bs4
import re
import time
import datetime
import concurrent.futures
import threading
import html as html_lib
from urllib.parse import quote_plus, urljoin
import database

BASE_URL = "https://www.ptt.cc"
BOARD_INDEX_URL = "https://www.ptt.cc/bbs/MacShop/index.html"
SEARCH_URL = "https://www.ptt.cc/bbs/MacShop/search"

SERIES_QUERIES = [
    "iPhone 18",
    "iPhone 17",
    "iPhone 16",
    "iPhone 15",
    "iPhone 14",
    "iPhone 13",
    "iPad mini 8",
    "iPad mini",
    "iPad mini 7",
    "iPad mini 6",
    "ipadmini",
    "ipdamini",
    "iPad Pro",
]

def create_session():
    session = requests.Session()
    session.cookies.set('over18', '1')
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
    })
    return session

def fetch_search_page(session, query, page=1):
    url = f"{SEARCH_URL}?page={page}&q={quote_plus(query)}"
    try:
        r = session.get(url, timeout=10)
        if r.status_code == 200:
            return r.text
    except Exception as e:
        print(f"Error fetching search page {url}: {e}")
    return None

def _parse_rent_entry(rent):
    title_tag = rent.select_one('.title a')
    if not title_tag:
        return None
    title = title_tag.text.strip()
    href = title_tag.get('href', '')
    author_tag = rent.select_one('.meta .author')
    author = author_tag.text.strip() if author_tag else ""

    # Check URL pattern M.<timestamp>.A.<hash>.html
    m = re.search(r'M\.(\d+)\.A\.([0-9A-Fa-f]+)', href)
    if not m:
        return None
    ts = int(m.group(1))
    article_id = f"M.{m.group(1)}.A.{m.group(2)}"
    full_url = urljoin(BOARD_INDEX_URL, href)

    return {
        "article_id": article_id,
        "url": full_url,
        "title": title,
        "author": author,
        "timestamp": ts,
    }


def extract_search_entries(html):
    soup = bs4.BeautifulSoup(html, 'lxml')
    entries = []
    for rent in soup.select('.r-ent'):
        entry = _parse_rent_entry(rent)
        if entry:
            entries.append(entry)
    return entries


def parse_board_index_page(html, current_url=BOARD_INDEX_URL):
    """
    Parse a PTT board index page into (entries, prev_url).
    Stops at `.r-list-sep` so pinned posts below the separator are excluded
    and do not distort timestamp cutoffs.
    """
    soup = bs4.BeautifulSoup(html, 'lxml')
    container = soup.select_one('.r-list-container') or soup
    entries = []
    for el in container.select('.r-ent, .r-list-sep'):
        if 'r-list-sep' in (el.get('class') or []):
            break
        entry = _parse_rent_entry(el)
        if entry:
            entries.append(entry)

    prev_url = None
    for a in soup.select('.btn-group-paging a'):
        if '上頁' in a.text:
            href = a.get('href')
            classes = a.get('class') or []
            if href and not href.startswith('#') and 'disabled' not in classes:
                prev_url = urljoin(current_url, href)
            break

    return entries, prev_url


def _get_html_with_retries(session, url, not_found_value=None):
    for _ in range(3):
        try:
            r = session.get(url, timeout=10)
            if r.status_code == 200:
                return r.text
            if r.status_code in (404, 410):
                return not_found_value
            time.sleep(0.5)
        except Exception:
            time.sleep(1)
    return None


def fetch_article_html(session, url):
    """Fetch article HTML; returns '' on 404/410 so deleted posts are cleared, or None on transient failure."""
    return _get_html_with_retries(session, url, not_found_value="")


def fetch_board_index_page(session, url):
    """Fetch a board index page; returns None on 404 or repeated failure."""
    return _get_html_with_retries(session, url, not_found_value=None)

def crawl_series(query, years=2, days=None, max_pages=None, max_workers=5, full_scan=False):
    """
    Crawls articles for a given series query going back up to `days` days or `years` years.
    If full_scan is False (default), stops early when encountering already-cached articles.
    """
    database.init_db()
    existing_ids = database.get_existing_article_ids()
    if days is not None:
        cutoff_ts = int(time.time() - days * 86400)
    else:
        cutoff_ts = int(time.time() - years * 365.25 * 86400)
    cutoff_date = datetime.datetime.fromtimestamp(cutoff_ts).strftime("%Y-%m-%d %H:%M")
    mode_str = "Full History Scan" if full_scan else "Incremental Scan (Early Stopping)"
    
    print(f"\n==========================================")
    print(f"[*] Starting crawl for [{query}] ({mode_str})")
    print(f"[*] Cutoff Date: {cutoff_date} (Timestamp: {cutoff_ts})")
    print(f"==========================================")

    session = create_session()
    page = 1
    total_found = 0
    to_fetch = []
    title_updates = {}
    reached_cutoff = False
    consecutive_existing = 0
    consecutive_cached_pages = 0

    while True:
        if max_pages and page > max_pages:
            print(f"  Reached max page limit: {max_pages}")
            break

        html = fetch_search_page(session, query, page)
        if not html:
            break
            
        entries = extract_search_entries(html)
        if not entries:
            print(f"  Page {page}: No more entries.")
            break

        sales_entries = [e for e in entries if re.search(r'\[\s*販售.*?\]|【\s*販售.*?】', e['title'])]
        oldest_on_page = min(e['timestamp'] for e in entries) if entries else cutoff_ts
        oldest_dt = datetime.datetime.fromtimestamp(oldest_on_page).strftime("%Y-%m-%d")

        # Sync list titles for already-cached articles (catches Shift+T edits such as
        # '[已售出] ...' or '...(暫售)' even when the [販售] tag was replaced).
        for entry in entries:
            if entry['article_id'] in existing_ids:
                title_updates.setdefault(entry['article_id'], entry['title'])

        new_on_page = 0
        for entry in sales_entries:
            if entry['timestamp'] < cutoff_ts:
                reached_cutoff = True
                continue
            total_found += 1
            if entry['article_id'] not in existing_ids:
                to_fetch.append(entry)
                new_on_page += 1
                consecutive_existing = 0
            else:
                consecutive_existing += 1

        print(f"  Page {page:2d}: Found {len(entries)} items ({len(sales_entries)} sales, {new_on_page} new). Oldest: {oldest_dt}")

        if reached_cutoff:
            print(f"  --> Reached cutoff date {cutoff_date} at page {page}!")
            break

        # Early stopping for incremental updates:
        # If at least 2 consecutive pages have 0 new sales articles, or we hit >= 30 consecutive existing articles
        if not full_scan:
            if len(sales_entries) > 0 and new_on_page == 0:
                consecutive_cached_pages += 1
            else:
                consecutive_cached_pages = 0

            if consecutive_cached_pages >= 2:
                print(f"  --> {consecutive_cached_pages} consecutive pages with no new sales articles. Stopping early.")
                break
            if consecutive_existing >= 30:
                print(f"  --> Reached {consecutive_existing} consecutive cached articles. Stopping early.")
                break

        page += 1
        time.sleep(0.2)

    if title_updates:
        updated_titles = database.batch_update_list_titles(title_updates)
        if updated_titles:
            print(f"[*] [{query}] Updated {updated_titles} cached article title(s) from search index.")

    print(f"[*] [{query}] Search index completed: {total_found} articles checked.")
    print(f"[*] Newly found articles needing download: {len(to_fetch)}")

    if not to_fetch:
        print(f"[*] All articles for [{query}] already cached in local database.")
        return total_found

    # Concurrent fetch with thread-local sessions for persistent connections
    print(f"[*] Downloading {len(to_fetch)} articles with {max_workers} threads (persistent HTTP keep-alive)...")
    completed = 0
    _thread_local = threading.local()

    def get_session():
        if not hasattr(_thread_local, "session"):
            _thread_local.session = create_session()
        return _thread_local.session

    def worker(entry):
        s = get_session()
        raw_html = fetch_article_html(s, entry['url'])
        if raw_html is not None:
            database.save_raw_article(
                article_id=entry['article_id'],
                url=entry['url'],
                query_keyword=query,
                title=entry['title'],
                author=entry['author'],
                timestamp=entry['timestamp'],
                raw_html=raw_html
            )
            return True
        return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(worker, entry): entry for entry in to_fetch}
        for f in concurrent.futures.as_completed(futures):
            completed += 1
            if completed % 25 == 0 or completed == len(to_fetch):
                print(f"    Progress: {completed}/{len(to_fetch)} articles downloaded ({completed/len(to_fetch)*100:.1f}%)")

    print(f"[OK] [{query}] Finished fetching.")
    return total_found

def crawl_all(years=2, days=None, max_pages=None, max_workers=5, full_scan=False):
    start_time = time.time()
    database.init_db()
    total = 0
    for query in SERIES_QUERIES:
        count = crawl_series(query, years=years, days=days, max_pages=max_pages, max_workers=max_workers, full_scan=full_scan)
        total += count
    elapsed = time.time() - start_time
    print(f"\n==========================================")
    print(f"[OK] All series crawl finished in {elapsed:.1f} seconds! Total articles scanned: {total}")
    print(f"==========================================")

def crawl_ipad_pro(years=2, days=None, max_pages=None, max_workers=5, full_scan=False):
    """Crawl iPad Pro sales posts only, using the shared cache and parsing pipeline."""
    return crawl_series("iPad Pro", years=years, days=days, max_pages=max_pages,
                        max_workers=max_workers, full_scan=full_scan)

def crawl_ipad_mini(years=2, days=None, max_pages=None, max_workers=5, full_scan=False):
    """Crawl iPad mini sales posts only."""
    total = 0
    for q in ["iPad mini 8", "iPad mini", "iPad mini 7", "iPad mini 6", "ipadmini", "ipdamini"]:
        total += crawl_series(q, years=years, days=days, max_pages=max_pages,
                              max_workers=max_workers, full_scan=full_scan)
    return total

def extract_html_title(raw_html):
    """Extract the current article title from PTT HTML metalines, if present."""
    if not raw_html:
        return None
    m = re.search(
        r'<div class="article-metaline">\s*<span class="article-meta-tag">標題</span>\s*<span class="article-meta-value">(.*?)</span>\s*</div>',
        raw_html,
        re.DOTALL,
    )
    if not m:
        return None
    cleaned = html_lib.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()
    return cleaned or None

def sync_board_index_titles(max_age_days=30, existing_ids=None, session=None):
    """
    Scan /bbs/MacShop/index.html backwards down indexN.html until non-pinned
    entries are older than cutoff_ts - 86400, syncing Shift+T list-title edits
    for articles already cached in raw_articles.
    """
    if existing_ids is None:
        existing_ids = database.get_existing_article_ids()
    if not existing_ids:
        return 0

    cutoff_ts = int(time.time() - max_age_days * 86400)
    scan_cutoff_ts = cutoff_ts - 86400
    session = session or create_session()

    current_url = BOARD_INDEX_URL
    visited_urls = set()
    title_map = {}
    pages_scanned = 0
    consecutive_empty = 0

    print(f"[*] Scanning MacShop board index for Shift+T title updates (past {max_age_days} days)...")
    while current_url and current_url not in visited_urls:
        visited_urls.add(current_url)
        html = fetch_board_index_page(session, current_url)
        if not html:
            break

        pages_scanned += 1
        entries, prev_url = parse_board_index_page(html, current_url=current_url)
        if entries:
            consecutive_empty = 0
            for entry in entries:
                aid = entry['article_id']
                if aid in existing_ids:
                    title_map.setdefault(aid, entry['title'])
            newest_on_page = max(e['timestamp'] for e in entries)
            if newest_on_page < scan_cutoff_ts:
                break
        else:
            consecutive_empty += 1
            if consecutive_empty >= 5:
                break

        current_url = prev_url

    changed = database.batch_update_list_titles(title_map) if title_map else 0
    print(
        f"[*] Board index scan checked {pages_scanned} page(s), "
        f"matched {len(title_map)} cached article(s), updated {changed} title(s)."
    )
    return changed


def refresh_stale_statuses(max_age_days=30, max_workers=8):
    """
    First scan MacShop board index pages to sync Shift+T list titles for cached
    articles, then re-fetch HTML for recently listed, non-sold articles to
    capture body edits, push comments, or 404 deletions.
    Only articles within the past `max_age_days` days are checked.
    """
    database.init_db()
    existing_ids = database.get_existing_article_ids()
    if existing_ids:
        sync_board_index_titles(max_age_days=max_age_days, existing_ids=existing_ids)

    stale = database.get_stale_articles(max_age_days=max_age_days)
    if not stale:
        print(f"[*] No stale articles to refresh (past {max_age_days} days, non-sold).")
        return 0

    print(f"[*] Refreshing {len(stale)} recent non-sold articles (past {max_age_days} days)...")

    _thread_local = threading.local()

    def get_session():
        if not hasattr(_thread_local, "session"):
            _thread_local.session = create_session()
        return _thread_local.session

    updates = []

    def worker(row):
        s = get_session()
        raw_html = fetch_article_html(s, row['url'])
        if raw_html is not None:
            # Keep raw_articles.title (list title) intact so Shift+T statuses aren't
            # overwritten by an unedited HTML metaline title.
            return (row['article_id'], raw_html, None)
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(worker, row): row for row in stale}
        for f in concurrent.futures.as_completed(futures):
            res = f.result()
            if res is not None:
                updates.append(res)

    changed = database.batch_update_raw_html(updates)
    print(f"[OK] Refreshed HTML for {len(updates)}/{len(stale)} articles ({changed} updated). Changed articles will be re-parsed in next analysis step.")
    return len(updates)

if __name__ == "__main__":
    import sys
    years = 2
    full = "--full" in sys.argv
    crawl_all(years=years, full_scan=full)
