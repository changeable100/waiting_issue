App({
  globalData: {
    defaultApiBaseUrl: 'http://127.0.0.1:8765',
  },
  onLaunch() {
    const saved = wx.getStorageSync('api_base_url');
    if (!saved) {
      wx.setStorageSync('api_base_url', this.globalData.defaultApiBaseUrl);
    }
  },
  getApiBaseUrl() {
    return wx.getStorageSync('api_base_url') || this.globalData.defaultApiBaseUrl;
  },
  setApiBaseUrl(url) {
    const clean = (url || '').trim().replace(/\/+$/, '');
    const target = clean || this.globalData.defaultApiBaseUrl;
    wx.setStorageSync('api_base_url', target);
    return target;
  },
});
