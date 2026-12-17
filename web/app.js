// ==========================================
// PTT MacShop Dashboard Application (v2.8)
// ==========================================

const SPARSE_SAMPLE_THRESHOLD = 5;
const PAGE_SIZE = 15;
const FAVORITES_STORAGE_KEY = 'ptt_macshop_favorites_v1';
const PRICE_SNAPSHOT_STORAGE_KEY = 'ptt_macshop_price_snapshot_v1';
const VALID_DATE_PRESETS = new Set(['all', '1y', '6m', '90d', '30d', '3d']);
const UNAVAILABLE_FAVORITE_STATUS = '已下架';
const UNAVAILABLE_STATUSES = new Set(['已下架', '已刪除', '已刪文']);

// Global state
let rawData = null;
let _priceSnapshotState = { generated_at: '', prices: {}, changes: {} };
let activeCategory = 'iphone'; // 'iphone' | 'ipad_mini' | 'ipad_pro' | 'mini_compare' | 'history_stats' | 'favorites'
let historyStatsCategory = 'iphone'; // 'iphone' | 'ipad_mini' | 'ipad_pro'
let _renderedHistoryControlsCategory = null;
const historyStatsFilterState = {
  iphone: { chartSeries: 'ALL', chartSize: 'ALL', gapSpec: 'BASE_128G' },
  ipad_mini: { chartSeries: 'ALL', chartSize: 'ALL', gapSpec: 'WIFI_BASE' },
  ipad_pro: { chartSeries: null, chartSize: 'ALL', gapSpec: 'OVERALL' }
};
let filteredItems = [];
let currentPage = 1;
let currentSort = { field: 'date', order: 'desc' };
let currentFilters = {
  series: 'ALL',
  model: 'ALL',
  capacity: 'ALL',
  status: 'ALL',
  quality: 'ALL',
  keyword: ''
};
let onlyBargain = false;
let onlyPencil = false;

// Date Range Filter State
let globalMinDate = '2024-09-20';
let globalMaxDate = new Date().toISOString().slice(0, 10);
let currentDateRange = {
  preset: 'all', // 'all', '1y', '6m', '90d', '30d', '3d', 'custom'
  startDate: globalMinDate,
  endDate: globalMaxDate
};

let _catDataCache = { key: null, data: null };
let currentChartSeries = 'ALL';
let currentChartSize = 'ALL';
let currentTrendMetric = 'median';

let priceChart = null;
let trendChart = null;
let gapChart = null;

let currentSummaryStats = [];
let summarySortField = 'default';
let summarySortOrder = 'desc';
let selectedSummaryRowKey = null;

// Mini Compare View State
let miniCompareItems = [];
let miniExcludedSoldCount = 0;
let miniFilteredItems = [];
let miniCurrentPage = 1;
let miniCurrentFilters = {
  gen: 'ALL',
  conn: 'ALL',
  capacity: 'ALL',
  priceChange: 'ALL',
  pencil: 'ALL',
  sort: 'date_desc',
  keyword: ''
};

// Category ordering & color configuration
const SERIES_ORDER_CONFIG = {
  iphone: ['iPhone 18', 'iPhone 17', 'iPhone 16', 'iPhone 15', 'iPhone 14', 'iPhone 13'],
  ipad_mini: ['iPad mini 8', 'iPad mini 7', 'iPad mini 6', 'iPad mini 5', 'iPad mini 4'],
  ipad_pro: ['iPad Pro']
};

const CAPACITY_ORDER_CONFIG = {
  iphone: ['128G', '256G', '512G', '1TB', '2TB', '64G', '未標示'],
  ipad_mini: ['16G', '32G', '64G', '128G', '256G', '512G', '1TB', '未標示'],
  ipad_pro: ['64G', '128G', '256G', '512G', '1TB', '2TB', '未標示']
};

const ALL_CAPACITY_ORDER = ['16G', '32G', '64G', '128G', '256G', '512G', '1TB', '2TB', '未標示'];

const SERIES_COLORS = {
  'iPhone 18': '#f43f5e',
  'iPhone 17': '#fb923c',
  'iPhone 16': '#38bdf8',
  'iPhone 15': '#818cf8',
  'iPhone 14': '#a78bfa',
  'iPhone 13': '#4ade80',
  'iPad mini 8': '#f43f5e',
  'iPad mini 7': '#fbbf24',
  'iPad mini 6': '#38bdf8',
  'iPad mini 5': '#34d399',
  'iPad mini 4': '#c084fc',
  'M5': '#f43f5e',
  'M4': '#fb923c',
  'M3': '#fbbf24',
  'M2': '#38bdf8',
  'M1': '#4ade80'
};

const SHORT_LABELS = {
  'iPhone 13': 'i13',
  'iPhone 14': 'i14',
  'iPhone 15': 'i15',
  'iPhone 16': 'i16',
  'iPhone 17': 'i17',
  'iPhone 18': 'i18',
  'iPad mini 4': 'mini 4',
  'iPad mini 5': 'mini 5',
  'iPad mini 6': 'mini 6',
  'iPad mini 7': 'mini 7',
  'iPad mini 8': 'mini 8'
};

// ==========================================
// Core Utilities & Safety Helpers
// ==========================================

function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function getItemUrl(item) {
  if (!item) return '#';
  if (item.url && /^https?:\/\//i.test(item.url)) {
    return item.url;
  }
  return item.id ? `https://www.ptt.cc/bbs/MacShop/${encodeURIComponent(item.id)}.html` : '#';
}

function getMinPriceThreshold(category) {
  return category === 'ipad_mini' ? 1500 : 3000;
}

function isMarketEligibleItem(item, category = activeCategory) {
  if (!item || item.price === null || item.price === undefined) return false;
  if (item.price < getMinPriceThreshold(category)) return false;
  return item.market_eligible !== false;
}

function isDateInRange(dateStr, startDate = currentDateRange.startDate, endDate = currentDateRange.endDate) {
  if (!dateStr) return false;
  if (startDate && dateStr < startDate) return false;
  if (endDate && dateStr > endDate) return false;
  return true;
}

function getSeriesBadgeClass(series) {
  if (series === 'iPad mini 8') return 'bg-rose-500/20 text-rose-300 border-rose-500/30';
  if (series === 'iPad mini 7') return 'bg-amber-500/20 text-amber-300 border-amber-500/30';
  if (series === 'iPad mini 6') return 'bg-sky-500/20 text-sky-300 border-sky-500/30';
  if (series === 'iPad mini 5') return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30';
  if (series === 'iPad mini 4') return 'bg-purple-500/20 text-purple-300 border-purple-500/30';
  return 'bg-slate-800 text-slate-300 border-slate-700';
}

function hasApplePencil(item) {
  return Boolean(item && item.device_type === 'ipad_mini' && (item.has_apple_pencil === true || Boolean(item.apple_pencil)));
}

function getApplePencilBadgeLabel(item) {
  if (!hasApplePencil(item)) return '';
  const raw = typeof item.apple_pencil === 'string' ? item.apple_pencil.trim() : '';
  if (!raw) return '附 Apple Pencil';
  const shortVariant = raw.replace(/^Apple\s+/i, '');
  return `附 ${shortVariant}`;
}

function buildApplePencilBadgeHtml(item, options = {}) {
  if (!hasApplePencil(item)) return '';
  const { compact = false } = options;
  const label = getApplePencilBadgeLabel(item);
  const rawVariant = (typeof item.apple_pencil === 'string' && item.apple_pencil.trim())
    ? item.apple_pencil.trim()
    : 'Apple Pencil';
  const tip = `此 iPad mini 貼文附帶 ${rawVariant}（價格可能含筆）`;
  const cls = compact ? 'pencil-badge pencil-badge--compact' : 'pencil-badge';
  return `<span class="${cls}" title="${escapeHtml(tip)}">✏️ ${escapeHtml(label)}</span>`;
}

function getItemRepostInfo(item) {
  const empty = {
    isRepostChain: false,
    isRepost: false,
    repostCount: null,
    repostTotal: null,
    repostPrevId: null,
    repostPrevDate: null,
    repostPrevPrice: null,
    repostInitialPrice: null,
    repostPriceChange: null,
    hasRepostPriceChange: false,
    repostDirection: null
  };
  if (!item) return empty;
  const repostCount = getValidNumber(item.repost_count);
  const repostTotal = getValidNumber(item.repost_total);
  const isRepostChain = Boolean(repostCount !== null && repostTotal !== null && repostTotal >= 2);
  if (!isRepostChain) return empty;

  const isRepost = repostCount >= 2;
  const repostPrevId = typeof item.repost_prev_id === 'string' && item.repost_prev_id ? item.repost_prev_id : null;
  const repostPrevDate = typeof item.repost_prev_date === 'string' && item.repost_prev_date ? item.repost_prev_date : null;
  const repostPrevPrice = isRepost ? getValidNumber(item.repost_prev_price) : null;
  const repostInitialPrice = getValidNumber(item.repost_initial_price);
  const rawRepostChange = isRepost ? getValidNumber(item.repost_price_change) : null;
  const currentPrice = getValidNumber(item.price !== undefined ? item.price : item.currentPrice);
  const repostPriceChange = rawRepostChange !== null
    ? rawRepostChange
    : ((isRepost && currentPrice !== null && repostPrevPrice !== null) ? (currentPrice - repostPrevPrice) : null);
  const hasRepostPriceChange = Boolean(isRepost && repostPriceChange !== null && repostPriceChange !== 0);
  const repostDirection = hasRepostPriceChange ? (repostPriceChange < 0 ? 'drop' : 'rise') : null;

  return {
    isRepostChain,
    isRepost,
    repostCount,
    repostTotal,
    repostPrevId,
    repostPrevDate,
    repostPrevPrice,
    repostInitialPrice,
    repostPriceChange,
    hasRepostPriceChange,
    repostDirection
  };
}

function buildRepostCountBadgeHtml(item, options = {}) {
  const info = getItemRepostInfo(item);
  if (!info.isRepostChain) return '';
  const { compact = false, linkPrev = true } = options;

  if (!info.isRepost) {
    const label = compact ? `🔁 1/${info.repostTotal}` : `🔁 首PO 1/${info.repostTotal}`;
    const tip = `同作者同規格共有 ${info.repostTotal} 篇連續貼文（此為第 1 篇）`;
    const cls = `repost-badge repost-badge--origin${compact ? ' repost-badge--compact' : ''}`;
    return `<span class="${cls}" title="${escapeHtml(tip)}">${escapeHtml(label)}</span>`;
  }

  const label = compact
    ? `🔁 #${info.repostCount}/${info.repostTotal}`
    : `🔁 重PO #${info.repostCount}/${info.repostTotal}`;
  const tipParts = [`同一作者第 ${info.repostCount} 次 PO（此串共 ${info.repostTotal} 篇）`];
  if (info.repostPrevDate) {
    tipParts.push(`前篇 ${info.repostPrevDate}`);
  }
  if (info.repostPrevPrice !== null) {
    if (info.repostPriceChange === 0) {
      tipParts.push(`同價 $${info.repostPrevPrice.toLocaleString()}`);
    } else {
      tipParts.push(`前價 $${info.repostPrevPrice.toLocaleString()}`);
    }
  }
  if (info.repostInitialPrice !== null && info.repostInitialPrice !== info.repostPrevPrice) {
    tipParts.push(`最初開價 $${info.repostInitialPrice.toLocaleString()}`);
  }
  if (linkPrev && info.repostPrevId) {
    tipParts.push('點擊開啟前一篇 PTT 原文');
  }
  const tip = tipParts.join('｜');
  const cls = `repost-badge${compact ? ' repost-badge--compact' : ''}`;

  if (linkPrev && info.repostPrevId) {
    const prevUrl = getItemUrl({ id: info.repostPrevId });
    return `<a href="${escapeHtml(prevUrl)}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" class="${cls}" title="${escapeHtml(tip)}">${escapeHtml(label)} ↗</a>`;
  }
  return `<span class="${cls}" title="${escapeHtml(tip)}">${escapeHtml(label)}</span>`;
}

function buildRepostPriceChangeBadgeHtml(repostInfo, options = {}) {
  if (!repostInfo || !repostInfo.hasRepostPriceChange || repostInfo.repostPriceChange === null) return '';
  const { compact = false } = options;
  const isDrop = repostInfo.repostPriceChange < 0;
  const badgeMod = isDrop ? 'fav-change-badge--drop' : 'fav-change-badge--rise';
  const sign = isDrop ? '-' : '+';
  const absDiff = Math.abs(repostInfo.repostPriceChange).toLocaleString();
  const prevStr = repostInfo.repostPrevPrice !== null ? Number(repostInfo.repostPrevPrice).toLocaleString() : '';

  const tipParts = [`同作者重PO${isDrop ? '降價' : '調漲'} ${sign}$${absDiff}`];
  if (repostInfo.repostPrevDate || prevStr) {
    tipParts.push(`前篇${repostInfo.repostPrevDate ? ` ${repostInfo.repostPrevDate}` : ''}${prevStr ? ` $${prevStr}` : ''}`);
  }
  if (repostInfo.repostInitialPrice !== null && repostInfo.repostInitialPrice !== repostInfo.repostPrevPrice) {
    tipParts.push(`最初開價 $${Number(repostInfo.repostInitialPrice).toLocaleString()}`);
  }
  const title = tipParts.join('｜');
  const text = compact
    ? `🔁 ${sign}$${absDiff}`
    : `🔁 重PO${isDrop ? '降' : '漲'} ${sign}$${absDiff}`;
  const compactCls = compact ? ' pencil-badge--compact' : '';
  const badgeHtml = `<span class="fav-change-badge ${badgeMod}${compactCls}" title="${escapeHtml(title)}">${escapeHtml(text)}</span>`;
  if (compact || !prevStr) return badgeHtml;
  const dateSuffix = repostInfo.repostPrevDate ? ` (${repostInfo.repostPrevDate.slice(5)})` : '';
  return `<div class="flex flex-col items-start gap-0.5">${badgeHtml}<span class="text-[10px] font-mono text-slate-400">前篇 $${escapeHtml(prevStr)}${escapeHtml(dateSuffix)}</span></div>`;
}

function matchesPriceChangeFilter(info, filterVal) {
  if (!filterVal || filterVal === 'ALL') return true;
  if (!info) return false;
  if (filterVal === 'CHANGED') return info.hasAnyPriceChange;
  if (filterVal === 'DROP') return info.isPriceDrop;
  if (filterVal === 'RISE') return info.isPriceRise;
  if (filterVal === 'REPOST_CHANGED') return info.hasRepostPriceChange;
  if (filterVal === 'REPOST') return info.isRepost;
  if (filterVal === 'FAV_CHANGED') return info.hasUnreadFavChange;
  return true;
}

function extractSubmodelForFilter(model, category = activeCategory) {
  if (!model) return 'ALL';
  if (category === 'iphone') {
    if (model.includes('Pro Max')) return 'Pro Max';
    if (model.includes('Pro')) return 'Pro';
    if (model.includes('Plus')) return 'Plus';
    if (model.includes('mini')) return 'mini';
    return '標準版';
  }
  if (category === 'ipad_pro') {
    const chipMatch = model.match(/\bM\d+\b/);
    if (chipMatch) return chipMatch[0];
  }
  if (model.includes('Cellular')) return 'Cellular';
  if (model.includes('WiFi')) return 'WiFi';
  return 'ALL';
}

function debounce(fn, delay = 200) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}

function initIcons(root = null) {
  if (!window.lucide || typeof window.lucide.createIcons !== 'function') return;
  if (root) {
    window.lucide.createIcons({ root });
  } else {
    window.lucide.createIcons();
  }
}

function setChartEmptyState(overlayId, isEmpty) {
  const el = document.getElementById(overlayId);
  if (!el) return;
  if (isEmpty) {
    el.classList.remove('hidden');
  } else {
    el.classList.add('hidden');
  }
}

function formatDate(d) {
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

// ==========================================
// Date Range Management
// ==========================================

function clampDateRange(startDate, endDate) {
  let start = startDate || globalMinDate;
  let end = endDate || globalMaxDate;
  if (start < globalMinDate) start = globalMinDate;
  if (start > globalMaxDate) start = globalMaxDate;
  if (end < globalMinDate) end = globalMinDate;
  if (end > globalMaxDate) end = globalMaxDate;
  if (start > end) end = start;
  return { startDate: start, endDate: end };
}

function calculatePresetDates(preset) {
  if (!VALID_DATE_PRESETS.has(preset) || preset === 'all') {
    return { startDate: globalMinDate, endDate: globalMaxDate };
  }
  const maxD = new Date(`${globalMaxDate}T00:00:00`);
  let startD = new Date(maxD);
  if (preset === '3d') startD.setDate(startD.getDate() - 3);
  else if (preset === '30d') startD.setDate(startD.getDate() - 30);
  else if (preset === '90d') startD.setDate(startD.getDate() - 90);
  else if (preset === '6m') startD.setMonth(startD.getMonth() - 6);
  else if (preset === '1y') startD.setFullYear(startD.getFullYear() - 1);

  const minD = new Date(`${globalMinDate}T00:00:00`);
  if (startD < minD) startD = minD;
  if (startD > maxD) startD = maxD;
  return { startDate: formatDate(startD), endDate: globalMaxDate };
}

function setDatePreset(preset) {
  const normalizedPreset = VALID_DATE_PRESETS.has(preset) ? preset : 'all';
  currentDateRange.preset = normalizedPreset;
  const range = calculatePresetDates(normalizedPreset);
  currentDateRange.startDate = range.startDate;
  currentDateRange.endDate = range.endDate;
  syncDateControls();
  refreshActiveView();
}

function onCustomDateChange() {
  const startEl = document.getElementById('date-start');
  const endEl = document.getElementById('date-end');
  const clamped = clampDateRange(startEl?.value || globalMinDate, endEl?.value || globalMaxDate);
  currentDateRange.preset = 'custom';
  currentDateRange.startDate = clamped.startDate;
  currentDateRange.endDate = clamped.endDate;
  syncDateControls();
  refreshActiveView();
}

function resetDateRange() {
  setDatePreset('all');
}

function syncDateControls() {
  const startEl = document.getElementById('date-start');
  const endEl = document.getElementById('date-end');
  if (startEl) {
    startEl.min = globalMinDate;
    startEl.max = globalMaxDate;
    startEl.value = currentDateRange.startDate;
  }
  if (endEl) {
    endEl.min = globalMinDate;
    endEl.max = globalMaxDate;
    endEl.value = currentDateRange.endDate;
  }

  document.querySelectorAll('#date-preset-buttons .date-preset-btn').forEach(btn => {
    const p = btn.getAttribute('data-preset');
    if (p === currentDateRange.preset) {
      btn.className = 'date-preset-btn cursor-pointer px-2.5 py-1 text-xs rounded-lg font-semibold bg-purple-600 text-white transition shadow-sm active:scale-95 ring-2 ring-purple-400/50';
    } else {
      btn.className = 'date-preset-btn cursor-pointer px-2.5 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 hover:text-white transition active:scale-95 ring-0';
    }
  });

  const badgeEl = document.getElementById('kpi-date-badge');
  if (badgeEl) {
    const presetNames = {
      all: '全部',
      '1y': '近 1 年',
      '6m': '近半年',
      '90d': '近 90 天',
      '30d': '近 30 天',
      '3d': '近 3 天',
      custom: '自訂區間'
    };
    badgeEl.textContent = presetNames[currentDateRange.preset] || '自訂';
  }
}

// ==========================================
// Statistics & Aggregation
// ==========================================

function getPercentile(sortedArr, p) {
  if (sortedArr.length === 0) return 0;
  if (sortedArr.length === 1) return sortedArr[0];
  const index = (sortedArr.length - 1) * p;
  const lower = Math.floor(index);
  const upper = Math.ceil(index);
  const weight = index - lower;
  return Math.round(sortedArr[lower] * (1 - weight) + sortedArr[upper] * weight);
}

function calculateStats(prices) {
  if (!prices || prices.length === 0) {
    return { count: 0, min: 0, max: 0, avg: 0, median: 0, mode: 0, lowest10_avg: 0, p25: 0, p75: 0 };
  }
  const sorted = [...prices].sort((a, b) => a - b);
  const count = sorted.length;
  const min = sorted[0];
  const max = sorted[count - 1];
  const sum = sorted.reduce((acc, val) => acc + val, 0);
  const avg = Math.round(sum / count);
  const median = getPercentile(sorted, 0.5);
  const p25 = getPercentile(sorted, 0.25);
  const p75 = getPercentile(sorted, 0.75);

  const freq = {};
  let maxCount = 0;
  for (const p of sorted) {
    freq[p] = (freq[p] || 0) + 1;
    if (freq[p] > maxCount) maxCount = freq[p];
  }
  const modes = Object.keys(freq).filter(p => freq[p] === maxCount).map(Number);
  let mode = median;
  if (modes.length === 1) {
    mode = modes[0];
  } else if (maxCount > 1) {
    const modeSum = modes.reduce((a, b) => a + b, 0);
    mode = Math.round(modeSum / modes.length / 100) * 100;
  }

  const lowest10 = sorted.slice(0, Math.min(10, count));
  const lowest10Sum = lowest10.reduce((acc, val) => acc + val, 0);
  const lowest10_avg = lowest10.length > 0 ? Math.round(lowest10Sum / lowest10.length) : 0;

  return { count, min, max, avg, median, mode, lowest10_avg, p25, p75 };
}

function isNewerListing(candidate, current) {
  if (!current) return true;
  if (candidate.date !== current.date) return candidate.date > current.date;
  return (candidate.id || '') > (current.id || '');
}

function computeDynamicCategoryData(category, startDate, endDate) {
  if (!rawData || !rawData.items) {
    return {
      summary: {
        total_items: 0, items_with_price: 0, excluded_count: 0,
        sold_count: 0, reserved_count: 0, pending_count: 0, active_count: 0,
        sold_ratio: 0, earliest_date: '', latest_date: '', updated_at: ''
      },
      grouped_stats: [],
      monthly_trends: { months: [], series: {}, averages: {}, counts: {} }
    };
  }

  const cacheKey = `${category}|${startDate || ''}|${endDate || ''}`;
  if (_catDataCache.key === cacheKey && _catDataCache.data) {
    return _catDataCache.data;
  }

  const seriesOrder = SERIES_ORDER_CONFIG[category] || [];
  const capacityOrder = CAPACITY_ORDER_CONFIG[category] || ALL_CAPACITY_ORDER;

  const catItems = rawData.items.filter(
    it => it.device_type === category && isDateInRange(it.date, startDate, endDate)
  );

  const itemsWithPrice = catItems.filter(it => isMarketEligibleItem(it, category));
  const excludedCount = catItems.length - itemsWithPrice.length;
  const soldItems = itemsWithPrice.filter(it => it.status === '已售出');
  const reservedItems = itemsWithPrice.filter(it => it.status === '暫售');
  const pendingItems = itemsWithPrice.filter(it => it.status === '洽中');
  const activeItems = itemsWithPrice.filter(it => it.status === '販售中');

  let earliestDate = '';
  let latestDate = '';
  if (catItems.length > 0) {
    earliestDate = catItems.reduce((min, it) => (it.date < min ? it.date : min), catItems[0].date);
    latestDate = catItems.reduce((max, it) => (it.date > max ? it.date : max), catItems[0].date);
  }

  const summary = {
    total_items: catItems.length,
    items_with_price: itemsWithPrice.length,
    excluded_count: excludedCount,
    sold_count: soldItems.length,
    reserved_count: reservedItems.length,
    pending_count: pendingItems.length,
    active_count: activeItems.length,
    sold_ratio: itemsWithPrice.length ? Math.round((soldItems.length / itemsWithPrice.length) * 1000) / 10 : 0,
    earliest_date: earliestDate,
    latest_date: latestDate,
    updated_at: rawData.summary ? rawData.summary.updated_at : ''
  };

  // Group by (series, model, capacity)
  const modelCapGroups = {};
  itemsWithPrice.forEach(it => {
    const key = `${it.series}____${it.model}____${it.capacity}`;
    if (!modelCapGroups[key]) {
      modelCapGroups[key] = {
        series: it.series,
        model: it.model,
        capacity: it.capacity,
        sold_prices: [],
        active_prices: [],
        all_prices: [],
        latest_sold: null,
        latest_active: null,
        min_date: it.date,
        max_date: it.date
      };
    }
    const grp = modelCapGroups[key];
    grp.all_prices.push(it.price);
    if (it.date < grp.min_date) grp.min_date = it.date;
    if (it.date > grp.max_date) grp.max_date = it.date;

    const listingSnapshot = {
      price: it.price,
      date: it.date,
      id: it.id,
      title: it.title || '',
      url: getItemUrl(it),
      battery: it.battery,
      warranty: it.warranty
    };

    if (it.status === '已售出') {
      grp.sold_prices.push(it.price);
      if (isNewerListing(it, grp.latest_sold)) {
        grp.latest_sold = listingSnapshot;
      }
    } else if (it.status === '販售中') {
      grp.active_prices.push(it.price);
      if (isNewerListing(it, grp.latest_active)) {
        grp.latest_active = listingSnapshot;
      }
    }
  });

  const groupedStats = Object.values(modelCapGroups).map(grp => {
    const soldStat = calculateStats(grp.sold_prices);
    const activeStat = calculateStats(grp.active_prices);
    const totalStat = calculateStats(grp.all_prices);
    const soldPct = totalStat.count > 0 ? Math.round((soldStat.count / totalStat.count) * 1000) / 10 : 0;

    // Prefer median-to-median spread when both sides have samples; fall back to latest diff
    let priceDiff = null;
    let diffBasis = null;
    if (activeStat.median > 0 && soldStat.median > 0) {
      priceDiff = activeStat.median - soldStat.median;
      diffBasis = activeStat.count >= 2 && soldStat.count >= 2 ? 'median' : 'single';
    } else if (grp.latest_active && grp.latest_sold) {
      priceDiff = grp.latest_active.price - grp.latest_sold.price;
      diffBasis = 'latest';
    }

    return {
      series: grp.series,
      model: grp.model,
      capacity: grp.capacity,
      total_count: totalStat.count,
      sold_count: soldStat.count,
      sold_ratio: soldPct,
      sold_stats: soldStat,
      active_stats: activeStat,
      total_stats: totalStat,
      latest_sold: grp.latest_sold,
      latest_active: grp.latest_active,
      price_diff: priceDiff,
      diff_basis: diffBasis,
      min_date: grp.min_date,
      max_date: grp.max_date
    };
  });

  groupedStats.sort((a, b) => {
    const sIdxA = seriesOrder.indexOf(a.series);
    const sIdxB = seriesOrder.indexOf(b.series);
    const sDiff = (sIdxA >= 0 ? sIdxA : 99) - (sIdxB >= 0 ? sIdxB : 99);
    if (sDiff !== 0) return sDiff;
    if (a.model !== b.model) return a.model.localeCompare(b.model);
    const cIdxA = capacityOrder.indexOf(a.capacity);
    const cIdxB = capacityOrder.indexOf(b.capacity);
    return (cIdxA >= 0 ? cIdxA : 99) - (cIdxB >= 0 ? cIdxB : 99);
  });

  // Monthly trends timeline
  const sDate = startDate || earliestDate || globalMinDate;
  const eDate = endDate || latestDate || globalMaxDate;
  const startY = parseInt(sDate.slice(0, 4), 10);
  const startM = parseInt(sDate.slice(5, 7), 10);
  const endY = parseInt(eDate.slice(0, 4), 10);
  const endM = parseInt(eDate.slice(5, 7), 10);

  const continuousMonths = [];
  if (!Number.isNaN(startY) && !Number.isNaN(endY)) {
    let cy = startY;
    let cm = startM;
    let guard = 0;
    while ((cy < endY || (cy === endY && cm <= endM)) && guard < 120) {
      continuousMonths.push(`${cy}-${String(cm).padStart(2, '0')}`);
      cm++;
      if (cm > 12) {
        cm = 1;
        cy++;
      }
      guard++;
    }
  }

  // For iPad Pro, group trend lines by chip generation (M5..M1) so lines represent real generations
  const trendKeys = category === 'ipad_pro'
    ? getIpadProChipGenerations()
    : seriesOrder;

  const monthlyData = {};
  soldItems.forEach(it => {
    const month = it.date.slice(0, 7);
    let trendKey = it.series;
    if (category === 'ipad_pro') {
      const chip = it.model.match(/\bM\d+\b/)?.[0];
      if (!chip) return;
      trendKey = chip;
    }
    if (!monthlyData[month]) monthlyData[month] = {};
    if (!monthlyData[month][trendKey]) monthlyData[month][trendKey] = [];
    monthlyData[month][trendKey].push(it.price);
  });

  const monthlyTrends = {
    months: continuousMonths,
    series: {},
    averages: {},
    counts: {}
  };

  trendKeys.forEach(key => {
    const medians = [];
    const averages = [];
    const counts = [];
    continuousMonths.forEach(m => {
      const plist = (monthlyData[m] && monthlyData[m][key]) || [];
      if (plist.length > 0) {
        const sorted = [...plist].sort((a, b) => a - b);
        const sum = sorted.reduce((acc, v) => acc + v, 0);
        medians.push(getPercentile(sorted, 0.5));
        averages.push(Math.round(sum / sorted.length));
        counts.push(sorted.length);
      } else {
        medians.push(null);
        averages.push(null);
        counts.push(0);
      }
    });
    monthlyTrends.series[key] = medians;
    monthlyTrends.averages[key] = averages;
    monthlyTrends.counts[key] = counts;
  });

  const result = { summary, grouped_stats: groupedStats, monthly_trends: monthlyTrends };
  _catDataCache = { key: cacheKey, data: result };
  return result;
}

// ==========================================
// Data Loading & Live Update API
// ==========================================

function loadScriptFallback(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Failed to load ${src}`));
    document.head.appendChild(script);
  });
}

async function loadData(forceFetch = false) {
  _catDataCache = { key: null, data: null };
  if (forceFetch) {
    window.IPHONE_DATA = null;
  }
  if (!forceFetch && window.IPHONE_DATA) {
    rawData = window.IPHONE_DATA;
    initDataRange();
    setupDashboard();
    return;
  }

  const cacheBuster = `?_t=${Date.now()}`;
  const jsonPaths = [`../data/iphone_data.json${cacheBuster}`, `./data/iphone_data.json${cacheBuster}`];
  for (const path of jsonPaths) {
    try {
      const res = await fetch(path, { cache: 'no-store' });
      if (res.ok) {
        rawData = await res.json();
        initDataRange();
        setupDashboard();
        return;
      }
    } catch (_) {
      // Try next fallback
    }
  }

  // Offline file:// fallback via web/iphone_data.js
  try {
    await loadScriptFallback(`./iphone_data.js${cacheBuster}`);
    if (window.IPHONE_DATA) {
      rawData = window.IPHONE_DATA;
      initDataRange();
      setupDashboard();
      return;
    }
  } catch (e) {
    console.error('Failed to load iphone_data.json and iphone_data.js:', e);
  }

  document.body.innerHTML = `
    <div class="p-8 text-center text-rose-400">
      <h2 class="text-xl font-bold">資料載入失敗</h2>
      <p class="text-sm mt-2 text-slate-400">請確認 data/iphone_data.json 或 web/iphone_data.js 是否已生成，或使用 python run.py --serve-only 啟動伺服器。</p>
    </div>
  `;
}

let isUpdatingRecent = false;
async function updateRecentData(days = 3) {
  if (isUpdatingRecent) return;

  const isLocal = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  if (!isLocal) {
    alert(
      '【GitHub Pages 雲端展示模式】\n\n' +
      '線上版本由 GitHub Actions 排程定時自動爬取更新。\n\n' +
      '若要手動點擊按鈕即時爬取 PTT 最新貼文，請在本地電腦啟動本系統（執行「啟動看板.bat」或 python run.py）。'
    );
    return;
  }

  const btn = document.getElementById('btn-update-recent');
  const icon = document.getElementById('btn-update-recent-icon');
  const text = document.getElementById('btn-update-recent-text');

  isUpdatingRecent = true;
  if (btn) btn.disabled = true;
  if (text) text.innerText = `正在抓取近 ${days} 天最新貼文...`;
  if (icon) icon.classList.add('animate-spin');

  try {
    const res = await fetch(`/api/update?days=${days}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    });
    const result = await res.json();
    if (result.success) {
      alert(`✅ ${result.message}\n資料已重新統計並同步至儀表板！`);
      await loadData(true);
    } else {
      alert(`⚠️ 更新未完成：${result.message || '未知錯誤'}`);
    }
  } catch (err) {
    console.error('Update request error:', err);
    alert('❌ 無法連線至本地更新服務，請確認 run.py 是否正在運行。');
  } finally {
    isUpdatingRecent = false;
    if (btn) btn.disabled = false;
    if (text) text.innerText = '更新近 3 天資料';
    if (icon) icon.classList.remove('animate-spin');
    initIcons();
  }
}

function initDataRange() {
  if (rawData && rawData.items && rawData.items.length > 0) {
    const dates = rawData.items
      .map(it => it.date)
      .filter(d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d));
    if (dates.length > 0) {
      globalMinDate = dates.reduce((min, d) => (d < min ? d : min), dates[0]);
      globalMaxDate = dates.reduce((max, d) => (d > max ? d : max), dates[0]);
    }
  }

  if (currentDateRange.preset === 'custom') {
    const clamped = clampDateRange(currentDateRange.startDate, currentDateRange.endDate);
    currentDateRange.startDate = clamped.startDate;
    currentDateRange.endDate = clamped.endDate;
  } else {
    const preset = VALID_DATE_PRESETS.has(currentDateRange.preset) ? currentDateRange.preset : 'all';
    currentDateRange.preset = preset;
    const range = calculatePresetDates(preset);
    currentDateRange.startDate = range.startDate;
    currentDateRange.endDate = range.endDate;
  }

  syncDateControls();
}

function setupDashboard() {
  syncPriceSnapshotWithDataset();
  syncFavoritesWithDataset();
  updateTabCounts();
  if (activeCategory === 'favorites') {
    renderFavoritesView();
    initIcons(document.getElementById('favorites-view'));
    return;
  }
  if (activeCategory === 'mini_compare') {
    renderMiniCompareView();
    initIcons();
    return;
  }
  if (activeCategory === 'history_stats') {
    renderHistoryStatsView();
    initIcons(document.getElementById('history-stats-view'));
    return;
  }
  renderCategoryControls();
  updateCategoryView();
}

function refreshActiveView() {
  updateTabCounts();
  if (activeCategory === 'favorites') {
    renderFavoritesView();
    initIcons(document.getElementById('favorites-view'));
  } else if (activeCategory === 'mini_compare') {
    renderMiniCompareView();
    initIcons();
  } else if (activeCategory === 'history_stats') {
    renderHistoryStatsView();
    initIcons(document.getElementById('history-stats-view'));
  } else {
    updateCategoryView();
  }
}

function updateTabCounts() {
  updateFavoritesBadge();
  if (!rawData || !rawData.items) return;
  const counts = { iphone: 0, ipad_mini: 0, ipad_pro: 0 };
  rawData.items.forEach(it => {
    if (!isDateInRange(it.date)) return;
    if (counts[it.device_type] !== undefined) counts[it.device_type]++;
  });

  const tabIphoneCount = document.getElementById('tab-iphone-count');
  const tabIpadCount = document.getElementById('tab-ipad-count');
  const tabIpadProCount = document.getElementById('tab-ipad-pro-count');
  if (tabIphoneCount) tabIphoneCount.textContent = counts.iphone.toLocaleString();
  if (tabIpadCount) tabIpadCount.textContent = counts.ipad_mini.toLocaleString();
  if (tabIpadProCount) tabIpadProCount.textContent = counts.ipad_pro.toLocaleString();

  if (rawData.summary && rawData.summary.updated_at) {
    const updateEl = document.getElementById('updated-at');
    if (updateEl) updateEl.textContent = `更新於 ${rawData.summary.updated_at}`;
  }
}

// ==========================================
// Category Switching & Controls
// ==========================================

function openMobileSidebar() {
  const rail = document.getElementById('sidebar-rail');
  const backdrop = document.getElementById('sidebar-backdrop');
  const toggleBtn = document.getElementById('sidebar-toggle-btn');
  if (!rail) return;

  rail.classList.add('is-open', 'translate-x-0');
  rail.classList.remove('-translate-x-full');
  if (backdrop) {
    backdrop.classList.remove('hidden');
    backdrop.setAttribute('aria-hidden', 'false');
  }
  if (toggleBtn) {
    toggleBtn.setAttribute('aria-expanded', 'true');
  }
  if (window.innerWidth < 1024) {
    document.body.classList.add('overflow-hidden');
  }
}

function closeMobileSidebar() {
  const rail = document.getElementById('sidebar-rail');
  const backdrop = document.getElementById('sidebar-backdrop');
  const toggleBtn = document.getElementById('sidebar-toggle-btn');

  if (rail) {
    rail.classList.remove('is-open', 'translate-x-0');
    rail.classList.add('-translate-x-full');
  }
  if (backdrop) {
    backdrop.classList.add('hidden');
    backdrop.setAttribute('aria-hidden', 'true');
  }
  if (toggleBtn) {
    toggleBtn.setAttribute('aria-expanded', 'false');
  }
  document.body.classList.remove('overflow-hidden');
}

function toggleMobileSidebar() {
  const rail = document.getElementById('sidebar-rail');
  if (!rail) return;
  if (rail.classList.contains('is-open')) {
    closeMobileSidebar();
  } else {
    openMobileSidebar();
  }
}

function resizeCharts() {
  [priceChart, trendChart, gapChart].forEach(chart => {
    if (chart && typeof chart.resize === 'function') {
      chart.resize();
    }
  });
}

function initSidebarNavigation() {
  const toggleBtn = document.getElementById('sidebar-toggle-btn');
  const closeBtn = document.getElementById('sidebar-close-btn');
  const backdrop = document.getElementById('sidebar-backdrop');

  if (toggleBtn) toggleBtn.addEventListener('click', toggleMobileSidebar);
  if (closeBtn) closeBtn.addEventListener('click', closeMobileSidebar);
  if (backdrop) backdrop.addEventListener('click', closeMobileSidebar);

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      closeMobileSidebar();
    }
  });

  let resizeTimer = null;
  window.addEventListener('resize', () => {
    if (window.innerWidth >= 1024) {
      closeMobileSidebar();
    }
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      requestAnimationFrame(resizeCharts);
    }, 120);
  });

  if (typeof ResizeObserver === 'function') {
    const workspace = document.querySelector('.workspace-column');
    if (workspace) {
      let obsTimer = null;
      const observer = new ResizeObserver(() => {
        if (obsTimer) clearTimeout(obsTimer);
        obsTimer = setTimeout(() => {
          requestAnimationFrame(resizeCharts);
        }, 80);
      });
      observer.observe(workspace);
    }
  }
}

function getChartsCategory() {
  return activeCategory === 'history_stats' ? historyStatsCategory : activeCategory;
}

function getHistoryCategoryDisplayName(cat) {
  if (cat === 'iphone') return 'iPhone 系列 (13 ~ 18)';
  if (cat === 'ipad_mini') return 'iPad mini 系列 (mini 4 ~ 8)';
  if (cat === 'ipad_pro') return 'iPad Pro 系列';
  return 'iPhone 系列';
}

function switchCategory(cat) {
  closeMobileSidebar();
  if (activeCategory === cat) return;
  activeCategory = cat;

  if (cat === 'iphone' || cat === 'ipad_mini' || cat === 'ipad_pro') {
    historyStatsCategory = cat;
  } else if (cat === 'mini_compare') {
    historyStatsCategory = 'ipad_mini';
  }

  const tabMiniCompare = document.getElementById('tab-mini-compare');
  const tabHistoryStats = document.getElementById('tab-history-stats');
  const tabFavorites = document.getElementById('tab-favorites');
  const tabIphone = document.getElementById('tab-iphone');
  const tabIpad = document.getElementById('tab-ipad');
  const tabIpadPro = document.getElementById('tab-ipad-pro');
  const stdView = document.getElementById('standard-category-view');
  const miniView = document.getElementById('mini-compare-view');
  const historyView = document.getElementById('history-stats-view');
  const favView = document.getElementById('favorites-view');
  const activeViewLabel = document.getElementById('active-view-label');

  const navMap = {
    mini_compare: { el: tabMiniCompare, label: '特設比價 · iPad mini 歷代成交與價差比較' },
    history_stats: { el: tabHistoryStats, label: `歷史成交統計 · ${getHistoryCategoryDisplayName(historyStatsCategory)}` },
    iphone: { el: tabIphone, label: 'iPhone 系列 (13 ~ 18)' },
    ipad_mini: { el: tabIpad, label: 'iPad mini 系列 (mini 4 ~ 8)' },
    ipad_pro: { el: tabIpadPro, label: 'iPad Pro 系列' },
    favorites: { el: tabFavorites, label: '我的蒐藏' }
  };

  Object.entries(navMap).forEach(([key, entry]) => {
    if (!entry.el) return;
    const isActive = key === cat;
    entry.el.classList.toggle('is-active', isActive);
    if (isActive) {
      entry.el.setAttribute('aria-current', 'page');
    } else {
      entry.el.removeAttribute('aria-current');
    }
  });

  if (activeViewLabel && navMap[cat]) {
    activeViewLabel.textContent = navMap[cat].label;
  }

  if (stdView) stdView.classList.toggle('hidden', !['iphone', 'ipad_mini', 'ipad_pro'].includes(cat));
  if (miniView) miniView.classList.toggle('hidden', cat !== 'mini_compare');
  if (historyView) historyView.classList.toggle('hidden', cat !== 'history_stats');
  if (favView) favView.classList.toggle('hidden', cat !== 'favorites');

  if (cat === 'favorites') {
    renderFavoritesView();
    initIcons(favView);
    return;
  }

  if (cat === 'mini_compare') {
    renderMiniCompareView();
    initIcons(miniView);
    requestAnimationFrame(resizeCharts);
    return;
  }

  if (cat === 'history_stats') {
    renderHistoryStatsView();
    initIcons(historyView);
    requestAnimationFrame(resizeCharts);
    return;
  }

  resetStandardFilterControls();
  selectedSummaryRowKey = null;
  const calcModelEl = document.getElementById('calc-model');
  const calcCapEl = document.getElementById('calc-capacity');
  if (calcModelEl) calcModelEl.innerHTML = '';
  if (calcCapEl) calcCapEl.innerHTML = '';

  renderCategoryControls();
  updateCategoryView();
}

function updateCategoryView() {
  const catData = computeDynamicCategoryData(activeCategory, currentDateRange.startDate, currentDateRange.endDate);
  if (!catData) return;

  updateTabCounts();
  updateKPIs(catData.summary);
  renderSummaryTable(catData.grouped_stats);
  initValuationCalculator();
  applyFilters();
  initIcons();
}

function switchHistoryStatsCategory(cat) {
  if (!['iphone', 'ipad_mini', 'ipad_pro'].includes(cat)) return;
  if (historyStatsCategory === cat && _renderedHistoryControlsCategory === cat) return;
  historyStatsCategory = cat;
  renderHistoryStatsView();
  const historyView = document.getElementById('history-stats-view');
  if (historyView) initIcons(historyView);
  requestAnimationFrame(resizeCharts);
}

function goToStandardCategoryFromHistory() {
  const target = ['iphone', 'ipad_mini', 'ipad_pro'].includes(historyStatsCategory)
    ? historyStatsCategory
    : 'iphone';
  switchCategory(target);
}

function renderHistoryStatsView() {
  if (!rawData || !rawData.items) return;
  const cat = ['iphone', 'ipad_mini', 'ipad_pro'].includes(historyStatsCategory)
    ? historyStatsCategory
    : 'iphone';
  historyStatsCategory = cat;

  document.querySelectorAll('#history-series-tabs .history-cat-btn').forEach(btn => {
    const isSel = btn.getAttribute('data-history-cat') === cat;
    btn.className = isSel
      ? 'history-cat-btn px-3 py-1.5 text-xs rounded-lg font-semibold bg-emerald-500 text-slate-950 transition active:scale-95'
      : 'history-cat-btn px-3 py-1.5 text-xs rounded-lg font-medium text-slate-300 hover:text-white transition active:scale-95';
    btn.setAttribute('aria-selected', isSel ? 'true' : 'false');
  });

  if (activeCategory === 'history_stats') {
    const activeViewLabel = document.getElementById('active-view-label');
    if (activeViewLabel) {
      activeViewLabel.textContent = `歷史成交統計 · ${getHistoryCategoryDisplayName(cat)}`;
    }
  }

  const catData = computeDynamicCategoryData(cat, currentDateRange.startDate, currentDateRange.endDate);
  if (!catData) return;

  const dateBadge = document.getElementById('history-stats-date-badge');
  if (dateBadge) {
    dateBadge.textContent = `區間 ${currentDateRange.startDate} ~ ${currentDateRange.endDate} · 有效成交 ${catData.summary.sold_count.toLocaleString()} 筆 · 掛售中 ${catData.summary.active_count.toLocaleString()} 筆`;
  }

  const subEl = document.getElementById('history-stats-subtitle');
  if (subEl) {
    subEl.textContent = `目前檢視「${getHistoryCategoryDisplayName(cat)}」— 各機型成交行情 K 線蠟燭圖、月度成交中位數歷史折舊軌跡，以及歷代成交基準與世代價差分析。`;
  }

  renderHistoryStatsControls(cat);
  initCharts(catData, cat);
}

function renderCategoryControls() {
  const badgesContainer = document.getElementById('series-badges');
  const modelSelect = document.getElementById('filter-model');
  const capSelect = document.getElementById('filter-capacity');
  if (!badgesContainer || !modelSelect || !capSelect) return;

  if (activeCategory === 'iphone') {
    badgesContainer.innerHTML = `
      <button onclick="setSeriesFilter('ALL')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-sky-600 text-white transition" data-val="ALL">全部</button>
      <button onclick="setSeriesFilter('iPhone 18')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPhone 18">i18</button>
      <button onclick="setSeriesFilter('iPhone 17')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPhone 17">i17</button>
      <button onclick="setSeriesFilter('iPhone 16')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPhone 16">i16</button>
      <button onclick="setSeriesFilter('iPhone 15')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPhone 15">i15</button>
      <button onclick="setSeriesFilter('iPhone 14')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPhone 14">i14</button>
      <button onclick="setSeriesFilter('iPhone 13')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPhone 13">i13</button>
    `;

    modelSelect.innerHTML = `
      <option value="ALL">全部子機型</option>
      <option value="Pro Max">Pro Max</option>
      <option value="Pro">Pro</option>
      <option value="Plus">Plus</option>
      <option value="標準版">標準版</option>
      <option value="mini">mini</option>
    `;

    capSelect.innerHTML = `<option value="ALL">全部容量</option>${CAPACITY_ORDER_CONFIG.iphone.map(c => `<option value="${c}">${c}</option>`).join('')}`;
  } else if (activeCategory === 'ipad_mini') {
    badgesContainer.innerHTML = `
      <button onclick="setSeriesFilter('ALL')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-sky-600 text-white transition" data-val="ALL">全部</button>
      <button onclick="setSeriesFilter('iPad mini 8')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPad mini 8">mini 8</button>
      <button onclick="setSeriesFilter('iPad mini 7')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPad mini 7">mini 7</button>
      <button onclick="setSeriesFilter('iPad mini 6')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPad mini 6">mini 6</button>
      <button onclick="setSeriesFilter('iPad mini 5')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPad mini 5">mini 5</button>
      <button onclick="setSeriesFilter('iPad mini 4')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPad mini 4">mini 4</button>
    `;

    modelSelect.innerHTML = `
      <option value="ALL">全部連線版本</option>
      <option value="WiFi">WiFi 版</option>
      <option value="Cellular">Cellular 行動網路版</option>
    `;

    capSelect.innerHTML = `<option value="ALL">全部容量</option>${CAPACITY_ORDER_CONFIG.ipad_mini.map(c => `<option value="${c}">${c}</option>`).join('')}`;
  } else {
    badgesContainer.innerHTML = `
      <button onclick="setSeriesFilter('ALL')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-sky-600 text-white transition" data-val="ALL">全部</button>
      <button onclick="setSeriesFilter('iPad Pro')" class="badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition" data-val="iPad Pro">iPad Pro</button>
    `;

    const chipsAsc = getIpadProChipGenerations().slice().reverse();
    modelSelect.innerHTML = `<option value="ALL">全部世代 / 版本</option>${chipsAsc.map(chip => `<option value="${chip}">${chip} 世代</option>`).join('')}<option value="WiFi">WiFi 版</option><option value="Cellular">Cellular 行動網路版</option>`;
    capSelect.innerHTML = `<option value="ALL">全部容量</option>${CAPACITY_ORDER_CONFIG.ipad_pro.map(c => `<option value="${c}">${c}</option>`).join('')}`;
  }
  syncPencilToggleUI();
}

function renderHistoryStatsControls(category = getChartsCategory()) {
  const chartFilter = document.getElementById('chart-series-filter');
  const chartSizeFilter = document.getElementById('chart-size-filter');
  const gapFilter = document.getElementById('gap-spec-filter');
  const gapTitle = document.getElementById('gap-chart-title');
  const gapSub = document.getElementById('gap-chart-sub');

  const saved = historyStatsFilterState[category] || { chartSeries: 'ALL', chartSize: 'ALL', gapSpec: 'OVERALL' };
  if (category === 'ipad_pro' && saved.chartSeries === null) {
    const chips = getIpadProChipGenerations();
    saved.chartSeries = chips[0] || 'ALL';
  }
  currentChartSeries = saved.chartSeries || 'ALL';
  currentChartSize = saved.chartSize || 'ALL';

  if (_renderedHistoryControlsCategory === category) {
    return;
  }

  if (category === 'iphone') {
    if (chartSizeFilter) chartSizeFilter.classList.add('hidden');
    if (chartFilter) {
      chartFilter.innerHTML = `
        <option value="ALL">全部系列</option>
        <option value="iPhone 18">iPhone 18</option>
        <option value="iPhone 17">iPhone 17</option>
        <option value="iPhone 16">iPhone 16</option>
        <option value="iPhone 15">iPhone 15</option>
        <option value="iPhone 14">iPhone 14</option>
        <option value="iPhone 13">iPhone 13</option>
      `;
    }
    if (gapFilter) {
      gapFilter.innerHTML = `
        <option value="BASE_128G">標準版 128G (中位數基準)</option>
        <option value="PRO_256G">Pro 256G (中位數基準)</option>
        <option value="PRO_MAX_256G">Pro Max 256G (中位數基準)</option>
        <option value="BASE_256G">標準版 256G (中位數基準)</option>
        <option value="OVERALL">全系列成交中位數</option>
        <option value="AVG">全系列成交均價</option>
        <option value="LATEST">全系列最新單筆成交</option>
      `;
      gapFilter.value = [...gapFilter.options].some(o => o.value === saved.gapSpec) ? saved.gapSpec : 'BASE_128G';
    }
    if (gapTitle) gapTitle.innerHTML = `<i data-lucide="arrow-up-right" class="w-4 h-4 mr-2 text-purple-400"></i>iPhone 歷代成交基準與世代價差`;
    if (gapSub) gapSub.textContent = `比較 i13 ~ i18 各代成交中位數 / 均價與跨代價差`;
  } else if (category === 'ipad_mini') {
    if (chartSizeFilter) chartSizeFilter.classList.add('hidden');
    if (chartFilter) {
      chartFilter.innerHTML = `
        <option value="ALL">全部世代</option>
        <option value="iPad mini 8">iPad mini 8</option>
        <option value="iPad mini 7">iPad mini 7</option>
        <option value="iPad mini 6">iPad mini 6</option>
        <option value="iPad mini 5">iPad mini 5</option>
        <option value="iPad mini 4">iPad mini 4</option>
      `;
    }
    if (gapFilter) {
      gapFilter.innerHTML = `
        <option value="WIFI_BASE">WiFi 入門款 (64G/128G 中位數)</option>
        <option value="WIFI_256G">WiFi 256G (中位數)</option>
        <option value="CELLULAR">Cellular 版 (中位數)</option>
        <option value="OVERALL">全版本成交中位數</option>
        <option value="AVG">全版本成交均價</option>
        <option value="LATEST">最新單筆成交</option>
      `;
      gapFilter.value = [...gapFilter.options].some(o => o.value === saved.gapSpec) ? saved.gapSpec : 'WIFI_BASE';
    }
    if (gapTitle) gapTitle.innerHTML = `<i data-lucide="arrow-up-right" class="w-4 h-4 mr-2 text-purple-400"></i>iPad mini 歷代成交基準與世代價差`;
    if (gapSub) gapSub.textContent = `比較 mini 4 ~ mini 8 各代成交中位數與升級價差`;
  } else {
    const chipsDesc = getIpadProChipGenerations();
    if (chartFilter) {
      chartFilter.innerHTML = `<option value="ALL">全部世代</option>${chipsDesc.map(chip => `<option value="${chip}">${chip} 世代</option>`).join('')}<option value="UNKNOWN">世代未辨識</option>`;
    }

    const sizes = getIpadProSizes();
    if (chartSizeFilter) {
      chartSizeFilter.innerHTML = `<option value="ALL">全部尺寸</option>${sizes.map(size => `<option value="${size}">${size === '12.9' ? '12 吋級（12.9 吋）' : `${size} 吋`}</option>`).join('')}<option value="UNKNOWN">尺寸未辨識</option>`;
      chartSizeFilter.value = [...chartSizeFilter.options].some(o => o.value === currentChartSize) ? currentChartSize : 'ALL';
      chartSizeFilter.classList.remove('hidden');
    }

    if (gapFilter) {
      gapFilter.innerHTML = `
        <option value="OVERALL">各晶片世代成交中位數</option>
        <option value="PRO_11_WIFI">11 吋 WiFi (中位數)</option>
        <option value="PRO_13_WIFI">12.9 / 13 吋 WiFi (中位數)</option>
        <option value="AVG">各世代成交均價</option>
        <option value="LATEST">各世代最新單筆成交</option>
      `;
      gapFilter.value = [...gapFilter.options].some(o => o.value === saved.gapSpec) ? saved.gapSpec : 'OVERALL';
    }
    if (gapTitle) gapTitle.innerHTML = `<i data-lucide="arrow-up-right" class="w-4 h-4 mr-2 text-purple-400"></i>iPad Pro 各晶片世代行情比較`;
    if (gapSub) gapSub.textContent = `對比 M1 ~ M5 世代成交中位數與跨代升級價差`;
  }

  _renderedHistoryControlsCategory = category;
}

function getIpadProChipGenerations() {
  const chips = [...new Set((rawData?.items || [])
    .filter(it => it.device_type === 'ipad_pro')
    .map(it => it.model.match(/\bM\d+\b/)?.[0])
    .filter(Boolean))];
  return chips.sort((a, b) => Number(b.slice(1)) - Number(a.slice(1)));
}

function getIpadProSizes() {
  const sizes = [...new Set((rawData?.items || [])
    .filter(it => it.device_type === 'ipad_pro')
    .map(it => it.model.match(/\b(11|12\.9|13)-inch\b/)?.[1])
    .filter(Boolean))];
  return sizes.sort((a, b) => Number(a) - Number(b));
}

function filterChartStats(stats, selection, sizeSelection = 'ALL', category = getChartsCategory()) {
  let filtered = stats;
  if (category === 'ipad_pro') {
    if (selection !== 'ALL') {
      filtered = filtered.filter(s => (selection === 'UNKNOWN'
        ? s.model.includes('世代未明')
        : s.model.match(/\bM\d+\b/)?.[0] === selection));
    }
    if (sizeSelection !== 'ALL') {
      filtered = filtered.filter(s => (sizeSelection === 'UNKNOWN'
        ? s.model.includes('尺寸未明')
        : s.model.match(/\b(11|12\.9|13)-inch\b/)?.[1] === sizeSelection));
    }
    return filtered;
  }
  return selection === 'ALL' ? filtered : filtered.filter(s => s.series === selection);
}

// ==========================================
// KPIs & Summary Table
// ==========================================

function updateKPIs(summary) {
  document.getElementById('kpi-total').textContent = summary.total_items.toLocaleString();
  const eligibleEl = document.getElementById('kpi-eligible-note');
  if (eligibleEl) {
    eligibleEl.textContent = `有效納入行情 ${summary.items_with_price.toLocaleString()} 篇 · 排除無價/複核 ${summary.excluded_count.toLocaleString()} 篇`;
  }

  document.getElementById('kpi-sold').textContent = summary.sold_count.toLocaleString();
  document.getElementById('kpi-sold-ratio').textContent = `${summary.sold_ratio}%`;
  const soldSubEl = document.getElementById('kpi-sold-subtext');
  if (soldSubEl) {
    soldSubEl.textContent = `占有效納入行情 ${summary.items_with_price.toLocaleString()} 篇之 ${summary.sold_ratio}%`;
  }

  document.getElementById('kpi-active').textContent = summary.active_count.toLocaleString();
  const resCount = (summary.reserved_count || 0) + (summary.pending_count || 0);
  document.getElementById('kpi-reserved').textContent = `${resCount.toLocaleString()} 篇暫售/洽中`;

  const dateRangeEl = document.getElementById('kpi-date-range');
  const subtextEl = document.getElementById('kpi-date-subtext');
  if (dateRangeEl) {
    dateRangeEl.textContent = `${currentDateRange.startDate} ~ ${currentDateRange.endDate}`;
  }
  if (subtextEl) {
    if (summary.total_items > 0) {
      subtextEl.textContent = `實際文章分佈 ${summary.earliest_date} ~ ${summary.latest_date}`;
    } else {
      subtextEl.textContent = `所選時間區間內查無文章資料`;
    }
  }
}

function toggleSummarySort(field) {
  if (summarySortField === field) {
    summarySortOrder = summarySortOrder === 'asc' ? 'desc' : 'asc';
  } else {
    summarySortField = field;
    summarySortOrder = 'desc';
  }
  updateSummarySortIcons();
  renderSummaryTable(currentSummaryStats, false);
}

function updateSummarySortIcons() {
  const fields = ['model', 'capacity', 'total_count', 'sold_ratio', 'sold_median', 'sold_min', 'latest_sold', 'latest_active', 'price_diff'];
  fields.forEach(f => {
    const el = document.getElementById(`sort-icon-${f}`);
    if (!el) return;
    if (summarySortField === f) {
      el.textContent = summarySortOrder === 'asc' ? '▲' : '▼';
      el.className = 'text-sky-400 font-bold';
    } else {
      el.textContent = '↕';
      el.className = 'text-slate-500';
    }
  });
}

function renderSummaryTable(stats, updateCache = true) {
  const tbody = document.getElementById('summary-tbody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (updateCache && stats) {
    currentSummaryStats = [...stats];
  }

  // Build lookup map for bargain detection
  window.modelMedianMap = {};
  currentSummaryStats.forEach(st => {
    if (st.sold_stats && st.sold_stats.median && st.sold_stats.count > 0) {
      window.modelMedianMap[`${st.model}_${st.capacity}`] = {
        median: st.sold_stats.median,
        count: st.sold_stats.count
      };
    }
  });

  if (!currentSummaryStats || currentSummaryStats.length === 0) {
    tbody.innerHTML = `<tr><td colspan="9" class="py-6 text-center text-slate-500">所選時間區間內尚無有效行情資料</td></tr>`;
    return;
  }

  const displayStats = [...currentSummaryStats];
  if (summarySortField !== 'default') {
    displayStats.sort((a, b) => {
      if (summarySortField === 'model') {
        return summarySortOrder === 'asc' ? a.model.localeCompare(b.model) : b.model.localeCompare(a.model);
      }
      if (summarySortField === 'capacity') {
        const iA = ALL_CAPACITY_ORDER.indexOf(a.capacity);
        const iB = ALL_CAPACITY_ORDER.indexOf(b.capacity);
        return summarySortOrder === 'asc' ? iA - iB : iB - iA;
      }
      let vA = 0;
      let vB = 0;
      if (summarySortField === 'total_count') {
        vA = a.total_count || 0; vB = b.total_count || 0;
      } else if (summarySortField === 'sold_ratio') {
        vA = a.sold_ratio || 0; vB = b.sold_ratio || 0;
      } else if (summarySortField === 'sold_median') {
        vA = a.sold_stats?.median || 0; vB = b.sold_stats?.median || 0;
      } else if (summarySortField === 'sold_min') {
        vA = a.sold_stats?.min || 0; vB = b.sold_stats?.min || 0;
      } else if (summarySortField === 'latest_sold') {
        vA = a.latest_sold?.price || 0; vB = b.latest_sold?.price || 0;
      } else if (summarySortField === 'latest_active') {
        vA = a.latest_active?.price || 0; vB = b.latest_active?.price || 0;
      } else if (summarySortField === 'price_diff') {
        vA = a.price_diff ?? -Infinity; vB = b.price_diff ?? -Infinity;
      }
      return summarySortOrder === 'asc' ? vA - vB : vB - vA;
    });
  }

  displayStats.forEach(st => {
    const tr = document.createElement('tr');
    tr.className = 'hover:bg-slate-800/50 transition cursor-pointer';
    tr.setAttribute('data-series', st.series);
    tr.setAttribute('data-model', st.model);
    tr.setAttribute('data-capacity', st.capacity);

    tr.onclick = () => {
      applySummaryRowToFilters(st.series, st.model, st.capacity);
    };

    const soldCount = st.sold_stats?.count || 0;
    const isSparse = soldCount > 0 && soldCount < SPARSE_SAMPLE_THRESHOLD;
    let sampleBadge = '';
    if (soldCount === 0) {
      sampleBadge = `<span class="ml-1.5 px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700 text-[10px] font-normal">尚無成交</span>`;
    } else if (isSparse) {
      sampleBadge = `<span class="ml-1.5 px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[10px] font-normal" title="成交樣本少於 ${SPARSE_SAMPLE_THRESHOLD} 筆，統計波動較大">樣本偏少 n=${soldCount}</span>`;
    }

    // Sold median & IQR
    let medianIqrHtml = '<span class="text-slate-500">-</span>';
    if (soldCount > 0) {
      const s = st.sold_stats;
      const iqrStr = soldCount >= 3
        ? `IQR $${s.p25.toLocaleString()}~$${s.p75.toLocaleString()}`
        : `均價 $${s.avg.toLocaleString()}`;
      medianIqrHtml = `
        <span class="font-bold ${isSparse ? 'text-amber-300' : 'text-emerald-400'}">NT$ ${s.median.toLocaleString()}</span>
        <span class="text-[10px] text-slate-400 block">${iqrStr}</span>
      `;
    }

    // Min ~ Max range
    let minMaxHtml = '<span class="text-slate-500">-</span>';
    if (soldCount > 0) {
      const s = st.sold_stats;
      minMaxHtml = s.min === s.max
        ? `<span class="text-slate-300">NT$ ${s.min.toLocaleString()}</span>`
        : `<span class="text-slate-300">$${s.min.toLocaleString()} ~ $${s.max.toLocaleString()}</span>`;
    }

    // Latest Sold (with clickable PTT verification link)
    let latestSoldHtml = '<span class="text-slate-500">-</span>';
    if (st.latest_sold && st.latest_sold.price) {
      latestSoldHtml = `
        <a href="${escapeHtml(st.latest_sold.url || '#')}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" title="${escapeHtml(st.latest_sold.title || '點擊開啟 PTT 原文')}" class="group inline-flex flex-col hover:underline">
          <span class="font-bold text-emerald-400 group-hover:text-emerald-300">NT$ ${st.latest_sold.price.toLocaleString()} ↗</span>
          <span class="text-[10px] text-slate-400 font-mono">${escapeHtml(st.latest_sold.date || '')}</span>
        </a>
      `;
    }

    // Latest Active (with clickable PTT verification link + active median subline)
    let latestActiveHtml = '<span class="text-slate-500">-</span>';
    if (st.latest_active && st.latest_active.price) {
      const activeMedSub = st.active_stats && st.active_stats.count > 1
        ? ` (中位 $${st.active_stats.median.toLocaleString()})`
        : '';
      latestActiveHtml = `
        <a href="${escapeHtml(st.latest_active.url || '#')}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" title="${escapeHtml(st.latest_active.title || '點擊開啟 PTT 原文')}" class="group inline-flex flex-col hover:underline">
          <span class="font-bold text-sky-400 group-hover:text-sky-300">NT$ ${st.latest_active.price.toLocaleString()} ↗</span>
          <span class="text-[10px] text-slate-400 font-mono">${escapeHtml(st.latest_active.date || '')}${activeMedSub}</span>
        </a>
      `;
    }

    // Price Diff (active median vs sold median)
    let diffHtml = '<span class="text-slate-500">-</span>';
    if (st.price_diff !== null && st.price_diff !== undefined) {
      const basisTag = st.diff_basis === 'median' ? '中位數' : '單筆';
      if (st.price_diff > 0) {
        diffHtml = `<span class="text-amber-400 font-medium">+${st.price_diff.toLocaleString()} (開高)</span><span class="text-[10px] text-slate-500 block">${basisTag}對比</span>`;
      } else if (st.price_diff < 0) {
        diffHtml = `<span class="text-emerald-400 font-medium">${st.price_diff.toLocaleString()}</span><span class="text-[10px] text-slate-500 block">${basisTag}對比</span>`;
      } else {
        diffHtml = `<span class="text-slate-400">持平</span><span class="text-[10px] text-slate-500 block">${basisTag}對比</span>`;
      }
    }

    tr.innerHTML = `
      <td class="py-3 px-4 font-semibold text-slate-200">
        <div class="flex flex-wrap items-center">${escapeHtml(st.model)}${sampleBadge}</div>
      </td>
      <td class="py-3 px-4"><span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">${escapeHtml(st.capacity)}</span></td>
      <td class="py-3 px-4 text-center text-slate-300 font-mono tabular-nums">${st.total_count}</td>
      <td class="py-3 px-4 text-center tabular-nums">
        <span class="text-emerald-400 font-medium">${st.sold_count}</span>
        <span class="text-slate-500 text-[10px] block">(${st.sold_ratio}%)</span>
      </td>
      <td class="py-3 px-4 font-mono tabular-nums">${medianIqrHtml}</td>
      <td class="py-3 px-4 font-mono tabular-nums">${minMaxHtml}</td>
      <td class="py-3 px-4 font-mono tabular-nums">${latestSoldHtml}</td>
      <td class="py-3 px-4 font-mono tabular-nums">${latestActiveHtml}</td>
      <td class="py-3 px-4 font-mono tabular-nums">${diffHtml}</td>
    `;
    tbody.appendChild(tr);
  });
}

function applySummaryRowToFilters(series, model, capacity) {
  setSeriesFilter(series, false);
  const submodel = extractSubmodelForFilter(model, activeCategory);
  const modelSelect = document.getElementById('filter-model');
  if (modelSelect) modelSelect.value = submodel;
  const capSelect = document.getElementById('filter-capacity');
  if (capSelect) capSelect.value = capacity;

  selectedSummaryRowKey = `${model}____${capacity}`;
  applyFilters(true);

  const sec = document.getElementById('articles-section');
  if (sec) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ==========================================
// Valuation Calculator
// ==========================================

function initValuationCalculator() {
  const modelSelect = document.getElementById('calc-model');
  if (!modelSelect || !rawData || !rawData.items) return;

  const currentCatData = computeDynamicCategoryData(activeCategory, currentDateRange.startDate, currentDateRange.endDate);
  if (!currentCatData || !currentCatData.grouped_stats) return;

  const models = [...new Set(currentCatData.grouped_stats.map(s => s.model))];
  if (models.length === 0) {
    modelSelect.innerHTML = '<option value="">無資料</option>';
    const capSelect = document.getElementById('calc-capacity');
    if (capSelect) capSelect.innerHTML = '';
    calculateValuation();
    return;
  }

  const prevModel = modelSelect.value;
  modelSelect.innerHTML = models.map(m => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('');
  if (prevModel && models.includes(prevModel)) {
    modelSelect.value = prevModel;
  } else {
    // Prefer a model with enough sold samples (>= 5), or at least >= 1 sold sample
    const wellSampled = currentCatData.grouped_stats.find(s => (s.sold_stats?.count || 0) >= SPARSE_SAMPLE_THRESHOLD);
    const anySold = currentCatData.grouped_stats.find(s => (s.sold_stats?.count || 0) > 0);
    const defaultModel = wellSampled?.model || anySold?.model || models[0];
    modelSelect.value = defaultModel;
  }
  onCalcModelChange(!prevModel || !models.includes(prevModel));
}

function onCalcModelChange(preferBestCap = false) {
  const modelSelect = document.getElementById('calc-model');
  const capSelect = document.getElementById('calc-capacity');
  if (!modelSelect || !capSelect) return;

  const currentCatData = computeDynamicCategoryData(activeCategory, currentDateRange.startDate, currentDateRange.endDate);
  if (!currentCatData) return;

  const selectedModel = modelSelect.value;
  const modelStats = currentCatData.grouped_stats.filter(s => s.model === selectedModel);
  const capacities = modelStats.map(s => s.capacity);

  capacities.sort((a, b) => {
    const iA = ALL_CAPACITY_ORDER.indexOf(a);
    const iB = ALL_CAPACITY_ORDER.indexOf(b);
    return (iA >= 0 ? iA : 99) - (iB >= 0 ? iB : 99);
  });

  const prevCap = capSelect.value;
  capSelect.innerHTML = capacities.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join('');
  if (!preferBestCap && prevCap && capacities.includes(prevCap)) {
    capSelect.value = prevCap;
  } else if (modelStats.length > 0) {
    const bestStat = [...modelStats].sort((a, b) => (b.sold_stats?.count || 0) - (a.sold_stats?.count || 0))[0];
    if (bestStat) capSelect.value = bestStat.capacity;
  }
  calculateValuation();
}

function onCalcBatteryInput(val) {
  const label = document.getElementById('calc-battery-val');
  const hint = document.getElementById('calc-battery-hint');
  if (label) label.textContent = `${val}%`;
  if (hint) {
    const v = parseInt(val, 10);
    if (v >= 95) hint.textContent = '⚡ 95%+ 原廠充沛溢價 (+NT$ 800)';
    else if (v >= 90) hint.textContent = '✨ 90%~94% 電池優良 (+NT$ 400)';
    else if (v >= 85) hint.textContent = '85%~89% 正常使用基準';
    else if (v >= 80) hint.textContent = '80%~84% 輕微老化折讓 (-NT$ 500)';
    else hint.textContent = '⚠️ < 80% 需更換電池折讓 (-NT$ 2,800)';
  }
  calculateValuation();
}

function calculateValuation() {
  const modelEl = document.getElementById('calc-model');
  const capEl = document.getElementById('calc-capacity');
  const battEl = document.getElementById('calc-battery');
  const warrEl = document.getElementById('calc-warranty');
  if (!modelEl || !capEl || !battEl || !warrEl) return;

  const model = modelEl.value;
  const capacity = capEl.value;
  const battery = parseInt(battEl.value, 10) || 85;
  const warranty = warrEl.value;

  const currentCatData = computeDynamicCategoryData(activeCategory, currentDateRange.startDate, currentDateRange.endDate);
  if (!currentCatData || !currentCatData.grouped_stats) return;

  const stat = currentCatData.grouped_stats.find(s => s.model === model && s.capacity === capacity);
  const sampleBadgeEl = document.getElementById('calc-sample-badge');
  const lowBannerEl = document.getElementById('calc-low-sample-banner');
  const lowTextEl = document.getElementById('calc-low-sample-text');
  const quickBadgeEl = document.getElementById('calc-quick-badge');
  const fairBadgeEl = document.getElementById('calc-fair-badge');
  const quickEl = document.getElementById('calc-price-quick');
  const fairEl = document.getElementById('calc-price-fair');
  const rangeEl = document.getElementById('calc-price-range');
  const premiumEl = document.getElementById('calc-price-premium');
  const noteEl = document.getElementById('calc-adjustment-note');
  const iqrNoteEl = document.getElementById('calc-iqr-note');
  const quickNoteEl = document.getElementById('calc-quick-note');
  const samplesEl = document.getElementById('calc-recent-samples');

  const soldCount = stat?.sold_stats?.count || 0;
  const activeCount = stat?.active_stats?.count || 0;

  if (!stat || soldCount === 0 || (!stat.sold_stats.median && !stat.sold_stats.mode)) {
    if (sampleBadgeEl) {
      sampleBadgeEl.className = 'text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 border border-slate-700 font-mono';
      sampleBadgeEl.textContent = activeCount > 0 ? `無成交樣本 · 僅掛售 ${activeCount} 筆` : '尚無成交樣本';
    }
    if (lowBannerEl) lowBannerEl.classList.remove('hidden');
    if (lowTextEl) {
      lowTextEl.textContent = activeCount > 0
        ? `所選期間內此規格尚無「已售出」紀錄（目前有 ${activeCount} 筆掛售，掛售中位數 NT$ ${stat.active_stats.median.toLocaleString()}），無法以成交價推算。`
        : '所選期間內尚無此規格的有效成交樣本，請放寬上方時間範圍或切換規格。';
    }
    if (quickEl) quickEl.textContent = '無成交樣本';
    if (fairEl) fairEl.textContent = '無已成交樣本';
    if (rangeEl) rangeEl.textContent = '--';
    if (premiumEl) premiumEl.textContent = '無成交樣本';
    if (noteEl) noteEl.textContent = '所選時間區間內尚無有效成交數據以供推算';
    if (iqrNoteEl) iqrNoteEl.textContent = '';
    if (quickNoteEl) quickNoteEl.textContent = '所選時間區間內無有效成交紀錄';
    if (samplesEl) samplesEl.innerHTML = '<span class="text-slate-500">尚無近期有效成交案例</span>';
    return;
  }

  // Sparse sample handling & transparent badge
  const isSparse = soldCount < SPARSE_SAMPLE_THRESHOLD;
  if (sampleBadgeEl) {
    if (isSparse) {
      sampleBadgeEl.className = 'text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40 font-mono font-semibold';
      sampleBadgeEl.textContent = `⚠️ 樣本偏少 (${soldCount} 筆成交)`;
    } else {
      sampleBadgeEl.className = 'text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-mono font-semibold';
      sampleBadgeEl.textContent = `有效成交 ${soldCount} 筆 (${stat.min_date.slice(5)}~${stat.max_date.slice(5)})`;
    }
  }

  if (lowBannerEl) {
    if (isSparse) {
      lowBannerEl.classList.remove('hidden');
      if (lowTextEl) {
        lowTextEl.textContent = `注意：${model} ${capacity} 在所選區間內僅有 ${soldCount} 筆有效成交紀錄（樣本偏少），電池與保固調整僅為經驗推算，建議直接點選下方 PTT 原文核對實際機況與配件！`;
      }
    } else {
      lowBannerEl.classList.add('hidden');
    }
  }

  // Use Median as the market benchmark (immune to coincidental mode ties/outliers)
  const s = stat.sold_stats;
  const baseAnchor = s.median || s.avg;
  const anchorLabel = '成交中位數';
  if (fairBadgeEl) fairBadgeEl.textContent = isSparse ? `中位數 (n=${soldCount})` : `成交中位數 (n=${soldCount})`;

  // Use P25 (bottom 25% quartile) for quick-sale benchmark when >= 4 samples, else min/lowest10 capped <= median
  const hasQuartile = soldCount >= 4 && s.p25 > 0;
  const baseQuick = hasQuartile ? s.p25 : Math.min(s.lowest10_avg || s.min, baseAnchor);
  if (quickBadgeEl) {
    quickBadgeEl.textContent = hasQuartile ? '25% 分位低標' : (soldCount <= 2 ? `低標 (僅${soldCount}筆)` : '低標成交價');
  }

  // Battery & warranty heuristic adjustments
  let adjBatt = 0;
  if (battery >= 95) adjBatt = 800;
  else if (battery >= 90) adjBatt = 400;
  else if (battery >= 85) adjBatt = 0;
  else if (battery >= 80) adjBatt = -500;
  else adjBatt = -2800;

  let adjWarr = 0;
  const wHint = document.getElementById('calc-warranty-hint');
  if (warranty === 'WARRANTY') {
    adjWarr = 1500;
    if (wHint) wHint.textContent = '原廠保內溢價約 +$1,500';
  } else if (warranty === 'APPLECARE') {
    adjWarr = 2500;
    if (wHint) wHint.textContent = 'AppleCare+ 意外保險溢價約 +$2,500';
  } else if (warranty === 'NEW_UNOPENED') {
    adjWarr = 3500;
    if (wHint) wHint.textContent = '全新未拆封溢價約 +$3,500';
  } else {
    adjWarr = 0;
    if (wHint) wHint.textContent = '過保標準基準價';
  }

  const minFloor = getMinPriceThreshold(activeCategory);
  const fairPrice = Math.max(minFloor, Math.round((baseAnchor + adjBatt + adjWarr) / 100) * 100);
  let quickPrice = Math.max(Math.min(minFloor, 1500), Math.round((baseQuick + adjBatt + adjWarr) / 100) * 100);
  if (quickPrice > fairPrice) quickPrice = fairPrice;

  const premiumPrice = Math.round((fairPrice * 1.08) / 100) * 100;
  const rangeLow = Math.round((fairPrice * 0.97) / 100) * 100;
  const rangeHigh = Math.round((fairPrice * 1.03) / 100) * 100;

  if (quickEl) quickEl.textContent = `NT$ ${quickPrice.toLocaleString()}`;
  if (fairEl) fairEl.textContent = `NT$ ${fairPrice.toLocaleString()}`;
  if (rangeEl) rangeEl.textContent = `NT$ ${rangeLow.toLocaleString()} ~ ${rangeHigh.toLocaleString()}`;
  if (premiumEl) premiumEl.textContent = `NT$ ${premiumPrice.toLocaleString()}`;

  const battSign = adjBatt >= 0 ? `+NT$${adjBatt}` : `-NT$${Math.abs(adjBatt)}`;
  const warrSign = adjWarr > 0 ? `+NT$${adjWarr}` : '';
  const noteParts = [`${anchorLabel}基準 NT$ ${baseAnchor.toLocaleString()}`];
  if (adjBatt !== 0) noteParts.push(`電池 (${battery}%): ${battSign}`);
  if (adjWarr > 0) noteParts.push(`保固: ${warrSign}`);
  if (noteEl) noteEl.textContent = noteParts.join(' ｜ ');

  if (iqrNoteEl) {
    if (s.count >= 3) {
      iqrNoteEl.textContent = `實際成交：中位數 $${s.median.toLocaleString()} · IQR $${s.p25.toLocaleString()}~$${s.p75.toLocaleString()} · 極值 $${s.min.toLocaleString()}~$${s.max.toLocaleString()}`;
    } else if (s.count === 2) {
      iqrNoteEl.textContent = `僅 2 筆成交：$${s.min.toLocaleString()} 與 $${s.max.toLocaleString()}（均價 $${s.avg.toLocaleString()}）`;
    } else {
      iqrNoteEl.textContent = `僅 1 筆實價成交紀錄：NT$ ${s.median.toLocaleString()}`;
    }
  }
  if (quickNoteEl) {
    quickNoteEl.textContent = hasQuartile
      ? `取成交 25% 分位低標 (NT$ ${baseQuick.toLocaleString()}) 計算`
      : `取選取區間低標成交基準 (NT$ ${baseQuick.toLocaleString()}) 計算`;
  }

  // Recent eligible sold samples for verification
  if (samplesEl && rawData && rawData.items) {
    let recentSold = rawData.items
      .filter(it =>
        it.device_type === activeCategory &&
        it.status === '已售出' &&
        it.model === model &&
        it.capacity === capacity &&
        isMarketEligibleItem(it, activeCategory) &&
        isDateInRange(it.date)
      )
      .sort((a, b) => (b.date || '').localeCompare(a.date || '') || (b.id || '').localeCompare(a.id || ''))
      .slice(0, 4);

    let fallbackLabel = '';
    if (recentSold.length === 0) {
      recentSold = rawData.items
        .filter(it =>
          it.device_type === activeCategory &&
          it.status === '已售出' &&
          it.model === model &&
          it.capacity === capacity &&
          isMarketEligibleItem(it, activeCategory)
        )
        .sort((a, b) => (b.date || '').localeCompare(a.date || '') || (b.id || '').localeCompare(a.id || ''))
        .slice(0, 4);
      if (recentSold.length > 0) fallbackLabel = '（區間外最近紀錄）';
    }

    if (recentSold.length > 0) {
      let samplesHtml = `<span class="text-slate-400 font-medium">📋 近期有效成交案例${fallbackLabel}：</span><div class="flex flex-wrap items-center gap-2">`;
      recentSold.forEach(sItem => {
        const battTag = sItem.battery ? ` · ${sItem.battery}%` : '';
        const shortTitle = (sItem.title || '').replace(/^\[.*?\]\s*/, '').slice(0, 18);
        const pencilChip = buildApplePencilBadgeHtml(sItem, { compact: true });
        const repostChip = buildRepostCountBadgeHtml(sItem, { compact: true, linkPrev: false });
        const repostDeltaChip = buildRepostPriceChangeBadgeHtml(getItemRepostInfo(sItem), { compact: true });
        samplesHtml += `
          <a href="${escapeHtml(getItemUrl(sItem))}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(sItem.title || '')} (原文價格: ${escapeHtml(sItem.raw_price || '')})" class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-sky-300 border border-slate-700/70 transition flex items-center gap-1.5">
            <span class="text-emerald-400 font-mono font-bold">NT$ ${sItem.price.toLocaleString()}</span>
            ${repostDeltaChip}
            ${repostChip}
            ${pencilChip}
            <span class="text-slate-400 text-[10px]">${escapeHtml(sItem.date)}${escapeHtml(battTag)}</span>
            <span class="text-slate-500 text-[10px] hidden sm:inline">· ${escapeHtml(shortTitle)} ↗</span>
          </a>
        `;
      });
      samplesHtml += `</div>`;
      samplesEl.innerHTML = samplesHtml;
    } else {
      samplesEl.innerHTML = '<span class="text-slate-500">尚無近期有效個案</span>';
    }
  }
}

function applyCalculatorToFilters() {
  const modelEl = document.getElementById('calc-model');
  const capEl = document.getElementById('calc-capacity');
  if (!modelEl || !capEl || !modelEl.value) return;

  const modelVal = modelEl.value;
  const capVal = capEl.value;
  const currentCatData = computeDynamicCategoryData(activeCategory, currentDateRange.startDate, currentDateRange.endDate);
  const stat = currentCatData?.grouped_stats?.find(s => s.model === modelVal && s.capacity === capVal)
    || currentCatData?.grouped_stats?.find(s => s.model === modelVal);
  if (stat && stat.series) {
    setSeriesFilter(stat.series, false);
  }

  const submodel = extractSubmodelForFilter(modelVal, activeCategory);
  const modelSelect = document.getElementById('filter-model');
  const capSelect = document.getElementById('filter-capacity');
  if (modelSelect) modelSelect.value = submodel;
  if (capSelect) capSelect.value = capVal;

  applyFilters();

  const sec = document.getElementById('articles-section');
  if (sec) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ==========================================
// Charts (Candlestick, Monthly Trend, Generation Gap)
// ==========================================

function initCharts(catData, category = getChartsCategory()) {
  const filterEl = document.getElementById('chart-series-filter');
  const sizeFilterEl = document.getElementById('chart-size-filter');
  if (filterEl) {
    if (![...filterEl.options].some(option => option.value === currentChartSeries)) {
      currentChartSeries = 'ALL';
      if (historyStatsFilterState[category]) {
        historyStatsFilterState[category].chartSeries = 'ALL';
      }
    }
    filterEl.value = currentChartSeries;
  }
  if (sizeFilterEl && category === 'ipad_pro') {
    if (![...sizeFilterEl.options].some(option => option.value === currentChartSize)) {
      currentChartSize = 'ALL';
      if (historyStatsFilterState[category]) {
        historyStatsFilterState[category].chartSize = 'ALL';
      }
    }
    sizeFilterEl.value = currentChartSize;
  }

  const filtered = filterChartStats(
    catData.grouped_stats,
    filterEl ? currentChartSeries : 'ALL',
    sizeFilterEl && category === 'ipad_pro' ? currentChartSize : 'ALL',
    category
  );
  renderPriceRangeChart(filtered, category);
  renderTrendChart(catData.monthly_trends);
  renderGenerationGapChart(category);

  if (filterEl) {
    filterEl.onchange = e => {
      currentChartSeries = e.target.value;
      if (historyStatsFilterState[category]) {
        historyStatsFilterState[category].chartSeries = currentChartSeries;
      }
      renderPriceRangeChart(
        filterChartStats(catData.grouped_stats, currentChartSeries, currentChartSize, category),
        category
      );
    };
  }
  if (sizeFilterEl) {
    sizeFilterEl.onchange = e => {
      currentChartSize = e.target.value;
      if (historyStatsFilterState[category]) {
        historyStatsFilterState[category].chartSize = currentChartSize;
      }
      renderPriceRangeChart(
        filterChartStats(catData.grouped_stats, currentChartSeries, currentChartSize, category),
        category
      );
    };
  }
}

function onTrendMetricChange() {
  const sel = document.getElementById('trend-metric-filter');
  currentTrendMetric = sel ? sel.value : 'median';
  const cat = getChartsCategory();
  const catData = computeDynamicCategoryData(cat, currentDateRange.startDate, currentDateRange.endDate);
  if (catData) renderTrendChart(catData.monthly_trends);
}

function navigateFromChartToModelFilter(cat, series, model, capacity) {
  const targetCat = ['iphone', 'ipad_mini', 'ipad_pro'].includes(cat) ? cat : 'iphone';
  if (activeCategory !== targetCat) {
    switchCategory(targetCat);
  }
  applySummaryRowToFilters(series, model, capacity);
}

function navigateFromGapChartToFilter(cat, pt) {
  const targetCat = ['iphone', 'ipad_mini', 'ipad_pro'].includes(cat) ? cat : 'iphone';
  if (activeCategory !== targetCat) {
    switchCategory(targetCat);
  }
  if (pt.chip) {
    setSeriesFilter('iPad Pro', false);
    const modelSelect = document.getElementById('filter-model');
    if (modelSelect) modelSelect.value = pt.chip;
    applyFilters();
  } else {
    setSeriesFilter(pt.series);
  }
  const sec = document.getElementById('summary-tbody');
  if (sec) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderPriceRangeChart(stats, category = getChartsCategory()) {
  const canvas = document.getElementById('priceRangeChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (priceChart) {
    priceChart.destroy();
    priceChart = null;
  }

  const SERIES_ORDER = [
    'iPhone 13', 'iPhone 14', 'iPhone 15', 'iPhone 16', 'iPhone 17', 'iPhone 18',
    'iPad mini 4', 'iPad mini 5', 'iPad mini 6', 'iPad mini 7', 'iPad mini 8', 'iPad Pro'
  ];

  function getSubmodelTier(modelName) {
    if (modelName.includes('mini') && !modelName.includes('iPad')) return 0;
    if (modelName.includes('Pro Max')) return 4;
    if (modelName.includes('Pro') && !modelName.includes('iPad')) return 3;
    if (modelName.includes('Plus')) return 2;
    if (modelName.includes('WiFi')) return 0;
    if (modelName.includes('Cellular')) return 1;
    return 1;
  }

  function compareModelsOldToNewLowToHigh(a, b) {
    if (category === 'ipad_pro') {
      const aChip = Number(a.model.match(/\bM(\d+)\b/)?.[1] || 0);
      const bChip = Number(b.model.match(/\bM(\d+)\b/)?.[1] || 0);
      if (aChip !== bChip) return aChip - bChip;
      const aSize = Number(a.model.match(/\b(11|12\.9|13)-inch\b/)?.[1] || 99);
      const bSize = Number(b.model.match(/\b(11|12\.9|13)-inch\b/)?.[1] || 99);
      if (aSize !== bSize) return aSize - bSize;
      const aNetwork = a.model.includes('Cellular') ? 1 : 0;
      const bNetwork = b.model.includes('Cellular') ? 1 : 0;
      if (aNetwork !== bNetwork) return aNetwork - bNetwork;
      const aCapacity = ALL_CAPACITY_ORDER.indexOf(a.capacity);
      const bCapacity = ALL_CAPACITY_ORDER.indexOf(b.capacity);
      return (aCapacity < 0 ? 99 : aCapacity) - (bCapacity < 0 ? 99 : bCapacity);
    }

    const sIdxA = SERIES_ORDER.indexOf(a.series);
    const sIdxB = SERIES_ORDER.indexOf(b.series);
    const sDiff = (sIdxA >= 0 ? sIdxA : 99) - (sIdxB >= 0 ? sIdxB : 99);
    if (sDiff !== 0) return sDiff;

    const tierA = getSubmodelTier(a.model);
    const tierB = getSubmodelTier(b.model);
    if (tierA !== tierB) return tierA - tierB;

    const cIdxA = ALL_CAPACITY_ORDER.indexOf(a.capacity);
    const cIdxB = ALL_CAPACITY_ORDER.indexOf(b.capacity);
    return (cIdxA >= 0 ? cIdxA : 99) - (cIdxB >= 0 ? cIdxB : 99);
  }

  const validStats = stats.filter(s => s.sold_stats && s.sold_stats.count > 0);
  const filterDropdown = document.getElementById('chart-series-filter');
  const selectedSeries = filterDropdown ? filterDropdown.value : 'ALL';

  let topStats = [];
  if (selectedSeries !== 'ALL' || category !== 'iphone') {
    topStats = [...validStats].sort(compareModelsOldToNewLowToHigh);
    if (topStats.length > 20) {
      topStats = topStats.sort((a, b) => b.total_count - a.total_count).slice(0, 20).sort(compareModelsOldToNewLowToHigh);
    }
  } else {
    const bySeries = {};
    validStats.forEach(s => {
      bySeries[s.series] = bySeries[s.series] || [];
      bySeries[s.series].push(s);
    });
    const selected = [];
    SERIES_ORDER_CONFIG.iphone.slice().reverse().forEach(ser => {
      const serModels = bySeries[ser] || [];
      selected.push(...[...serModels].sort((a, b) => b.total_count - a.total_count).slice(0, 3));
    });
    topStats = selected.sort(compareModelsOldToNewLowToHigh);
  }

  if (topStats.length === 0) {
    setChartEmptyState('price-chart-empty', true);
    return;
  }
  setChartEmptyState('price-chart-empty', false);

  const labels = topStats.map(s => {
    const sparseSuffix = s.sold_stats.count < SPARSE_SAMPLE_THRESHOLD ? ` (n=${s.sold_stats.count})` : '';
    if (category === 'ipad_pro') {
      const chip = s.model.match(/\bM\d+\b/)?.[0] || '?世代';
      const size = s.model.match(/\b(11|12\.9|13)-inch\b/)?.[1];
      const network = s.model.includes('Cellular') ? 'Cell' : 'WiFi';
      const generationLabel = selectedSeries === 'ALL' ? `${chip} ` : '';
      return `${generationLabel}${size ? `${size}” ` : ''}${network} ${s.capacity}${sparseSuffix}`;
    }
    return `${s.model.replace('iPhone ', 'i').replace('iPad mini ', 'mini ')} ${s.capacity}${sparseSuffix}`;
  });

  const candleBodies = topStats.map(s => {
    let low = s.sold_stats.p25 || s.sold_stats.min || 0;
    let high = s.sold_stats.p75 || s.sold_stats.max || 0;
    if (low === high) {
      low = Math.max(0, low - 80);
      high = high + 80;
    }
    return [low, high];
  });

  const bgColors = topStats.map(s =>
    s.sold_stats.count < SPARSE_SAMPLE_THRESHOLD ? 'rgba(245, 158, 11, 0.25)' : 'rgba(16, 185, 129, 0.45)'
  );
  const borderColors = topStats.map(s =>
    s.sold_stats.count < SPARSE_SAMPLE_THRESHOLD ? '#f59e0b' : '#10b981'
  );

  let globalMin = Infinity;
  let globalMax = -Infinity;
  topStats.forEach(s => {
    if (s.sold_stats.min > 0) globalMin = Math.min(globalMin, s.sold_stats.min);
    if (s.sold_stats.max > 0) globalMax = Math.max(globalMax, s.sold_stats.max);
    if (s.active_stats && s.active_stats.median > 0) {
      globalMin = Math.min(globalMin, s.active_stats.median);
      globalMax = Math.max(globalMax, s.active_stats.median);
    }
  });
  if (globalMin === Infinity) globalMin = 3000;
  if (globalMax === -Infinity) globalMax = 50000;

  const yAxisMin = Math.max(0, Math.floor((globalMin * 0.88) / 1000) * 1000);
  const yAxisMax = Math.ceil((globalMax * 1.08) / 1000) * 1000;

  const candlestickPlugin = {
    id: 'candlestickCustomWicks',
    afterDatasetsDraw(chart) {
      const { ctx: c, scales: { y } } = chart;
      const meta = chart.getDatasetMeta(0);
      if (!meta || !meta.data) return;

      meta.data.forEach((bar, index) => {
        const stat = topStats[index];
        if (!stat || !stat.sold_stats || stat.sold_stats.count === 0) return;

        const s = stat.sold_stats;
        const isSparse = s.count < SPARSE_SAMPLE_THRESHOLD;
        const wickColor = isSparse ? '#fbbf24' : '#34d399';
        const xCenter = bar.x;
        const barWidth = Math.min(Math.max(bar.width, 16), 38);

        const yMax = y.getPixelForValue(s.max);
        const yMin = y.getPixelForValue(s.min);
        const yP75 = y.getPixelForValue(s.p75 || s.max);
        const yP25 = y.getPixelForValue(s.p25 || s.min);
        const yMed = y.getPixelForValue(s.median);

        c.save();
        if (isSparse) c.setLineDash([3, 3]);
        c.beginPath();
        c.strokeStyle = wickColor;
        c.lineWidth = 2;
        c.moveTo(xCenter, yMax);
        c.lineTo(xCenter, Math.min(yP75, yP25));
        c.stroke();

        c.beginPath();
        c.moveTo(xCenter - 5, yMax);
        c.lineTo(xCenter + 5, yMax);
        c.stroke();

        c.beginPath();
        c.moveTo(xCenter, yMin);
        c.lineTo(xCenter, Math.max(yP75, yP25));
        c.stroke();

        c.beginPath();
        c.moveTo(xCenter - 5, yMin);
        c.lineTo(xCenter + 5, yMin);
        c.stroke();

        c.setLineDash([]);
        c.beginPath();
        c.strokeStyle = '#ffffff';
        c.lineWidth = 2.5;
        c.moveTo(xCenter - (barWidth / 2) + 1, yMed);
        c.lineTo(xCenter + (barWidth / 2) - 1, yMed);
        c.stroke();

        if (stat.active_stats && stat.active_stats.median > 0) {
          const yActive = y.getPixelForValue(stat.active_stats.median);
          c.fillStyle = '#38bdf8';
          c.strokeStyle = '#0f172a';
          c.lineWidth = 1.5;
          c.beginPath();
          c.arc(xCenter, yActive, 5, 0, Math.PI * 2);
          c.fill();
          c.stroke();
        }
        c.restore();
      });
    }
  };

  priceChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: '核心成交區間 (25%~75%)',
        data: candleBodies,
        backgroundColor: bgColors,
        borderColor: borderColors,
        borderWidth: 1.5,
        borderRadius: 3,
        barPercentage: 0.55,
        categoryPercentage: 0.8
      }]
    },
    plugins: [candlestickPlugin],
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          enabled: true,
          backgroundColor: 'rgba(15, 23, 42, 0.95)',
          titleColor: '#f8fafc',
          titleFont: { size: 13, weight: 'bold' },
          bodyColor: '#cbd5e1',
          bodyFont: { size: 12 },
          borderColor: 'rgba(56, 189, 248, 0.4)',
          borderWidth: 1,
          padding: 12,
          callbacks: {
            title: items => {
              const stat = topStats[items[0].dataIndex];
              const warn = stat.sold_stats.count < SPARSE_SAMPLE_THRESHOLD ? ' ⚠️ 樣本偏少' : '';
              return `${stat.model} ${stat.capacity}${warn}`;
            },
            label: item => {
              const stat = topStats[item.dataIndex];
              const s = stat.sold_stats;
              const a = stat.active_stats;
              const diffStr = stat.price_diff !== null && stat.price_diff !== undefined
                ? (stat.price_diff > 0 ? `+${stat.price_diff.toLocaleString()} (開高)` : `${stat.price_diff.toLocaleString()}`)
                : '-';

              return [
                `已成交: ${stat.sold_count} 筆 (${stat.sold_ratio}% 成交率) / 掛售中: ${a.count || 0} 筆`,
                `────────────────────────────────`,
                `🔺 最高成交價 (Max): NT$ ${s.max ? s.max.toLocaleString() : '-'}`,
                `🟩 75% 成交分位 (P75): NT$ ${s.p75 ? s.p75.toLocaleString() : '-'}`,
                `⭐️ 成交中位數 (Median): NT$ ${s.median ? s.median.toLocaleString() : '-'}`,
                `📊 成交平均價 (Avg): NT$ ${s.avg ? s.avg.toLocaleString() : '-'}`,
                `🟩 25% 成交分位 (P25): NT$ ${s.p25 ? s.p25.toLocaleString() : '-'}`,
                `🔻 最低成交價 (Min): NT$ ${s.min ? s.min.toLocaleString() : '-'}`,
                `────────────────────────────────`,
                `🔵 掛售中位數 (Asking): NT$ ${a.median ? a.median.toLocaleString() : '-'}`,
                `⚖️ 掛售 vs 成交價差: ${diffStr}`
              ];
            }
          }
        }
      },
      onClick: (e, elements) => {
        if (elements && elements.length > 0) {
          const stat = topStats[elements[0].index];
          if (stat) navigateFromChartToModelFilter(category, stat.series, stat.model, stat.capacity);
        }
      },
      scales: {
        x: {
          ticks: { color: '#94a3b8', font: { size: 11 } },
          grid: { color: 'rgba(51, 65, 85, 0.2)' }
        },
        y: {
          min: yAxisMin,
          max: yAxisMax,
          ticks: {
            color: '#94a3b8',
            font: { size: 11 },
            callback: v => `$${(v / 1000).toFixed(0)}k`
          },
          grid: { color: 'rgba(51, 65, 85, 0.3)' }
        }
      }
    }
  });
}

function renderTrendChart(trends) {
  const titleEl = document.getElementById('trend-chart-title');
  const subEl = document.getElementById('trend-chart-sub');
  const metricLabel = currentTrendMetric === 'avg' ? '均價' : '中位數';

  if (titleEl) {
    if (currentDateRange.preset === 'all') {
      titleEl.innerHTML = `<i data-lucide="trending-up" class="w-4 h-4 mr-2 text-emerald-400"></i>月度成交${metricLabel}走勢 (歷史折舊軌跡)`;
    } else {
      titleEl.innerHTML = `<i data-lucide="trending-up" class="w-4 h-4 mr-2 text-emerald-400"></i>月度成交${metricLabel}走勢 (${currentDateRange.startDate.slice(0, 7)} ~ ${currentDateRange.endDate.slice(0, 7)})`;
    }
    initIcons(titleEl);
  }
  if (subEl) {
    subEl.textContent = `統計 ${currentDateRange.startDate} ~ ${currentDateRange.endDate} 之月度成交${metricLabel} (游標可檢視單月樣本數)`;
  }

  const canvas = document.getElementById('trendChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (trendChart) {
    trendChart.destroy();
    trendChart = null;
  }

  const seriesSource = currentTrendMetric === 'avg' ? trends?.averages : trends?.series;
  const countsSource = trends?.counts || {};
  const datasets = [];
  const datasetCounts = [];

  if (seriesSource) {
    for (const [ser, prices] of Object.entries(seriesSource)) {
      if (prices && prices.some(p => p !== null)) {
        datasets.push({
          label: ser,
          data: prices,
          borderColor: SERIES_COLORS[ser] || '#cbd5e1',
          backgroundColor: SERIES_COLORS[ser] || '#cbd5e1',
          tension: 0.3,
          pointRadius: 4,
          spanGaps: true
        });
        datasetCounts.push(countsSource[ser] || []);
      }
    }
  }

  if (!trends || !trends.months || trends.months.length === 0 || datasets.length === 0) {
    setChartEmptyState('trend-chart-empty', true);
    return;
  }
  setChartEmptyState('trend-chart-empty', false);

  trendChart = new Chart(ctx, {
    type: 'line',
    data: { labels: trends.months, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: {
          position: 'top',
          labels: { color: '#94a3b8', boxWidth: 12, font: { size: 11 } }
        },
        tooltip: {
          callbacks: {
            label: ctxItem => {
              const val = ctxItem.parsed.y;
              const n = datasetCounts[ctxItem.datasetIndex]?.[ctxItem.dataIndex] || 0;
              if (!val) return `${ctxItem.dataset.label}: 無成交`;
              const sparseHint = n < 3 ? ' (樣本少)' : '';
              return `${ctxItem.dataset.label}: NT$ ${val.toLocaleString()} (n=${n}${sparseHint})`;
            }
          }
        }
      },
      scales: {
        x: {
          ticks: { color: '#94a3b8', font: { size: 10 } },
          grid: { color: 'rgba(51, 65, 85, 0.3)' }
        },
        y: {
          ticks: {
            color: '#94a3b8',
            font: { size: 10 },
            callback: v => `$${(v / 1000).toFixed(0)}k`
          },
          grid: { color: 'rgba(51, 65, 85, 0.3)' }
        }
      }
    }
  });
}

function renderGenerationGapChart(category = getChartsCategory()) {
  const cat = category || getChartsCategory();
  const canvas = document.getElementById('generationGapChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const summaryEl = document.getElementById('gap-summary-cards');

  if (gapChart) {
    gapChart.destroy();
    gapChart = null;
  }

  const specFilter = document.getElementById('gap-spec-filter')?.value || 'OVERALL';
  if (historyStatsFilterState[cat]) {
    historyStatsFilterState[cat].gapSpec = specFilter;
  }
  const allSold = (rawData?.items || []).filter(it =>
    it.device_type === cat &&
    it.status === '已售出' &&
    isMarketEligibleItem(it, cat) &&
    isDateInRange(it.date)
  );

  // Determine generations to compare per category
  let genBuckets = [];
  if (cat === 'iphone') {
    genBuckets = ['iPhone 13', 'iPhone 14', 'iPhone 15', 'iPhone 16', 'iPhone 17', 'iPhone 18'].map(ser => ({
      key: ser,
      shortLabel: SHORT_LABELS[ser] || ser,
      color: SERIES_COLORS[ser] || '#818cf8',
      matchFn: it => it.series === ser
    }));
  } else if (cat === 'ipad_mini') {
    genBuckets = ['iPad mini 4', 'iPad mini 5', 'iPad mini 6', 'iPad mini 7', 'iPad mini 8'].map(ser => ({
      key: ser,
      shortLabel: SHORT_LABELS[ser] || ser,
      color: SERIES_COLORS[ser] || '#818cf8',
      matchFn: it => it.series === ser
    }));
  } else {
    const chipsAsc = getIpadProChipGenerations().slice().reverse();
    genBuckets = chipsAsc.map(chip => ({
      key: chip,
      shortLabel: chip,
      color: SERIES_COLORS[chip] || '#818cf8',
      matchFn: it => it.model.match(/\bM\d+\b/)?.[0] === chip
    }));
  }

  const points = [];
  genBuckets.forEach(bucket => {
    let matching = allSold.filter(bucket.matchFn);

    if (cat === 'iphone') {
      if (specFilter === 'BASE_128G') {
        matching = matching.filter(it => it.capacity === '128G' && (it.model === bucket.key || it.model.endsWith('標準版')));
      } else if (specFilter === 'BASE_256G') {
        matching = matching.filter(it => it.capacity === '256G' && (it.model === bucket.key || it.model.endsWith('標準版')));
      } else if (specFilter === 'PRO_256G') {
        matching = matching.filter(it => it.capacity === '256G' && it.model === `${bucket.key} Pro`);
      } else if (specFilter === 'PRO_MAX_256G') {
        matching = matching.filter(it => it.capacity === '256G' && it.model === `${bucket.key} Pro Max`);
      }
    } else if (cat === 'ipad_mini') {
      if (specFilter === 'WIFI_BASE') {
        matching = matching.filter(it => it.model.includes('WiFi') && (it.capacity === '64G' || it.capacity === '128G'));
      } else if (specFilter === 'WIFI_256G') {
        matching = matching.filter(it => it.model.includes('WiFi') && it.capacity === '256G');
      } else if (specFilter === 'CELLULAR') {
        matching = matching.filter(it => it.model.includes('Cellular'));
      }
    } else if (cat === 'ipad_pro') {
      if (specFilter === 'PRO_11_WIFI') {
        matching = matching.filter(it => it.model.includes('11-inch') && it.model.includes('WiFi'));
      } else if (specFilter === 'PRO_13_WIFI') {
        matching = matching.filter(it => (it.model.includes('12.9-inch') || it.model.includes('13-inch')) && it.model.includes('WiFi'));
      }
    }

    if (matching.length === 0) return;

    const prices = matching.map(m => m.price);
    const stat = calculateStats(prices);
    const sortedByDate = [...matching].sort(
      (a, b) => (b.date || '').localeCompare(a.date || '') || (b.id || '').localeCompare(a.id || '')
    );
    const latest = sortedByDate[0];

    let value = stat.median;
    let modeLabel = '成交中位數';
    if (specFilter === 'AVG') {
      value = stat.avg;
      modeLabel = '成交均價';
    } else if (specFilter === 'LATEST') {
      value = latest.price;
      modeLabel = '最新單筆成交';
    }

    points.push({
      series: cat === 'ipad_pro' ? 'iPad Pro' : bucket.key,
      chip: cat === 'ipad_pro' ? bucket.key : null,
      shortLabel: bucket.shortLabel,
      price: value,
      color: bucket.color,
      details: {
        modeLabel,
        count: matching.length,
        median: stat.median,
        avg: stat.avg,
        p25: stat.p25,
        p75: stat.p75,
        date: latest.date,
        model: latest.model,
        capacity: latest.capacity,
        latestPrice: latest.price,
        url: getItemUrl(latest)
      }
    });
  });

  if (points.length === 0) {
    setChartEmptyState('gap-chart-empty', true);
    if (summaryEl) summaryEl.innerHTML = '<span class="text-slate-500">無足夠成交資料以比較跨代價差</span>';
    return;
  }
  setChartEmptyState('gap-chart-empty', false);

  for (let i = 0; i < points.length; i++) {
    if (i > 0) {
      const prev = points[i - 1];
      const diff = points[i].price - prev.price;
      const diffPct = prev.price > 0 ? Math.round((diff / prev.price) * 1000) / 10 : 0;
      points[i].diff = diff;
      points[i].diffPct = diffPct;
      points[i].prevLabel = prev.shortLabel;
    }
    if (i < points.length - 1) {
      const next = points[i + 1];
      points[i].nextDiff = next.price - points[i].price;
      points[i].nextLabel = next.shortLabel;
    }
  }

  if (summaryEl) {
    let summaryHtml = '';
    points.forEach((p, idx) => {
      const sparseMark = p.details.count < SPARSE_SAMPLE_THRESHOLD ? ' ⚠️' : '';
      summaryHtml += `
        <div class="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800/90 border border-slate-700/80 shadow-sm" title="樣本數 ${p.details.count} 筆${sparseMark}">
          <span class="font-bold text-slate-200">${escapeHtml(p.shortLabel)}</span>
          <span class="font-semibold text-sky-400">NT$ ${p.price.toLocaleString()}</span>
          <span class="text-[10px] ${p.details.count < SPARSE_SAMPLE_THRESHOLD ? 'text-amber-300' : 'text-slate-400'}">n=${p.details.count}${sparseMark}</span>
        </div>
      `;
      if (idx < points.length - 1 && points[idx + 1].diff !== undefined) {
        const nextDiff = points[idx + 1].diff;
        const nextPct = points[idx + 1].diffPct;
        const isUp = nextDiff >= 0;
        const colorClass = isUp ? 'text-purple-400' : 'text-rose-400';
        const sign = isUp ? '+' : '';
        summaryHtml += `
          <div class="flex items-center ${colorClass} font-medium text-xs px-1">
            <span>${sign}$${nextDiff.toLocaleString()}</span>
            <span class="text-[10px] ml-1 opacity-80">(${sign}${nextPct}%)</span>
            <i data-lucide="arrow-right" class="w-3.5 h-3.5 ml-1"></i>
          </div>
        `;
      }
    });
    summaryEl.innerHTML = summaryHtml;
    initIcons(summaryEl);
  }

  const gapVisualPlugin = {
    id: 'gapVisualPlugin',
    afterDatasetsDraw(chart) {
      const { ctx: c } = chart;
      const elements = chart.getDatasetMeta(0).data;

      elements.forEach((bar, idx) => {
        const p = points[idx];
        if (!p || p.price === null) return;

        c.save();
        c.fillStyle = '#f8fafc';
        c.font = 'bold 11px Inter, system-ui, sans-serif';
        c.textAlign = 'center';
        c.textBaseline = 'bottom';
        c.fillText(`$${p.price.toLocaleString()}`, bar.x, bar.y - 6);

        if (idx < elements.length - 1 && points[idx + 1] && points[idx + 1].diff !== undefined) {
          const nextBar = elements[idx + 1];
          const diff = points[idx + 1].diff;
          const sign = diff >= 0 ? '+' : '';
          const diffText = `${sign}$${diff.toLocaleString()}`;

          const midX = (bar.x + nextBar.x) / 2;
          const topY = Math.min(bar.y, nextBar.y) - 24;

          c.beginPath();
          c.setLineDash([3, 2]);
          c.strokeStyle = diff >= 0 ? 'rgba(192, 132, 252, 0.4)' : 'rgba(244, 63, 94, 0.4)';
          c.lineWidth = 1;
          c.moveTo(bar.x, bar.y - 10);
          c.lineTo(bar.x, topY + 6);
          c.lineTo(nextBar.x, topY + 6);
          c.lineTo(nextBar.x, nextBar.y - 10);
          c.stroke();
          c.setLineDash([]);

          c.font = 'bold 10px Inter, system-ui, sans-serif';
          const textW = c.measureText(diffText).width;
          const bW = textW + 12;
          const bH = 17;
          const bX = midX - bW / 2;
          const bY = topY - bH / 2 + 6;

          c.fillStyle = diff >= 0 ? 'rgba(88, 28, 135, 0.9)' : 'rgba(159, 18, 57, 0.9)';
          c.strokeStyle = diff >= 0 ? '#c084fc' : '#fb7185';
          c.lineWidth = 1;
          c.beginPath();
          if (c.roundRect) c.roundRect(bX, bY, bW, bH, 8);
          else c.rect(bX, bY, bW, bH);
          c.fill();
          c.stroke();

          c.fillStyle = diff >= 0 ? '#f3e8ff' : '#ffe4e6';
          c.textAlign = 'center';
          c.textBaseline = 'middle';
          c.fillText(diffText, midX, bY + bH / 2);
        }
        c.restore();
      });
    }
  };

  const maxPrice = Math.max(...points.map(p => p.price));

  gapChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: points.map(p => `${p.shortLabel} (n=${p.details.count})`),
      datasets: [{
        label: points[0]?.details.modeLabel || '成交中位數',
        data: points.map(p => p.price),
        backgroundColor: points.map(p => (p.color.startsWith('#') ? p.color + 'cc' : p.color)),
        borderColor: points.map(p => p.color),
        borderWidth: 1.5,
        borderRadius: 6,
        maxBarThickness: 48
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      onClick: (event, elements) => {
        if (elements && elements.length > 0) {
          const pt = points[elements[0].index];
          if (pt) navigateFromGapChartToFilter(cat, pt);
        }
      },
      layout: { padding: { top: 38, bottom: 4 } },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: 'rgba(15, 23, 42, 0.95)',
          titleColor: '#f8fafc',
          bodyColor: '#cbd5e1',
          borderColor: 'rgba(51, 65, 85, 0.8)',
          borderWidth: 1,
          padding: 10,
          displayColors: false,
          callbacks: {
            title: items => {
              const p = points[items[0].dataIndex];
              const warn = p.details.count < SPARSE_SAMPLE_THRESHOLD ? ' ⚠️ 樣本偏少' : '';
              return `${p.shortLabel}${warn}`;
            },
            label: ctxItem => {
              const p = points[ctxItem.dataIndex];
              const d = p.details;
              const lines = [
                `${d.modeLabel}: NT$ ${p.price.toLocaleString()} (n=${d.count} 筆)`,
                `IQR 集中區間: $${d.p25.toLocaleString()} ~ $${d.p75.toLocaleString()}`,
                `最新一筆: NT$ ${d.latestPrice.toLocaleString()} (${d.date})`
              ];
              if (p.diff !== undefined) {
                const s = p.diff >= 0 ? '+' : '';
                lines.push(`較前代 (${p.prevLabel}): ${s}NT$ ${p.diff.toLocaleString()} (${s}${p.diffPct}%)`);
              }
              if (p.nextDiff !== undefined) {
                const s = p.nextDiff >= 0 ? '+' : '';
                lines.push(`升級下一代 (${p.nextLabel}): ${s}NT$ ${p.nextDiff.toLocaleString()}`);
              }
              return lines;
            }
          }
        }
      },
      scales: {
        x: {
          ticks: { color: '#cbd5e1', font: { size: 11, weight: '600' } },
          grid: { display: false }
        },
        y: {
          suggestedMax: maxPrice * 1.18,
          ticks: {
            color: '#94a3b8',
            font: { size: 10 },
            callback: v => `$${(v / 1000).toFixed(0)}k`
          },
          grid: { color: 'rgba(51, 65, 85, 0.3)' }
        }
      }
    },
    plugins: [gapVisualPlugin]
  });
}

// ==========================================
// Articles Filtering, Sorting & Table
// ==========================================

function updateSubmodelDropdown(series) {
  const modelSelect = document.getElementById('filter-model');
  if (!modelSelect) return;
  const currentVal = modelSelect.value;

  let options;
  if (activeCategory === 'iphone') {
    if (series === 'iPhone 13') {
      options = [
        { val: 'ALL', label: '全部子機型' },
        { val: 'Pro Max', label: 'Pro Max' },
        { val: 'Pro', label: 'Pro' },
        { val: '標準版', label: '標準版' },
        { val: 'mini', label: 'mini' }
      ];
    } else if (['iPhone 14', 'iPhone 15', 'iPhone 16', 'iPhone 17'].includes(series)) {
      options = [
        { val: 'ALL', label: '全部子機型' },
        { val: 'Pro Max', label: 'Pro Max' },
        { val: 'Pro', label: 'Pro' },
        { val: 'Plus', label: 'Plus' },
        { val: '標準版', label: '標準版' }
      ];
    } else if (series === 'iPhone 18') {
      options = [
        { val: 'ALL', label: '全部子機型' },
        { val: 'Pro Max', label: 'Pro Max' },
        { val: 'Pro', label: 'Pro' },
        { val: '標準版', label: '標準版' }
      ];
    } else {
      options = [
        { val: 'ALL', label: '全部子機型' },
        { val: 'Pro Max', label: 'Pro Max' },
        { val: 'Pro', label: 'Pro' },
        { val: 'Plus', label: 'Plus' },
        { val: '標準版', label: '標準版' },
        { val: 'mini', label: 'mini' }
      ];
    }
  } else if (activeCategory === 'ipad_pro') {
    return;
  } else {
    options = [
      { val: 'ALL', label: '全部連線版本' },
      { val: 'WiFi', label: 'WiFi 版' },
      { val: 'Cellular', label: 'Cellular 行動網路版' }
    ];
  }

  modelSelect.innerHTML = options.map(o => `<option value="${escapeHtml(o.val)}">${escapeHtml(o.label)}</option>`).join('');
  modelSelect.value = options.some(o => o.val === currentVal) ? currentVal : 'ALL';
}

function setSeriesFilter(series, autoApply = true) {
  currentFilters.series = series;
  updateSubmodelDropdown(series);
  document.querySelectorAll('#series-badges .badge-btn').forEach(btn => {
    btn.className = btn.getAttribute('data-val') === series
      ? 'badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-sky-600 text-white transition'
      : 'badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition';
  });
  if (autoApply) applyFilters();
}

function syncBargainToggleUI() {
  const btn = document.getElementById('btn-toggle-bargain');
  const text = document.getElementById('bargain-btn-text');
  if (!btn) return;
  if (onlyBargain) {
    btn.className = 'flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-emerald-400 bg-emerald-500/30 text-emerald-200 shadow-lg shadow-emerald-950/50 text-xs font-bold transition';
    if (text) text.textContent = '🔥 只看超值撿漏好康 (啟用中)';
  } else {
    btn.className = 'flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20 text-xs font-semibold transition';
    if (text) text.textContent = '🔥 只看超值撿漏好康 (低於行情)';
  }
}

function resetStandardFilterControls() {
  currentFilters = { series: 'ALL', model: 'ALL', capacity: 'ALL', status: 'ALL', quality: 'ALL', keyword: '' };
  onlyBargain = false;
  onlyPencil = false;
  syncBargainToggleUI();
  syncPencilToggleUI();

  document.querySelectorAll('#series-badges .badge-btn').forEach(btn => {
    btn.className = btn.getAttribute('data-val') === 'ALL'
      ? 'badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-sky-600 text-white transition'
      : 'badge-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:bg-slate-700 transition';
  });

  const idsToReset = ['filter-model', 'filter-capacity', 'filter-status', 'filter-price-change', 'filter-quality'];
  idsToReset.forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = 'ALL';
  });
  syncPriceChangeQuickButton('ALL');
  const kwInput = document.getElementById('filter-keyword');
  if (kwInput) kwInput.value = '';
}

function resetAllFilters() {
  resetStandardFilterControls();

  document.querySelectorAll('#summary-tbody tr').forEach(r => {
    r.classList.remove('bg-sky-950/60', 'border-l-4', 'border-sky-400');
  });

  applyFilters();
}

function togglePriceChangeQuickFilter() {
  const selectEl = document.getElementById('filter-price-change');
  if (!selectEl) return;
  selectEl.value = selectEl.value === 'ALL' ? 'CHANGED' : 'ALL';
  applyFilters();
}

function syncPriceChangeQuickButton(priceChangeVal = 'ALL') {
  const btn = document.getElementById('btn-toggle-price-change');
  const text = document.getElementById('price-change-btn-text');
  if (!btn) return;
  const isActive = priceChangeVal !== 'ALL';
  if (isActive) {
    btn.className = 'flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-amber-400 bg-amber-500/25 text-amber-200 shadow-lg shadow-amber-950/40 text-xs font-bold transition';
    if (text) {
      const labels = {
        CHANGED: '📉 僅看價格異動 (啟用中)',
        DROP: '📉 僅看降價 (啟用中)',
        RISE: '📈 僅看漲價 (啟用中)',
        REPOST_CHANGED: '🔁 僅看重PO改價 (啟用中)',
        REPOST: '🔁 僅看重PO貼文 (啟用中)',
        FAV_CHANGED: '🔔 蒐藏未讀異動 (啟用中)'
      };
      text.textContent = labels[priceChangeVal] || '📉 僅看價格異動 (啟用中)';
    }
  } else {
    btn.className = 'flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 text-amber-300 hover:bg-amber-500/20 text-xs font-semibold transition';
    if (text) text.textContent = '📉 僅看價格異動';
  }
}

function updateArticlesPriceChangeCount(favMap = null) {
  const badge = document.getElementById('articles-price-change-count');
  if (!badge || !rawData || !Array.isArray(rawData.items)) return;
  const resolvedFavMap = favMap || loadFavorites();
  let count = 0;
  rawData.items.forEach(item => {
    if (item.device_type !== activeCategory) return;
    if (!isDateInRange(item.date)) return;
    if (getItemPriceChangeInfo(item, resolvedFavMap).hasAnyPriceChange) {
      count++;
    }
  });
  badge.textContent = `${count.toLocaleString()} 筆`;
}

function toggleBargainFilter() {
  onlyBargain = !onlyBargain;
  syncBargainToggleUI();
  applyFilters();
}

function syncPencilToggleUI() {
  const btn = document.getElementById('btn-toggle-pencil');
  if (!btn) return;
  if (activeCategory !== 'ipad_mini') {
    onlyPencil = false;
    btn.className = 'hidden items-center gap-1.5 px-3 py-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 text-cyan-300 hover:bg-cyan-500/20 text-xs font-semibold transition';
    return;
  }
  const text = document.getElementById('pencil-btn-text');
  if (onlyPencil) {
    btn.className = 'flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-cyan-400 bg-cyan-500/25 text-cyan-200 shadow-lg shadow-cyan-950/40 text-xs font-bold transition';
    if (text) text.textContent = '僅看附 Apple Pencil (啟用中)';
  } else {
    btn.className = 'flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 text-cyan-300 hover:bg-cyan-500/20 text-xs font-semibold transition';
    if (text) text.textContent = '僅看附 Apple Pencil';
  }
}

function updateArticlesPencilCount() {
  const badge = document.getElementById('articles-pencil-count');
  if (!badge || !rawData || !Array.isArray(rawData.items) || activeCategory !== 'ipad_mini') return;
  let count = 0;
  rawData.items.forEach(item => {
    if (item.device_type !== 'ipad_mini') return;
    if (!isDateInRange(item.date)) return;
    if (hasApplePencil(item)) count++;
  });
  badge.textContent = `${count.toLocaleString()} 筆`;
}

function togglePencilFilter() {
  if (activeCategory !== 'ipad_mini') return;
  onlyPencil = !onlyPencil;
  syncPencilToggleUI();
  applyFilters();
}

const onKeywordInput = debounce(() => applyFilters(), 180);

function applyFilters(keepSummarySelection = false) {
  if (!rawData || !rawData.items) return;
  if (!keepSummarySelection) {
    selectedSummaryRowKey = null;
  }

  const modelVal = document.getElementById('filter-model')?.value || 'ALL';
  const capVal = document.getElementById('filter-capacity')?.value || 'ALL';
  const statusVal = document.getElementById('filter-status')?.value || 'ALL';
  const priceChangeVal = document.getElementById('filter-price-change')?.value || 'ALL';
  const qualityVal = document.getElementById('filter-quality')?.value || 'ALL';
  const keyword = (document.getElementById('filter-keyword')?.value || '').trim().toLowerCase();

  syncPriceChangeQuickButton(priceChangeVal);
  syncPencilToggleUI();
  const favMap = loadFavorites();
  updateArticlesPriceChangeCount(favMap);
  updateArticlesPencilCount();

  const isDirectLookup = keyword.includes('ptt.cc') || /m\.\d+\.a\.[0-9a-z]+/i.test(keyword);

  filteredItems = rawData.items.filter(item => {
    if (isDirectLookup) {
      const itemUrl = getItemUrl(item).toLowerCase();
      return itemUrl.includes(keyword) || (item.id && item.id.toLowerCase().includes(keyword));
    }

    if (item.device_type !== activeCategory) return false;
    if (!isDateInRange(item.date)) return false;

    const qualityFlags = Array.isArray(item.quality_flags) ? item.quality_flags : [];
    const hasQualityConcerns = item.quality_score == null || qualityFlags.length > 0;
    const isEligible = isMarketEligibleItem(item, activeCategory);
    if (qualityVal === 'ELIGIBLE' && !isEligible) return false;
    if (qualityVal === 'REVIEW' && !hasQualityConcerns && isEligible) return false;
    if (qualityVal === 'GOOD' && hasQualityConcerns) return false;

    if (currentFilters.series !== 'ALL' && item.series !== currentFilters.series) return false;

    if (modelVal !== 'ALL') {
      if (activeCategory === 'iphone') {
        if (modelVal === '標準版') {
          if (item.model.includes('Pro') || item.model.includes('Plus') || item.model.includes('mini')) return false;
        } else if (modelVal === 'Pro') {
          if (!item.model.includes('Pro') || item.model.includes('Pro Max')) return false;
        } else if (!item.model.includes(modelVal)) {
          return false;
        }
      } else if (activeCategory === 'ipad_pro' && /^M\d+$/.test(modelVal)) {
        if (!item.model.includes(` ${modelVal} `)) return false;
      } else if (!item.model.includes(modelVal)) {
        return false;
      }
    }

    if (capVal !== 'ALL' && item.capacity !== capVal) return false;
    if (statusVal !== 'ALL' && item.status !== statusVal) return false;

    if (priceChangeVal !== 'ALL') {
      const info = getItemPriceChangeInfo(item, favMap);
      if (!matchesPriceChangeFilter(info, priceChangeVal)) return false;
    }

    if (onlyBargain) {
      if (item.status !== '販售中' || !isEligible) return false;
      const entry = window.modelMedianMap?.[`${item.model}_${item.capacity}`];
      if (!entry || !entry.median || entry.count < 3) return false;
      const diff = entry.median - item.price;
      if (diff < 1200 || (diff / entry.median) < 0.07) return false;
    }

    if (onlyPencil && activeCategory === 'ipad_mini' && !hasApplePencil(item)) return false;

    if (keyword) {
      const terms = keyword.split(/\s+/).filter(Boolean);
      const pencilSearch = `${item.apple_pencil || ''} ${hasApplePencil(item) ? '附筆 apple pencil' : ''}`;
      const repostSearch = item.repost_total >= 2 ? '重po repost' : '';
      const textFields = `${item.title || ''} ${item.model || ''} ${item.series || ''} ${item.capacity || ''} ${item.location || ''} ${item.status || ''} ${item.warranty || ''} ${item.battery ? `${item.battery}%` : ''} ${item.date || ''} ${pencilSearch} ${repostSearch}`.toLowerCase();
      const allFields = `${textFields} ${item.price || ''} ${item.raw_price || ''}`.toLowerCase();
      const matched = terms.every(term => {
        if (/^\d{1,2}$/.test(term)) {
          const numRe = new RegExp(`(?<!\\d)${term}(?!\\d)`);
          return numRe.test(`${item.title || ''} ${item.model || ''} ${item.series || ''}`.toLowerCase());
        }
        return allFields.includes(term);
      });
      if (!matched) return false;
    }

    return true;
  });

  updateFilterChips(modelVal, capVal, statusVal, keyword, qualityVal, priceChangeVal);
  syncSummaryTableHighlight(currentFilters.series, modelVal, capVal);

  sortItems();
  currentPage = 1;
  renderArticlesTable();
}

function updateFilterChips(modelVal, capVal, statusVal, keyword, qualityVal = 'ALL', priceChangeVal = 'ALL') {
  const container = document.getElementById('active-filter-chips');
  if (!container) return;

  const chips = [];
  if (currentDateRange.preset !== 'all') {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-purple-900/60 border border-purple-700/60 text-purple-200 text-xs font-mono">📅 期間: ${escapeHtml(currentDateRange.startDate)} ~ ${escapeHtml(currentDateRange.endDate)}</span>`);
  }
  if (onlyBargain) {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-emerald-900/70 border border-emerald-500/60 text-emerald-200 text-xs font-bold">🔥 僅看超值撿漏好康</span>`);
  }
  if (onlyPencil && activeCategory === 'ipad_mini') {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-cyan-900/60 border border-cyan-500/60 text-cyan-200 text-xs font-bold">✏️ 僅看附 Apple Pencil</span>`);
  }
  if (currentFilters.series !== 'ALL') {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-sky-900/60 border border-sky-700/60 text-sky-200 text-xs font-mono">${escapeHtml(currentFilters.series)}</span>`);
  }
  if (modelVal !== 'ALL') {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-sky-900/60 border border-sky-700/60 text-sky-200 text-xs font-mono">${escapeHtml(modelVal)}</span>`);
  }
  if (capVal !== 'ALL') {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-indigo-900/60 border border-indigo-700/60 text-indigo-200 text-xs font-mono">${escapeHtml(capVal)}</span>`);
  }
  if (statusVal !== 'ALL') {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300 text-xs font-mono">${escapeHtml(statusVal)}</span>`);
  }
  if (priceChangeVal !== 'ALL') {
    const pcLabels = {
      CHANGED: '📉📈 僅看價格異動',
      DROP: '📉 僅看降價',
      RISE: '📈 僅看漲價',
      REPOST_CHANGED: '🔁 僅看重PO改價',
      REPOST: '🔁 僅看重PO貼文 (含同價)',
      FAV_CHANGED: '🔔 蒐藏未讀異動'
    };
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-amber-900/60 border border-amber-700/60 text-amber-200 text-xs font-mono">${escapeHtml(pcLabels[priceChangeVal] || priceChangeVal)}</span>`);
  }
  if (qualityVal !== 'ALL') {
    const qLabels = { ELIGIBLE: '僅納入行情樣本', REVIEW: '需複核/排除統計', GOOD: '無品質疑慮' };
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-amber-900/60 border border-amber-700/60 text-amber-200 text-xs font-mono">${escapeHtml(qLabels[qualityVal] || qualityVal)}</span>`);
  }
  if (keyword) {
    chips.push(`<span class="inline-flex items-center px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300 text-xs font-mono">搜尋: "${escapeHtml(keyword)}"</span>`);
  }

  if (chips.length > 0) {
    container.innerHTML = `
      <div class="flex items-center flex-wrap gap-2 py-2 px-3 rounded-lg bg-slate-900/80 border border-slate-800 text-xs">
        <span class="text-slate-400 font-medium flex items-center gap-1">
          <i data-lucide="filter" class="w-3.5 h-3.5 text-sky-400"></i> 當前篩選：
        </span>
        <div class="flex items-center flex-wrap gap-1.5">${chips.join('')}</div>
        <button onclick="resetAllFilters()" class="text-sky-400 hover:text-sky-300 underline font-medium ml-auto transition flex items-center gap-1">
          <i data-lucide="x" class="w-3 h-3"></i> 清除條件
        </button>
      </div>
    `;
    container.classList.remove('hidden');
    initIcons(container);
  } else {
    container.innerHTML = '';
    container.classList.add('hidden');
  }
}

function syncSummaryTableHighlight(series, modelVal, capVal) {
  document.querySelectorAll('#summary-tbody tr').forEach(r => {
    const rSeries = r.getAttribute('data-series');
    const rModel = r.getAttribute('data-model');
    const rCap = r.getAttribute('data-capacity');

    let isMatch = false;
    if (selectedSummaryRowKey) {
      isMatch = `${rModel}____${rCap}` === selectedSummaryRowKey;
    } else {
      const sub = extractSubmodelForFilter(rModel, activeCategory);
      isMatch = (series === rSeries) && (modelVal === sub) && (capVal === rCap);
    }
    if (isMatch) {
      r.classList.add('bg-sky-950/60', 'border-l-4', 'border-sky-400');
    } else {
      r.classList.remove('bg-sky-950/60', 'border-l-4', 'border-sky-400');
    }
  });
}

function changeSort(field) {
  if (currentSort.field === field) {
    currentSort.order = currentSort.order === 'asc' ? 'desc' : 'asc';
  } else {
    currentSort.field = field;
    currentSort.order = 'desc';
  }
  const dateIcon = document.getElementById('articles-sort-date');
  const priceIcon = document.getElementById('articles-sort-price');
  if (dateIcon) {
    dateIcon.textContent = currentSort.field === 'date' ? (currentSort.order === 'asc' ? '▲' : '▼') : '↕';
    dateIcon.className = currentSort.field === 'date' ? 'text-sky-400 font-bold' : 'text-slate-500';
  }
  if (priceIcon) {
    priceIcon.textContent = currentSort.field === 'price' ? (currentSort.order === 'asc' ? '▲' : '▼') : '↕';
    priceIcon.className = currentSort.field === 'price' ? 'text-sky-400 font-bold' : 'text-slate-500';
  }

  sortItems();
  currentPage = 1;
  renderArticlesTable();
}

function sortItems() {
  filteredItems.sort((a, b) => {
    if (currentSort.field === 'price') {
      const hasA = a.price !== null && a.price !== undefined;
      const hasB = b.price !== null && b.price !== undefined;
      if (hasA !== hasB) return hasA ? -1 : 1; // Always push unpriced rows to the bottom
      const diff = (a.price || 0) - (b.price || 0);
      if (diff !== 0) return currentSort.order === 'asc' ? diff : -diff;
    }
    const dDiff = (a.date || '').localeCompare(b.date || '');
    if (dDiff !== 0) return currentSort.order === 'asc' ? dDiff : -dDiff;
    return currentSort.order === 'asc'
      ? (a.id || '').localeCompare(b.id || '')
      : (b.id || '').localeCompare(a.id || '');
  });
}

function getStatusDisplayMeta(status, isUnavailable = false) {
  if (isUnavailable || UNAVAILABLE_STATUSES.has(status)) {
    return {
      badgeClass: 'bg-slate-700/70 text-slate-300 border border-slate-600/80',
      priceClass: 'text-slate-400 font-medium'
    };
  }
  if (status === '已售出') {
    return { badgeClass: 'badge-sold', priceClass: 'price-sold' };
  }
  if (status === '暫售') {
    return { badgeClass: 'badge-reserved', priceClass: 'text-amber-400 font-bold' };
  }
  if (status === '洽中') {
    return { badgeClass: 'badge-pending', priceClass: 'text-purple-400 font-bold' };
  }
  if (status === '販售中') {
    return { badgeClass: 'badge-active', priceClass: 'price-active' };
  }
  return {
    badgeClass: 'bg-slate-700/70 text-slate-300 border border-slate-600/80',
    priceClass: 'text-slate-400 font-medium'
  };
}

function renderArticlesTable() {
  const total = filteredItems.length;
  document.getElementById('filtered-count').textContent = total.toLocaleString();
  document.getElementById('page-total').textContent = total.toLocaleString();

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  if (currentPage > totalPages) currentPage = totalPages;

  const startIdx = (currentPage - 1) * PAGE_SIZE;
  const endIdx = Math.min(startIdx + PAGE_SIZE, total);

  document.getElementById('page-start').textContent = total === 0 ? 0 : startIdx + 1;
  document.getElementById('page-end').textContent = endIdx;
  document.getElementById('page-current').textContent = `${currentPage} / ${totalPages}`;

  document.getElementById('btn-prev').disabled = currentPage <= 1;
  document.getElementById('btn-next').disabled = currentPage >= totalPages;

  const tbody = document.getElementById('articles-tbody');
  tbody.innerHTML = '';

  if (total === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="10" class="py-8 text-center text-slate-500">
          查無符合條件的文章資料
        </td>
      </tr>
    `;
    return;
  }

  const favMap = loadFavorites();
  const fragment = document.createDocumentFragment();
  const pageItems = filteredItems.slice(startIdx, endIdx);

  pageItems.forEach(item => {
    const tr = document.createElement('tr');
    tr.className = 'hover:bg-slate-800/40 transition';
    const favKey = getFavKey(item);
    const isFav = Boolean(favMap[favKey]);

    const { badgeClass, priceClass } = getStatusDisplayMeta(item.status);

    const isEligible = isMarketEligibleItem(item, activeCategory);
    let statusBadgeHtml = `<span class="px-2 py-0.5 rounded text-[11px] font-semibold ${badgeClass}">${escapeHtml(item.status || '未知')}</span>`;

    if (item.status === '販售中' && isEligible) {
      const entry = window.modelMedianMap?.[`${item.model}_${item.capacity}`];
      if (entry && entry.median > 0 && entry.count >= 3) {
        const diff = entry.median - item.price;
        if (diff >= 1200 && (diff / entry.median) >= 0.07) {
          statusBadgeHtml = `
            <div class="flex flex-col gap-1 items-start">
              <span class="px-2 py-0.5 rounded text-[11px] font-semibold ${badgeClass}">販售中</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/50 whitespace-nowrap">🔥 低於中位數 $${diff.toLocaleString()}</span>
            </div>
          `;
        } else if (diff <= -entry.median * 0.15) {
          statusBadgeHtml = `
            <div class="flex flex-col gap-1 items-start">
              <span class="px-2 py-0.5 rounded text-[11px] font-semibold ${badgeClass}">販售中</span>
              <span class="px-2 py-0.5 rounded-full text-[10px] font-medium bg-amber-500/15 text-amber-300 border border-amber-500/30 whitespace-nowrap">⚠️ 高於中位數 (+${Math.abs(diff).toLocaleString()})</span>
            </div>
          `;
        }
      }
    }

    const itemQualityFlags = Array.isArray(item.quality_flags) ? item.quality_flags : [];
    const qualityScoreLabel = item.quality_score == null ? '未評估' : `解析 ${item.quality_score}%`;
    const qualityTitle = item.quality_score == null
      ? '舊資料尚未套用品質檢查'
      : (itemQualityFlags.length ? itemQualityFlags.join('、') : '未發現解析疑慮');
    const marketExcludedLabel = !isEligible ? ' · 不納入行情' : '';
    const hasFlags = itemQualityFlags.length > 0 || item.quality_score == null || !isEligible;

    statusBadgeHtml += `<span title="${escapeHtml(qualityTitle)}" class="inline-block mt-1 px-1.5 py-0.5 rounded text-[10px] ${hasFlags ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30' : 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/20'}">${escapeHtml(qualityScoreLabel)}${itemQualityFlags.length || item.quality_score == null ? ' · 需複核' : ''}${escapeHtml(marketExcludedLabel)}</span>`;

    const priceText = item.price ? `NT$ ${item.price.toLocaleString()}` : (item.raw_price ? escapeHtml(item.raw_price) : '面議/未標');
    const priceTitle = item.raw_price ? `原文價格欄：${item.raw_price}` : '無原文價格欄';
    const changeInfo = getItemPriceChangeInfo(item, favMap);
    const priceChangeBadgesHtml = buildPriceChangeBadgeHtml(changeInfo, { includeUnreadFav: true, includeTargetHit: true });

    let batteryHtml = '<span class="text-slate-500">-</span>';
    if (item.battery) {
      if (item.battery >= 90) {
        batteryHtml = `<span class="font-bold text-emerald-400 font-mono">${item.battery}%</span>`;
      } else if (item.battery >= 80) {
        batteryHtml = `<span class="text-sky-300 font-mono">${item.battery}%</span>`;
      } else {
        batteryHtml = `<span class="font-bold text-rose-400 font-mono" title="低於80%建議更換原廠電池">${item.battery}% ⚠️</span>`;
      }
    }

    const rawWarranty = item.warranty && item.warranty !== '-' ? String(item.warranty) : '';
    let warrantyHtml = '<span class="text-slate-500">-</span>';
    if (rawWarranty === 'AppleCare+') {
      warrantyHtml = `<span class="px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300 border border-purple-500/30 font-semibold text-[11px] whitespace-nowrap">AppleCare+</span>`;
    } else if (rawWarranty.includes('保內') || rawWarranty.includes('保至') || rawWarranty === '原廠保固中') {
      warrantyHtml = `<span class="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[11px] whitespace-nowrap">${escapeHtml(rawWarranty)}</span>`;
    } else if (rawWarranty === '全新/未開通') {
      warrantyHtml = `<span class="px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30 text-[11px] whitespace-nowrap">全新未拆</span>`;
    } else if (rawWarranty) {
      warrantyHtml = `<span class="text-slate-400 text-[11px]">${escapeHtml(rawWarranty)}</span>`;
    }

    const pencilBadgeHtml = buildApplePencilBadgeHtml(item);
    const repostBadgeHtml = buildRepostCountBadgeHtml(item, { linkPrev: true });

    tr.innerHTML = `
      <td class="py-3 px-2.5 text-center whitespace-nowrap">${buildFavoriteButtonHtml(favKey, isFav)}</td>
      <td class="py-3 px-3">${statusBadgeHtml}</td>
      <td class="py-3 px-3 font-mono text-slate-400 whitespace-nowrap">${escapeHtml(item.date)}</td>
      <td class="py-3 px-3 text-slate-300">${escapeHtml(item.location || '全國')}</td>
      <td class="py-3 px-3 font-medium text-slate-200 whitespace-nowrap">${escapeHtml(item.model)}</td>
      <td class="py-3 px-3"><span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 font-mono text-[11px]">${escapeHtml(item.capacity)}</span></td>
      <td class="py-3 px-3 font-mono tabular-nums ${priceClass}" title="${escapeHtml(priceTitle)}">
        <div class="whitespace-nowrap">${priceText}</div>
        ${priceChangeBadgesHtml ? `<div class="mt-1 flex flex-col items-start gap-1">${priceChangeBadgesHtml}</div>` : ''}
      </td>
      <td class="py-3 px-3 font-mono">${batteryHtml}</td>
      <td class="py-3 px-3">${warrantyHtml}</td>
      <td class="py-3 px-3 min-w-[10rem] max-w-xs">
        <a href="${escapeHtml(getItemUrl(item))}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(item.title || '')}" class="text-slate-300 hover:text-sky-400 hover:underline transition line-clamp-1">
          ${escapeHtml(item.title)}
        </a>
        ${(repostBadgeHtml || pencilBadgeHtml || item.item_index) ? `<div class="mt-1 flex flex-wrap items-center gap-1.5">${repostBadgeHtml}${pencilBadgeHtml}${item.item_index ? `<span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 text-[10px] font-mono" title="同篇多商品貼文">件 ${escapeHtml(item.item_index)}</span>` : ''}</div>` : ''}
      </td>
    `;
    fragment.appendChild(tr);
  });

  tbody.appendChild(fragment);
  initIcons(tbody);
}

function prevPage() {
  if (currentPage > 1) {
    currentPage--;
    renderArticlesTable();
  }
}

function nextPage() {
  const totalPages = Math.ceil(filteredItems.length / PAGE_SIZE);
  if (currentPage < totalPages) {
    currentPage++;
    renderArticlesTable();
  }
}

function exportCSV() {
  if (activeCategory === 'mini_compare') {
    exportMiniCompareCSV();
    return;
  }

  const targetCategory = getChartsCategory();
  const itemsToExport = activeCategory === 'history_stats'
    ? (rawData?.items || [])
        .filter(it => it.device_type === targetCategory && isDateInRange(it.date))
        .sort((a, b) => (b.date || '').localeCompare(a.date || '') || (b.id || '').localeCompare(a.id || ''))
    : filteredItems;

  if (!itemsToExport || itemsToExport.length === 0) {
    alert('目前無資料可匯出');
    return;
  }

  const includePencilCol = targetCategory === 'ipad_mini';
  const headers = [
    '狀態', '解析信心度', '行情統計採用', '品質疑慮', '日期', '地點', '類別', '系列', '機型', '容量',
    ...(includePencilCol ? ['Apple Pencil'] : []),
    '重PO次數', '重PO價差(NTD)',
    '售價(NTD)', '原文價格欄', '電池健康度', '保固狀態', '標題', '連結'
  ];
  const rows = itemsToExport.map(it => {
    const rInfo = getItemRepostInfo(it);
    return [
      it.status || '',
      it.quality_score ?? '',
      isMarketEligibleItem(it, targetCategory) ? '是' : '否',
      `"${(it.quality_flags || []).join('、').replace(/"/g, '""')}"`,
      it.date || '',
      it.location || '全國',
      it.device_type || '',
      it.series || '',
      it.model || '',
      it.capacity || '',
      ...(includePencilCol ? [`"${(hasApplePencil(it) ? (it.apple_pencil || 'Apple Pencil') : '').replace(/"/g, '""')}"`] : []),
      rInfo.isRepostChain ? `${rInfo.repostCount}/${rInfo.repostTotal}` : '',
      rInfo.hasRepostPriceChange ? rInfo.repostPriceChange : '',
      it.price || '',
      `"${(it.raw_price || '').replace(/"/g, '""')}"`,
      it.battery ? `${it.battery}%` : '',
      it.warranty && it.warranty !== '-' ? it.warranty : '未標示',
      `"${(it.title || '').replace(/"/g, '""')}"`,
      getItemUrl(it)
    ];
  });

  const csvContent = '\uFEFF' + [headers.join(','), ...rows.map(e => e.join(','))].join('\n');
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  const exportLabel = activeCategory === 'history_stats' ? `${targetCategory}_History` : targetCategory;
  a.download = `PTT_MacShop_${exportLabel}_Prices_${currentDateRange.startDate}_至_${currentDateRange.endDate}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

// ==========================================
// iPad mini Generational Comparison View
// ==========================================

const MINI_GEN_CONFIG = [
  {
    series: 'iPad mini 8',
    badge: '最新世代',
    subtitle: '持續收錄中',
    borderClass: 'border-rose-500/40',
    gradClass: 'to-rose-950/20',
    pillClass: 'bg-rose-500/20 text-rose-300 border-rose-500/30',
    accentClass: 'text-rose-300/80',
    specs: [
      { label: 'WiFi 128G', conn: 'WiFi', caps: ['128G'] },
      { label: 'WiFi 256G', conn: 'WiFi', caps: ['256G'] },
      { label: 'Cellular 版', conn: 'Cellular', caps: null }
    ],
    anchorCapLabel: '128G'
  },
  {
    series: 'iPad mini 7',
    badge: '現役主力 · A17 Pro',
    subtitle: '8GB RAM / Apple Intelligence',
    borderClass: 'border-amber-500/40',
    gradClass: 'to-amber-950/20',
    pillClass: 'bg-amber-500/20 text-amber-300 border-amber-500/30',
    accentClass: 'text-amber-300/80',
    specs: [
      { label: 'WiFi 128G', conn: 'WiFi', caps: ['128G'] },
      { label: 'WiFi 256G', conn: 'WiFi', caps: ['256G'] },
      { label: 'Cellular 版', conn: 'Cellular', caps: null }
    ],
    anchorCapLabel: '128G'
  },
  {
    series: 'iPad mini 6',
    badge: '甜點性價比 · A15',
    subtitle: '全面屏 Type-C / Pencil 2',
    borderClass: 'border-sky-500/40',
    gradClass: 'to-sky-950/20',
    pillClass: 'bg-sky-500/20 text-sky-300 border-sky-500/30',
    accentClass: 'text-sky-300/80',
    specs: [
      { label: 'WiFi 64G', conn: 'WiFi', caps: ['64G'] },
      { label: 'WiFi 256G', conn: 'WiFi', caps: ['256G'] },
      { label: 'Cellular 版', conn: 'Cellular', caps: null }
    ],
    anchorCapLabel: '64G'
  },
  {
    series: 'iPad mini 5',
    badge: '經典實用 · A12',
    subtitle: '全貼合螢幕 / Pencil 1',
    borderClass: 'border-emerald-500/40',
    gradClass: 'to-emerald-950/20',
    pillClass: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30',
    accentClass: 'text-emerald-300/80',
    specs: [
      { label: 'WiFi 64G', conn: 'WiFi', caps: ['64G'] },
      { label: 'WiFi 256G', conn: 'WiFi', caps: ['256G'] },
      { label: 'Cellular 版', conn: 'Cellular', caps: null }
    ],
    anchorCapLabel: '64G'
  },
  {
    series: 'iPad mini 4',
    badge: '入門閱讀 · A8',
    subtitle: '電子書 / 影音看盤',
    borderClass: 'border-purple-500/40',
    gradClass: 'to-purple-950/20',
    pillClass: 'bg-purple-500/20 text-purple-300 border-purple-500/30',
    accentClass: 'text-purple-300/80',
    specs: [
      { label: 'WiFi 16G~64G', conn: 'WiFi', caps: ['16G', '32G', '64G'] },
      { label: 'WiFi 128G', conn: 'WiFi', caps: ['128G'] },
      { label: 'Cellular 版', conn: 'Cellular', caps: null }
    ],
    anchorCapLabel: '全規格'
  }
];

function renderMiniCompareView() {
  if (!rawData || !rawData.items) return;

  const allSoldInDateRange = rawData.items.filter(it =>
    it.device_type === 'ipad_mini' &&
    it.status === '已售出' &&
    isDateInRange(it.date)
  );

  miniCompareItems = allSoldInDateRange.filter(it => isMarketEligibleItem(it, 'ipad_mini'));
  miniExcludedSoldCount = allSoldInDateRange.length - miniCompareItems.length;

  const dateBadge = document.getElementById('mini-compare-date-badge');
  if (dateBadge) {
    dateBadge.textContent = `區間 ${currentDateRange.startDate} ~ ${currentDateRange.endDate} · 有效成交 ${miniCompareItems.length} 筆 (已排除複核/無價 ${miniExcludedSoldCount} 筆)`;
  }

  updateMiniPriceChangeCount();
  updateMiniPencilCount();
  renderMiniGenOverviewCards();
  renderMiniCrossGenDiffCards();
  renderMiniCompareSummaryTable();
  applyMiniFilters();
}

function updateMiniPencilCount() {
  const countEl = document.getElementById('mini-pencil-count');
  if (!countEl) return;
  const pencilCount = miniCompareItems.filter(it => hasApplePencil(it)).length;
  countEl.textContent = `(${pencilCount.toLocaleString()} 筆附筆)`;
}

function updateMiniPriceChangeCount(favMap = null) {
  const countEl = document.getElementById('mini-price-change-count');
  if (!countEl) return;
  const resolvedFavMap = favMap || loadFavorites();
  let changedCount = 0;
  miniCompareItems.forEach(it => {
    if (getItemPriceChangeInfo(it, resolvedFavMap).hasAnyPriceChange) {
      changedCount++;
    }
  });
  countEl.textContent = changedCount > 0 ? `(${changedCount.toLocaleString()} 筆異動)` : '(0 筆)';
}

function formatStatRangeHtml(prices) {
  if (!prices || prices.length === 0) {
    return '<span class="text-slate-500 font-normal">尚無成交</span>';
  }
  const st = calculateStats(prices);
  if (st.count === 1) {
    return `<span class="text-amber-300 font-bold whitespace-nowrap">$${st.median.toLocaleString()}</span> <span class="text-[10px] text-slate-400 font-normal">(n=1)</span>`;
  }
  const rangeStr = st.p25 === st.p75
    ? `$${st.median.toLocaleString()}`
    : `$${st.p25.toLocaleString()}~$${st.p75.toLocaleString()}`;
  const colorClass = st.count < SPARSE_SAMPLE_THRESHOLD ? 'text-amber-300' : 'text-emerald-400';
  return `<span class="${colorClass} font-bold whitespace-nowrap">${rangeStr}</span> <span class="text-[10px] text-slate-400 font-normal">(n=${st.count})</span>`;
}

function renderMiniGenOverviewCards() {
  const grid = document.getElementById('mini-gen-cards-grid');
  if (!grid) return;

  grid.innerHTML = MINI_GEN_CONFIG.map(cfg => {
    const genItems = miniCompareItems.filter(it => it.series === cfg.series);
    const totalCount = genItems.length;
    const isSparse = totalCount > 0 && totalCount < SPARSE_SAMPLE_THRESHOLD;

    const specRows = cfg.specs.map(sp => {
      const matched = genItems.filter(it => {
        const conn = it.model && it.model.includes('Cellular') ? 'Cellular' : 'WiFi';
        if (conn !== sp.conn) return false;
        if (sp.caps && !sp.caps.includes(it.capacity)) return false;
        return true;
      });
      return `
        <div class="flex justify-between items-baseline gap-2 text-xs">
          <span class="text-slate-400 shrink-0">${escapeHtml(sp.label)}:</span>
          <span class="font-mono text-right">${formatStatRangeHtml(matched.map(m => m.price))}</span>
        </div>
      `;
    }).join('');

    const allStats = calculateStats(genItems.map(i => i.price));
    const anchorItems = cfg.series === 'iPad mini 4'
      ? genItems
      : genItems.filter(it => (!it.model || !it.model.includes('Cellular')) && it.capacity === cfg.anchorCapLabel);
    const anchorStat = calculateStats(anchorItems.map(i => i.price));
    const medVal = anchorStat.count > 0 ? anchorStat.median : allStats.median;
    const medLabel = anchorStat.count > 0 ? cfg.anchorCapLabel : '全規格';

    const countBadge = totalCount === 0
      ? '<span class="text-xs text-slate-500">成交 0 筆</span>'
      : isSparse
        ? `<span class="text-xs text-amber-300 font-medium">成交 ${totalCount} 筆 · 樣本少</span>`
        : `<span class="text-xs text-slate-300 font-medium">成交 ${totalCount} 筆</span>`;

    const dates = genItems.map(i => i.date).filter(Boolean).sort();
    const dateSpan = dates.length > 0 ? `${dates[0].slice(2, 7)}~${dates[dates.length - 1].slice(2, 7)}` : '無資料';

    return `
      <div onclick="filterMiniFromCard('${escapeHtml(cfg.series)}')" class="cursor-pointer p-5 rounded-2xl bg-gradient-to-b from-slate-900/90 ${cfg.gradClass} border ${cfg.borderClass} hover:brightness-110 shadow-sm relative overflow-hidden flex flex-col justify-between transition">
        <div>
          <div class="flex justify-between items-start gap-2">
            <span class="px-2 py-0.5 text-[11px] font-bold rounded-lg border ${cfg.pillClass}">${escapeHtml(cfg.badge)}</span>
            ${countBadge}
          </div>
          <h3 class="text-lg font-bold text-white mt-3 flex items-center gap-2">
            ${escapeHtml(cfg.series)}
          </h3>
          <p class="text-[11px] text-slate-400 mt-0.5">${escapeHtml(cfg.subtitle)} · ${escapeHtml(dateSpan)}</p>
          <div class="mt-3 space-y-1.5">
            ${specRows}
          </div>
        </div>
        <div class="mt-4 pt-3 border-t border-slate-800 text-[11px] ${cfg.accentClass} flex items-center justify-between">
          <span>中位數：<strong class="text-white font-mono">${medVal > 0 ? `$${medVal.toLocaleString()}` : '--'}</strong> (${escapeHtml(medLabel)})</span>
          <span class="text-slate-400">點選篩選 →</span>
        </div>
      </div>
    `;
  }).join('');
}

function filterMiniFromCard(series) {
  setMiniGenFilter(series);
  const el = document.getElementById('mini-transactions-section');
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderMiniCrossGenDiffCards() {
  const grid = document.getElementById('mini-diff-cards-grid');
  if (!grid) return;

  const comparisons = [
    {
      title: 'iPad mini 8 🆚 mini 7',
      borderClass: 'border-rose-500/25',
      textClass: 'text-rose-300',
      badgeClass: 'bg-rose-500/20 text-rose-300',
      priceClass: 'text-rose-400',
      newer: { series: 'iPad mini 8', conn: 'WiFi', cap: '128G', label: 'mini 8 128G' },
      older: { series: 'iPad mini 7', conn: 'WiFi', cap: '128G', label: 'mini 7 128G' },
      secondaryNewer: { series: 'iPad mini 8', conn: 'WiFi', cap: '256G', label: 'mini 8 256G' },
      secondaryOlder: { series: 'iPad mini 7', conn: 'WiFi', cap: '256G', label: 'mini 7 256G' }
    },
    {
      title: 'iPad mini 7 🆚 mini 6',
      borderClass: 'border-amber-500/25',
      textClass: 'text-amber-300',
      badgeClass: 'bg-amber-500/20 text-amber-300',
      priceClass: 'text-amber-400',
      newer: { series: 'iPad mini 7', conn: 'WiFi', cap: '128G', label: 'mini 7 128G' },
      older: { series: 'iPad mini 6', conn: 'WiFi', cap: '64G', label: 'mini 6 64G' },
      secondaryNewer: { series: 'iPad mini 7', conn: 'WiFi', cap: '256G', label: 'mini 7 256G' },
      secondaryOlder: { series: 'iPad mini 6', conn: 'WiFi', cap: '256G', label: 'mini 6 256G' }
    },
    {
      title: 'iPad mini 6 🆚 mini 5',
      borderClass: 'border-sky-500/25',
      textClass: 'text-sky-300',
      badgeClass: 'bg-sky-500/20 text-sky-300',
      priceClass: 'text-sky-400',
      newer: { series: 'iPad mini 6', conn: 'WiFi', cap: '64G', label: 'mini 6 64G' },
      older: { series: 'iPad mini 5', conn: 'WiFi', cap: '64G', label: 'mini 5 64G' },
      secondaryNewer: { series: 'iPad mini 6', conn: 'WiFi', cap: '256G', label: 'mini 6 256G' },
      secondaryOlder: { series: 'iPad mini 5', conn: 'WiFi', cap: '256G', label: 'mini 5 256G' }
    },
    {
      title: 'iPad mini 5 🆚 mini 4',
      borderClass: 'border-emerald-500/25',
      textClass: 'text-emerald-300',
      badgeClass: 'bg-emerald-500/20 text-emerald-300',
      priceClass: 'text-emerald-400',
      newer: { series: 'iPad mini 5', conn: 'WiFi', cap: '64G', label: 'mini 5 64G' },
      older: { series: 'iPad mini 4', conn: 'WiFi', cap: null, label: 'mini 4 WiFi' },
      secondaryNewer: { series: 'iPad mini 5', conn: 'WiFi', cap: null, label: 'mini 5 全WiFi' },
      secondaryOlder: { series: 'iPad mini 4', conn: 'WiFi', cap: null, label: 'mini 4 全WiFi' }
    }
  ];

  function getSpecStat(spec) {
    const matches = miniCompareItems.filter(it => {
      if (it.series !== spec.series) return false;
      const conn = it.model && it.model.includes('Cellular') ? 'Cellular' : 'WiFi';
      if (conn !== spec.conn) return false;
      if (spec.cap && it.capacity !== spec.cap) return false;
      return true;
    });
    return calculateStats(matches.map(m => m.price));
  }

  grid.innerHTML = comparisons.map(c => {
    const sNew = getSpecStat(c.newer);
    const sOld = getSpecStat(c.older);
    const sNew2 = getSpecStat(c.secondaryNewer);
    const sOld2 = getSpecStat(c.secondaryOlder);

    const hasPrimary = sNew.count > 0 && sOld.count > 0;
    const diff = hasPrimary ? sNew.median - sOld.median : null;
    const pct = hasPrimary && sOld.median > 0 ? Math.round((diff / sOld.median) * 1000) / 10 : null;
    const sign = diff !== null && diff >= 0 ? '+' : '';
    const isSparse = !hasPrimary || sNew.count < SPARSE_SAMPLE_THRESHOLD || sOld.count < SPARSE_SAMPLE_THRESHOLD;

    const primaryDetail = hasPrimary
      ? `• <strong>入門基準</strong>：${c.newer.label} ($${sNew.median.toLocaleString()}, n=${sNew.count}) vs ${c.older.label} ($${sOld.median.toLocaleString()}, n=${sOld.count})，價差 <strong>${sign}$${diff.toLocaleString()}</strong>。`
      : `• <strong>入門基準</strong>：所選區間樣本不足（${c.newer.label} n=${sNew.count} / ${c.older.label} n=${sOld.count}）。`;

    let secondaryDetail = '';
    if (sNew2.count > 0 && sOld2.count > 0) {
      const diff2 = sNew2.median - sOld2.median;
      const sign2 = diff2 >= 0 ? '+' : '';
      secondaryDetail = `<br>• <strong>進階對比</strong>：${c.secondaryNewer.label} ($${sNew2.median.toLocaleString()}, n=${sNew2.count}) vs ${c.secondaryOlder.label} ($${sOld2.median.toLocaleString()}, n=${sOld2.count})，價差 <strong>${sign2}$${diff2.toLocaleString()}</strong>。`;
    }

    return `
      <div class="p-4 rounded-xl bg-slate-800/60 border ${c.borderClass} flex flex-col justify-between">
        <div>
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold ${c.textClass}">${escapeHtml(c.title)}</span>
            <span class="px-2 py-0.5 text-[10px] font-bold rounded-full ${c.badgeClass}">${pct !== null ? `${sign}${pct}%` : '樣本不足'}</span>
          </div>
          <div class="mt-3 flex items-baseline gap-2">
            <span class="text-2xl font-black ${c.priceClass} font-mono tabular-nums">${diff !== null ? `${sign}NT$ ${diff.toLocaleString()}` : '--'}</span>
            ${isSparse ? '<span class="text-[10px] text-amber-300">⚠️ 樣本少</span>' : ''}
          </div>
        </div>
        <p class="text-xs text-slate-300 mt-2.5 leading-relaxed">
          ${primaryDetail}${secondaryDetail}
        </p>
      </div>
    `;
  }).join('');
}

function renderMiniCompareSummaryTable() {
  const tbody = document.getElementById('mini-compare-summary-tbody');
  if (!tbody) return;

  const groups = {};
  miniCompareItems.forEach(it => {
    const conn = it.model && it.model.includes('Cellular') ? 'Cellular' : 'WiFi';
    const cap = it.capacity || '未標示';
    const key = `${it.series}|${conn}|${cap}`;

    if (!groups[key]) {
      groups[key] = {
        series: it.series,
        conn,
        capacity: cap,
        prices: [],
        latest: null
      };
    }
    groups[key].prices.push(it.price);
    if (isNewerListing(it, groups[key].latest)) {
      groups[key].latest = { price: it.price, date: it.date, id: it.id, title: it.title || '', url: getItemUrl(it) };
    }
  });

  const groupStats = {};
  Object.keys(groups).forEach(k => {
    const g = groups[k];
    const st = calculateStats(g.prices);
    groupStats[k] = { ...g, ...st };
  });

  // Sort dynamically across all observed specs (so e.g. 1TB / 16G / 32G are never omitted)
  const genOrder = SERIES_ORDER_CONFIG.ipad_mini;
  const sortedKeys = Object.keys(groupStats).sort((a, b) => {
    const gA = groupStats[a];
    const gB = groupStats[b];
    const sDiff = (genOrder.indexOf(gA.series) >= 0 ? genOrder.indexOf(gA.series) : 99)
      - (genOrder.indexOf(gB.series) >= 0 ? genOrder.indexOf(gB.series) : 99);
    if (sDiff !== 0) return sDiff;
    if (gA.conn !== gB.conn) return gA.conn === 'WiFi' ? -1 : 1;
    return ALL_CAPACITY_ORDER.indexOf(gA.capacity) - ALL_CAPACITY_ORDER.indexOf(gB.capacity);
  });

  if (sortedKeys.length === 0) {
    tbody.innerHTML = `<tr><td colspan="9" class="py-8 text-center text-slate-500">所選時間區間內尚無 iPad mini 有效成交資料</td></tr>`;
    return;
  }

  // Previous generation comparable key mapping
  function getPrevGenCompareKey(series, conn, cap) {
    if (series === 'iPad mini 8') return `iPad mini 7|${conn}|${cap}`;
    if (series === 'iPad mini 7') return `iPad mini 6|${conn}|${cap === '128G' ? '64G' : cap}`;
    if (series === 'iPad mini 6') return `iPad mini 5|${conn}|${cap}`;
    if (series === 'iPad mini 5') return `iPad mini 4|${conn}|${cap === '256G' ? '128G' : cap}`;
    return null;
  }

  let html = '';
  sortedKeys.forEach(key => {
    const st = groupStats[key];
    const sBadgeClass = getSeriesBadgeClass(st.series);
    const connBadge = st.conn === 'Cellular'
      ? '<span class="px-1.5 py-0.5 text-[10px] rounded bg-sky-500/20 text-sky-300 border border-sky-500/30">Cellular</span>'
      : '<span class="px-1.5 py-0.5 text-[10px] rounded bg-slate-800 text-slate-400 border border-slate-700">WiFi</span>';

    const isSparse = st.count < SPARSE_SAMPLE_THRESHOLD;
    const countHtml = isSparse
      ? `<span class="text-amber-300 font-bold">${st.count} 筆</span><span class="text-[10px] text-amber-400/80 block">樣本偏少</span>`
      : `<span class="text-slate-200 font-bold">${st.count} 筆</span>`;

    let diffHtml = '<span class="text-slate-500">-</span>';
    const prevKey = getPrevGenCompareKey(st.series, st.conn, st.capacity);
    if (prevKey && groupStats[prevKey]) {
      const prevSt = groupStats[prevKey];
      const diffVal = st.median - prevSt.median;
      const pct = prevSt.median > 0 ? ((diffVal / prevSt.median) * 100).toFixed(1) : '0.0';
      const sign = diffVal >= 0 ? '+' : '';
      const color = diffVal >= 0 ? 'text-amber-400' : 'text-emerald-400';
      diffHtml = `<span class="${color} font-bold">${sign}NT$ ${diffVal.toLocaleString()}</span> <span class="text-[10px] text-slate-400 block">${sign}${pct}% vs ${escapeHtml(prevSt.series.replace('iPad ', ''))} ${escapeHtml(prevSt.capacity)}</span>`;
    }

    const latestText = st.latest
      ? `<a href="${escapeHtml(st.latest.url)}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" title="${escapeHtml(st.latest.title)}" class="hover:underline">NT$ ${st.latest.price.toLocaleString()} ↗ <span class="text-[10px] text-slate-500">(${escapeHtml(st.latest.date.slice(5))})</span></a>`
      : '-';

    const iqrText = st.count >= 3
      ? `NT$ ${st.p25.toLocaleString()} ~ ${st.p75.toLocaleString()}`
      : `<span class="text-slate-400">均價 $${st.avg.toLocaleString()}</span>`;

    html += `
      <tr class="hover:bg-slate-800/40 transition cursor-pointer" onclick="quickFilterMini('${escapeHtml(st.series)}', '${escapeHtml(st.capacity)}', '${escapeHtml(st.conn)}')">
        <td class="py-3 px-4 whitespace-nowrap">
          <span class="px-2 py-0.5 text-xs font-semibold rounded-lg border ${sBadgeClass}">${escapeHtml(st.series)}</span>
        </td>
        <td class="py-3 px-4 whitespace-nowrap">${connBadge}</td>
        <td class="py-3 px-4 font-bold text-white whitespace-nowrap">${escapeHtml(st.capacity)}</td>
        <td class="py-3 px-4 text-center whitespace-nowrap tabular-nums">${countHtml}</td>
        <td class="py-3 px-4 font-bold text-emerald-400 whitespace-nowrap tabular-nums">${latestText}</td>
        <td class="py-3 px-4 font-bold ${isSparse ? 'text-amber-300' : 'text-emerald-400'} whitespace-nowrap tabular-nums">NT$ ${st.median.toLocaleString()}</td>
        <td class="py-3 px-4 text-sky-300/90 whitespace-nowrap tabular-nums">${iqrText}</td>
        <td class="py-3 px-4 text-slate-300 whitespace-nowrap tabular-nums">NT$ ${st.min.toLocaleString()} ~ ${st.max.toLocaleString()}</td>
        <td class="py-3 px-4 whitespace-nowrap tabular-nums">${diffHtml}</td>
      </tr>
    `;
  });

  tbody.innerHTML = html;
}

function quickFilterMini(series, cap, conn) {
  setMiniGenFilter(series);
  const capEl = document.getElementById('mini-filter-cap');
  const connEl = document.getElementById('mini-filter-conn');
  if (capEl) capEl.value = cap;
  if (connEl) connEl.value = conn;
  applyMiniFilters();
  const el = document.getElementById('mini-transactions-section');
  if (el) el.scrollIntoView({ behavior: 'smooth' });
}

function setMiniGenFilter(gen) {
  miniCurrentFilters.gen = gen;
  document.querySelectorAll('#mini-gen-pills .mini-gen-btn').forEach(btn => {
    btn.className = btn.getAttribute('data-gen') === gen
      ? 'mini-gen-btn px-3 py-1 text-xs rounded-lg font-semibold bg-amber-500 text-slate-950 transition active:scale-95'
      : 'mini-gen-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:text-white transition active:scale-95';
  });
  applyMiniFilters();
}

const onMiniKeywordInput = debounce(() => applyMiniFilters(), 180);

function applyMiniFilters() {
  const connVal = document.getElementById('mini-filter-conn')?.value || 'ALL';
  const capVal = document.getElementById('mini-filter-cap')?.value || 'ALL';
  const priceChangeVal = document.getElementById('mini-filter-price-change')?.value || 'ALL';
  const pencilVal = document.getElementById('mini-filter-pencil')?.value || 'ALL';
  const sortVal = document.getElementById('mini-sort-order')?.value || 'date_desc';
  const kwVal = (document.getElementById('mini-filter-kw')?.value || '').trim().toLowerCase();

  miniCurrentFilters.conn = connVal;
  miniCurrentFilters.capacity = capVal;
  miniCurrentFilters.priceChange = priceChangeVal;
  miniCurrentFilters.pencil = pencilVal;
  miniCurrentFilters.sort = sortVal;
  miniCurrentFilters.keyword = kwVal;

  const favMap = loadFavorites();
  updateMiniPriceChangeCount(favMap);
  updateMiniPencilCount();

  let items = miniCompareItems.slice();

  if (miniCurrentFilters.gen !== 'ALL') {
    items = items.filter(it => it.series === miniCurrentFilters.gen);
  }
  if (connVal !== 'ALL') {
    items = connVal === 'Cellular'
      ? items.filter(it => it.model && it.model.includes('Cellular'))
      : items.filter(it => !it.model || !it.model.includes('Cellular'));
  }
  if (capVal !== 'ALL') {
    items = items.filter(it => it.capacity === capVal);
  }
  if (priceChangeVal !== 'ALL') {
    items = items.filter(it => matchesPriceChangeFilter(getItemPriceChangeInfo(it, favMap), priceChangeVal));
  }
  if (pencilVal === 'WITH_PENCIL') {
    items = items.filter(it => hasApplePencil(it));
  } else if (pencilVal === 'WITHOUT_PENCIL') {
    items = items.filter(it => !hasApplePencil(it));
  }
  if (kwVal) {
    const terms = kwVal.split(/\s+/).filter(Boolean);
    items = items.filter(it => {
      const pencilSearch = `${it.apple_pencil || ''} ${hasApplePencil(it) ? '附筆 apple pencil' : ''}`;
      const repostSearch = it.repost_total >= 2 ? '重po repost' : '';
      const textFields = `${it.title || ''} ${it.location || ''} ${it.model || ''} ${it.series || ''} ${it.capacity || ''} ${it.raw_price || ''} ${pencilSearch} ${repostSearch}`.toLowerCase();
      return terms.every(term => {
        if (/^\d{1,2}$/.test(term)) {
          return new RegExp(`(?<!\\d)${term}(?!\\d)`).test(`${it.title || ''} ${it.model || ''} ${it.series || ''}`.toLowerCase());
        }
        return textFields.includes(term);
      });
    });
  }

  if (sortVal === 'date_desc') {
    items.sort((a, b) => (b.date || '').localeCompare(a.date || '') || (b.id || '').localeCompare(a.id || ''));
  } else if (sortVal === 'price_asc') {
    items.sort((a, b) => (a.price || 0) - (b.price || 0));
  } else if (sortVal === 'price_desc') {
    items.sort((a, b) => (b.price || 0) - (a.price || 0));
  }

  miniFilteredItems = items;
  miniCurrentPage = 1;
  renderMiniTransactionsTable();
}

function resetMiniFilters() {
  miniCurrentFilters.gen = 'ALL';
  document.querySelectorAll('#mini-gen-pills .mini-gen-btn').forEach(btn => {
    btn.className = btn.getAttribute('data-gen') === 'ALL'
      ? 'mini-gen-btn px-3 py-1 text-xs rounded-lg font-semibold bg-amber-500 text-slate-950 transition active:scale-95'
      : 'mini-gen-btn px-3 py-1 text-xs rounded-lg font-medium bg-slate-800 text-slate-300 hover:text-white transition active:scale-95';
  });
  const connEl = document.getElementById('mini-filter-conn');
  const capEl = document.getElementById('mini-filter-cap');
  const priceChangeEl = document.getElementById('mini-filter-price-change');
  const pencilEl = document.getElementById('mini-filter-pencil');
  const sortEl = document.getElementById('mini-sort-order');
  const kwEl = document.getElementById('mini-filter-kw');
  if (connEl) connEl.value = 'ALL';
  if (capEl) capEl.value = 'ALL';
  if (priceChangeEl) priceChangeEl.value = 'ALL';
  if (pencilEl) pencilEl.value = 'ALL';
  if (sortEl) sortEl.value = 'date_desc';
  if (kwEl) kwEl.value = '';
  miniCurrentFilters.priceChange = 'ALL';
  miniCurrentFilters.pencil = 'ALL';
  applyMiniFilters();
}

function renderMiniTransactionsTable() {
  const tbody = document.getElementById('mini-transactions-tbody');
  const countEl = document.getElementById('mini-tx-count');
  if (countEl) countEl.textContent = miniFilteredItems.length.toLocaleString();

  const total = miniFilteredItems.length;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  miniCurrentPage = Math.min(miniCurrentPage, totalPages);

  const startIdx = (miniCurrentPage - 1) * PAGE_SIZE;
  const endIdx = Math.min(startIdx + PAGE_SIZE, total);
  const pageItems = miniFilteredItems.slice(startIdx, endIdx);

  const pStart = document.getElementById('mini-page-start');
  const pEnd = document.getElementById('mini-page-end');
  const pTotal = document.getElementById('mini-page-total');
  const pCur = document.getElementById('mini-page-current');
  const btnPrev = document.getElementById('mini-btn-prev');
  const btnNext = document.getElementById('mini-btn-next');

  if (pStart) pStart.textContent = total === 0 ? 0 : startIdx + 1;
  if (pEnd) pEnd.textContent = endIdx;
  if (pTotal) pTotal.textContent = total.toLocaleString();
  if (pCur) pCur.textContent = `${miniCurrentPage} / ${totalPages}`;
  if (btnPrev) btnPrev.disabled = miniCurrentPage <= 1;
  if (btnNext) btnNext.disabled = miniCurrentPage >= totalPages;

  if (!tbody) return;

  if (pageItems.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="py-12 text-center text-slate-500 text-xs">
          無符合條件的成交貼文，請嘗試放寬篩選條件或清除關鍵字。
        </td>
      </tr>
    `;
    return;
  }

  const favMap = loadFavorites();
  let html = '';
  pageItems.forEach(it => {
    const favKey = getFavKey(it);
    const isFav = Boolean(favMap[favKey]);
    const isCell = it.model && it.model.includes('Cellular');
    const connBadge = isCell
      ? '<span class="px-1.5 py-0.5 text-[10px] rounded bg-sky-500/20 text-sky-300 border border-sky-500/30">Cellular</span>'
      : '<span class="px-1.5 py-0.5 text-[10px] rounded bg-slate-800 text-slate-400 border border-slate-700">WiFi</span>';
    const sBadgeClass = getSeriesBadgeClass(it.series);
    const itemUrl = escapeHtml(getItemUrl(it));
    const rawPriceTip = it.raw_price ? `原文價格欄：${it.raw_price}` : '';
    const changeInfo = getItemPriceChangeInfo(it, favMap);
    const priceChangeBadgesHtml = buildPriceChangeBadgeHtml(changeInfo, { includeUnreadFav: true, includeTargetHit: true });
    const pencilBadgeHtml = buildApplePencilBadgeHtml(it);
    const repostBadgeHtml = buildRepostCountBadgeHtml(it, { linkPrev: true });

    html += `
      <tr class="hover:bg-slate-800/40 transition">
        <td class="py-3 px-3 text-center whitespace-nowrap">${buildFavoriteButtonHtml(favKey, isFav)}</td>
        <td class="py-3 px-4 font-mono text-slate-400 whitespace-nowrap text-xs">${escapeHtml(it.date)}</td>
        <td class="py-3 px-4 whitespace-nowrap">
          <span class="px-2 py-0.5 text-[11px] font-semibold rounded-lg border ${sBadgeClass}">${escapeHtml(it.series)}</span>
        </td>
        <td class="py-3 px-4 font-bold text-white whitespace-nowrap">${escapeHtml(it.capacity || '未標示')}</td>
        <td class="py-3 px-4 whitespace-nowrap">${connBadge}</td>
        <td class="py-3 px-4" title="${escapeHtml(rawPriceTip)}">
          <div class="text-sm font-black text-emerald-400 font-mono tabular-nums whitespace-nowrap">NT$ ${(it.price || 0).toLocaleString()}</div>
          ${priceChangeBadgesHtml ? `<div class="mt-1 flex flex-col items-start gap-1">${priceChangeBadgesHtml}</div>` : ''}
        </td>
        <td class="py-3 px-4 min-w-[12rem] max-w-md text-slate-200 font-normal">
          <a href="${itemUrl}" target="_blank" rel="noopener noreferrer" class="hover:text-amber-400 transition hover:underline line-clamp-1" title="${escapeHtml(it.title)}">
            ${escapeHtml(it.title)}
          </a>
          ${(repostBadgeHtml || pencilBadgeHtml || it.item_index) ? `<div class="mt-1 flex flex-wrap items-center gap-1.5">${repostBadgeHtml}${pencilBadgeHtml}${it.item_index ? `<span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 text-[10px] font-mono" title="同篇多商品貼文">件 ${escapeHtml(it.item_index)}</span>` : ''}</div>` : ''}
        </td>
        <td class="py-3 px-4 text-right whitespace-nowrap">
          <a href="${itemUrl}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 hover:text-white text-[11px] transition">
            前往原文 <i data-lucide="external-link" class="w-3 h-3 ml-1 text-slate-400"></i>
          </a>
        </td>
      </tr>
    `;
  });

  tbody.innerHTML = html;
  initIcons(tbody);
}

function prevMiniPage() {
  if (miniCurrentPage > 1) {
    miniCurrentPage--;
    renderMiniTransactionsTable();
  }
}

function nextMiniPage() {
  const totalPages = Math.ceil(miniFilteredItems.length / PAGE_SIZE);
  if (miniCurrentPage < totalPages) {
    miniCurrentPage++;
    renderMiniTransactionsTable();
  }
}

function exportMiniCompareCSV() {
  if (!miniFilteredItems || miniFilteredItems.length === 0) {
    alert('目前無成交資料可匯出');
    return;
  }

  const headers = ['成交日期', '世代', '型號規格', '容量', '連線版本', 'Apple Pencil', '重PO次數', '重PO價差(NTD)', '成交金額(NTD)', '原文價格欄', '文章標題', 'PTT原文網址'];
  const rows = miniFilteredItems.map(it => {
    const isCell = it.model && it.model.includes('Cellular');
    const pencilText = hasApplePencil(it) ? (it.apple_pencil || 'Apple Pencil') : '';
    const rInfo = getItemRepostInfo(it);
    return [
      it.date || '',
      it.series || '',
      it.model || '',
      it.capacity || '未標示',
      isCell ? 'Cellular' : 'WiFi',
      `"${pencilText.replace(/"/g, '""')}"`,
      rInfo.isRepostChain ? `${rInfo.repostCount}/${rInfo.repostTotal}` : '',
      rInfo.hasRepostPriceChange ? rInfo.repostPriceChange : '',
      it.price || '',
      `"${(it.raw_price || '').replace(/"/g, '""')}"`,
      `"${(it.title || '').replace(/"/g, '""')}"`,
      getItemUrl(it)
    ];
  });

  const csvContent = '\uFEFF' + [headers.join(','), ...rows.map(e => e.join(','))].join('\n');
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `PTT_MacShop_iPad_mini_成交清單_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

// ==========================================
// Unified Price-Change Snapshot & Resolution
// ==========================================

function getValidNumber(val) {
  return (typeof val === 'number' && Number.isFinite(val)) ? val : null;
}

function getDatasetVersion(data) {
  if (!data || typeof data !== 'object') return '';
  return String(data.generated_at || data.summary?.updated_at || '');
}

function loadPriceSnapshot() {
  try {
    const raw = localStorage.getItem(PRICE_SNAPSHOT_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object') return null;
    return {
      generated_at: typeof parsed.generated_at === 'string' ? parsed.generated_at : '',
      prices: (parsed.prices && typeof parsed.prices === 'object' && !Array.isArray(parsed.prices)) ? parsed.prices : {},
      changes: (parsed.changes && typeof parsed.changes === 'object' && !Array.isArray(parsed.changes)) ? parsed.changes : {}
    };
  } catch (e) {
    console.warn('Failed to load price snapshot from localStorage:', e);
    return null;
  }
}

function savePriceSnapshot(snapshot) {
  try {
    localStorage.setItem(PRICE_SNAPSHOT_STORAGE_KEY, JSON.stringify(snapshot));
    return true;
  } catch (e) {
    console.warn('Price snapshot exceeded localStorage quota or failed to save; retrying compact recent snapshot:', e);
    try {
      const cutoffDateObj = new Date();
      cutoffDateObj.setDate(cutoffDateObj.getDate() - 90);
      const cutoffDate = formatDate(cutoffDateObj);
      const compactPrices = {};
      if (rawData && Array.isArray(rawData.items)) {
        rawData.items.forEach(it => {
          const key = getFavKey(it);
          if (!key) return;
          const p = snapshot.prices[key];
          if (typeof p !== 'number') return;
          if ((it.date && it.date >= cutoffDate) || it.status !== '已售出' || snapshot.changes[key]) {
            compactPrices[key] = p;
          }
        });
      }
      localStorage.setItem(PRICE_SNAPSHOT_STORAGE_KEY, JSON.stringify({
        generated_at: snapshot.generated_at,
        prices: compactPrices,
        changes: snapshot.changes
      }));
      return true;
    } catch (innerErr) {
      console.warn('Compact price snapshot fallback also failed (using memory only):', innerErr);
      return false;
    }
  }
}

function syncPriceSnapshotWithDataset() {
  if (!rawData || !Array.isArray(rawData.items)) {
    _priceSnapshotState = { generated_at: '', prices: {}, changes: {} };
    return;
  }

  const datasetVersion = getDatasetVersion(rawData);
  const stored = loadPriceSnapshot();

  const currentPrices = {};
  rawData.items.forEach(it => {
    const key = getFavKey(it);
    if (!key) return;
    if (typeof it.price === 'number' && Number.isFinite(it.price) && it.price > 0) {
      currentPrices[key] = it.price;
    }
  });

  if (!stored) {
    _priceSnapshotState = {
      generated_at: datasetVersion,
      prices: currentPrices,
      changes: {}
    };
    savePriceSnapshot(_priceSnapshotState);
    return;
  }

  const isSameDatasetVersion = Boolean(datasetVersion) && stored.generated_at === datasetVersion;
  const nextChanges = {};

  Object.entries(currentPrices).forEach(([key, curPrice]) => {
    const prevSnapshotPrice = stored.prices[key];
    const existingChange = stored.changes[key];

    if (!isSameDatasetVersion && typeof prevSnapshotPrice === 'number' && Number.isFinite(prevSnapshotPrice) && prevSnapshotPrice !== curPrice) {
      const existingInit = existingChange ? getValidNumber(existingChange.i ?? existingChange.initialPrice) : null;
      nextChanges[key] = {
        p: prevSnapshotPrice,
        i: existingInit ?? prevSnapshotPrice,
        d: curPrice - prevSnapshotPrice
      };
    } else if (existingChange && typeof existingChange === 'object') {
      const prevP = getValidNumber(existingChange.p ?? existingChange.prevPrice);
      const initP = getValidNumber(existingChange.i ?? existingChange.initialPrice);
      if (prevP !== null && prevP !== curPrice) {
        nextChanges[key] = {
          p: prevP,
          i: initP ?? prevP,
          d: curPrice - prevP
        };
      }
    }
  });

  _priceSnapshotState = {
    generated_at: datasetVersion || stored.generated_at || '',
    prices: currentPrices,
    changes: nextChanges
  };

  if (!isSameDatasetVersion || Object.keys(stored.prices).length === 0) {
    savePriceSnapshot(_priceSnapshotState);
  }
}

function getItemPriceChangeInfo(item, favMap = null) {
  const repostInfo = getItemRepostInfo(item);
  const emptyResult = {
    hasPriceChange: false,
    hasAnyPriceChange: false,
    priceChange: null,
    prevPrice: null,
    initialPrice: null,
    direction: null,
    isPriceDrop: false,
    isPriceRise: false,
    source: null,
    backendPrevPrice: null,
    backendInitialPrice: null,
    backendPriceChange: null,
    backendChangeType: null,
    snapshotPrevPrice: null,
    isFavorited: false,
    favPriceChanged: false,
    favStatusChanged: false,
    hasUnreadFavChange: false,
    favTargetHit: false,
    favInitialPrice: null,
    favLastSeenPrice: null,
    ...repostInfo
  };

  if (!item) return emptyResult;

  const key = item.key || getFavKey(item);
  const currentPrice = getValidNumber(item.price !== undefined ? item.price : item.currentPrice);

  const rawBackendPrev = getValidNumber(item.prev_price);
  const rawBackendInit = getValidNumber(item.initial_price);
  const backendPrevPrice = (currentPrice !== null && rawBackendPrev !== null && rawBackendPrev !== currentPrice)
    ? rawBackendPrev
    : null;
  const rawBackendChange = getValidNumber(item.price_change);
  const backendPriceChange = backendPrevPrice !== null
    ? ((rawBackendChange !== null && rawBackendChange !== 0) ? rawBackendChange : (currentPrice - backendPrevPrice))
    : null;
  const backendInitialPrice = backendPrevPrice !== null
    ? ((rawBackendInit !== null && rawBackendInit !== currentPrice) ? rawBackendInit : backendPrevPrice)
    : null;
  const backendChangeType = backendPrevPrice !== null ? (item.price_change_type || 'db_history') : null;

  const snapEntry = key ? _priceSnapshotState.changes?.[key] : null;
  const rawSnapPrev = snapEntry ? getValidNumber(snapEntry.p ?? snapEntry.prevPrice) : null;
  const rawSnapInit = snapEntry ? getValidNumber(snapEntry.i ?? snapEntry.initialPrice) : null;
  const snapshotPrevPrice = (currentPrice !== null && rawSnapPrev !== null && rawSnapPrev !== currentPrice)
    ? rawSnapPrev
    : null;

  const resolvedFavMap = favMap || loadFavorites();
  const fav = key ? resolvedFavMap[key] : null;
  const isFavorited = Boolean(fav);
  const favInitialPrice = fav ? getValidNumber(fav.initialPrice) : null;
  const favLastSeenPrice = fav ? getValidNumber(fav.lastSeenPrice) : null;
  const favTargetPrice = fav ? getValidNumber(fav.targetPrice) : null;
  const favPriceChanged = Boolean(fav && fav.priceChanged);
  const favStatusChanged = Boolean(fav && fav.statusChanged);
  const hasUnreadFavChange = favPriceChanged || favStatusChanged;
  const favTargetHit = Boolean(favTargetPrice !== null && favTargetPrice > 0 && currentPrice !== null && currentPrice <= favTargetPrice);

  let prevPrice = null;
  let initialPrice = null;
  let priceChange = null;
  let source = null;

  if (backendPrevPrice !== null && backendPriceChange !== null && backendPriceChange !== 0) {
    prevPrice = backendPrevPrice;
    initialPrice = backendInitialPrice;
    priceChange = backendPriceChange;
    source = backendChangeType;
  } else if (snapshotPrevPrice !== null) {
    prevPrice = snapshotPrevPrice;
    initialPrice = (rawSnapInit !== null && rawSnapInit !== currentPrice) ? rawSnapInit : snapshotPrevPrice;
    priceChange = currentPrice - snapshotPrevPrice;
    source = 'snapshot';
  } else if (fav && currentPrice !== null) {
    const favRefPrice = (favPriceChanged && favLastSeenPrice !== null && favLastSeenPrice !== currentPrice)
      ? favLastSeenPrice
      : ((favInitialPrice !== null && favInitialPrice !== currentPrice) ? favInitialPrice : null);
    if (favRefPrice !== null) {
      prevPrice = favRefPrice;
      initialPrice = favInitialPrice ?? favRefPrice;
      priceChange = currentPrice - favRefPrice;
      source = 'favorite';
    }
  }

  const hasPriceChange = priceChange !== null && priceChange !== 0;
  const direction = hasPriceChange ? (priceChange < 0 ? 'drop' : 'rise') : null;
  const hasAnyPriceChange = hasPriceChange || repostInfo.hasRepostPriceChange;
  const isPriceDrop = direction === 'drop' || repostInfo.repostDirection === 'drop';
  const isPriceRise = direction === 'rise' || repostInfo.repostDirection === 'rise';

  return {
    hasPriceChange,
    hasAnyPriceChange,
    priceChange: hasPriceChange ? priceChange : null,
    prevPrice: hasPriceChange ? prevPrice : null,
    initialPrice: hasPriceChange ? initialPrice : null,
    direction,
    isPriceDrop,
    isPriceRise,
    source,
    backendPrevPrice,
    backendInitialPrice,
    backendPriceChange,
    backendChangeType,
    snapshotPrevPrice,
    isFavorited,
    favPriceChanged,
    favStatusChanged,
    hasUnreadFavChange,
    favTargetHit,
    favInitialPrice,
    favLastSeenPrice,
    ...repostInfo
  };
}

function getPriceChangeSourceLabel(source, prevPrice) {
  const prevStr = prevPrice !== null ? `$${Number(prevPrice).toLocaleString()}` : '';
  if (source === 'inline_drop') return `貼文原文標示價格調整（原 ${prevStr}）`;
  if (source === 'db_history') return `資料庫追蹤價格異動（前次紀錄 ${prevStr}）`;
  if (source === 'snapshot') return `相較上次造訪快取價格異動（上次 ${prevStr}）`;
  if (source === 'favorite') return `相較蒐藏紀錄價格異動（原 ${prevStr}）`;
  return prevStr ? `原價 ${prevStr}` : '';
}

function buildPriceChangeBadgeHtml(changeInfo, options = {}) {
  if (!changeInfo) return '';
  const { includeUnreadFav = true, includeTargetHit = false, includeRepost = true } = options;
  const parts = [];

  if (changeInfo.hasPriceChange && changeInfo.priceChange !== null && changeInfo.prevPrice !== null) {
    const isDrop = changeInfo.priceChange < 0;
    const badgeMod = isDrop ? 'fav-change-badge--drop' : 'fav-change-badge--rise';
    const icon = isDrop ? '📉' : '📈';
    const sign = isDrop ? '-' : '+';
    const absDiff = Math.abs(changeInfo.priceChange).toLocaleString();
    const prevStr = Number(changeInfo.prevPrice).toLocaleString();
    const title = getPriceChangeSourceLabel(changeInfo.source, changeInfo.prevPrice);
    parts.push(
      `<span class="fav-change-badge ${badgeMod}" title="${escapeHtml(title)}">${icon} ${sign}$${escapeHtml(absDiff)} (原 $${escapeHtml(prevStr)})</span>`
    );
  }

  if (includeRepost && changeInfo.hasRepostPriceChange) {
    parts.push(buildRepostPriceChangeBadgeHtml(changeInfo));
  }

  if (includeUnreadFav) {
    if (changeInfo.favPriceChanged) {
      const lastSeenTip = changeInfo.favLastSeenPrice !== null
        ? `蒐藏未讀：上次檢視為 $${Number(changeInfo.favLastSeenPrice).toLocaleString()}`
        : '蒐藏價格有未讀變動';
      parts.push(`<span class="fav-change-badge" title="${escapeHtml(lastSeenTip)}">🔔 價格變動</span>`);
    }
    if (changeInfo.favStatusChanged) {
      parts.push(`<span class="fav-change-badge fav-change-badge--status" title="蒐藏貼文售出狀態有未讀變動">🔔 狀態變動</span>`);
    }
  }

  if (includeTargetHit && changeInfo.favTargetHit) {
    parts.push(`<span class="fav-change-badge fav-change-badge--drop">🎯 達目標價</span>`);
  }

  return parts.join('');
}

// ==========================================
// Favorites ("我的蒐藏") Persistence & View
// ==========================================

function getFavKey(item) {
  if (!item || !item.id) return '';
  return `${item.id}::${item.item_index || ''}`;
}

function loadFavorites() {
  try {
    const raw = localStorage.getItem(FAVORITES_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      const map = {};
      parsed.forEach(entry => {
        if (entry && (entry.key || entry.id)) {
          const k = entry.key || getFavKey(entry);
          map[k] = { ...entry, key: k };
        }
      });
      return map;
    }
    if (parsed && typeof parsed === 'object') {
      return parsed;
    }
    return {};
  } catch (e) {
    console.warn('Failed to load favorites from localStorage:', e);
    return {};
  }
}

function saveFavorites(favMap) {
  try {
    localStorage.setItem(FAVORITES_STORAGE_KEY, JSON.stringify(favMap || {}));
  } catch (e) {
    console.warn('Failed to save favorites to localStorage:', e);
  }
}

function updateFavoritesBadge() {
  const badge = document.getElementById('tab-favorites-count');
  const unreadBadge = document.getElementById('tab-favorites-unread');
  const favMap = loadFavorites();
  const favList = Object.values(favMap);

  if (badge) {
    badge.textContent = favList.length.toLocaleString();
  }

  if (unreadBadge) {
    const unreadCount = favList.filter(f => f && (f.priceChanged || f.statusChanged)).length;
    if (unreadCount > 0) {
      unreadBadge.textContent = `${unreadCount.toLocaleString()} 異動`;
      unreadBadge.title = `${unreadCount.toLocaleString()} 筆蒐藏有未讀價格或狀態變動`;
      unreadBadge.classList.remove('hidden');
    } else {
      unreadBadge.textContent = '';
      unreadBadge.removeAttribute('title');
      unreadBadge.classList.add('hidden');
    }
  }
}

function getFavoriteEffectiveStatus(fav) {
  if (!fav) return '未知';
  if (fav.missingInDataset) {
    const st = fav.currentStatus || '';
    return UNAVAILABLE_STATUSES.has(st) ? st : UNAVAILABLE_FAVORITE_STATUS;
  }
  return fav.currentStatus || fav.initialStatus || '未知';
}

function isFavoriteUnavailable(fav) {
  if (!fav) return false;
  return Boolean(fav.missingInDataset) || UNAVAILABLE_STATUSES.has(getFavoriteEffectiveStatus(fav));
}

function syncFavoritesWithDataset() {
  const favMap = loadFavorites();
  const keys = Object.keys(favMap);
  if (keys.length === 0) {
    updateFavoritesBadge();
    return;
  }

  if (!rawData || !Array.isArray(rawData.items)) {
    updateFavoritesBadge();
    return;
  }

  const itemMap = new Map();
  rawData.items.forEach(it => {
    const k = getFavKey(it);
    if (k) itemMap.set(k, it);
  });

  keys.forEach(k => {
    const fav = favMap[k];
    if (!fav) return;
    const item = itemMap.get(k);
    if (item) {
      fav.currentPrice = item.price ?? null;
      fav.currentStatus = item.status || '';
      fav.priceChanged = fav.currentPrice !== fav.lastSeenPrice;
      fav.statusChanged = fav.currentStatus !== (fav.lastSeenStatus ?? '');
      fav.missingInDataset = false;
      fav.url = getItemUrl(item);
      if (item.title) fav.title = item.title;
      if (item.date) fav.date = item.date;
      if (item.location !== undefined) fav.location = item.location || '';
      if (item.battery !== undefined) fav.battery = item.battery ?? null;
      if (item.warranty !== undefined) fav.warranty = item.warranty || '';
      fav.has_apple_pencil = Boolean(item.has_apple_pencil);
      fav.apple_pencil = item.apple_pencil || null;
      fav.repost_count = item.repost_count ?? null;
      fav.repost_total = item.repost_total ?? null;
      fav.repost_prev_id = item.repost_prev_id ?? null;
      fav.repost_prev_date = item.repost_prev_date ?? null;
      fav.repost_prev_price = item.repost_prev_price ?? null;
      fav.repost_initial_price = item.repost_initial_price ?? null;
      fav.repost_price_change = item.repost_price_change ?? null;
    } else {
      fav.missingInDataset = true;
      fav.currentStatus = UNAVAILABLE_FAVORITE_STATUS;
      fav.statusChanged = fav.currentStatus !== (fav.lastSeenStatus ?? '');
    }
  });

  saveFavorites(favMap);
  updateFavoritesBadge();
}

function buildFavoriteButtonHtml(favKey, isFavorited) {
  const escapedKey = escapeHtml(favKey);
  const activeClass = isFavorited
    ? 'is-favorited text-rose-400 border-rose-500/40 bg-rose-500/15'
    : 'text-slate-400 border-slate-700/70 bg-slate-800/60 hover:text-rose-300 hover:border-rose-500/40';
  const fillAttr = isFavorited ? ' fill="currentColor"' : '';
  const title = isFavorited ? '從我的蒐藏移除' : '加入我的蒐藏';
  return `<button type="button" onclick="event.stopPropagation(); toggleFavorite('${escapedKey}')" data-fav-key="${escapedKey}" title="${title}" aria-pressed="${isFavorited ? 'true' : 'false'}" class="fav-toggle-btn inline-flex items-center justify-center w-8 h-8 rounded-lg border transition ${activeClass}"><i data-lucide="heart" class="w-4 h-4"${fillAttr}></i></button>`;
}

function syncFavoriteButtonsInDom(targetKey, isFavorited) {
  const buttons = document.querySelectorAll('.fav-toggle-btn[data-fav-key]');
  buttons.forEach(btn => {
    const key = btn.getAttribute('data-fav-key');
    if (targetKey !== null && key !== targetKey) return;
    btn.className = `fav-toggle-btn inline-flex items-center justify-center w-8 h-8 rounded-lg border transition ${
      isFavorited
        ? 'is-favorited text-rose-400 border-rose-500/40 bg-rose-500/15'
        : 'text-slate-400 border-slate-700/70 bg-slate-800/60 hover:text-rose-300 hover:border-rose-500/40'
    }`;
    btn.title = isFavorited ? '從我的蒐藏移除' : '加入我的蒐藏';
    btn.setAttribute('aria-pressed', isFavorited ? 'true' : 'false');
    btn.innerHTML = `<i data-lucide="heart" class="w-4 h-4"${isFavorited ? ' fill="currentColor"' : ''}></i>`;
    initIcons(btn);
  });
}

function toggleFavorite(favKey) {
  if (!favKey) return;
  const favMap = loadFavorites();
  let isNowFav = false;

  if (favMap[favKey]) {
    delete favMap[favKey];
    isNowFav = false;
  } else {
    const item = rawData && Array.isArray(rawData.items)
      ? rawData.items.find(it => getFavKey(it) === favKey)
      : null;
    if (!item) return;

    favMap[favKey] = {
      key: favKey,
      id: item.id,
      item_index: item.item_index || '',
      device_type: item.device_type || '',
      series: item.series || '',
      model: item.model || '',
      capacity: item.capacity || '',
      title: item.title || '',
      date: item.date || '',
      location: item.location || '',
      battery: item.battery ?? null,
      warranty: item.warranty || '',
      has_apple_pencil: Boolean(item.has_apple_pencil),
      apple_pencil: item.apple_pencil || null,
      repost_count: item.repost_count ?? null,
      repost_total: item.repost_total ?? null,
      repost_prev_id: item.repost_prev_id ?? null,
      repost_prev_date: item.repost_prev_date ?? null,
      repost_prev_price: item.repost_prev_price ?? null,
      repost_initial_price: item.repost_initial_price ?? null,
      repost_price_change: item.repost_price_change ?? null,
      url: getItemUrl(item),
      addedAt: new Date().toISOString(),
      initialPrice: item.price ?? null,
      initialStatus: item.status || '',
      lastSeenPrice: item.price ?? null,
      lastSeenStatus: item.status || '',
      currentPrice: item.price ?? null,
      currentStatus: item.status || '',
      priceChanged: false,
      statusChanged: false,
      note: '',
      targetPrice: null,
      missingInDataset: false
    };
    isNowFav = true;
  }

  saveFavorites(favMap);
  syncFavoriteButtonsInDom(favKey, isNowFav);
  updateFavoritesBadge();
  if (activeCategory === 'favorites') {
    renderFavoritesView();
  } else if (activeCategory === 'mini_compare') {
    updateMiniPriceChangeCount(favMap);
  } else {
    updateArticlesPriceChangeCount(favMap);
  }
}

function removeFavorite(favKey) {
  if (!favKey) return;
  const favMap = loadFavorites();
  if (!favMap[favKey]) return;
  delete favMap[favKey];
  saveFavorites(favMap);
  syncFavoriteButtonsInDom(favKey, false);
  updateFavoritesBadge();
  renderFavoritesView();
}

function updateFavoriteNote(favKey, note) {
  if (!favKey) return;
  const favMap = loadFavorites();
  if (!favMap[favKey]) return;
  favMap[favKey].note = String(note ?? '');
  saveFavorites(favMap);
}

function updateFavoriteTargetPrice(favKey, value) {
  if (!favKey) return;
  const favMap = loadFavorites();
  if (!favMap[favKey]) return;
  const trimmed = String(value ?? '').trim();
  const parsed = trimmed === '' ? null : Number(trimmed);
  favMap[favKey].targetPrice = (parsed !== null && Number.isFinite(parsed) && parsed > 0)
    ? Math.round(parsed)
    : null;
  saveFavorites(favMap);
  updateFavoritesBadge();
  renderFavoritesView();
}

function clearFavorites() {
  const favMap = loadFavorites();
  if (Object.keys(favMap).length === 0) return;
  if (!confirm('確定要清空所有蒐藏項目嗎？')) return;
  saveFavorites({});
  syncFavoriteButtonsInDom(null, false);
  updateFavoritesBadge();
  renderFavoritesView();
}

function markAllFavoritesSeen() {
  const favMap = loadFavorites();
  const keys = Object.keys(favMap);
  if (keys.length === 0) return;
  keys.forEach(k => {
    const fav = favMap[k];
    if (!fav) return;
    fav.lastSeenPrice = fav.currentPrice ?? null;
    fav.lastSeenStatus = getFavoriteEffectiveStatus(fav);
    fav.priceChanged = false;
    fav.statusChanged = false;
  });
  saveFavorites(favMap);
  updateFavoritesBadge();
  renderFavoritesView();
}

function isFavoritePriceDropOrTargetHit(fav) {
  const hasPriceDrop = fav.currentPrice !== null && fav.initialPrice !== null && fav.currentPrice < fav.initialPrice;
  const hasTargetHit = fav.targetPrice !== null && fav.targetPrice > 0 && fav.currentPrice !== null && fav.currentPrice <= fav.targetPrice;
  return hasPriceDrop || hasTargetHit;
}

function getDeviceTypeLabel(deviceType) {
  if (deviceType === 'iphone') return 'iPhone';
  if (deviceType === 'ipad_mini') return 'iPad mini';
  if (deviceType === 'ipad_pro') return 'iPad Pro';
  return deviceType || '其他';
}

function applyFavoritesFilters() {
  renderFavoritesView();
}

function renderFavoritesView() {
  const favMap = loadFavorites();
  const allFavs = Object.values(favMap);

  const totalEl = document.getElementById('fav-kpi-total');
  const activeEl = document.getElementById('fav-kpi-active');
  const dropEl = document.getElementById('fav-kpi-price-drop');
  const changedEl = document.getElementById('fav-kpi-status-changed');

  const activeCount = allFavs.filter(f => !isFavoriteUnavailable(f) && getFavoriteEffectiveStatus(f) === '販售中').length;
  const dropCount = allFavs.filter(f => isFavoritePriceDropOrTargetHit(f)).length;
  const changedCount = allFavs.filter(f => Boolean(f.priceChanged || f.statusChanged)).length;

  if (totalEl) totalEl.textContent = allFavs.length.toLocaleString();
  if (activeEl) activeEl.textContent = activeCount.toLocaleString();
  if (dropEl) dropEl.textContent = dropCount.toLocaleString();
  if (changedEl) changedEl.textContent = changedCount.toLocaleString();

  const statusFilter = document.getElementById('fav-filter-status')?.value || 'ALL';
  const deviceFilter = document.getElementById('fav-filter-device')?.value || 'ALL';
  const kwFilter = (document.getElementById('fav-filter-kw')?.value || '').trim().toLowerCase();
  const sortOrder = document.getElementById('fav-sort-order')?.value || 'added_desc';

  let filtered = allFavs.filter(fav => {
    const curStatus = getFavoriteEffectiveStatus(fav);
    const unavailable = isFavoriteUnavailable(fav);
    if (statusFilter === 'CHANGED') {
      if (!fav.priceChanged && !fav.statusChanged) return false;
    } else if (statusFilter === 'REPOST') {
      if (!getItemRepostInfo({ ...fav, price: fav.currentPrice }).isRepost) return false;
    } else if (statusFilter === 'UNAVAILABLE' || statusFilter === UNAVAILABLE_FAVORITE_STATUS) {
      if (!unavailable) return false;
    } else if (statusFilter === '販售中') {
      if (unavailable || curStatus !== '販售中') return false;
    } else if (statusFilter !== 'ALL' && curStatus !== statusFilter) {
      return false;
    }

    if (deviceFilter !== 'ALL' && fav.device_type !== deviceFilter) {
      return false;
    }

    if (kwFilter) {
      const pencilSearch = `${fav.apple_pencil || ''} ${hasApplePencil(fav) ? '附筆 apple pencil' : ''}`;
      const repostSearch = getItemRepostInfo({ ...fav, price: fav.currentPrice }).isRepostChain ? '重po repost' : '';
      const haystack = `${fav.title || ''} ${fav.model || ''} ${fav.series || ''} ${fav.capacity || ''} ${fav.location || ''} ${fav.note || ''} ${fav.id || ''} ${pencilSearch} ${repostSearch}`.toLowerCase();
      if (!haystack.includes(kwFilter)) return false;
    }

    return true;
  });

  filtered.sort((a, b) => {
    if (sortOrder === 'date_desc') {
      const cmp = (b.date || '').localeCompare(a.date || '');
      if (cmp !== 0) return cmp;
      return (b.addedAt || '').localeCompare(a.addedAt || '');
    }
    if (sortOrder === 'price_asc') {
      const pa = a.currentPrice ?? Number.MAX_SAFE_INTEGER;
      const pb = b.currentPrice ?? Number.MAX_SAFE_INTEGER;
      if (pa !== pb) return pa - pb;
      return (b.addedAt || '').localeCompare(a.addedAt || '');
    }
    if (sortOrder === 'price_desc') {
      const pa = a.currentPrice ?? -1;
      const pb = b.currentPrice ?? -1;
      if (pa !== pb) return pb - pa;
      return (b.addedAt || '').localeCompare(a.addedAt || '');
    }
    return (b.addedAt || '').localeCompare(a.addedAt || '');
  });

  const tbody = document.getElementById('favorites-tbody');
  const emptyEl = document.getElementById('fav-empty-state');
  if (!tbody) return;

  if (filtered.length === 0) {
    tbody.innerHTML = '';
    if (emptyEl) {
      emptyEl.classList.remove('hidden');
    } else {
      tbody.innerHTML = `
        <tr>
          <td colspan="8" class="py-10 text-center text-slate-500 text-sm">
            目前沒有符合條件的蒐藏項目
          </td>
        </tr>
      `;
    }
    return;
  }

  if (emptyEl) emptyEl.classList.add('hidden');

  const datasetItemMap = new Map();
  if (rawData && Array.isArray(rawData.items)) {
    rawData.items.forEach(it => {
      const k = getFavKey(it);
      if (k) datasetItemMap.set(k, it);
    });
  }

  let html = '';
  filtered.forEach(fav => {
    const favKey = fav.key || getFavKey(fav);
    const escapedKey = escapeHtml(favKey);
    const curStatus = getFavoriteEffectiveStatus(fav);
    const unavailable = isFavoriteUnavailable(fav);
    const curPrice = fav.currentPrice;
    const initPrice = fav.initialPrice;
    const datasetItem = datasetItemMap.get(favKey) || { id: fav.id, item_index: fav.item_index, price: curPrice };
    const mergedItem = {
      ...fav,
      price: curPrice,
      repost_count: fav.repost_count ?? datasetItem?.repost_count,
      repost_total: fav.repost_total ?? datasetItem?.repost_total,
      repost_prev_id: fav.repost_prev_id ?? datasetItem?.repost_prev_id,
      repost_prev_date: fav.repost_prev_date ?? datasetItem?.repost_prev_date,
      repost_prev_price: fav.repost_prev_price ?? datasetItem?.repost_prev_price,
      repost_initial_price: fav.repost_initial_price ?? datasetItem?.repost_initial_price,
      repost_price_change: fav.repost_price_change ?? datasetItem?.repost_price_change
    };
    const changeInfo = getItemPriceChangeInfo(datasetItem, favMap);
    const repostInfo = getItemRepostInfo(mergedItem);

    const { badgeClass, priceClass } = getStatusDisplayMeta(curStatus, unavailable);

    let changeBadgesHtml = '';
    if (fav.priceChanged) {
      changeBadgesHtml += `<span class="fav-change-badge">🔔 價格變動</span>`;
    }
    if (fav.statusChanged) {
      changeBadgesHtml += `<span class="fav-change-badge fav-change-badge--status">🔔 狀態變動</span>`;
    }
    if (fav.missingInDataset) {
      changeBadgesHtml += `<span class="inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold bg-slate-800 text-slate-400 border border-slate-700 whitespace-nowrap" title="此貼文已從目前資料集中移除（可能已刪文、404 或編輯為非販售文）">不在目前資料集</span>`;
    }

    const priceText = curPrice !== null && curPrice !== undefined
      ? `NT$ ${Number(curPrice).toLocaleString()}`
      : '面議/未標';

    let priceDiffHtml = '';
    if (curPrice !== null && initPrice !== null && curPrice !== initPrice) {
      const favDiffInfo = {
        hasPriceChange: true,
        priceChange: curPrice - initPrice,
        prevPrice: initPrice,
        source: 'favorite'
      };
      priceDiffHtml = `<div class="mt-1 flex flex-col items-start gap-1">${buildPriceChangeBadgeHtml(favDiffInfo, { includeUnreadFav: false, includeTargetHit: false, includeRepost: false })}</div>`;
      if (changeInfo.backendPrevPrice !== null && changeInfo.backendPrevPrice !== initPrice && changeInfo.backendPrevPrice !== curPrice) {
        priceDiffHtml += `<div class="mt-0.5 text-[10px] font-mono text-slate-400">原文/前次紀錄 $${Number(changeInfo.backendPrevPrice).toLocaleString()}</div>`;
      }
    } else if (changeInfo.hasPriceChange && changeInfo.source !== 'favorite') {
      priceDiffHtml = `<div class="mt-1 flex flex-col items-start gap-1">${buildPriceChangeBadgeHtml(changeInfo, { includeUnreadFav: false, includeTargetHit: false, includeRepost: false })}</div>`;
    }
    const repostPriceBadgeHtml = repostInfo.hasRepostPriceChange
      ? `<div class="mt-1">${buildRepostPriceChangeBadgeHtml(repostInfo)}</div>`
      : '';

    let targetHitHtml = '';
    if (fav.targetPrice !== null && fav.targetPrice > 0 && curPrice !== null && curPrice <= fav.targetPrice) {
      targetHitHtml = `<span class="fav-change-badge fav-change-badge--drop mt-1">🎯 達目標價</span>`;
    }

    const itemUrl = escapeHtml(fav.url || getItemUrl(fav));
    const deviceLabel = getDeviceTypeLabel(fav.device_type);
    const pencilBadgeHtml = buildApplePencilBadgeHtml({
      device_type: fav.device_type,
      has_apple_pencil: fav.has_apple_pencil ?? datasetItem?.has_apple_pencil,
      apple_pencil: fav.apple_pencil ?? datasetItem?.apple_pencil
    });
    const repostBadgeHtml = buildRepostCountBadgeHtml(mergedItem, { linkPrev: true });

    html += `
      <tr class="hover:bg-slate-800/40 transition">
        <td class="py-3 px-3 text-center whitespace-nowrap">
          <button type="button" onclick="removeFavorite('${escapedKey}')" title="移除蒐藏" class="inline-flex items-center justify-center w-8 h-8 rounded-lg border border-slate-700/70 bg-slate-800/60 text-slate-400 hover:text-rose-400 hover:border-rose-500/40 transition">
            <i data-lucide="trash-2" class="w-4 h-4"></i>
          </button>
        </td>
        <td class="py-3 px-4 font-mono text-slate-400 whitespace-nowrap text-xs">
          ${escapeHtml(fav.date || '-')}
        </td>
        <td class="py-3 px-4 whitespace-nowrap">
          <div class="text-[11px] text-slate-400">${escapeHtml(deviceLabel)}${fav.series ? ` · ${escapeHtml(fav.series)}` : ''}</div>
          <div class="font-medium text-slate-200">${escapeHtml(fav.model || '-')} <span class="ml-1 px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 font-mono text-[11px]">${escapeHtml(fav.capacity || '未標示')}</span></div>
        </td>
        <td class="py-3 px-4 max-w-xs">
          <a href="${itemUrl}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(fav.title || '')}" class="text-slate-200 hover:text-rose-300 hover:underline transition line-clamp-2">
            ${escapeHtml(fav.title || '(無標題)')}
          </a>
          ${(repostBadgeHtml || pencilBadgeHtml || fav.item_index) ? `<div class="mt-1 flex flex-wrap items-center gap-1.5">${repostBadgeHtml}${pencilBadgeHtml}${fav.item_index ? `<span class="inline-block px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 text-[10px] font-mono">件 ${escapeHtml(fav.item_index)}</span>` : ''}</div>` : ''}
        </td>
        <td class="py-3 px-4 font-mono tabular-nums whitespace-nowrap">
          <div class="${priceClass}">${priceText}</div>
          ${priceDiffHtml}
          ${repostPriceBadgeHtml}
          ${targetHitHtml}
        </td>
        <td class="py-3 px-4 whitespace-nowrap">
          <div class="flex flex-col items-start gap-1">
            <span class="px-2 py-0.5 rounded text-[11px] font-semibold ${badgeClass}">${escapeHtml(curStatus)}</span>
            ${changeBadgesHtml}
          </div>
        </td>
        <td class="py-3 px-3 whitespace-nowrap">
          <input type="number" min="0" step="500" value="${fav.targetPrice !== null && fav.targetPrice !== undefined ? fav.targetPrice : ''}" placeholder="目標價" onchange="updateFavoriteTargetPrice('${escapedKey}', this.value)" class="w-24 px-2 py-1 rounded-lg bg-slate-900/80 border border-slate-700 text-xs text-slate-200 font-mono focus:outline-none focus:border-rose-500" />
        </td>
        <td class="py-3 px-3 min-w-[160px]">
          <input type="text" value="${escapeHtml(fav.note || '')}" placeholder="新增備註..." onchange="updateFavoriteNote('${escapedKey}', this.value)" class="w-full px-2.5 py-1 rounded-lg bg-slate-900/80 border border-slate-700 text-xs text-slate-200 focus:outline-none focus:border-rose-500" />
        </td>
      </tr>
    `;
  });

  tbody.innerHTML = html;
  initIcons(tbody);
}

// Expose global functions to window for HTML event attributes
window.updateRecentData = updateRecentData;
window.setMiniGenFilter = setMiniGenFilter;
window.quickFilterMini = quickFilterMini;
window.filterMiniFromCard = filterMiniFromCard;
window.applyMiniFilters = applyMiniFilters;
window.onMiniKeywordInput = onMiniKeywordInput;
window.resetMiniFilters = resetMiniFilters;
window.prevMiniPage = prevMiniPage;
window.nextMiniPage = nextMiniPage;
window.exportMiniCompareCSV = exportMiniCompareCSV;
window.setDatePreset = setDatePreset;
window.onCustomDateChange = onCustomDateChange;
window.resetDateRange = resetDateRange;
window.switchCategory = switchCategory;
window.switchHistoryStatsCategory = switchHistoryStatsCategory;
window.goToStandardCategoryFromHistory = goToStandardCategoryFromHistory;
window.openMobileSidebar = openMobileSidebar;
window.closeMobileSidebar = closeMobileSidebar;
window.toggleMobileSidebar = toggleMobileSidebar;
window.setSeriesFilter = setSeriesFilter;
window.resetAllFilters = resetAllFilters;
window.applyFilters = applyFilters;
window.onKeywordInput = onKeywordInput;
window.toggleBargainFilter = toggleBargainFilter;
window.togglePencilFilter = togglePencilFilter;
window.togglePriceChangeQuickFilter = togglePriceChangeQuickFilter;
window.changeSort = changeSort;
window.prevPage = prevPage;
window.nextPage = nextPage;
window.exportCSV = exportCSV;
window.toggleSummarySort = toggleSummarySort;
window.initValuationCalculator = initValuationCalculator;
window.onCalcModelChange = onCalcModelChange;
window.onCalcBatteryInput = onCalcBatteryInput;
window.calculateValuation = calculateValuation;
window.applyCalculatorToFilters = applyCalculatorToFilters;
window.onTrendMetricChange = onTrendMetricChange;
window.renderGenerationGapChart = renderGenerationGapChart;
window.toggleFavorite = toggleFavorite;
window.removeFavorite = removeFavorite;
window.updateFavoriteNote = updateFavoriteNote;
window.updateFavoriteTargetPrice = updateFavoriteTargetPrice;
window.applyFavoritesFilters = applyFavoritesFilters;
window.clearFavorites = clearFavorites;
window.markAllFavoritesSeen = markAllFavoritesSeen;

document.addEventListener('DOMContentLoaded', () => {
  initSidebarNavigation();
  loadData();
});
