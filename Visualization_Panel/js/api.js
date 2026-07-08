const LEGACY_API_BASE_URL = window.LEGACY_API_BASE_URL || window.location.origin;

function buildApiUrl(path, baseUrl = LEGACY_API_BASE_URL) {
    if (/^https?:\/\//i.test(path)) return new URL(path);
    return new URL(path, baseUrl);
}

async function readJsonResponse(res) {
    try {
        return await res.json();
    } catch (error) {
        throw new Error(`JSON解析失败: ${error.message}`);
    }
}

async function apiGet(path, params = {}, baseUrl = LEGACY_API_BASE_URL) {
    const url = buildApiUrl(path, baseUrl);
    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
            url.searchParams.set(key, value);
        }
    });

    const res = await fetch(url);
    const data = await readJsonResponse(res);
    if (!res.ok) throw new Error(data.error || `请求失败: ${res.status}`);
    return data;
}

async function apiPost(path, body = {}) {
    const res = await fetch(buildApiUrl(path), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    });
    const data = await readJsonResponse(res);
    if (!res.ok) throw new Error(data.error || `请求失败: ${res.status}`);
    return data;
}

async function apiUpload(path, file) {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(buildApiUrl(path), { method: 'POST', body: form });
    const data = await readJsonResponse(res);
    if (!res.ok) throw new Error(data.error || `上传失败: ${res.status}`);
    return data;
}

async function apiV2Get(path, params = {}) {
    return apiGet(path, params, window.API_BASE_URL);
}

async function checkServerHealth() {
    try {
        await apiGet('/health');
        return { serverOk: true, dbOk: true };
    } catch {
        return { serverOk: false, dbOk: false };
    }
}

async function loginApi(username, password) {
    return apiPost('/api/login', { username, password });
}

async function fetchStoresList() {
    return apiGet('/api/stores/list');
}

async function fetchDashboardSummary(month) {
    return apiGet('/api/dashboard/summary', { month });
}

async function fetchStoreRanking(month) {
    return apiGet('/api/dashboard/store-ranking', { month });
}

async function fetchDashboardSummaryV2(month) {
    return apiV2Get('/api/v2/dashboard/summary', { month });
}

async function fetchDashboardMonthlyV2() {
    return apiV2Get('/api/v2/dashboard/monthly');
}

async function fetchStoreRankingV2(month, limit = 15) {
    return apiV2Get('/api/v2/stores/rank', { month, limit });
}

async function fetchStoreTrendV2(store_id = '') {
    return apiV2Get('/api/v2/stores/trend', { store_id });
}

async function fetchStoreCategoryMixV2(store_id = '', month = '') {
    return apiV2Get('/api/v2/stores/category-mix', { store_id, month });
}

async function fetchEmployeeRankingV2(month = '', limit = 100) {
    return apiV2Get('/api/v2/employees/rank', { month, limit });
}

async function fetchEmployeeTrendV2(employee_id = '') {
    return apiV2Get('/api/v2/employees/trend', { employee_id });
}

async function fetchEmployeeCategoryMixV2(employee_id = '', month = '') {
    return apiV2Get('/api/v2/employees/category-mix', { employee_id, month });
}

async function fetchEmployeeExclusionsV2() {
    return apiV2Get('/api/v2/employees/exclusions');
}

async function fetchBusinessSummaryV2(month = '') {
    return apiV2Get('/api/v2/business/summary', { month });
}

async function fetchBusinessAlertsV2(month = '') {
    return apiV2Get('/api/v2/business/alerts', { month });
}

async function fetchBusinessStoreStructureV2(month = '', limit = 20) {
    return apiV2Get('/api/v2/business/store-structure', { month, limit });
}

async function fetchBusinessEmployeeStructureV2(month = '', limit = 20) {
    return apiV2Get('/api/v2/business/employee-structure', { month, limit });
}

async function fetchOrders(params = {}) {
    return apiGet('/api/orders', {
        page: params.page || 1,
        page_size: params.page_size || 20,
        keyword: params.keyword || '',
        store_code: params.store_code || '',
        category: params.category || '',
        order_source: params.order_source || '',
        month: params.month || ''
    });
}

async function fetchOrdersV2(params = {}) {
    return apiV2Get('/api/v2/orders', params);
}

async function fetchOrderFiltersV2() {
    return apiV2Get('/api/v2/orders/filters');
}

async function fetchOrderDetailV2(transactionType, id) {
    return apiV2Get(`/api/v2/orders/${transactionType}/${id}`);
}

function buildOrdersExportUrlV2(params = {}) {
    const url = buildApiUrl('/api/v2/orders/export', window.API_BASE_URL);
    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
            url.searchParams.set(key, value);
        }
    });
    return url.toString();
}

async function fetchOrderDetail(id) {
    return apiGet(`/api/orders/${id}`);
}

async function fetchOrderFilters() {
    return apiGet('/api/orders/filters');
}

async function fetchStoreCompare(month) {
    return apiGet('/api/analysis/store-compare', { month });
}

async function fetchTrend(store_code, category = 'GMV') {
    return apiGet('/api/analysis/trend', { store_code, category });
}

async function importSales(file) {
    return apiUpload('/api/import/sales', file);
}

async function importOrders(file) {
    return apiUpload('/api/import/orders', file);
}

/**
 * 检查指定月份是否已有导入数据
 * @param {string} month - YYYY-MM 格式的月份
 * @returns {Promise<{exists: boolean, month: string, batch: object|null}>}
 */
async function checkMonthImport(month) {
    return apiV2Get('/api/import/check-month', { month });
}

/**
 * 覆盖导入订单（带 replace 标志，会回滚旧数据再导入）
 * @param {File} file - Excel 文件
 * @returns {Promise<object>}
 */
async function importOrdersWithReplace(file) {
    const form = new FormData();
    form.append('file', file);
    form.append('replace', 'true');
    const res = await fetch(buildApiUrl('/api/import/orders'), { method: 'POST', body: form });
    const data = await readJsonResponse(res);
    if (!res.ok) throw new Error(data.error || `上传失败: ${res.status}`);
    return data;
}
