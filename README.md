# 门店经营数据分析与订单追溯系统

基于 Flask、MySQL、Chart.js 的门店经营数据分析系统。系统支持从零售通订单/退货 Excel 导入数据，沉淀到 MySQL 事实库，并提供首页总览、门店分析、员工分析、订单追溯和数据导入页面。

## 功能

- 原始 Excel 订单/退货明细导入
- MySQL 维度表、事实表和查询视图
- 首页经营指标看板
- 门店经营分析
- 员工经营分析
- 订单查询与追溯
- 数据健康检查
- 导入文件命名校验和覆盖导入

## 目录

```text
.
├── Visualization_Panel/      # 正式项目代码
├── data_new/                 # 本地放新版原始 Excel，真实数据不上传
├── data_old/                 # 本地放历史/参考数据，真实数据不上传
├── outputs/                  # 本地导出结果，不上传
├── templates/                # 本地模板目录
├── tools/                    # 外层预留工具目录
└── xiaomiapp_preference/     # 本地参考素材目录
```

## 快速启动

```powershell
cd .\Visualization_Panel
pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`：

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=请填写本机MySQL密码
MYSQL_DATABASE=xiaomi_store
MYSQL_CHARSET=utf8mb4
```

数据库名可以自定义，但配置、建库和建表命令必须保持一致，并且必须执行
`sql/001_schema_v1.sql` 创建新版事实表、维度表和查询视图。只有旧版
`tb_order` 等表的数据库不能直接运行新版页面。

创建数据库并建表：

```sql
CREATE DATABASE IF NOT EXISTS xiaomi_store
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;
```

```powershell
mysql -u root -p xiaomi_store < .\sql\001_schema_v1.sql
mysql -u root -p xiaomi_store < .\sql\002_seed_rules_v1.sql
```

启动：

```powershell
python .\api_v2_app.py
```

打开：

```text
http://127.0.0.1:5001
```

不要直接双击 HTML 文件，页面需要通过正在运行的 Flask 服务访问。

完整教程见：

```text
Visualization_Panel/运行教程.md
Visualization_Panel/docs/STARTUP_GUIDE.md
```

## 数据导入

把原始订单明细 Excel 放入：

```text
data_new/
```

文件名必须是：

```text
YYYY-MM.xlsx
```

例如：

```text
2025-01.xlsx
```

页面导入：

```text
http://127.0.0.1:5001/pages/import.html
```

命令行导入：

```powershell
python .\import_data_new_to_mysql.py --file ..\data_new\2025-01.xlsx
```

## 隐私说明

仓库不包含真实业务 Excel、数据库文件或 `.env`。

不要上传：

```text
.env
*.xlsx
*.xls
*.csv
*.db
outputs/
```

这些规则已经写入 `.gitignore`。
