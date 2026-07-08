let storeChart = null;
let trendChart = null;
let categoryMixChart = null;

let storeRankingRows = [];
let latestMonth = '';

document.addEventListener('DOMContentLoaded', async () => {
    await loadSidebar('stores');

    const monthInput = document.getElementById('compare-month');
    if (monthInput) {
        monthInput.addEventListener('change', async () => {
            await loadStoreRank();
            await loadCategoryMix();
        });
    }

    const storeSelect = document.getElementById('trend-store');
    if (storeSelect) {
        storeSelect.addEventListener('change', async () => {
            await loadTrend();
            await loadCategoryMix();
        });
    }

    await initializeMonth();
    await loadStoreRank();
    fillStoreSelect();
    await loadTrend();
    await loadCategoryMix();
});

async function initializeMonth() {
    const monthInput = document.getElementById('compare-month');
    if (!monthInput) return;

    try {
        const monthly = await fetchDashboardMonthlyV2();
        const rows = monthly.data || [];
        latestMonth = rows.length ? rows[rows.length - 1].month : getCurrentMonth();
        monthInput.value = latestMonth;
    } catch (error) {
        latestMonth = getCurrentMonth();
        monthInput.value = latestMonth;
        showNotification(`月份数据加载失败：${error.message}`, 'warning');
    }
}

async function loadStoreRank() {
    const month = document.getElementById('compare-month')?.value || latestMonth;
    try {
        setTableLoading();
        const result = await fetchStoreRankingV2(month, 100);
        storeRankingRows = result.data || [];
        renderCompareChart(storeRankingRows);
        renderCompareTable(storeRankingRows);
        fillStoreSelect();
    } catch (error) {
        showNotification(`门店排名加载失败：${error.message}`, 'error');
        renderCompareChart([]);
        renderCompareTable([]);
    }
}

function fillStoreSelect() {
    const select = document.getElementById('trend-store');
    if (!select) return;
    const selected = select.value;
    select.innerHTML = '<option value="">全部门店汇总</option>' +
        storeRankingRows.map(row => `<option value="${row.store_id}">${escapeHtml(row.store || row.store_code)}</option>`).join('');
    if ([...select.options].some(option => option.value === selected)) {
        select.value = selected;
    }
}

function setTableLoading() {
    const tbody = document.getElementById('compare-table-body');
    if (tbody) tbody.innerHTML = '<tr><td colspan="6">加载中</td></tr>';
}

function renderCompareChart(rows) {
    const ctx = document.getElementById('store-compare-chart');
    if (!ctx) return;
    if (storeChart) storeChart.destroy();

    const topRows = rows.slice(0, 15);
    storeChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: topRows.map(row => shortName(row.store || row.store_code || '未命名门店')),
            datasets: [{
                label: '净GMV',
                data: topRows.map(row => row.net_gmv),
                backgroundColor: 'rgba(255,111,0,0.8)',
                borderColor: '#FF6F00',
                borderWidth: 1,
                borderRadius: 4
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false }, tooltip: moneyTooltip() },
            scales: { x: { ticks: { callback: value => formatMoney(value) } } }
        }
    });
}

function renderCompareTable(rows) {
    const tbody = document.getElementById('compare-table-body');
    if (!tbody) return;
    if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="6">暂无数据</td></tr>';
        return;
    }
    tbody.innerHTML = rows.map(row => `
        <tr>
            <td>${row.rank}</td>
            <td>${escapeHtml(row.store || row.store_code || '')}</td>
            <td>${formatMoney(row.gmv)}</td>
            <td>${formatMoney(row.refund)}</td>
            <td>${formatMoney(row.net_gmv)}</td>
            <td>${row.order_count || 0}</td>
        </tr>
    `).join('');
}

async function loadTrend() {
    const storeId = document.getElementById('trend-store')?.value || '';
    try {
        const result = await fetchStoreTrendV2(storeId);
        renderTrendChart(result.data || []);
    } catch (error) {
        showNotification(`门店趋势加载失败：${error.message}`, 'error');
        renderTrendChart([]);
    }
}

function renderTrendChart(rows) {
    const ctx = document.getElementById('trend-chart');
    if (!ctx) return;
    if (trendChart) trendChart.destroy();

    trendChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: rows.map(row => row.month),
            datasets: [
                { label: '净GMV', data: rows.map(row => row.gmv), borderColor: '#4CAF50', backgroundColor: 'rgba(76,175,80,0.12)', fill: true, tension: 0.3 },
                { label: '订单数', data: rows.map(row => row.order_count), borderColor: '#2196F3', backgroundColor: 'rgba(33,150,243,0.08)', yAxisID: 'count', tension: 0.3 }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'top' }, tooltip: moneyTooltip() },
            scales: {
                y: { ticks: { callback: value => formatMoney(value) } },
                count: { position: 'right', grid: { drawOnChartArea: false }, ticks: { precision: 0 } }
            }
        }
    });
}

async function loadCategoryMix() {
    const storeId = document.getElementById('trend-store')?.value || '';
    const month = document.getElementById('compare-month')?.value || latestMonth;
    try {
        const result = await fetchStoreCategoryMixV2(storeId, month);
        renderCategoryMixChart(result.data || []);
    } catch (error) {
        showNotification(`品类结构加载失败：${error.message}`, 'error');
        renderCategoryMixChart([]);
    }
}

function renderCategoryMixChart(rows) {
    const ctx = document.getElementById('category-mix-chart');
    if (!ctx) return;
    if (categoryMixChart) categoryMixChart.destroy();

    categoryMixChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: rows.map(row => `${row.category} ${row.percentage}%`),
            datasets: [{
                label: '销售流水',
                data: rows.map(row => row.gmv),
                backgroundColor: colorList(rows.length)
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'right' }, tooltip: moneyTooltip() }
        }
    });
}

function shortName(name) {
    return name.length > 12 ? `${name.substring(0, 12)}...` : name;
}

function colorList(count) {
    const colors = ['#FF6F00', '#4CAF50', '#2196F3', '#9C27B0', '#F44336', '#00BCD4', '#795548', '#607D8B', '#8BC34A', '#FFC107'];
    return Array.from({ length: count }, (_, i) => colors[i % colors.length]);
}

function moneyTooltip() {
    return { callbacks: { label: ctx => `${ctx.dataset.label || ctx.label}: ${formatMoney(ctx.raw)}` } };
}
