# 部署与运行说明

## 运行环境

| 项目 | 要求 |
| --- | --- |
| Python | 3.10+，当前本地使用 Python 3.12 |
| 数据库 | MySQL 8.0+ |
| 浏览器 | Chrome、Edge 等现代浏览器 |
| Python 依赖 | Flask、openpyxl、PyMySQL |

## 安装依赖

在项目目录执行：

```powershell
pip install -r requirements.txt
```

## 配置数据库

项目读取 `.env` 中的 MySQL 连接配置。可参考 `.env.example`：

```text
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=请填写本机MySQL密码
MYSQL_DATABASE=xiaomi_store
MYSQL_CHARSET=utf8mb4
```

数据库名可以自定义，但 `.env`、建库和建表命令必须保持一致，且目标库必须
安装新版事实表、维度表和查询视图。

## 初始化数据库

首次部署时执行：

```powershell
mysql -u root -p < .\sql\001_schema_v1.sql
mysql -u root -p xiaomi_store < .\sql\002_seed_rules_v1.sql
```

## 导入数据

将系统导出的 Excel 放入项目约定的数据目录后执行：

文件名必须使用月份命名：

```text
YYYY-MM.xlsx
```

例如：

```text
2026-03.xlsx
2026-04.xlsx
2026-05.xlsx
2026-06.xlsx
```

文件名月份必须和 Excel 内容月份一致。若命名为 `3.xlsx`、`4.xlsx` 这类简写，导入脚本会拒绝处理，避免月份口径混乱。

```powershell
python .\import_data_new_to_mysql.py
```

导入后可运行健康检查：

```powershell
python .\tools\data_health_check.py
```

## 启动服务

```powershell
cd .\Visualization_Panel
python .\api_v2_app.py
```

默认地址：

```text
http://127.0.0.1:5001
```

说明：正式入口是 `api_v2_app.py`，服务端口为 `5001`。

## 访问页面

| 页面 | 地址 |
| --- | --- |
| 首页经营总览 | `http://127.0.0.1:5001` |
| 门店经营分析 | `http://127.0.0.1:5001/pages/stores.html` |
| 员工经营分析 | `http://127.0.0.1:5001/pages/employees.html` |
| 订单查询追溯 | `http://127.0.0.1:5001/pages/orders.html` |

## 注意事项

- 当前阶段以本地运行和答辩演示为主，不建议临时加入 Docker、云部署、权限系统或自动调度。
- 如果 MySQL 未启动，页面会显示接口加载失败，不会影响前端静态文件本身。
- 当前主线以 `api_v2_app.py`、MySQL 和 API v2 为准。

