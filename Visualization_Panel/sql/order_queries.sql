-- name: order_filters
SELECT 'months' AS kind, transaction_month AS value, transaction_month AS label, NULL AS id
FROM vw_transaction_ledger
WHERE transaction_month IS NOT NULL
GROUP BY transaction_month
UNION ALL
SELECT 'stores' AS kind, CAST(s.store_id AS CHAR) AS value, COALESCE(NULLIF(s.store_name, ''), CAST(s.store_id AS CHAR)) AS label, s.store_id AS id
FROM vw_transaction_ledger v
LEFT JOIN dim_store s ON s.store_id = v.store_id
WHERE s.store_id IS NOT NULL
GROUP BY s.store_id, s.store_name
UNION ALL
SELECT 'employees' AS kind, CAST(e.employee_id AS CHAR) AS value, COALESCE(NULLIF(e.employee_name, ''), e.employee_account, CAST(e.employee_id AS CHAR)) AS label, e.employee_id AS id
FROM vw_transaction_ledger v
LEFT JOIN dim_employee e ON e.employee_id = v.employee_id
WHERE e.employee_id IS NOT NULL
GROUP BY e.employee_id, e.employee_name, e.employee_account
UNION ALL
SELECT 'categories' AS kind, COALESCE(NULLIF(p.business_group, ''), NULLIF(p.category_l1, ''), '未分类') AS value, COALESCE(NULLIF(p.business_group, ''), NULLIF(p.category_l1, ''), '未分类') AS label, NULL AS id
FROM vw_transaction_ledger v
LEFT JOIN dim_product p ON p.product_id = v.product_id
GROUP BY value
UNION ALL
SELECT 'statuses' AS kind, transaction_status AS value, transaction_status AS label, NULL AS id
FROM vw_transaction_ledger
WHERE transaction_status IS NOT NULL AND transaction_status <> ''
GROUP BY transaction_status;

-- name: sales_detail
SELECT
    'SALE' AS transaction_type,
    s.sales_line_id AS id,
    s.*,
    st.store_short_name,
    e.employee_name,
    e.employee_account,
    p.business_group,
    p.business_subgroup,
    b.source_file_name,
    b.source_file_path,
    b.source_sheet_name,
    b.source_file_hash,
    b.import_mode,
    b.period_month,
    b.status AS batch_status
FROM fact_sales_line s
LEFT JOIN dim_store st ON st.store_id = s.store_id
LEFT JOIN dim_employee e ON e.employee_id = s.employee_id
LEFT JOIN dim_product p ON p.product_id = s.product_id
LEFT JOIN etl_import_batch b ON b.batch_id = s.batch_id
WHERE s.sales_line_id = %(id)s;

-- name: return_detail
SELECT
    'REFUND' AS transaction_type,
    r.return_line_id AS id,
    r.*,
    st.store_short_name,
    e.employee_name,
    e.employee_account,
    p.business_group,
    p.business_subgroup,
    b.source_file_name,
    b.source_file_path,
    b.source_sheet_name,
    b.source_file_hash,
    b.import_mode,
    b.period_month,
    b.status AS batch_status
FROM fact_return_line r
LEFT JOIN dim_store st ON st.store_id = r.store_id
LEFT JOIN dim_employee e ON e.employee_id = r.employee_id
LEFT JOIN dim_product p ON p.product_id = r.product_id
LEFT JOIN etl_import_batch b ON b.batch_id = r.batch_id
WHERE r.return_line_id = %(id)s;
