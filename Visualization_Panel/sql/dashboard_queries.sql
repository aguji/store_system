-- name: dashboard_summary
SELECT
    COALESCE(SUM(CASE WHEN transaction_type = 'SALES' THEN amount ELSE 0 END), 0) AS total_gmv,
    ABS(COALESCE(SUM(CASE WHEN transaction_type = 'RETURN' THEN amount ELSE 0 END), 0)) AS refund_amount,
    COALESCE(SUM(amount), 0) AS net_gmv,
    COUNT(DISTINCT CASE
        WHEN transaction_type = 'SALES'
        THEN COALESCE(NULLIF(sa_order_no, ''), CAST(source_line_id AS CHAR))
    END) AS order_count,
    COUNT(DISTINCT store_id) AS store_count,
    COUNT(DISTINCT employee_id) AS employee_count,
    COUNT(DISTINCT CASE WHEN transaction_type = 'SALES' THEN product_id END) AS sku_count,
    COUNT(CASE WHEN transaction_type = 'SALES' THEN 1 END) AS sales_line_count,
    COUNT(CASE WHEN transaction_type = 'RETURN' THEN 1 END) AS return_line_count,
    COALESCE(%(month)s, MAX(transaction_month)) AS data_month,
    MAX(transaction_time) AS data_latest_time
FROM vw_transaction_ledger
WHERE (%(month)s IS NULL OR transaction_month = %(month)s);

-- name: dashboard_monthly
SELECT
    transaction_month AS month,
    COALESCE(SUM(CASE WHEN transaction_type = 'SALES' THEN amount ELSE 0 END), 0) AS sales,
    ABS(COALESCE(SUM(CASE WHEN transaction_type = 'RETURN' THEN amount ELSE 0 END), 0)) AS refund,
    COALESCE(SUM(amount), 0) AS net,
    COUNT(DISTINCT CASE
        WHEN transaction_type = 'SALES'
        THEN COALESCE(NULLIF(sa_order_no, ''), CAST(source_line_id AS CHAR))
    END) AS order_count
FROM vw_transaction_ledger
GROUP BY transaction_month
ORDER BY transaction_month;
