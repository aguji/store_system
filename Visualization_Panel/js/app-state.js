/* 小米门店数据管理系统 - 全局应用状态 */

/**
 * AppState —— 全局单例状态对象
 * 管理当前登录用户信息、页面路由、用户偏好设置
 * 状态通过 localStorage 持久化，刷新页面不丢失
 */
const AppState = {
    /** 当前登录用户对象（含 id, username, name, role, store_code） */
    currentUser: JSON.parse(localStorage.getItem('store_user') || 'null'),
    /** 是否已登录标记 */
    isLoggedIn: localStorage.getItem('store_logged_in') === 'true',
    /** 当前所在页面标识 */
    currentPage: 'dashboard',
    /** 用户设置 */
    settings: { pageSize: 20 },
};
