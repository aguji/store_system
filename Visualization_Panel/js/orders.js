let orderPage = 1;
let orderTotal = 0;
let orderPageSize = 50;
let orderFilters = null;

document.addEventListener('DOMContentLoaded', async () => {
    await loadSidebar('orders');
    bindOrderEvents();
    await loadOrderFilters();
    await loadOrders();
});

function bindOrderEvents() {
    document.getElementById('order-search-btn')?.addEventListener('click', () => {
        orderPage = 1;
        loadOrders();
    });
    document.getElementById('order-search-input')?.addEventListener('keypress', event => {
        if (event.key === 'Enter') {
            orderPage = 1;
            loadOrders();
        }
    });
    ['filter-transaction-type', 'filter-store', 'filter-employee', 'filter-category', 'filter-status', 'filter-month'].forEach(id => {
        document.getElementById(id)?.addEventListener('change', () => {
            orderPage = 1;
            loadOrders();
        });
    });
    document.getElementById('order-export-btn')?.addEventListener('click', exportOrders);
}

async function loadOrderFilters() {
    try {
        const result = await fetchOrderFiltersV2();
        orderFilters = result.data;
        renderFilterOptions(orderFilters);
    } catch (error) {
        showNotification(`筛选项加载失败：${error.message}`, 'error');
    }
}

function renderFilterOptions(filters) {
    if (!filters) return;
    fillSelect('filter-store', filters.stores || [], '全部门店');
    fillSelect('filter-employee', filters.employees || [], '全部员工');
    fillPlainSelect('filter-category', filters.categories || [], '全部分类');
    fillPlainSelect('filter-status', filters.statuses || [], '全部状态');

    const monthInput = document.getElementById('filter-month');
    if (monthInput && filters.months?.length) {
        monthInput.value = filters.months.includes('2026-06') ? '2026-06' : filters.months[0];
    }
}

function fillSelect(id, rows, placeholder) {
    const select = document.getElementById(id);
    if (!select) return;
    select.innerHTML = `<option value="">${placeholder}</option>` +
        rows.map(row => `<option value="${escapeHtml(row.value)}">${escapeHtml(row.label)}</option>`).join('');
}

function fillPlainSelect(id, rows, placeholder) {
    const select = document.getElementById(id);
    if (!select) return;
    select.innerHTML = `<option value="">${placeholder}</option>` +
        rows.map(value => `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join('');
}

function currentOrderParams() {
    return {
        page: orderPage,
        page_size: orderPageSize,
        keyword: document.getElementById('order-search-input')?.value || '',
        transaction_type: document.getElementById('filter-transaction-type')?.value || 'SALE',
        store_id: document.getElementById('filter-store')?.value || '',
        employee_id: document.getElementById('filter-employee')?.value || '',
        category: document.getElementById('filter-category')?.value || '',
        order_status: document.getElementById('filter-status')?.value || '',
        month: document.getElementById('filter-month')?.value || '',
    };
}

async function loadOrders() {
    const tbody = document.getElementById('order-table-body');
    if (tbody) tbody.innerHTML = '<tr><td colspan="11">加载中</td></tr>';

    try {
        const result = await fetchOrdersV2(currentOrderParams());
        const data = result.data || {};
        orderTotal = data.total || 0;
        orderPage = data.page || 1;
        orderPageSize = data.page_size || orderPageSize;
        renderOrderTable(data.rows || []);
        renderPagination(orderTotal, orderPage, orderPageSize);
    } catch (error) {
        if (tbody) tbody.innerHTML = '<tr><td colspan="11" class="empty-cell">订单加载失败</td></tr>';
        showNotification(`订单加载失败：${error.message}`, 'error');
    }
}

function renderOrderTable(rows) {
    const tbody = document.getElementById('order-table-body');
    if (!tbody) return;
    if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="11" class="empty-cell">没有找到订单流水</td></tr>';
        return;
    }

    tbody.innerHTML = rows.map(row => `
        <tr onclick="showOrderDetail('${row.transaction_type}', ${row.id})" class="clickable-row">
            <td>${row.transaction_type === 'SALE' ? '销售' : '退款'}</td>
            <td>${escapeHtml(row.store_name || '')}</td>
            <td>${escapeHtml(row.order_no || row.sa_order_no || '')}</td>
            <td>${escapeHtml(row.product_name || '')}</td>
            <td>${escapeHtml(row.category || '')}</td>
            <td>${row.quantity || 0}</td>
            <td>${formatMoney(row.amount)}</td>
            <td>${escapeHtml(row.order_status || '')}</td>
            <td>${escapeHtml(row.employee_name || '')}</td>
            <td>${formatDate(row.transaction_time)}</td>
            <td>批次 ${row.batch_id || ''} / 行 ${row.source_row_no || ''}</td>
        </tr>
    `).join('');
}

function renderPagination(total, page, pageSize) {
    const el = document.getElementById('order-pagination');
    if (!el) return;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    el.innerHTML = `
        <button class="btn-small" onclick="goPage(${page - 1})" ${page <= 1 ? 'disabled' : ''}><i class="fas fa-chevron-left"></i></button>
        <span class="page-info">${page} / ${totalPages}（共 ${total} 条）</span>
        <button class="btn-small" onclick="goPage(${page + 1})" ${page >= totalPages ? 'disabled' : ''}><i class="fas fa-chevron-right"></i></button>
    `;
}

function goPage(page) {
    const totalPages = Math.max(1, Math.ceil(orderTotal / orderPageSize));
    if (page < 1 || page > totalPages) return;
    orderPage = page;
    loadOrders();
}

async function showOrderDetail(transactionType, id) {
    try {
        const result = await fetchOrderDetailV2(transactionType, id);
        const data = result.data;
        if (!data) {
            showNotification('订单不存在', 'error');
            return;
        }
        renderOrderDetail(data);
    } catch (error) {
        showNotification(`订单详情加载失败：${error.message}`, 'error');
    }
}

function renderOrderDetail(data) {
    const modal = document.getElementById('order-detail-modal');
    const body = document.getElementById('order-detail-body');
    if (!modal || !body) return;

    const amount = data.transaction_type === 'SALE' ? data.total_payment : -Math.abs(data.refund_total || 0);
    const time = data.transaction_type === 'SALE' ? data.pay_time : data.return_time;
    const status = data.transaction_type === 'SALE' ? data.order_status : data.return_status;

    body.innerHTML = `
        <div class="detail-grid">
            ${detailItem('交易类型', data.transaction_type === 'SALE' ? '销售' : '退款')}
            ${detailItem('订单ID', data.id)}
            ${detailItem('门店', `${data.store_name || ''} (${data.store_code || ''})`)}
            ${detailItem('员工', `${data.employee_name || data.salesperson_name || ''} (${data.employee_account || data.salesperson_account || ''})`)}
            ${detailItem('SA单号', data.sa_order_no)}
            ${detailItem('OD单号', data.od_delivery_no || '')}
            ${detailItem('退货单号', data.return_order_no || '')}
            ${detailItem('平台订单号', data.platform_order_no)}
            ${detailItem('SKU', data.product_sku)}
            ${detailItem('商品名称', data.product_name)}
            ${detailItem('经营分类', data.business_group || data.category_l1)}
            ${detailItem('三级分类', [data.category_l1, data.category_l2, data.category_l3].filter(Boolean).join(' / '))}
            ${detailItem('数量', data.quantity)}
            ${detailItem('金额', formatMoney(amount))}
            ${detailItem('状态', status)}
            ${detailItem('来源', data.order_source)}
            ${detailItem('交易时间', formatDate(time))}
            ${detailItem('批次ID', data.batch_id)}
            ${detailItem('来源文件', data.source_file_name)}
            ${detailItem('来源工作表', data.source_sheet_name)}
            ${detailItem('Excel行号', data.source_row_no)}
            ${detailItem('行Hash', data.row_hash)}
        </div>
        <h4>raw_payload</h4>
        <pre style="white-space:pre-wrap;max-height:260px;overflow:auto;background:#f7f7f7;padding:12px;border-radius:6px;">${escapeHtml(formatRawPayload(data.raw_payload))}</pre>
    `;
    modal.classList.remove('hidden');
}

function detailItem(label, value) {
    return `<div><strong>${escapeHtml(label)}：</strong>${escapeHtml(value == null ? '' : String(value))}</div>`;
}

function formatRawPayload(value) {
    if (!value) return '';
    if (typeof value === 'string') {
        try {
            return JSON.stringify(JSON.parse(value), null, 2);
        } catch {
            return value;
        }
    }
    return JSON.stringify(value, null, 2);
}

function closeOrderDetail() {
    document.getElementById('order-detail-modal')?.classList.add('hidden');
}

function exportOrders() {
    const url = buildOrdersExportUrlV2(currentOrderParams());
    window.open(url, '_blank');
}
