let categoryChart = null;
let rankingChart = null;
let orderCategoryChart = null;
let sourceChart = null;
let statusChart = null;
let deliveryChart = null;
let salespersonChart = null;
let paymentChart = null;

let dashboardMonthlyRows = [];

document.addEventListener('DOMContentLoaded', async () => {
    await loadSidebar('dashboard');

    const monthInput = document.getElementById('summary-month');
    if (monthInput) {
        monthInput.addEventListener('change', loadDashboard);
    }

    await initializeDashboardMonth();
    await loadDashboard();
});

async function initializeDashboardMonth() {
    const monthInput = document.getElementById('summary-month');
    if (!monthInput) return;

    try {
        const monthly = await fetchDashboardMonthlyV2();
        dashboardMonthlyRows = monthly.data || [];
        const months = dashboardMonthlyRows.map(row => row.month).filter(Boolean);
        const savedMonth = localStorage.getItem('store_selected_month');
        monthInput.value = months.includes(savedMonth) ? savedMonth : (months[months.length - 1] || getCurrentMonth());
    } catch (error) {
        monthInput.value = getCurrentMonth();
        showNotification(`月份数据加载失败：${error.message}`, 'warning');
    }
}

async function loadDashboard() {
    const month = document.getElementById('summary-month')?.value || getCurrentMonth();
    localStorage.setItem('store_selected_month', month);
    setDashboardLoading(true);

    try {
        const [summaryResult, monthlyResult, rankingResult, businessResult, alertsResult] = await Promise.all([
            fetchDashboardSummaryV2(month),
            dashboardMonthlyRows.length ? Promise.resolve({ data: dashboardMonthlyRows }) : fetchDashboardMonthlyV2(),
            fetchStoreRankingV2(month, 15),
            fetchBusinessSummaryV2(month),
            fetchBusinessAlertsV2(month)
        ]);

        dashboardMonthlyRows = monthlyResult.data || [];
        renderSummaryCards(summaryResult.data || {});
        renderBusinessMetrics(businessResult.data || {});
        renderBusinessAlerts(alertsResult.data || []);
        renderMonthlyTrendChart(dashboardMonthlyRows);
        renderRankingChart(rankingResult.data || []);
        orderCategoryChart = renderEmptyChart(orderCategoryChart, 'order-category-chart', 'bar');
        sourceChart = renderEmptyChart(sourceChart, 'source-chart', 'bar');
        statusChart = renderEmptyChart(statusChart, 'status-chart', 'doughnut');
        deliveryChart = renderEmptyChart(deliveryChart, 'delivery-chart', 'bar');
        salespersonChart = renderEmptyChart(salespersonChart, 'salesperson-chart', 'bar');
        paymentChart = renderEmptyChart(paymentChart, 'payment-chart', 'pie');
        renderProductTopTable([]);
        renderRiskTable([]);
    } catch (error) {
        showNotification(`首页数据加载失败：${error.message}`, 'error');
        renderDashboardError();
    } finally {
        setDashboardLoading(false);
    }
}

function setDashboardLoading(isLoading) {
    if (!isLoading) return;
    [
        'card-stores',
        'card-gmv',
        'card-orders',
        'card-total',
        'card-delivered',
        'card-refund',
        'card-sku',
        'card-salespeople'
    ].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.textContent = '加载中';
    });
}

function renderDashboardError() {
    [
        'card-stores',
        'card-gmv',
        'card-orders',
        'card-total',
        'card-delivered',
        'card-refund',
        'card-sku',
        'card-salespeople'
    ].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.textContent = '--';
    });
}

function renderSummaryCards(data) {
    setText('card-stores', data.store_count || 0);
    setText('card-gmv', formatMoney(data.total_gmv));
    setText('card-orders', data.order_count || 0);
    setText('card-total', formatMoney(data.net_gmv));
    setText('card-delivered', data.sales_line_count || 0);
    setText('card-refund', formatMoney(data.refund_amount));
    setText('card-sku', '--');
    setText('card-salespeople', data.employee_count || 0);
    const latest = data.data_latest_time ? data.data_latest_time.slice(0, 10) : '';
    setText('data-freshness', latest ? `数据更新至：${latest}` : '');
}


function renderBusinessMetrics(data) {
    setText('business-non-mobile-gmv', formatMoney(data.non_mobile_gmv));
    setText('business-non-mobile-ratio', `${Number(data.non_mobile_ratio || 0).toFixed(2)}%`);
    setText('business-large-appliance-gmv', formatMoney(data.large_appliance_gmv));
    setText('business-refund-ratio', `${Number(data.refund_ratio || 0).toFixed(2)}%`);

    const warning = document.getElementById('business-warning');
    if (!warning) return;
    if (data.classification_warning) {
        warning.textContent = data.classification_warning;
        warning.style.display = 'block';
    } else {
        warning.textContent = '';
        warning.style.display = 'none';
    }
}

function renderBusinessAlerts(rows) {
    const body = document.getElementById('business-alert-body');
    if (!body) return;
    if (!rows.length) {
        body.innerHTML = '<tr><td colspan="4" class="empty-cell">暂无经营风险提示</td></tr>';
        return;
    }
    body.innerHTML = rows.map(row => `
        <tr>
            <td>${row.level === 'high' ? '高' : '中'}</td>
            <td>${escapeHtml(row.target_name || '')}</td>
            <td>${escapeHtml(row.alert_type || '')} ${Number(row.metric_value || 0).toFixed(2)}%</td>
            <td>${escapeHtml(row.message || '')}</td>
        </tr>
    `).join('');
}

function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function destroy(chart) {
    if (chart) chart.destroy();
}

function moneyTooltip() {
    return { callbacks: { label: ctx => `${ctx.dataset.label || ctx.label}: ${formatMoney(ctx.raw)}` } };
}

function colorList(count) {
    const colors = ['#FF6F00', '#4CAF50', '#2196F3', '#9C27B0', '#F44336', '#00BCD4', '#795548', '#607D8B', '#8BC34A', '#FFC107'];
    return Array.from({ length: count }, (_, i) => colors[i % colors.length]);
}

function renderMonthlyTrendChart(rows) {
    const ctx = document.getElementById('category-chart');
    if (!ctx) return;
    destroy(categoryChart);
    categoryChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: rows.map(row => row.month),
            datasets: [
                { label: '销售流水', data: rows.map(row => row.sales), borderColor: '#4CAF50', backgroundColor: 'rgba(76,175,80,0.12)', fill: true, tension: 0.3 },
                { label: '退款金额', data: rows.map(row => row.refund), borderColor: '#F44336', backgroundColor: 'rgba(244,67,54,0.08)', fill: true, tension: 0.3 },
                { label: '净GMV', data: rows.map(row => row.net), borderColor: '#2196F3', backgroundColor: 'rgba(33,150,243,0.10)', fill: true, tension: 0.3 }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'top' }, tooltip: moneyTooltip() },
            scales: { y: { ticks: { callback: value => formatMoney(value) } } }
        }
    });
}

function renderRankingChart(ranking) {
    const ctx = document.getElementById('ranking-chart');
    if (!ctx) return;
    destroy(rankingChart);
    rankingChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: ranking.map(row => shortName(row.store || row.store_code || '未命名门店')),
            datasets: [{
                label: '净GMV',
                data: ranking.map(row => row.net_gmv),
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

function shortName(name) {
    return name.length > 12 ? `${name.substring(0, 12)}...` : name;
}

function renderEmptyChart(chartRef, canvasId, type) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return null;
    destroy(chartRef);
    return new Chart(ctx, {
        type,
        data: { labels: [], datasets: [{ label: '暂无数据', data: [] }] },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } }
    });
}

function renderProductTopTable(rows) {
    const body = document.getElementById('product-top-body');
    if (!body) return;
    body.innerHTML = rows.length
        ? rows.map(row => `<tr><td>${escapeHtml(row.name)}</td><td>${row.quantity}</td><td>${formatMoney(row.amount)}</td></tr>`).join('')
        : '<tr><td colspan="3" class="empty-cell">等待订单明细接口迁移</td></tr>';
}

function renderRiskTable(rows) {
    const body = document.getElementById('risk-body');
    if (!body) return;
    body.innerHTML = rows.length
        ? rows.map(row => `<tr><td>${escapeHtml(row.status)}</td><td>${row.count}</td><td>${formatMoney(row.amount)}</td></tr>`).join('')
        : '<tr><td colspan="3" class="empty-cell">等待订单明细接口迁移</td></tr>';
}
