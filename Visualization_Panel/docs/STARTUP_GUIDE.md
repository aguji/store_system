# 快速启动指南

## 1. 配置环境

```powershell
cd .\Visualization_Panel
pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`，重点确认：

```env
MYSQL_PASSWORD=请填写本机MySQL密码
MYSQL_DATABASE=xiaomi_store
```

数据库名可以自定义，但 `.env`、建库和建表命令必须一致，且目标库必须包含
新版 `fact_*`、`dim_*` 表和 `vw_transaction_ledger` 视图。

## 2. 初始化数据库

先创建数据库：

```sql
CREATE DATABASE IF NOT EXISTS xiaomi_store
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;
```

再执行：

```powershell
mysql -u root -p xiaomi_store < .\sql\001_schema_v1.sql
mysql -u root -p xiaomi_store < .\sql\002_seed_rules_v1.sql
```

## 3. 启动服务

```powershell
python .\api_v2_app.py
```

访问：

```text
http://127.0.0.1:5001
```

不要直接双击 HTML 文件，必须通过已启动的 Flask 服务访问。

## 4. 导入数据

把原始零售通订单明细放到：

```text
..\data_new
```

命名规则：

```text
YYYY-MM.xlsx
```

页面导入：

```text
http://127.0.0.1:5001/pages/import.html
```

命令行导入：

```powershell
python .\import_data_new_to_mysql.py --file ..\data_new\2025-01.xlsx
```

覆盖导入：

```powershell
python .\import_data_new_to_mysql.py --file ..\data_new\2025-01.xlsx --mode replace-month
```

## 5. 检查

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:5001/health -UseBasicParsing
python .\tools\data_health_check.py
python .\tools\excel_accuracy_check.py ..\data_new
```

## 6. 常见错误

| 错误 | 处理 |
| --- | --- |
| 数据库不存在或表结构不对 | 检查 `.env` 数据库名，并确认已执行新版建表 SQL |
| 账号或密码错误 | 检查 `.env` 的 `MYSQL_USER` / `MYSQL_PASSWORD` |
| 页面无数据 | 先建表并导入 Excel |
| 文件名错误 | 改成 `YYYY-MM.xlsx` |
| 5000 端口打不开 | 正式版本使用 `5001` |



