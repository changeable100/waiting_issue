const api = require('../../utils/api');

const DAY_KEYS = ['weekday', 'weekend'];
const WEATHER_KEYS = ['clear', 'rain'];
const PERIOD_KEYS = ['lunch', 'dinner'];
const WEEK_KEYS = ['normal', 'exam'];
const PATIENCE_VALS = [2, 3, 5];

Page({
  data: {
    dayLabels: ['工作日', '周末'],
    weatherLabels: ['晴天', '雨天'],
    periodLabels: ['午高峰', '晚高峰'],
    weekLabels: ['普通周', '考试周'],
    patienceLabels: ['2 分钟', '3 分钟', '5 分钟'],
    dayIdx: 0,
    weatherIdx: 1,
    periodIdx: 0,
    weekIdx: 0,
    patienceIdx: 1,
    patienceVal: 3,
    capacity: '16',
    replications: '20',
    seed: '42',
    loading: false,
    dirty: false,
    hasResult: false,
    errorMsg: '',
    resultContext: '',
    cacheStatus: 'MISS',
    elapsedMs: '0',
    paramVersion: '',
    provenance: '',
    verdictLevel: 'good',
    verdictBadge: '评估中',
    verdictHeadline: '',
    verdictAdvice: '',
    fullPctText: '—',
    utilText: '—',
    depositMean: '—',
    pickupMean: '—',
    overflowPctText: '—',
    overflowOrders: '0',
    peakSummary: '',
    timeline: [],
  },

  onLoad() {
    this.runPredict();
  },

  markDirty() {
    if (this.data.hasResult) this.setData({ dirty: true });
  },

  onDayChange(e) { this.setData({ dayIdx: Number(e.detail.value) }); this.markDirty(); },
  onWeatherChange(e) { this.setData({ weatherIdx: Number(e.detail.value) }); this.markDirty(); },
  onPeriodChange(e) { this.setData({ periodIdx: Number(e.detail.value) }); this.markDirty(); },
  onWeekChange(e) { this.setData({ weekIdx: Number(e.detail.value) }); this.markDirty(); },
  onPatienceChange(e) {
    const idx = Number(e.detail.value);
    this.setData({ patienceIdx: idx, patienceVal: PATIENCE_VALS[idx] });
    this.markDirty();
  },
  onCapacityInput(e) { this.setData({ capacity: e.detail.value }); this.markDirty(); },
  onRepInput(e) { this.setData({ replications: e.detail.value }); this.markDirty(); },

  applyPreset(e) {
    const preset = e.currentTarget.dataset.preset;
    const map = {
      normal: { dayIdx: 0, weatherIdx: 0, periodIdx: 0, weekIdx: 0, capacity: '16' },
      rain: { dayIdx: 0, weatherIdx: 1, periodIdx: 0, weekIdx: 0, capacity: '16' },
      exam: { dayIdx: 0, weatherIdx: 1, periodIdx: 1, weekIdx: 1, capacity: '16' },
      tight: { dayIdx: 0, weatherIdx: 0, periodIdx: 0, weekIdx: 0, capacity: '8' },
    };
    if (map[preset]) {
      this.setData(map[preset], () => this.runPredict());
    }
  },

  async runPredict() {
    const capacity = Number(this.data.capacity);
    const replications = Number(this.data.replications);
    const seed = Number(this.data.seed);
    const patienceMin = PATIENCE_VALS[this.data.patienceIdx];

    if (!Number.isInteger(capacity) || capacity < 1 || capacity > 200) {
      this.setData({ errorMsg: '主柜格口数需为 1—200 的整数' });
      return;
    }
    if (!Number.isInteger(replications) || replications < 1 || replications > 100) {
      this.setData({ errorMsg: '模拟轮次需为 1—100 的整数' });
      return;
    }

    const scenarioId = [
      DAY_KEYS[this.data.dayIdx],
      WEATHER_KEYS[this.data.weatherIdx],
      PERIOD_KEYS[this.data.periodIdx],
      WEEK_KEYS[this.data.weekIdx],
    ].join('_');

    this.setData({ loading: true, errorMsg: '' });
    try {
      const res = await api.predictWait({
        scenario_id: scenarioId,
        capacity,
        replications,
        seed,
        patience_min: patienceMin,
      });

      const m = res.metrics || {};
      const ops = res.operations || {};
      const v = ops.verdict || { level: 'good', badge: '正常', headline: '预测完成', advice: '' };
      const s = res.settings || {};
      const meta = res.meta || {};
      const timeline = (ops.timeline || []).map((t) => ({
        ...t,
        fullPct: Math.round((t.full_prob || 0) * 100),
      }));

      // 存入本地缓存供“治堵沙盘”页同步使用当前场景
      wx.setStorageSync('last_scenario_payload', {
        scenario_id: scenarioId,
        capacity,
        patience_min: patienceMin,
      });

      this.setData({
        hasResult: true,
        dirty: false,
        patienceVal: patienceMin,
        resultContext: `${s.scenario_label || scenarioId} ｜ 主柜 ${s.capacity} 格 ｜ ${s.replications} 轮模拟`,
        cacheStatus: meta.cache_status || 'MISS',
        elapsedMs: meta.elapsed_ms != null ? String(meta.elapsed_ms) : '—',
        paramVersion: meta.param_version || '—',
        provenance: res.provenance || '',
        verdictLevel: v.level,
        verdictBadge: v.badge,
        verdictHeadline: v.headline,
        verdictAdvice: v.advice,
        fullPctText: api.formatPercent(ops.full_time_fraction),
        utilText: api.formatPercent(ops.utilization),
        depositMean: api.formatMetric(m.deposit_wait_min && m.deposit_wait_min.mean),
        pickupMean: api.formatMetric(m.student_queue_wait_min && m.student_queue_wait_min.mean),
        overflowPctText: api.formatPercent(ops.overflow_rate),
        overflowOrders: ops.overflow_orders_mean != null ? String(ops.overflow_orders_mean) : '0',
        peakSummary: ops.peak_window_summary || '',
        timeline,
      });
    } catch (err) {
      this.setData({ errorMsg: err.message || '预测请求失败' });
    } finally {
      this.setData({ loading: false });
    }
  },
});
