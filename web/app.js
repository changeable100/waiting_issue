'use strict';

const $ = id => document.getElementById(id);
const fmt = (v, digits = 2) => (v == null || Number.isNaN(Number(v))) ? '无可用样本' : Number(v).toFixed(digits);
const pct = (v, digits = 1) => (v == null || Number.isNaN(Number(v))) ? '—' : `${(Number(v) * 100).toFixed(digits)}%`;
const ns = 'http://www.w3.org/2000/svg';

let latest = null;
let latestSandbox = null;
let scenarios = new Set();
let playTimer = null;

function svgEl(tag, attrs = {}, text) {
  const el = document.createElementNS(ns, tag);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
  if (text != null) el.textContent = text;
  return el;
}

// ==================== 顶部导航 ====================
document.querySelectorAll('.nav-tab').forEach(btn => {
  btn.addEventListener('click', () => {
    const target = btn.dataset.tab;
    document.querySelectorAll('.nav-tab').forEach(b => {
      b.classList.toggle('active', b === btn);
      b.setAttribute('aria-selected', String(b === btn));
    });
    document.querySelectorAll('.tab-panel').forEach(p => {
      p.classList.toggle('active', p.id === `tab-${target}`);
    });
    if (target === 'sandbox' && !latestSandbox) runSandbox();
    if (target === 'system') {
      loadSystemStatus();
      loadSchemes();
    }
  });
});

// ==================== 滑块与快捷场景 ====================
$('capacity-range').addEventListener('input', () => {
  $('capacity').value = $('capacity-range').value;
  markDirty();
});
$('capacity').addEventListener('input', () => {
  $('capacity-range').value = Math.max(4, Math.min(48, Number($('capacity').value) || 16));
  markDirty();
});

$('sb-speedup').addEventListener('input', () => { $('sb-speedup-val').textContent = `${$('sb-speedup').value}%`; });
$('sb-divert').addEventListener('input', () => { $('sb-divert-val').textContent = `${$('sb-divert').value}%`; });

function markDirty() {
  if (latest) {
    $('dirty-banner').hidden = false;
    $('status').textContent = '条件已修改，点绿色按钮刷新右侧结果。';
  }
}

document.querySelectorAll('.chip[data-preset]').forEach(btn => {
  btn.addEventListener('click', () => {
    const p = btn.dataset.preset;
    const map = {
      normal: ['weekday', 'clear', 'lunch', 'normal', 16],
      rain: ['weekday', 'rain', 'lunch', 'normal', 16],
      rain_exam: ['weekday', 'rain', 'dinner', 'exam', 16],
      tight: ['weekday', 'clear', 'lunch', 'normal', 8],
    }[p];
    if (!map) return;
    [$('day').value, $('weather').value, $('period').value, $('week').value, $('capacity').value] = map;
    $('capacity-range').value = map[4];
    latestSandbox = null;
    execute();
  });
});

// ==================== 格口状态回放 ====================
function stateAtTime(run, t) {
  let occ = 0, dq = 0, pq = 0;
  run.lockers.forEach(bank => {
    const pts = run.trace.filter(p => p.locker_id === bank.locker_id && p.time_min <= t + 1e-9);
    const last = pts.length ? pts[pts.length - 1] : {occupied: 0, delivery_queue: 0, pickup_queue: 0};
    occ += last.occupied;
    dq += last.delivery_queue;
    pq += last.pickup_queue;
  });
  return {occ, dq, pq};
}

function renderLockerGrid(run, capacity, t) {
  const {occ, dq, pq} = stateAtTime(run, t);
  $('playback-time').textContent = `第 ${t.toFixed(1)} 分钟`;
  $('snap-occ').textContent = `${occ} / ${capacity}`;
  $('snap-dq').textContent = dq;
  $('snap-pq').textContent = pq;

  const grid = $('locker-grid');
  const displayCap = Math.min(capacity, 64);
  if (grid.childElementCount !== displayCap) {
    grid.replaceChildren();
    for (let i = 0; i < displayCap; i++) {
      const cell = document.createElement('div');
      cell.className = 'cell';
      cell.textContent = String(i + 1);
      grid.append(cell);
    }
  }
  const scaledOcc = capacity <= 64 ? occ : Math.round((occ / capacity) * displayCap);
  const isFull = occ >= capacity;
  Array.from(grid.children).forEach((cell, idx) => {
    cell.className = 'cell' + (idx < scaledOcc ? (isFull ? ' full-alert' : ' occupied') : '');
  });
}

function stopPlayback() {
  if (playTimer) {
    clearInterval(playTimer);
    playTimer = null;
    $('play-btn').textContent = '▶ 播放过程';
  }
}

$('time-scrubber').addEventListener('input', () => {
  if (!latest) return;
  stopPlayback();
  renderLockerGrid(latest.single_run, latest.settings.capacity, Number($('time-scrubber').value));
});

$('play-btn').addEventListener('click', () => {
  if (!latest) return;
  if (playTimer) { stopPlayback(); return; }
  const maxT = Math.ceil(latest.single_run.drain_complete_min);
  let cur = Number($('time-scrubber').value);
  if (cur >= maxT) cur = 0;
  $('play-btn').textContent = '⏸ 暂停回放';
  playTimer = setInterval(() => {
    cur += 2.0;
    if (cur >= maxT) { cur = maxT; stopPlayback(); }
    $('time-scrubber').value = cur;
    renderLockerGrid(latest.single_run, latest.settings.capacity, cur);
  }, 85);
});

// ==================== 占用与排队双曲线 ====================
function drawOccupancy(run, capacity) {
  const width = 700, height = 225, left = 40, right = 18, top = 18, bottom = 32;
  const end = Math.max(run.horizon_min, run.drain_complete_min, 1);
  const maxQ = Math.max(...run.trace.map(p => p.delivery_queue), 0);
  const yMax = Math.max(capacity, maxQ, 1) * 1.08;
  const x = t => left + (t / end) * (width - left - right);
  const y = n => height - bottom - (n / yMax) * (height - top - bottom);

  const svg = svgEl('svg', {viewBox: `0 0 ${width} ${height}`});
  for (let i = 0; i <= 4; i++) {
    const n = (yMax * i) / 4;
    svg.append(svgEl('line', {x1: left, y1: y(n), x2: width - right, y2: y(n), stroke: '#e9efeb'}));
    svg.append(svgEl('text', {x: left - 8, y: y(n) + 4, 'text-anchor': 'end'}, n.toFixed(0)));
    const t = (end * i) / 4;
    svg.append(svgEl('text', {x: x(t), y: height - 12, 'text-anchor': 'middle'}, `${t.toFixed(0)}分`));
  }
  svg.append(svgEl('line', {x1: x(run.horizon_min), x2: x(run.horizon_min), y1: top, y2: height - bottom, stroke: '#9aaea8', 'stroke-dasharray': '4 4'}));
  svg.append(svgEl('line', {x1: left, x2: width - right, y1: y(capacity), y2: y(capacity), stroke: '#cf9b47', 'stroke-dasharray': '5 4'}));

  run.lockers.forEach(bank => {
    const pts = run.trace.filter(p => p.locker_id === bank.locker_id);
    let occPath = `M ${x(0)} ${y(0)}`;
    let qPath = `M ${x(0)} ${y(0)}`;
    pts.forEach(p => {
      occPath += ` H ${x(p.time_min)} V ${y(p.occupied)}`;
      qPath += ` H ${x(p.time_min)} V ${y(p.delivery_queue)}`;
    });
    occPath += ` H ${x(end)}`;
    qPath += ` H ${x(end)}`;
    svg.append(svgEl('path', {d: occPath, fill: 'none', stroke: '#0f766e', 'stroke-width': 2.3, 'stroke-linejoin': 'round'}));
    if (maxQ > 0) {
      svg.append(svgEl('path', {d: qPath, fill: 'none', stroke: '#dc2626', 'stroke-width': 1.8, 'stroke-dasharray': '4 2', 'stroke-linejoin': 'round'}));
    }
  });
  $('occupancy-chart').replaceChildren(svg);
  $('trace-context').textContent = `首轮共 ${run.orders.length} 份外卖 · 高峰窗口 ${run.horizon_min} 分钟 · 全部取走于第 ${run.drain_complete_min.toFixed(1)} 分钟`;
}

function setMetric(valId, unitId, rawVal, digits = 2) {
  const missing = rawVal == null || Number.isNaN(Number(rawVal));
  $(valId).textContent = missing ? '无可用样本' : Number(rawVal).toFixed(digits);
  $(unitId).hidden = missing;
}

function showResult(result) {
  const {settings: s, prediction: p, single_run: run, operations: ops, meta} = result;
  const fullFrac = ops ? ops.full_time_fraction : (p.lockers[0]?.full_time_fraction ?? 0);
  const utilFrac = ops ? ops.utilization : (p.lockers[0]?.utilization ?? 0);

  // 一句话大字结论横幅
  const v = ops?.verdict || {
    level: fullFrac > 0.5 ? 'danger' : (fullFrac > 0.2 ? 'warn' : 'good'),
    badge: fullFrac > 0.5 ? '易爆仓' : (fullFrac > 0.2 ? '偏挤' : '顺畅'),
    headline: fullFrac > 0.5 ? '柜子很容易塞满爆仓，建议分流或扩容' : '当前时段整体运行可控',
    advice: '可切到「02 治堵决策沙盘」查看催取提速与邻柜分流效果。',
  };
  const banner = $('verdict-banner');
  banner.className = `verdict-banner ${v.level}`;
  $('verdict-badge').textContent = v.badge;
  $('verdict-headline').textContent = v.headline;
  $('verdict-advice').textContent = v.advice;

  $('result-context').textContent = `${s.scenario_label} ｜ 主柜 ${s.capacity} 格 ｜ 模拟 ${s.replications} 轮（种子 ${s.seed}）`;
  $('dirty-banner').hidden = true;
  if (meta) {
    $('meta-strip').hidden = false;
    $('meta-cache').textContent = meta.cache_status;
    $('meta-ms').textContent = meta.elapsed_ms;
    $('meta-param').textContent = meta.param_version;
  }

  // 4 张大字主卡片（去掉含步行的总延迟）
  setMetric('kpi-full', 'kpi-full-unit', fullFrac * 100, 1);
  $('kpi-util-sub').textContent = `平均格口利用率 ${(utilFrac * 100).toFixed(1)}%`;
  setMetric('deposit', 'deposit-unit', p.metrics.deposit_wait_min.mean, 2);
  setMetric('pickup', 'pickup-unit', p.metrics.student_queue_wait_min.mean, 2);

  if (ops) {
    setMetric('kpi-overflow', 'kpi-overflow-unit', ops.overflow_rate * 100, 1);
    $('kpi-overflow-sub').textContent = `等超 ${ops.patience_min} 分钟约 ${ops.overflow_orders_mean} 份 / 次高峰（共约 ${ops.avg_orders_per_peak} 份）`;
  } else {
    $('kpi-overflow').textContent = '—';
    $('kpi-overflow-unit').hidden = true;
    $('kpi-overflow-sub').textContent = '请使用 Start_System.cmd 开启溢流风险计算';
  }

  // 12 段分时段红黄绿拥堵预警条
  const tlGrid = $('timeline-grid');
  if (ops && ops.timeline && ops.timeline.length) {
    $('peak-summary').textContent = ops.peak_window_summary;
    tlGrid.replaceChildren();
    ops.timeline.forEach(item => {
      const cell = document.createElement('div');
      cell.className = `t-cell ${item.level}`;
      cell.innerHTML = `
        <div class="t-time">${item.label}</div>
        <div class="t-status">${item.status_text}</div>
        <div class="t-detail">满柜 ${(item.full_prob * 100).toFixed(0)}% · 等 ${item.deposit_wait_mean_min.toFixed(1)}分</div>`;
      tlGrid.append(cell);
    });
  } else {
    $('peak-summary').textContent = '轻量演示模式下不提供分时段预警，请启动正式 Flask 服务。';
    tlGrid.innerHTML = '<p class="empty">请使用 Start_System.cmd 启动完整服务</p>';
  }

  // 格口回放 & 双曲线
  stopPlayback();
  const maxT = Math.max(run.horizon_min, Math.ceil(run.drain_complete_min));
  $('time-scrubber').max = maxT;
  const initT = Math.min(maxT, Math.round(run.horizon_min * 0.45));
  $('time-scrubber').value = initT;
  renderLockerGrid(run, s.capacity, initT);
  drawOccupancy(run, s.capacity);

  // 分位数分布
  const rows = [
    ['骑手存餐等待 (投递等待)', p.metrics.deposit_wait_min],
    ['学生扫码排队 (操作排队)', p.metrics.student_queue_wait_min],
    ['两类排队合计 (总排队)', p.metrics.total_queue_wait_min],
  ];
  const maxP90 = Math.max(...rows.map(([, d]) => d.p90 ?? 0), 0.01);
  $('wait-chart').replaceChildren();
  rows.forEach(([label, d]) => {
    const row = document.createElement('div'); row.className = 'wait-row';
    const p90Text = d.p90 == null ? '无可用样本' : `九成订单 ≤ ${fmt(d.p90)} 分钟 (P90)`;
    row.innerHTML = `
      <div class="wait-label"><span>${label}</span><span>${p90Text}</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${((d.p90 ?? 0) / maxP90 * 100).toFixed(1)}%"></div></div>
      <div class="dist-detail">平均 ${fmt(d.mean)} · 中位数(P50) ${fmt(d.p50)} · P95 ${fmt(d.p95)} 分钟</div>`;
    $('wait-chart').append(row);
  });

  // 后台占格说明（把含步行总延迟退居折叠区）
  const holdMean = p.metrics.arrival_to_pickup_min.mean;
  $('bg-holding-note').textContent = `后台模型内部参数：单份外卖从到柜至被取走的平均占格全周期约 ${fmt(holdMean)} 分钟（含通知、学生步行与开柜操作，仅用于计算格口何时腾空，不作为面向学生的排队等待指标）。`;
  $('provenance').textContent = `参数来源：${p.provenance}。${p.warnings.join(' ')}`;
  $('download').disabled = false;
}

async function execute(event) {
  event?.preventDefault();
  if (!$('simulation-form').reportValidity()) return;
  const scenario_id = ['day', 'weather', 'period', 'week'].map(id => $(id).value).join('_');
  $('error').hidden = true;
  if (scenarios.size && !scenarios.has(scenario_id)) {
    $('error').textContent = '所选场景暂无可用参数（不静默降级）。';
    $('error').hidden = false;
    return;
  }
  const payload = {
    scenario_id,
    capacity: Number($('capacity').value),
    replications: Number($('replications').value),
    seed: Number($('seed').value),
    patience_min: Number($('patience').value),
  };
  $('fields').disabled = true;
  $('download').disabled = true;
  $('results').setAttribute('aria-busy', 'true');
  $('run-button').textContent = '正在预测…';
  $('status').textContent = '正在调用后端计算爆仓与溢流风险…';
  try {
    const response = await fetch('/api/simulate', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || '预测请求未完成');
    latest = result;
    showResult(result);
    $('status').textContent = result.meta
      ? `预测完成（缓存 ${result.meta.cache_status}，耗时 ${result.meta.elapsed_ms} ms）。`
      : '预测完成。';
  } catch (err) {
    $('error').textContent = `运行失败：${err.message}`;
    $('error').hidden = false;
    $('status').textContent = latest ? '保留上次成功结果。' : '暂无结果，请重试。';
    $('download').disabled = !latest;
  } finally {
    $('fields').disabled = false;
    $('results').setAttribute('aria-busy', 'false');
    $('run-button').textContent = '开始预测爆仓风险 ↗';
  }
}

$('simulation-form').addEventListener('submit', e => {
  latestSandbox = null;
  execute(e);
});
$('simulation-form').addEventListener('change', markDirty);

$('download').addEventListener('click', () => {
  if (!latest) return;
  const blob = new Blob([JSON.stringify(latest, null, 2)], {type: 'application/json;charset=utf-8'});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `locker-risk-${latest.settings.scenario_id}-c${latest.settings.capacity}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

// ==================== TAB 2: 治堵决策沙盘 ====================
function renderBarList(containerId, rows, maxVal, colorClass = '') {
  const wrap = $(containerId);
  wrap.replaceChildren();
  rows.forEach(r => {
    const fullPct = r.full_time_fraction * 100;
    const widthPct = Math.max(2, (fullPct / Math.max(maxVal, 1)) * 100).toFixed(1);
    const barCls = fullPct >= 50 ? 'coral' : (fullPct >= 20 ? 'amber' : colorClass);
    const item = document.createElement('div');
    item.className = 'wait-row';
    item.innerHTML = `
      <div class="wait-label">
        <span>${r.label}</span>
        <span>塞满概率 <strong>${fullPct.toFixed(1)}%</strong> · 存餐等 ${r.deposit_wait_mean_min.toFixed(2)} 分</span>
      </div>
      <div class="bar-track"><div class="bar-fill ${barCls}" style="width:${widthPct}%"></div></div>
      <div class="dist-detail">外卖放地上风险：${(r.overflow_rate * 100).toFixed(1)}%（约 ${r.overflow_orders_mean} 份/高峰） · 格口利用率 ${(r.utilization * 100).toFixed(1)}%</div>`;
    wrap.append(item);
  });
}

function renderSandbox(data) {
  const s = data.settings;
  $('sandbox-context').textContent = `当前推演场景：${s.scenario_label} ｜ 主柜 ${s.capacity} 格 ｜ 催取提速 ${s.speedup_pct}% ｜ 邻柜分流 ${s.divert_pct}%（${s.divert_mode_label} → 隔壁 B 柜 ${s.aux_capacity} 格）`;

  $('sb-soft-headline').textContent = data.soft_vs_hard.headline;
  $('sb-div-headline').textContent = data.diversion.headline;

  const allFulls = [
    ...data.soft_vs_hard.soft_sweep.map(x => x.full_time_fraction * 100),
    ...data.soft_vs_hard.hard_sweep.map(x => x.full_time_fraction * 100),
  ];
  const maxFull = Math.max(...allFulls, 10);
  renderBarList('sb-soft-bars', data.soft_vs_hard.soft_sweep, maxFull);
  renderBarList('sb-hard-bars', data.soft_vs_hard.hard_sweep, maxFull);

  // 邻柜分流前后 A/B 柜对比卡片
  const b = data.diversion.before;
  const a = data.diversion.after;
  $('sb-diversion-cards').innerHTML = `
    <div class="div-card">
      <h4>分流前：主柜 A 独自硬扛 <span class="term">(${s.capacity} 格)</span></h4>
      <div class="div-kv"><span>柜子塞满概率</span><strong class="text-danger">${pct(b.full_time_fraction)}</strong></div>
      <div class="div-kv"><span>骑手存餐要等</span><strong>${fmt(b.deposit_wait_mean_min)} 分钟</strong></div>
      <div class="div-kv"><span>外卖放地上风险</span><strong class="text-danger">${pct(b.overflow_rate)}（约 ${b.overflow_orders_mean} 份）</strong></div>
      <div class="div-kv"><span>格口平均利用率</span><strong>${pct(b.utilization)}</strong></div>
    </div>
    <div class="div-card highlight">
      <h4>分流后：主柜 A 压力大减 <span class="term">(保留 ${a.primary.orders_mean} 份)</span></h4>
      <div class="div-kv"><span>柜子塞满概率</span><strong style="color:#0f766e">${pct(a.primary.full_time_fraction)}</strong></div>
      <div class="div-kv"><span>骑手存餐要等</span><strong>${fmt(a.primary.deposit_wait_mean_min)} 分钟</strong></div>
      <div class="div-kv"><span>外卖放地上风险</span><strong>${pct(a.primary.overflow_rate)}（约 ${a.primary.overflow_orders_mean} 份）</strong></div>
      <div class="div-kv"><span>格口平均利用率</span><strong>${pct(a.primary.utilization)}</strong></div>
    </div>
    <div class="div-card">
      <h4>隔壁 B 柜分担接流 <span class="term">(${s.aux_capacity} 格 · 分担 ${a.auxiliary.orders_mean} 份)</span></h4>
      <div class="div-kv"><span>隔壁 B 柜塞满概率</span><strong>${pct(a.auxiliary.full_time_fraction)}</strong></div>
      <div class="div-kv"><span>B 柜骑手存餐等待</span><strong>${fmt(a.auxiliary.deposit_wait_mean_min)} 分钟</strong></div>
      <div class="div-kv"><span>两柜合并放地上风险</span><strong style="color:#0f766e">${pct(a.overall_overflow_rate)}（约 ${a.overall_overflow_orders_mean} 份）</strong></div>
      <div class="div-kv"><span>B 柜平均利用率</span><strong>${pct(a.auxiliary.utilization)}</strong></div>
    </div>`;

  // 4 场景抗压红绿灯体检表
  const tbody = $('sb-stress-table').querySelector('tbody');
  tbody.replaceChildren();
  (data.stress_matrix || []).forEach(row => {
    const tr = document.createElement('tr');
    const bPill = `<span class="pill pill-${row.before.level}">${row.before.badge}</span>`;
    const aPill = `<span class="pill pill-${row.after.level}">${row.after.badge}</span>`;
    tr.innerHTML = `
      <td><strong>${row.title}</strong><div class="dist-detail">${row.desc}</div></td>
      <td>${bPill}</td>
      <td>塞满 <strong>${pct(row.before.full_time_fraction)}</strong> · 等 ${fmt(row.before.deposit_wait_mean_min)} 分 · 放地上 ${pct(row.before.overflow_rate)}</td>
      <td>${aPill}</td>
      <td>塞满 <strong>${pct(row.after.full_time_fraction)}</strong> · 等 ${fmt(row.after.deposit_wait_mean_min)} 分 · 放地上 ${pct(row.after.overflow_rate)}</td>`;
    tbody.append(tr);
  });
}

async function runSandbox() {
  const btn = $('run-sandbox-btn');
  btn.disabled = true;
  btn.textContent = '沙盘推演中…';
  try {
    const payload = {
      scenario_id: ['day', 'weather', 'period', 'week'].map(id => $(id).value).join('_'),
      capacity: Number($('capacity').value),
      replications: Math.min(Number($('replications').value), 12),
      seed: Number($('seed').value),
      patience_min: Number($('patience').value),
      speedup_pct: Number($('sb-speedup').value),
      divert_pct: Number($('sb-divert').value),
      divert_mode: $('sb-mode').value,
      aux_capacity: Number($('sb-aux-cap').value),
    };
    const res = await fetch('/api/v1/governance-sandbox', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '沙盘计算失败');
    latestSandbox = data;
    renderSandbox(data);
  } catch (err) {
    $('sb-soft-headline').textContent = `沙盘推演失败：${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = '刷新沙盘推演 ↗';
  }
}
$('run-sandbox-btn').addEventListener('click', runSandbox);

// ==================== TAB 4: 方案契约与系统监控 ====================
async function loadSchemes() {
  const tbody = $('schemes-table').querySelector('tbody');
  try {
    const res = await fetch('/api/v1/optimization-schemes');
    if (res.status === 404) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty">请启动 Start_System.cmd 开启正式 Flask 服务。</td></tr>';
      return;
    }
    const data = await res.json();
    $('schemes-version-pill').textContent = `${data.is_placeholder ? '契约占位样例' : '正式输出'} · ${data.file_version || ''}`;
    $('schemes-version-pill').className = `pill ${data.is_placeholder ? 'pill-amber' : 'pill-teal'}`;
    $('schemes-objective').textContent = `${data.scenario_label || ''}：${data.objective_definition || ''}`;
    tbody.replaceChildren();
    (data.schemes || []).forEach(sc => {
      const tr = document.createElement('tr');
      if (sc.tag === 'baseline') tr.className = 'highlight-row';
      const m = sc.metrics || {};
      const c = sc.config || {};
      tr.innerHTML = `
        <td><strong>${sc.scheme_name}</strong><div class="dist-detail"><code>${sc.scheme_id}</code></div></td>
        <td>${c.locker_count} 柜 × ${c.capacity_per_locker} 格 / ${c.pickup_servers} 终端</td>
        <td><strong>${fmt(m.deposit_wait_mean_min)}</strong> 分</td>
        <td>${fmt(m.student_queue_wait_mean_min)} 分</td>
        <td>${pct(m.utilization)}</td>
        <td>${pct(m.full_time_fraction)}</td>
        <td>${sc.vs_baseline || '—'}<div class="dist-detail">${sc.cost_note || ''}</div></td>`;
      tbody.append(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty">加载失败：${err.message}</td></tr>`;
  }
}

async function loadSystemStatus() {
  try {
    const res = await fetch('/api/v1/system-status');
    if (res.status === 404) {
      $('service-pill').innerHTML = '<i></i> 轻量演示模式';
      return;
    }
    const data = await res.json();
    $('service-pill').innerHTML = '<i></i> Flask v1 在线';
    const c = data.cache || {};
    $('sys-hit-rate').textContent = ((c.hit_rate || 0) * 100).toFixed(1);
    $('sys-cache-detail').textContent = `命中 ${c.hits || 0} / 未命中 ${c.misses || 0}（已缓存 ${c.entries || 0} 条）`;
    $('sys-scenarios').textContent = data.scenario_count ?? '—';
    $('sys-reg-src').textContent = `目录：${data.registry_source || '—'}`;
    $('sys-timeout').textContent = data.limits?.timeout_sec ?? '—';
    $('sys-concurrency').textContent = `并发上限 ${data.limits?.max_concurrency ?? '—'} · 重复上限 ${data.limits?.max_replications ?? '—'}`;
    $('sys-opt-state').textContent = data.optimization_feed?.is_placeholder ? '契约占位就绪' : '已接入正式结果';
    $('sys-opt-ver').textContent = data.optimization_feed?.file_version || '—';
    $('sys-versions').textContent = `模型：${data.model_version} ｜ 参数：${data.registry_version}`;

    const rtBody = $('route-table').querySelector('tbody');
    rtBody.replaceChildren();
    (data.route_mapping || []).forEach(r => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td><code>${r.legacy}</code></td><td><code>${r.v1}</code></td><td>${r.purpose}</td>`;
      rtBody.append(tr);
    });

    const tb = $('team-board');
    tb.replaceChildren();
    (data.team_board || []).forEach(m => {
      const card = document.createElement('div'); card.className = 'team-card';
      card.innerHTML = `
        <div class="team-head">
          <strong>${m.member} · ${m.module}</strong>
          <span class="pill ${m.member === '王泽宇' ? 'pill-teal' : 'pill-gray'}">${m.branch}</span>
        </div>
        <p class="muted">${m.state}</p>`;
      tb.append(card);
    });
  } catch (_) {
    $('service-pill').innerHTML = '<i></i> 服务离线';
  }
}
$('refresh-status-btn').addEventListener('click', () => { loadSystemStatus(); loadSchemes(); });

// ==================== 初始化 ====================
(async () => {
  try {
    const res = await fetch('/api/scenarios');
    if (!res.ok) throw new Error('无法载入场景目录');
    const data = await res.json();
    scenarios = new Set((data.scenarios || []).map(s => s.id));
    await Promise.all([execute(), loadSystemStatus()]);
  } catch (err) {
    $('status').textContent = '本地服务未连接';
    $('error').textContent = `${err.message}，请先双击 Start_System.cmd 启动服务。`;
    $('error').hidden = false;
    $('results').setAttribute('aria-busy', 'false');
  }
})();
