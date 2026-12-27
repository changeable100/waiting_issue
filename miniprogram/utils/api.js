const app = getApp();

function getBaseUrl() {
  return app ? app.getApiBaseUrl() : 'http://127.0.0.1:8765';
}

function requestJson(path, options = {}) {
  const { method = 'GET', data = undefined, timeout = 15000 } = options;
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${getBaseUrl()}${path}`,
      method,
      data,
      timeout,
      header: {
        'Content-Type': 'application/json',
      },
      success(res) {
        const body = res.data || {};
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(body);
          return;
        }
        const msg = body.error || `请求失败（HTTP ${res.statusCode}）`;
        reject(new Error(msg));
      },
      fail() {
        reject(new Error('无法连接本地 Flask 服务，请确认 Start_System.cmd 已启动并在本地设置勾选“不校验合法域名”'));
      },
    });
  });
}

function formatMetric(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '无可用样本';
  }
  return Number(value).toFixed(digits);
}

function formatPercent(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

module.exports = {
  getBaseUrl,
  formatMetric,
  formatPercent,
  getHealth: () => requestJson('/api/v1/health'),
  getSystemStatus: () => requestJson('/api/v1/system-status'),
  getScenarios: () => requestJson('/api/v1/scenarios'),
  predictWait: (payload) => requestJson('/api/v1/predictions', { method: 'POST', data: payload }),
  runGovernanceSandbox: (payload) => requestJson('/api/v1/governance-sandbox', { method: 'POST', data: payload }),
  getOptimizationSchemes: () => requestJson('/api/v1/optimization-schemes'),
};
