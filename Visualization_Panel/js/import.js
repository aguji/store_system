/* 小米门店数据管理系统 - Excel 导入（对接 Flask 后端）
 *
 * 前端只负责文件选择和上传，Excel 解析由 Flask 后端处理。
 * 不再在浏览器端进行 Excel 解析和数据写入。
 */

// ============================================================================
// 页面初始化 —— 绑定导入按钮
// ============================================================================
document.addEventListener('DOMContentLoaded', async () => {
    await loadSidebar('import');  // 加载侧边栏

    // 销售表导入按钮
    const btnSales = document.getElementById('btn-import-sales');
    const fileSales = document.getElementById('file-sales');
    if (btnSales && fileSales) {
        btnSales.addEventListener('click', () => {
            const file = fileSales.files[0];
            if (!file) { showNotification('请先选择文件', 'warning'); return; }
            importSalesFile(file);
        });
        // 选择新文件时清除旧的状态
        fileSales.addEventListener('change', () => clearImportStatus('sales'));
    }

    // 订单明细导入按钮（带月份重复检查）
    const btnOrders = document.getElementById('btn-import-orders');
    const fileOrders = document.getElementById('file-orders');
    if (btnOrders && fileOrders) {
        btnOrders.addEventListener('click', async () => {
            const file = fileOrders.files[0];
            if (!file) { showNotification('请先选择文件', 'warning'); return; }
            const nameError = validateSourceExcelName(file.name);
            if (nameError) {
                showImportNameError('orders', nameError);
                return;
            }

            // 从文件名提取月份，检查是否已有导入数据
            const month = file.name.replace(/\.xlsx$/i, '');
            try {
                const check = await checkMonthImport(month);
                if (check.exists) {
                    // 已有数据 → 弹窗确认是否覆盖
                    const confirmed = await showReplaceConfirmModal(month);
                    if (!confirmed) {
                        showNotification('已取消导入', 'info');
                        return;
                    }
                    // 用户确认覆盖 → 带 replace 标志导入
                    await importOrdersFile(file, true);
                } else {
                    // 无重复 → 正常导入
                    await importOrdersFile(file, false);
                }
            } catch (e) {
                // 检查接口失败，尝试普通导入（降级兼容）
                console.warn('月份检查失败，尝试直接导入:', e);
                await importOrdersFile(file, false);
            }
        });
        // 选择新文件时清除旧的状态
        fileOrders.addEventListener('change', () => clearImportStatus('orders'));
    }
});

/**
 * 选择新文件时，清除之前的导入状态和提示信息
 */
function clearImportStatus(type) {
    const status = document.getElementById(`${type}-status`);
    const textEl = document.getElementById(`${type}-progress-text`);
    const wrap = document.getElementById(`${type}-progress-wrap`);
    const bar = document.getElementById(`${type}-progress-bar`);

    if (status) status.textContent = '';
    if (textEl) textEl.textContent = '';
    if (wrap) wrap.style.display = 'none';
    if (bar) bar.style.width = '0%';
}

/**
 * 显示覆盖导入确认弹窗
 * @param {string} month - YYYY-MM 格式的月份
 * @returns {Promise<boolean>} true=用户确认覆盖, false=取消
 */
function showReplaceConfirmModal(month) {
    return new Promise((resolve) => {
        const modal = document.getElementById('replace-modal');
        const msg = document.getElementById('replace-modal-message');
        if (!modal || !msg) {
            // 兜底：如果没有弹窗元素，直接用原生 confirm
            resolve(confirm(`月份 ${month} 已有导入数据，确定要覆盖重新导入吗？\n\n注意：覆盖后将删除旧数据并重新导入，不可撤销。`));
            return;
        }
        msg.textContent = `月份 ${month} 已有导入数据，确定要覆盖重新导入吗？`;
        modal.style.display = 'flex';

        const cancelBtn = document.getElementById('btn-replace-cancel');
        const confirmBtn = document.getElementById('btn-replace-confirm');
        const cleanup = () => {
            modal.style.display = 'none';
            if (cancelBtn) cancelBtn.onclick = null;
            if (confirmBtn) confirmBtn.onclick = null;
        };
        if (cancelBtn) cancelBtn.onclick = () => { cleanup(); resolve(false); };
        if (confirmBtn) confirmBtn.onclick = () => { cleanup(); resolve(true); };
    });
}

function validateSourceExcelName(fileName) {
    if (!/\.xlsx$/i.test(fileName || '')) {
        return '请上传 .xlsx 格式的 Excel 文件。';
    }
    const stem = fileName.replace(/\.xlsx$/i, '');
    if (!/^20\d{2}-(0[1-9]|1[0-2])$/.test(stem)) {
        return `文件名不符合规定：${fileName}。请改名为 YYYY-MM.xlsx，例如 2026-03.xlsx。`;
    }
    return '';
}

function showImportNameError(type, message) {
    const status = document.getElementById(`${type}-status`);
    const textEl = document.getElementById(`${type}-progress-text`);
    const wrap = document.getElementById(`${type}-progress-wrap`);
    const bar = document.getElementById(`${type}-progress-bar`);

    if (wrap) wrap.style.display = 'none';
    if (bar) bar.style.width = '0%';
    if (status) status.innerHTML = '<span style="color:#f44336;">文件命名错误</span>';
    if (textEl) textEl.textContent = message;
    showNotification(message, 'error');
}

// ============================================================================
// UI 层导入包装函数（带进度条和状态反馈）
// ============================================================================

/**
 * 导入月度销售表（UI 包装）
 * 将文件上传到 Flask 后端 /api/import/sales，由后端解析并写入 MySQL
 */
async function importSalesFile(file) {
    const status = document.getElementById('sales-status');
    const bar = document.getElementById('sales-progress-bar');
    const wrap = document.getElementById('sales-progress-wrap');
    const textEl = document.getElementById('sales-progress-text');

    if (status) status.textContent = `正在上传并导入：${file.name} ...`;
    if (wrap) wrap.style.display = 'block';
    if (bar) bar.style.width = '35%';

    try {
        const result = await importSales(file);  // 调用 api.js 中的 apiUpload
        if (result.month) localStorage.setItem('store_selected_month', result.month);
        if (bar) bar.style.width = '100%';
        if (status) status.innerHTML = '<span style="color:#4CAF50;">导入成功</span>';
        if (textEl) textEl.textContent = `成功导入 ${result.inserted} 条月度销售汇总（月份：${result.month}）。`;
        showNotification(`销售导入完成：${result.inserted} 条汇总`, 'success');
    } catch (e) {
        if (bar) bar.style.width = '0%';
        if (status) status.innerHTML = '<span style="color:#f44336;">导入失败</span>';
        if (textEl) textEl.textContent = '错误：' + e.message;
        showNotification('导入失败：' + e.message, 'error');
    }
    setTimeout(() => {
        if (wrap) wrap.style.display = 'none';
        if (bar) bar.style.width = '0%';
    }, 5000);
}

/**
 * 导入订单明细（UI 包装）
 * 将文件上传到 Flask 后端 /api/import/orders，由后端解析并写入 MySQL
 * @param {File} file - Excel 文件
 * @param {boolean} replace - 是否覆盖导入已有月份
 */
async function importOrdersFile(file, replace = false) {
    const status = document.getElementById('orders-status');
    const bar = document.getElementById('orders-progress-bar');
    const wrap = document.getElementById('orders-progress-wrap');
    const textEl = document.getElementById('orders-progress-text');

    const actionLabel = replace ? '覆盖导入' : '导入';
    if (status) status.textContent = `正在${actionLabel}：${file.name} ...`;
    if (wrap) wrap.style.display = 'block';
    if (bar) bar.style.width = '35%';

    try {
        const result = replace ? await importOrdersWithReplace(file) : await importOrders(file);
        if (result.month) localStorage.setItem('store_selected_month', result.month);
        if (bar) bar.style.width = '100%';
        const message = result.message || `成功导入 ${result.inserted} 条订单明细。`;
        if (status) status.innerHTML = '<span style="color:#4CAF50;">导入完成</span>';
        if (textEl) textEl.textContent = `${message} 销售 ${result.sales_rows || 0} 行，退货 ${result.return_rows || 0} 行。`;
        showNotification(message, 'success');
    } catch (e) {
        if (bar) bar.style.width = '0%';
        if (status) status.innerHTML = '<span style="color:#f44336;">导入失败</span>';
        if (textEl) textEl.textContent = '错误：' + e.message;
        showNotification('导入失败：' + e.message, 'error');
    }
    setTimeout(() => {
        if (wrap) wrap.style.display = 'none';
        if (bar) bar.style.width = '0%';
    }, 5000);
}
