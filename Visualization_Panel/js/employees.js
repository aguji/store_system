let employeeRankChart = null;
let employeeTrendChart = null;
let employeeCategoryChart = null;

let employeeRows = [];
let latestEmployeeMonth = '';

document.addEventListener('DOMContentLoaded', async () => {
    await loadSidebar('employees');

    const monthInput = document.getElementById('employee-month');
    if (monthInput) {
        monthInput.addEventListener('change', async () => {
            await loadEmployeeRank();
            await loadEmployeeCategoryMix();
        });
    }

    const employeeSelect = document.getElementById('employee-select');
    if (employeeSelect) {
        employeeSelect.addEventListener('change', async () => {
            await loadEmployeeTrend();
            await loadEmployeeCategoryMix();
        });
    }

    await initializeEmployeeMonth();
    await loadExclusionNote();
    await loadEmployeeRank();
    fillEmployeeSelect();
    await loadEmployeeTrend();
    await loadEmployeeCategoryMix();
});

async function initializeEmployeeMonth() {
    const monthInput = document.getElementById('employee-month');
    if (!monthInput) return;
    try {
        const monthly = await fetchDashboardMonthlyV2();
        const rows = monthly.data || [];
        latestEmployeeMonth = rows.length ? rows[rows.length - 1].month : getCurrentMonth();
        monthInput.value = latestEmployeeMonth;
    } catch (error) {
        latestEmployeeMonth = getCurrentMonth();
        monthInput.value = latestEmployeeMonth;
        showNotification(`月份数据加载失败：${error.message}`, 'warning');
    }
}

async function loadExclusionNote() {
    try {
        const result = await fetchEmployeeExclusionsV2();
        const count = (result.data || []).length;
        setText('exclusion-note', count ? `经营排名已过滤 ${count} 条人员规则` : '');
    } catch {
        setText('exclusion-note', '');
    }
}

async function loadEmployeeRank() {
    const month = document.getElementById('employee-month')?.value || latestEmployeeMonth;
    try {
        setRankLoading();
        const result = await fetchEmployeeRankingV2(month, 100);
        employeeRows = result.data || [];
        renderEmployeeRankChart(employeeRows);
        renderEmployeeRankTable(employeeRows);
        fillEmployeeSelect();
    } catch (error) {
        showNotification(`员工排名加载失败：${error.message}`, 'error');
        employeeRows = [];
        renderEmployeeRankChart([]);
        renderEmployeeRankTable([]);
    }
}

function setRankLoading() {
    const body = document.getElementById('employee-rank-body');
    if (body) body.innerHTML = '<tr><td colspan="10">加载中</td></tr>';
}

function fillEmployeeSelect() {
    const select = document.getElementById('employee-select');
    if (!select) return;
    const selected = select.value;
    select.innerHTML = '<option value="">全部员工汇总</option>' +
        employeeRows.map(row => `<option value="${row.employee_id}">${escapeHtml(row.employee_name || row.employee_account)}</option>`).join('');
    if ([...select.options].some(option => option.value === selected)) {
        select.value = selected;
    }
}

function renderEmployeeRankChart(rows) {
    const ctx = document.getElementById('employee-rank-chart');
    if (!ctx) return;
    if (employeeRankChart) employeeRankChart.destroy();

    const topRows = rows.slice(0, 15);
    employeeRankChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: topRows.map(row => row.employee_name || row.employee_account || '未识别员工'),
            datasets: [{
                label: '净GMV',
                data: topRows.map(row => row.net_gmv),
                backgroundColor: 'rgba(33,150,243,0.78)',
                borderColor: '#2196F3',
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

function renderEmployeeRankTable(rows) {
    const body = document.getElementById('employee-rank-body');
    if (!body) return;
    if (!rows.length) {
        body.innerHTML = '<tr><td colspan="10">暂无数据</td></tr>';
        return;
    }

    body.innerHTML = rows.map(row => `
        <tr>
            <td>${row.rank}</td>
            <td>${escapeHtml(row.employee_name || row.employee_account || '')}</td>
            <td>${escapeHtml(row.store_name || '')}</td>
            <td>${formatMoney(row.gmv)}</td>
            <td>${formatMoney(row.refund)}</td>
            <td>${formatMoney(row.net_gmv)}</td>
            <td>${row.order_count || 0}</td>
            <td>${formatMoney(row.avg_order_value)}</td>
            <td>${formatMoney(row.large_appliance_gmv)}</td>
            <td>${formatMoney(row.ecosystem_gmv)}</td>
        </tr>
    `).join('');
}

async function loadEmployeeTrend() {
    const employeeId = document.getElementById('employee-select')?.value || '';
    try {
        const result = await fetchEmployeeTrendV2(employeeId);
        renderEmployeeTrendChart(result.data || []);
    } catch (error) {
        showNotification(`员工趋势加载失败：${error.message}`, 'error');
        renderEmployeeTrendChart([]);
    }
}

function renderEmployeeTrendChart(rows) {
    const ctx = document.getElementById('employee-trend-chart');
    if (!ctx) return;
    if (employeeTrendChart) employeeTrendChart.destroy();

    employeeTrendChart = new Chart(ctx, {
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

async function loadEmployeeCategoryMix() {
    const employeeId = document.getElementById('employee-select')?.value || '';
    const month = document.getElementById('employee-month')?.value || latestEmployeeMonth;
    try {
        const result = await fetchEmployeeCategoryMixV2(employeeId, month);
        renderEmployeeCategoryChart(result.data || []);
    } catch (error) {
        showNotification(`员工品类结构加载失败：${error.message}`, 'error');
        renderEmployeeCategoryChart([]);
    }
}

function renderEmployeeCategoryChart(rows) {
    const ctx = document.getElementById('employee-category-chart');
    if (!ctx) return;
    if (employeeCategoryChart) employeeCategoryChart.destroy();

    employeeCategoryChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: rows.map(row => `${row.category} ${row.ratio}%`),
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

function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
}

function colorList(count) {
    const colors = ['#FF6F00', '#4CAF50', '#2196F3', '#9C27B0', '#F44336', '#00BCD4', '#795548', '#607D8B', '#8BC34A', '#FFC107'];
    return Array.from({ length: count }, (_, i) => colors[i % colors.length]);
}

function moneyTooltip() {
    return { callbacks: { label: ctx => `${ctx.dataset.label || ctx.label}: ${formatMoney(ctx.raw)}` } };
}
