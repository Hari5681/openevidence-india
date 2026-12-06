'use strict';

const byId = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 3 });
const compact = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 });
const date = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC',
});
const dateLabel = (value) => value ? date.format(new Date(value)) + ' UTC' : 'Unavailable';
const form = byId('filter');
const detail = document.querySelector('.detail');
let selected;
let currentRows = [];
let displayedRows = [];
let activeRange = new URLSearchParams();
let request;
let chartWidth;
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

function reveal(node, distance = 5) {
  if (reducedMotion.matches) return;
  node.getAnimations().forEach((animation) => animation.cancel());
  node.animate([
    { opacity: 0.55, transform: 'translateY(' + distance + 'px)' },
    { opacity: 1, transform: 'translateY(0)' },
  ], { duration: 230, easing: 'ease-out' });
}

reducedMotion.addEventListener('change', (event) => {
  if (event.matches) {
    document.getAnimations().forEach((animation) => animation.cancel());
  }
});

async function readJson(url, signal) {
  const response = await fetch(url, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Request failed');
  return response.json();
}

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function formatValue(value, indicator) {
  return indicator.unit === '% of population' ? number.format(value) + '%' : number.format(value);
}

function renderCards(indicators) {
  byId('cards').replaceChildren(...indicators.map((indicator) => {
    const card = element('button', '');
    card.type = 'button';
    card.className = 'card';
    card.setAttribute('aria-pressed', 'false');
    card.setAttribute('aria-controls', 'detail-title');
    const latest = indicator.latest;
    const unit = indicator.unit === '% of population' ? 'of population' : indicator.unit;
    card.append(element('span', indicator.title),
      element('strong', latest ? formatValue(latest.value, indicator) : 'Unavailable'),
      element('small', latest ? unit + ' · ' + latest.year : 'No saved observations'));
    card.addEventListener('click', () => selectIndicator(indicator, card, true));
    return card;
  }));
}

function datasetUrl(indicator) {
  return '/api/v1/datasets/' + encodeURIComponent(indicator.dataset_id);
}

async function selectIndicator(indicator, card, moveFocus = false) {
  request?.abort();
  request = new AbortController();
  const signal = request.signal;
  selected = indicator;
  currentRows = [];
  renderRange([]);
  document.querySelectorAll('.card').forEach((item) => item.setAttribute('aria-pressed', String(item === card)));
  detail.hidden = false;
  byId('detail-title').textContent = indicator.title;
  byId('detail-meta').textContent = 'India · ' + indicator.unit + ' · ' + indicator.note;
  byId('publisher').textContent = indicator.publisher;
  byId('code').textContent = indicator.code;
  byId('unit').textContent = indicator.unit;
  byId('refreshed').textContent = dateLabel(indicator.refreshed_at);
  byId('snapshot').textContent = dateLabel(indicator.snapshot_date);
  byId('source-link').href = indicator.source_url;
  reveal(detail.querySelector('.detail-header'));
  reveal(detail.querySelector('.source'));
  form.reset();
  form.hidden = true;
  if (moveFocus) byId('detail-title').focus();
  const failed = indicator.refresh_failed_at;
  const warning = failed ? 'Latest refresh failed on ' + dateLabel(failed) + '. ' : '';
  if (!indicator.snapshot_id) {
    byId('detail-status').textContent = warning + 'No verified snapshot is available yet.';
    return;
  }
  byId('detail-status').textContent = 'Loading observations…';
  try {
    const response = await readJson(datasetUrl(indicator) + '/series?snapshot_id=' + indicator.snapshot_id, signal);
    if (signal.aborted) return;
    currentRows = response.observations;
    form.hidden = !currentRows.length;
    applyRange();
  } catch {
    if (!signal.aborted) {
      byId('detail-status').textContent = warning + 'Observations could not be loaded. Select this indicator to retry.';
    }
  }
}

function applyRange() {
  const start = form.elements.start.value;
  const end = form.elements.end.value;
  if (start && end && Number(start) > Number(end)) {
    byId('detail-status').textContent = 'From year must be before or equal to To year. The previous range is still shown.';
    return;
  }
  activeRange = new URLSearchParams({ snapshot_id: selected.snapshot_id });
  if (start) activeRange.set('start_year', start);
  if (end) activeRange.set('end_year', end);
  const rows = currentRows.filter((row) => (!start || row.year >= Number(start)) && (!end || row.year <= Number(end)));
  renderRange(rows);
  const failed = selected.refresh_failed_at;
  const warning = failed ? 'Latest refresh failed on ' + dateLabel(failed) + '. Showing the saved snapshot. ' : '';
  const summary = rows.length ? 'Showing ' + rows[0].year + '–' + rows.at(-1).year + '.'
    : 'No observations fall within this year range.';
  byId('detail-status').textContent = warning + summary;
}

function renderRange(rows) {
  displayedRows = rows;
  const hasRows = rows.length > 0;
  byId('trend').hidden = !hasRows;
  byId('table-section').hidden = !hasRows;
  byId('download').hidden = !hasRows;
  if (!hasRows) return;
  const scale = selected.unit === 'people' ? 'Population in people (M = million, B = billion).' : 'Unit: ' + selected.unit + '.';
  byId('chart-caption').textContent = scale + ' Gaps mark years with no published value.';
  byId('value-heading').textContent = 'Value (' + selected.unit + ')';
  byId('records').replaceChildren(...rows.map((row) => {
    const tr = document.createElement('tr');
    const th = element('th', row.year);
    th.scope = 'row';
    tr.append(th, element('td', row.value === null ? 'Missing' : formatValue(row.value, selected)));
    return tr;
  }));
  byId('download').href = datasetUrl(selected) + '/export.csv?' + activeRange;
  drawChart(true);
  reveal(byId('table-section'));
  reveal(byId('download'), 2);
}

function drawChart(animate = false) {
  if (!displayedRows.length) return;
  const container = byId('chart');
  const values = displayedRows.filter((row) => row.value !== null).map((row) => row.value);
  if (!values.length) {
    container.replaceChildren(element('p', 'The selected years have no published values to plot.'));
    return;
  }
  chartWidth = container.getBoundingClientRect().width;
  const width = Math.max(chartWidth, 230);
  const height = width < 520 ? 200 : 245;
  const left = 48;
  const right = width - 25;
  const bottom = height - 31;
  const top = 16;
  const first = displayedRows[0].year;
  const last = displayedRows.at(-1).year;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const margin = (max - min) * 0.07 || Math.abs(min) * 0.03 || 1;
  const low = Math.max(0, min - margin);
  const high = max + margin;
  const x = (year) => last === first ? (left + right) / 2 : left + (year - first) / (last - first) * (right - left);
  const y = (value) => bottom - (value - low) / (high - low) * (bottom - top);
  const add = (parent, tag, attrs, text) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  };
  container.replaceChildren();
  const svg = add(container, 'svg', {
    viewBox: '0 0 ' + width + ' ' + height, role: 'img',
    'aria-label': selected.title + ' trend from ' + first + ' to ' + last + '. Exact values appear in the table.',
  });
  for (let tick = 0; tick <= 4; tick++) {
    const value = low + (high - low) * tick / 4;
    const py = y(value);
    add(svg, 'line', { x1: left, x2: right, y1: py, y2: py, class: 'grid-line' });
    const label = selected.unit === 'people' ? compact.format(value)
      : Number(value.toFixed(2)) + (selected.unit.startsWith('%') ? '%' : '');
    add(svg, 'text', { x: left - 7, y: py + 4, 'text-anchor': 'end' }, label);
  }
  const steps = Math.min(last - first, width < 500 ? 3 : 5);
  for (let tick = 0; tick <= steps; tick++) {
    const year = steps ? Math.round(first + (last - first) * tick / steps) : first;
    add(svg, 'text', { x: x(year), y: bottom + 21, 'text-anchor': 'middle' }, year);
  }
  const series = add(svg, 'g', { class: animate ? 'trend-reveal' : 'trend-marks' });
  const line = add(series, 'path', { class: 'series-line' });
  let previous = null;
  let path = '';
  for (const { year, value } of displayedRows) {
    if (value === null) {
      previous = null;
      continue;
    }
    const px = x(year);
    const py = y(value);
    path += (previous === year - 1 ? 'L' : 'M') + px + ' ' + py + ' ';
    const point = add(series, 'circle', { cx: px, cy: py, r: 2.6 });
    const unit = selected.unit.startsWith('%') ? ' of population' : ' ' + selected.unit;
    add(point, 'title', {}, year + ' · ' + formatValue(value, selected) + unit);
    previous = year;
  }
  line.setAttribute('d', path);
}

async function loadDashboard() {
  byId('retry').hidden = true;
  byId('overview-status').textContent = 'Loading indicators…';
  try {
    const indicators = await readJson('/api/v1/india');
    renderCards(indicators);
    byId('overview-status').textContent = indicators.some((indicator) => indicator.latest)
      ? '' : 'No verified data has been loaded yet.';
    const firstAvailable = indicators.findIndex((indicator) => indicator.latest);
    const index = Math.max(0, firstAvailable);
    await selectIndicator(indicators[index], byId('cards').children[index]);
  } catch {
    byId('overview-status').textContent = 'The indicator list is currently unavailable.';
    byId('retry').hidden = false;
  }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  applyRange();
});
byId('reset-filter').addEventListener('click', () => {
  form.reset();
  applyRange();
});
byId('retry').addEventListener('click', loadDashboard);
new ResizeObserver(([entry]) => {
  if (entry.contentRect.width !== chartWidth) {
    chartWidth = entry.contentRect.width;
    drawChart();
  }
}).observe(byId('chart'));
loadDashboard();
