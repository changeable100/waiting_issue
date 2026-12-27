const api = require('../../utils/api');

Page({
  data: {
    loaded: false,
    loading: false,
    errorMsg: '',
    speedupPct: 20,
    divertPct: 20,
    contextText: '默认以雨天午峰（16 格）推演',
    softHeadline: '',
    divHeadline: '',
    stressRows: [],
  },

  onShow() {
    this.runSandbox();
  },

  onSpeedupChange(e) {
    this.setData({ speedupPct: Number(e.detail.value) });
  },

  onDivertChange(e) {
    this.setData({ divertPct: Number(e.detail.value) });
  },

  async runSandbox() {
    const saved = wx.getStorageSync('last_scenario_payload') || {
      scenario_id: 'weekday_rain_lunch_normal',
      capacity: 16,
      patience_min: 3,
    };
    this.setData({ loading: true, errorMsg: '' });
    try {
      const data = await api.runGovernanceSandbox({
        scenario_id: saved.scenario_id,
        capacity: saved.capacity,
        replications: 10,
        seed: 42,
        patience_min: saved.patience_min,
        speedup_pct: this.data.speedupPct,
        divert_pct: this.data.divertPct,
        divert_mode: 'peak_only',
        aux_capacity: 12,
      });

      const s = data.settings || {};
      const stressRows = (data.stress_matrix || []).map((r) => ({
        ...r,
        beforeFull: api.formatPercent(r.before.full_time_fraction, 0),
        afterFull: api.formatPercent(r.after.full_time_fraction, 0),
        beforeOver: api.formatPercent(r.before.overflow_rate, 0),
        afterOver: api.formatPercent(r.after.overflow_rate, 0),
      }));

      this.setData({
        loaded: true,
        contextText: `${s.scenario_label || saved.scenario_id} ｜ 主柜 ${s.capacity} 格 ｜ 隔壁 B 柜 12 格`,
        softHeadline: data.soft_vs_hard && data.soft_vs_hard.headline || '',
        divHeadline: data.diversion && data.diversion.headline || '',
        stressRows,
      });
    } catch (err) {
      this.setData({ errorMsg: err.message || '沙盘计算失败' });
    } finally {
      this.setData({ loading: false });
    }
  },
});
