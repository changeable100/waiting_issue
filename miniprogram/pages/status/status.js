const api = require('../../utils/api');
const app = getApp();

Page({
  data: {
    apiUrl: 'http://127.0.0.1:8765',
    online: false,
    errorMsg: '',
    statusData: null,
    cacheText: '',
  },

  onShow() {
    this.setData({ apiUrl: api.getBaseUrl() });
    this.refreshStatus();
  },

  onUrlInput(e) {
    this.setData({ apiUrl: e.detail.value });
  },

  saveAndCheck() {
    const saved = app.setApiBaseUrl(this.data.apiUrl);
    this.setData({ apiUrl: saved });
    this.refreshStatus();
  },

  async refreshStatus() {
    this.setData({ errorMsg: '' });
    try {
      const data = await api.getSystemStatus();
      const c = data.cache || {};
      const rate = ((c.hit_rate || 0) * 100).toFixed(1);
      this.setData({
        online: true,
        statusData: data,
        cacheText: `命中 ${c.hits || 0} / 未命中 ${c.misses || 0}（命中率 ${rate}%，缓存 ${c.entries || 0} 条）`,
      });
    } catch (err) {
      this.setData({
        online: false,
        statusData: null,
        errorMsg: err.message || '服务检测失败',
      });
    }
  },
});
