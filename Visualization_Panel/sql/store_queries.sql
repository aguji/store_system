-- name: stores_rank
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(v.amount) DESC) AS ranking,
    v.store_id,
    s.store_code,
    COALESCE(NULLIF(s.store_name, ''), CAST(v.store_id AS CHAR)) AS store,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS gmv,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund,
    COALESCE(SUM(v.amount), 0) AS net_gmv,
    COUNT(DISTINCT CASE
        WHEN v.transaction_type = 'SALES'
        THEN COALESCE(NULLIF(v.sa_order_no, ''), CAST(v.source_line_id AS CHAR))
    END) AS order_count
FROM vw_transaction_ledger v
LEFT JOIN dim_store s ON s.store_id = v.store_id
WHERE (%(month)s IS NULL OR v.transaction_month = %(month)s)
GROUP BY v.store_id, s.store_code, s.store_name
ORDER BY net_gmv DESC
LIMIT %(limit)s;

-- name: store_trend
SELECT
    v.transaction_month AS month,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS sales,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund,
    COALESCE(SUM(v.amount), 0) AS gmv,
    COUNT(DISTINCT CASE
        WHEN v.transaction_type = 'SALES'
        THEN COALESCE(NULLIF(v.sa_order_no, ''), CAST(v.source_line_id AS CHAR))
    END) AS order_count
FROM vw_transaction_ledger v
WHERE (%(store_id)s IS NULL OR v.store_id = %(store_id)s)
GROUP BY v.transaction_month
ORDER BY v.transaction_month;

-- name: store_category_mix
SELECT
    COALESCE(NULLIF(p.business_group, ''), NULLIF(p.category_l1, ''), '未分类') AS category,
    COALESCE(SUM(s.total_payment), 0) AS gmv,
    COUNT(DISTINCT COALESCE(NULLIF(s.sa_order_no, ''), CAST(s.sales_line_id AS CHAR))) AS order_count
FROM fact_sales_line s
LEFT JOIN dim_product p ON p.product_id = s.product_id
WHERE (%(store_id)s IS NULL OR s.store_id = %(store_id)s)
    AND (%(month)s IS NULL OR DATE_FORMAT(s.pay_time, '%%Y-%%m') = %(month)s)
GROUP BY category
ORDER BY gmv DESC;
