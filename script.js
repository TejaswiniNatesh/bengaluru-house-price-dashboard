/* ── Bengaluru House Dashboard — script.js ── */

const PALETTE = {
  blue:   ['#1D5FC4','#2563EB','#3B82F6','#60A5FA','#93C5FD','#BFDBFE'],
  mixed:  ['#1D5FC4','#7C3AED','#059669','#D97706','#DC2626','#0891B2'],
};

let RAW = null;         // full data from JSON
let FILTERED = null;    // after filter applied
let CHARTS = {};        // chart instances
let PAGE = 1;
const PER_PAGE = 15;

// ── Bootstrap ──────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('run-date').textContent =
    new Date().toLocaleDateString('en-IN', { day:'numeric', month:'short', year:'numeric' });

  fetch('house_data.json')
    .then(r => r.json())
    .then(data => {
      RAW = data;
      FILTERED = [...data.listings];
      init(data);
    })
    .catch(() => alert('house_data.json not found. Run: python analysis.py'));

  // Try loading model results
  fetch('model_results.json')
    .then(r => r.json())
    .then(m => populateMLPanel(m))
    .catch(() => {});

  // Event listeners
  document.getElementById('btn-apply').addEventListener('click', applyFilters);
  document.getElementById('btn-reset').addEventListener('click', resetFilters);
  document.getElementById('search-box').addEventListener('input', handleSearch);
});

// ── Init ───────────────────────────────────────────────────────────────────
function init(data) {
  // Badge
  if (data.meta?.real_data) {
    const b = document.getElementById('data-badge');
    b.textContent = '✅ Real Kaggle Data';
    b.className = 'badge badge-real';
  }

  populateKPIs(data.summary);
  populateLocationFilter(data.location_stats);
  renderAllCharts(data);
  renderTable(FILTERED);
}

// ── KPIs ───────────────────────────────────────────────────────────────────
function populateKPIs(s) {
  const kpis = [
    { label: 'Total Listings',    value: s.total_listings.toLocaleString('en-IN'), sub: 'properties' },
    { label: 'Average Price',     value: `₹${s.avg_price}L`,  sub: 'mean across all' },
    { label: 'Median Price',      value: `₹${s.median_price}L`, sub: 'mid-market price' },
    { label: 'Min Price',         value: `₹${s.min_price}L`,  sub: 'cheapest listing' },
    { label: 'Max Price',         value: `₹${s.max_price}L`,  sub: 'most expensive' },
    { label: 'Avg ₹/sqft',        value: `₹${parseInt(s.avg_ppsf).toLocaleString('en-IN')}`, sub: 'per sq ft' },
    { label: 'Locations',         value: s.locations,         sub: 'neighbourhoods' },
    { label: 'Avg BHK',           value: s.avg_bhk,           sub: 'configuration' },
  ];
  const grid = document.getElementById('kpi-grid');
  grid.innerHTML = kpis.map(k =>
    `<div class="kpi-item">
       <div class="kpi-label">${k.label}</div>
       <div class="kpi-value">${k.value}</div>
       <div class="kpi-sub">${k.sub}</div>
     </div>`
  ).join('');
}

// ── Location filter dropdown ───────────────────────────────────────────────
function populateLocationFilter(locStats) {
  const sel = document.getElementById('filter-location');
  locStats.forEach(l => {
    const o = document.createElement('option');
    o.value = l.location; o.textContent = l.location;
    sel.appendChild(o);
  });
}

// ── Charts ─────────────────────────────────────────────────────────────────
function renderAllCharts(data) {
  renderLocationChart(data.location_stats);
  renderPriceDistChart(data.price_dist);
  renderBHKChart(data.bhk_stats);
  renderSizeChart(data.size_stats);
  renderBathChart(data.bath_stats);
  if (data.society_stats?.length > 1) {
    renderSocietyChart(data.society_stats);
  } else {
    document.getElementById('soc-card').style.display = 'none';
  }
}

function makeChart(id, type, labels, datasets, options = {}) {
  const ctx = document.getElementById(id).getContext('2d');
  if (CHARTS[id]) CHARTS[id].destroy();
  CHARTS[id] = new Chart(ctx, {
    type,
    data: { labels, datasets },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: {
        legend: { display: options.legend ?? false,
          labels: { font: { family: 'DM Sans', size: 11 }, color: '#3D4F60', boxWidth: 12, padding: 12 }
        },
        tooltip: {
          backgroundColor: '#0F1923', titleFont: { family: 'DM Serif Display', size: 13 },
          bodyFont: { family: 'DM Sans', size: 11 }, padding: 10, cornerRadius: 6,
          callbacks: options.tooltipCallbacks || {},
        },
      },
      scales: options.scales || {},
      ...options.extra,
    }
  });
}

function renderLocationChart(locStats) {
  const top = locStats.slice(0, 15);
  makeChart('chart-location', 'bar',
    top.map(l => l.location),
    [{
      data: top.map(l => l.avg_price),
      backgroundColor: top.map((_, i) => `hsl(${220 - i*6},${70 - i*2}%,${40 + i*2}%)`),
      borderRadius: 5, borderSkipped: false,
    }],
    {
      tooltipCallbacks: { label: c => `Avg: ₹${c.raw}L · Listings: ${top[c.dataIndex].count}` },
      scales: {
        x: { ticks: { font: { family: 'DM Sans', size: 10 }, color: '#6B7F91', maxRotation: 35 }, grid: { display: false } },
        y: { ticks: { font: { family: 'DM Sans', size: 10 }, color: '#6B7F91',
                      callback: v => `₹${v}L` }, grid: { color: '#E2E8ED' } },
      }
    }
  );
}

function renderPriceDistChart(priceDist) {
  makeChart('chart-price-dist', 'bar',
    priceDist.map(p => p.range),
    [{
      data: priceDist.map(p => p.count),
      backgroundColor: PALETTE.blue[1] + 'CC',
      borderColor: PALETTE.blue[0],
      borderWidth: 1, borderRadius: 4, borderSkipped: false,
    }],
    {
      tooltipCallbacks: { label: c => `${c.raw} listings` },
      scales: {
        x: { ticks: { font: { family: 'DM Sans', size: 9 }, color: '#6B7F91', maxRotation: 40 }, grid: { display: false } },
        y: { ticks: { font: { family: 'DM Sans', size: 10 }, color: '#6B7F91' }, grid: { color: '#E2E8ED' } },
      }
    }
  );
}

function renderBHKChart(bhkStats) {
  makeChart('chart-bhk', 'bar',
    bhkStats.map(b => `${b.bhk} BHK`),
    [
      {
        label: 'Count', data: bhkStats.map(b => b.count),
        backgroundColor: PALETTE.blue[2] + 'BB', borderRadius: 4,
        yAxisID: 'y',
      },
      {
        label: 'Avg Price (₹L)', data: bhkStats.map(b => b.avg_price),
        type: 'line', borderColor: PALETTE.mixed[1],
        backgroundColor: 'transparent', borderWidth: 2,
        pointBackgroundColor: PALETTE.mixed[1], pointRadius: 4,
        yAxisID: 'y1',
      }
    ],
    {
      legend: true,
      tooltipCallbacks: {},
      scales: {
        x: { ticks: { font: { family: 'DM Sans', size: 10 }, color: '#6B7F91' }, grid: { display: false } },
        y:  { position: 'left',  ticks: { color: '#6B7F91', font: { size: 10 } }, grid: { color: '#E2E8ED' } },
        y1: { position: 'right', ticks: { color: PALETTE.mixed[1], font: { size: 10 }, callback: v => `₹${v}L` },
              grid: { display: false } },
      }
    }
  );
}

function renderSizeChart(sizeStats) {
  makeChart('chart-size', 'bar',
    sizeStats.map(s => s.range),
    [{
      data: sizeStats.map(s => s.avg_price),
      backgroundColor: PALETTE.mixed[2] + 'BB',
      borderColor: PALETTE.mixed[2], borderWidth: 1,
      borderRadius: 4, borderSkipped: false,
    }],
    {
      tooltipCallbacks: { label: c => `Avg: ₹${c.raw}L · Listings: ${sizeStats[c.dataIndex].count}` },
      scales: {
        x: { ticks: { font: { family: 'DM Sans', size: 9 }, color: '#6B7F91', maxRotation: 30 }, grid: { display: false } },
        y: { ticks: { font: { size: 10 }, color: '#6B7F91', callback: v => `₹${v}L` }, grid: { color: '#E2E8ED' } },
      }
    }
  );
}

function renderBathChart(bathStats) {
  makeChart('chart-bath', 'line',
    bathStats.map(b => `${b.bath} Bath`),
    [{
      data: bathStats.map(b => b.avg_price),
      borderColor: PALETTE.mixed[3], borderWidth: 2.5,
      backgroundColor: PALETTE.mixed[3] + '22',
      pointBackgroundColor: PALETTE.mixed[3], pointRadius: 5,
      fill: true, tension: 0.35,
    }],
    {
      tooltipCallbacks: { label: c => `Avg: ₹${c.raw}L · Listings: ${bathStats[c.dataIndex].count}` },
      scales: {
        x: { ticks: { font: { size: 10 }, color: '#6B7F91' }, grid: { display: false } },
        y: { ticks: { font: { size: 10 }, color: '#6B7F91', callback: v => `₹${v}L` }, grid: { color: '#E2E8ED' } },
      }
    }
  );
}

function renderSocietyChart(socStats) {
  makeChart('chart-society', 'doughnut',
    socStats.map(s => s.society_type),
    [{
      data: socStats.map(s => s.count),
      backgroundColor: PALETTE.mixed,
      borderWidth: 2, borderColor: '#fff',
      hoverOffset: 6,
    }],
    {
      legend: true,
      extra: { cutout: '60%' },
      tooltipCallbacks: { label: c => ` ${c.label}: ${c.raw} listings · Avg ₹${socStats[c.dataIndex].avg_price}L` }
    }
  );
}

// ── Stats helpers (compute from any listings array) ────────────────────────
function computeStats(listings) {
  // location_stats
  const locMap = {};
  listings.forEach(l => {
    if (!locMap[l.location]) locMap[l.location] = { sum: 0, count: 0 };
    locMap[l.location].sum += l.price;
    locMap[l.location].count++;
  });
  const location_stats = Object.entries(locMap)
    .map(([location, v]) => ({ location, avg_price: Math.round(v.sum / v.count), count: v.count }))
    .sort((a, b) => b.avg_price - a.avg_price);

  // bhk_stats
  const bhkMap = {};
  listings.forEach(l => {
    if (!bhkMap[l.bhk]) bhkMap[l.bhk] = { sum: 0, count: 0 };
    bhkMap[l.bhk].sum += l.price;
    bhkMap[l.bhk].count++;
  });
  const bhk_stats = Object.entries(bhkMap)
    .map(([bhk, v]) => ({ bhk: parseInt(bhk), avg_price: Math.round(v.sum / v.count), count: v.count }))
    .sort((a, b) => a.bhk - b.bhk);

  // bath_stats
  const bathMap = {};
  listings.forEach(l => {
    if (!bathMap[l.bath]) bathMap[l.bath] = { sum: 0, count: 0 };
    bathMap[l.bath].sum += l.price;
    bathMap[l.bath].count++;
  });
  const bath_stats = Object.entries(bathMap)
    .map(([bath, v]) => ({ bath: parseInt(bath), avg_price: Math.round(v.sum / v.count), count: v.count }))
    .sort((a, b) => a.bath - b.bath);

  // size_stats (buckets of 500 sqft)
  const sizeMap = {};
  listings.forEach(l => {
    const bucket = Math.floor(l.sqft / 500) * 500;
    const label = `${bucket}–${bucket + 500}`;
    if (!sizeMap[label]) sizeMap[label] = { sum: 0, count: 0, bucket };
    sizeMap[label].sum += l.price;
    sizeMap[label].count++;
  });
  const size_stats = Object.entries(sizeMap)
    .map(([range, v]) => ({ range, avg_price: Math.round(v.sum / v.count), count: v.count, bucket: v.bucket }))
    .sort((a, b) => a.bucket - b.bucket);

  // price_dist
  const prices = listings.map(l => l.price);
  const minP = Math.min(...prices), maxP = Math.max(...prices);
  const step = Math.ceil((maxP - minP) / 10 / 50) * 50 || 50;
  const distMap = {};
  listings.forEach(l => {
    const b = Math.floor((l.price - minP) / step) * step + minP;
    const label = `₹${b}–${b + step}L`;
    distMap[label] = (distMap[label] || 0) + 1;
  });
  const price_dist = Object.entries(distMap).map(([range, count]) => ({ range, count }));

  // society_stats
  const socMap = {};
  listings.forEach(l => {
    const t = l.society_type || 'Unknown';
    if (!socMap[t]) socMap[t] = { sum: 0, count: 0 };
    socMap[t].sum += l.price;
    socMap[t].count++;
  });
  const society_stats = Object.entries(socMap)
    .map(([society_type, v]) => ({ society_type, avg_price: Math.round(v.sum / v.count), count: v.count }))
    .sort((a, b) => b.count - a.count);

  return { location_stats, bhk_stats, bath_stats, size_stats, price_dist, society_stats };
}

// ── Filters ────────────────────────────────────────────────────────────────
function applyFilters() {
  if (!RAW) return;
  const loc  = document.getElementById('filter-location').value;
  const bhk  = document.getElementById('filter-bhk').value;
  const minP = parseFloat(document.getElementById('filter-min-price').value) || 0;
  const maxP = parseFloat(document.getElementById('filter-max-price').value) || Infinity;

  FILTERED = RAW.listings.filter(l =>
    (!loc  || l.location === loc) &&
    (!bhk  || l.bhk == bhk) &&
    l.price >= minP && l.price <= maxP
  );
  PAGE = 1;

  const stats = computeStats(FILTERED);
  renderAllCharts(stats);
  renderTable(FILTERED);
}

function resetFilters() {
  document.getElementById('filter-location').value  = '';
  document.getElementById('filter-bhk').value       = '';
  document.getElementById('filter-min-price').value = '';
  document.getElementById('filter-max-price').value = '';
  document.getElementById('search-box').value       = '';
  FILTERED = [...RAW.listings];
  PAGE = 1;
  renderAllCharts(RAW);
  renderTable(FILTERED);
}

function handleSearch() {
  const q = document.getElementById('search-box').value.trim().toLowerCase();
  const base = (document.getElementById('filter-location').value ||
                document.getElementById('filter-bhk').value ||
                document.getElementById('filter-min-price').value ||
                document.getElementById('filter-max-price').value)
    ? FILTERED : RAW.listings;

  const result = q ? base.filter(l => l.location.toLowerCase().includes(q)) : [...RAW.listings];
  PAGE = 1;
  renderTable(result);
}

// ── Table ──────────────────────────────────────────────────────────────────
function renderTable(data) {
  const total = data.length;
  const start = (PAGE - 1) * PER_PAGE;
  const slice = data.slice(start, start + PER_PAGE);

  document.getElementById('listing-count').textContent = `${total.toLocaleString('en-IN')} listings`;

  const tbody = document.getElementById('listings-body');
  tbody.innerHTML = slice.map((l, i) => `
    <tr>
      <td style="color:var(--ink-faint);font-size:.75rem">${start + i + 1}</td>
      <td class="loc-cell">${l.location}</td>
      <td><span class="bhk-pill">${l.bhk} BHK</span></td>
      <td>${parseInt(l.sqft).toLocaleString('en-IN')}</td>
      <td>${l.bath}</td>
      <td style="font-size:.77rem;color:var(--ink-mid)">${l.society_type || '—'}</td>
      <td class="price-cell">₹${l.price}</td>
      <td class="ppsf-cell">₹${parseInt(l.price_per_sqft).toLocaleString('en-IN')}</td>
    </tr>
  `).join('');

  renderPagination(total);
}

function renderPagination(total) {
  const totalPages = Math.ceil(total / PER_PAGE);
  const el = document.getElementById('pagination');
  if (totalPages <= 1) { el.innerHTML = ''; return; }

  const pages = [];
  pages.push(`<button ${PAGE===1?'disabled':''} onclick="changePage(${PAGE-1})">‹</button>`);

  for (let p = 1; p <= totalPages; p++) {
    if (p === 1 || p === totalPages || Math.abs(p - PAGE) <= 2) {
      pages.push(`<button class="${p===PAGE?'active':''}" onclick="changePage(${p})">${p}</button>`);
    } else if (Math.abs(p - PAGE) === 3) {
      pages.push(`<button disabled>…</button>`);
    }
  }

  pages.push(`<button ${PAGE===totalPages?'disabled':''} onclick="changePage(${PAGE+1})">›</button>`);
  el.innerHTML = pages.join('');
}

function changePage(p) {
  PAGE = p;
  renderTable(FILTERED);
  window.scrollTo({ top: document.querySelector('.listings-section').offsetTop - 80, behavior: 'smooth' });
}

// ── ML Panel ───────────────────────────────────────────────────────────────
function populateMLPanel(m) {
  document.getElementById('r2-val').textContent  = `${m.r2} (${(m.r2*100).toFixed(1)}%)`;
  document.getElementById('mae-val').textContent  = `₹${m.mae} L`;
  document.getElementById('rmse-val').textContent = `₹${m.rmse} L`;
  document.getElementById('cv-val').textContent   = `${m.cv_mean} ± ${m.cv_std}`;
}