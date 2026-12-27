'use strict';

const $ = id => document.getElementById(id);
const fmt = v => (v == null || Number.isNaN(Number(v))) ? '无可用样本' : Number(v).toFixed(2);
const pct = (v, d = 1) => `${((Number(v) || 0) * 100).toFixed(d)}%`;

const TITLES = {
  predict: '校园外卖柜 · 爆仓预警',
  schemes: '治堵沙盘 · 软催取与分流',
  status: '服务状态与接口联调',
};

document.querySelectorAll('.wx-tab').forEach(btn => {
  btn.addEventListener('click', () => {
    const key = btn.dataset.mp;
    document.querySelectorAll('.wx-tab').forEach(b => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.mp-page').forEach(p => p.classList.toggle('active', p.id === `mp-${key}`));
    $('wx-title').textContent = TITLES[key];
    if (key === 'schemes') runMobileSandbox();
    if (key === 'status') loadStatus();
  });
});

document.querySelectorAll('.mp-chip').forEach(btn => {
  btn.addEventListener('click', () => {
    const map = {
      normal: ['weekday', 'clear', 'lunch', 'normal', 16],
      rain: ['weekday', 'rain', 'lunch', 'normal', 16],
      exam: ['weekday', 'rain', 'dinner', 'exam', 16],
      tight: ['weekday', 'clear', 'lunch', 'normal', 8],
    }[btn.dataset.preset];
    if (!map) return;
    [$('m-day').value, $('m-weather').value, $('m-period').value, $('m-week').value, $('m-cap').value] = map;
    runPredict();
  });
});

$('m-sp').addEventListener('input', () => { $('m-sp-val').textContent = `${$('m-sp').value}%`; });
$('m-dv').addEventListener('input', () => { $('m-dv-val').textContent = `${$('m-dv').value}%`; });

async function runPredict() {
  const btn = $('m-run');
  btn.disabled = true;
  btn.textContent = '预测中…';
  $('m-err').hidden = true;
  try {
    const payload = {
      scenario_id: ['m-day', 'm-weather', 'm-period', 'm-week'].map(id => $(id).value).join('_'),
      capacity: Number($('m-cap').value),
      replications: Number($('m-reps').value),
      seed: 42,
      patience_min: Number($('m-patience').value),
    };
    const res = await fetch('/api/v1/predictions', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '查询失败');

    const m = data.metrics;
    const ops = data.operations;
    const v = ops.verdict;
    const s = data.settings;

    $('m-verdict').hidden = false;
    $('m-verdict').className = `mp-verdict ${v.level}`;
    $('m-v-badge').textContent = v.badge;
    $('m-v-head').textContent = v.headline;
    $('m-v-adv').textContent = v.advice;
    $('m-cache').textContent = data.meta ? `缓存 ${data.meta.cache_status} · ${data.meta.elapsed_ms}ms` : '';

    $('m-result').hidden = false;
    $('m-ctx').textContent = `${s.scenario_label} ｜ 主柜 ${s.capacity} 格 ｜ ${s.replications} 轮`;
    $('m-full').textContent = pct(ops.full_time_fraction);
    $('m-dep').textContent = fmt(m.deposit_wait_min.mean);
    $('m-over').textContent = pct(ops.overflow_rate);
    $('m-over-cnt').textContent = `约 ${ops.overflow_orders_mean} 份`;
    $('m-peak-tip').textContent = ops.peak_window_summary;

    $('m-tl').innerHTML = (ops.timeline || []).map(t => `
      <div class="mp-tl-cell ${t.level}">
        <span class="t1">${t.label}</span>
        <span class="t2">${t.status_text}</span>
        <span class="t3">满${Math.round(t.full_prob * 100)}%</span>
      </div>`).join('');

    $('m-prov').textContent = `取餐窗口排队：${fmt(m.student_queue_wait_min.mean)} 分 ｜ 利用率 ${pct(ops.utilization)} ｜ 参数 ${data.meta?.param_version || '—'}`;
  } catch (err) {
    $('m-err').textContent = err.message;
    $('m-err').hidden = false;
  } finally {
    btn.disabled = false;
    btn.textContent = '查询爆仓与放地上风险';
  }
}

async function runMobileSandbox() {
  const wrap = $('m-sb-out');
  const btn = $('m-sb-run');
  btn.disabled = true;
  btn.textContent = '推演中…';
  try {
    const payload = {
      scenario_id: ['m-day', 'm-weather', 'm-period', 'm-week'].map(id => $(id).value).join('_'),
      capacity: Number($('m-cap').value),
      replications: 10,
      seed: 42,
      patience_min: Number($('m-patience').value),
      speedup_pct: Number($('m-sp').value),
      divert_pct: Number($('m-dv').value),
      divert_mode: 'peak_only',
      aux_capacity: 12,
    };
    const res = await fetch('/api/v1/governance-sandbox', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '推演失败');

    const stressHtml = (data.stress_matrix || []).map(r => `
      <div class="mp-kv" style="padding:6px 0;border-bottom:1px solid #eef3f1">
        <div style="border:0;padding:2px 0"><strong>${r.title}</strong><span>${r.before.badge} → <strong>${r.after.badge}</strong></span></div>
        <div style="border:0;padding:0;font-size:11px;color:#5a6c67"><span>塞满 ${pct(r.before.full_time_fraction, 0)} → ${pct(r.after.full_time_fraction, 0)}</span><span>放地上 ${pct(r.before.overflow_rate, 0)} → ${pct(r.after.overflow_rate, 0)}</span></div>
      </div>`).join('');

    wrap.innerHTML = `
      <div class="mp-takeaway"><span class="mp-pill">省钱软治理（不买新柜）</span><h4>${data.soft_vs_hard.headline}</h4></div>
      <div class="mp-takeaway blue"><span class="mp-pill">隔壁 B 柜分流</span><h4>${data.diversion.headline}</h4></div>
      <div class="mp-card"><div class="mp-title">四类校园场景抗压体检</div>${stressHtml}</div>`;
  } catch (err) {
    wrap.innerHTML = `<div class="mp-err">推演失败：${err.message}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = '刷新治堵效果';
  }
}

async function loadStatus() {
  try {
    const res = await fetch('/api/v1/system-status');
    const data = await res.json();
    $('m-srv-pill').textContent = '服务在线';
    const c = data.cache || {};
    $('m-status-kv').innerHTML = [
      ['API 版本', data.api_version],
      ['模型版本', data.model_version],
      ['参数版本', data.registry_version],
      ['缓存命中', `${c.hits || 0} / ${(c.hits || 0) + (c.misses || 0)} (${((c.hit_rate || 0) * 100).toFixed(1)}%)`],
      ['超时 / 并发', `${data.limits.timeout_sec}s / ${data.limits.max_concurrency}`],
    ].map(([k, v]) => `<div><span style="color:#5a6c67">${k}</span><strong>${v}</strong></div>`).join('');
  } catch (err) {
    $('m-srv-pill').textContent = '离线';
    $('m-status-kv').innerHTML = `<div class="mp-err">${err.message}</div>`;
  }
}

$('m-run').addEventListener('click', runPredict);
$('m-sb-run').addEventListener('click', runMobileSandbox);
$('m-refresh-status').addEventListener('click', loadStatus);
runPredict();
