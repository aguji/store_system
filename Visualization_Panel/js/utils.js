/* 小米门店数据管理系统 - 通用工具函数 */

/**
 * HTML 转义 —— 防止 XSS 攻击，将特殊字符转为 HTML 实体
 * @param {string} text - 原始文本
 * @returns {string} 转义后的安全文本
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text || '';
    return div.innerHTML;
}

/**
 * 显示页面顶部通知条
 * @param {string} message - 通知内容
 * @param {string} type - 通知类型：info(蓝) / success(绿) / warning(橙) / error(红)
 */
function showNotification(message, type = 'info') {
    const el = document.getElementById('notification');
    const msg = document.getElementById('notification-message');
    if (!el || !msg) { alert(message); return; }  // 回退到 alert
    msg.textContent = message;
    const colors = { info: '#2196F3', success: '#4CAF50', warning: '#FF9800', error: '#F44336' };
    el.style.backgroundColor = colors[type] || colors.info;
    el.classList.remove('hidden');
    setTimeout(() => el.classList.add('hidden'), 3000);  // 3 秒后自动消失
}

/**
 * 金额格式化 —— 显示为 ¥xxx.xx（带千位分隔符）
 * @param {number} val - 金额数值
 * @returns {string} 格式化后的金额字符串
 */
function formatMoney(val) {
    if (val == null || isNaN(val)) return '¥0.00';
    return '¥' + Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/**
 * 日期格式化 —— 显示为中文日期时间格式
 * @param {string} str - 日期字符串
 * @returns {string} 格式化后的日期，如 "2024-05-01 14:30"
 */
function formatDate(str) {
    if (!str) return '';
    try {
        const d = new Date(str);
        return d.toLocaleDateString('zh-CN') + ' ' + d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    } catch {
        return str;  // 解析失败返回原值
    }
}

/**
 * 获取当前月份 —— 格式 YYYY-MM
 * @returns {string} 如 "2024-06"
 */
function getCurrentMonth() {
    const d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
}

/**
 * 百分比格式化 —— 保留一位小数
 * @param {number} val - 百分比数值（如 85.6）
 * @returns {string} 如 "85.6%"
 */
function getPercentage(val) {
    if (val == null || isNaN(val)) return '0%';
    return Number(val).toFixed(1) + '%';
}

/**
 * 退出登录 —— 清除本地存储的用户信息并跳转到登录页
 */
function logout() {
    localStorage.removeItem('store_user');
    localStorage.removeItem('store_logged_in');
    // 根据当前页面路径计算登录页的相对路径
    const href = window.location.href;
    let depth = 0;
    if (href.includes('/pages/user/')) depth = 2;
    else if (href.includes('/pages/')) depth = 1;
    const base = depth > 0 ? '../'.repeat(depth) : '';
    window.location.href = base + 'pages/user/login.html';
}

/**
 * 加载侧边栏导航 —— 动态生成左侧菜单 HTML
 * @param {string} activePage - 当前激活的页面标识（dashboard/orders/stores/import）
 */
async function loadSidebar(activePage) {
    const sb = document.getElementById('sidebar-container');
    if (!sb) return;

    // 计算当前页面相对于项目根目录的深度，修正相对路径
    const href = window.location.href;
    let depth = 0;
    if (href.includes('/pages/user/')) depth = 2;
    else if (href.includes('/pages/')) depth = 1;
    const base = depth > 0 ? '../'.repeat(depth) : '';

    // 菜单项配置
    const menu = [
        { id: 'dashboard', icon: 'fa-chart-pie', label: '数据仪表盘', href: base + 'index.html' },
        { id: 'orders', icon: 'fa-list-alt', label: '订单明细', href: base + 'pages/orders.html' },
        { id: 'stores', icon: 'fa-store-alt', label: '门店分析', href: base + 'pages/stores.html' },
        { id: 'employees', icon: 'fa-user-tie', label: '员工分析', href: base + 'pages/employees.html' },
        { id: 'import', icon: 'fa-upload', label: '数据导入', href: base + 'pages/import.html' },
    ];

    // 构建侧边栏 HTML
    let h = '<div class="sidebar-header"><i class="fas fa-store fa-2x"></i><h3>小米门店管理</h3></div><nav class="sidebar-nav">';
    menu.forEach(m => {
        h += `<a href="${m.href}" class="sidebar-item${m.id === activePage ? ' active' : ''}"><i class="fas ${m.icon}"></i><span>${m.label}</span></a>`;
    });
    h += '</nav><div class="sidebar-footer"><span id="sidebar-user"><i class="fas fa-user-shield"></i> 管理员</span><br><button onclick="logout()" class="btn-logout-sidebar"><i class="fas fa-sign-out-alt"></i> 退出</button></div>';
    sb.innerHTML = h;

    // 更新登录用户名显示
    const user = JSON.parse(localStorage.getItem('store_user') || 'null');
    const ue = document.getElementById('sidebar-user');
    if (ue && user) ue.innerHTML = `<i class="fas fa-user-shield"></i> ${escapeHtml(user.name)}`;
}
