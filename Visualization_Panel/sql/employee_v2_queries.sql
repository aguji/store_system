-- name: employees_rank
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(v.amount) DESC) AS ranking,
    e.employee_id,
    e.employee_account,
    COALESCE(NULLIF(e.employee_name, ''), e.employee_account, '未识别员工') AS employee_name,
    COALESCE(NULLIF(s.store_name, ''), '') AS store_name,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS gmv,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund,
    COALESCE(SUM(v.amount), 0) AS net_gmv,
    COUNT(DISTINCT CASE
        WHEN v.transaction_type = 'SALES'
        THEN COALESCE(NULLIF(v.sa_order_no, ''), CAST(v.source_line_id AS CHAR))
    END) AS order_count,
    CASE
        WHEN COUNT(DISTINCT CASE WHEN v.transaction_type = 'SALES' THEN COALESCE(NULLIF(v.sa_order_no, ''), CAST(v.source_line_id AS CHAR)) END) = 0
        THEN 0
        ELSE COALESCE(SUM(v.amount), 0) / COUNT(DISTINCT CASE WHEN v.transaction_type = 'SALES' THEN COALESCE(NULLIF(v.sa_order_no, ''), CAST(v.source_line_id AS CHAR)) END)
    END AS avg_order_value,
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES'
            AND (
                COALESCE(p.is_large_appliance, 0) = 1
                OR p.category_l1 IN ('白电', '电视')
                OR p.category_l2 IN ('空调', '冰箱', '洗衣机')
            )
        THEN v.amount
        ELSE 0
    END), 0) AS large_appliance_gmv,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' AND p.business_group = '生态链' THEN v.amount ELSE 0 END), 0) AS ecosystem_gmv
FROM vw_transaction_ledger v
LEFT JOIN dim_employee e ON e.employee_id = v.employee_id
LEFT JOIN dim_store s ON s.store_id = e.current_store_id
LEFT JOIN dim_product p ON p.product_id = v.product_id
LEFT JOIN cfg_employee_exclusion x
    ON x.is_active = 1
    AND (
        (x.employee_account IS NOT NULL AND x.employee_account <> '' AND x.employee_account = e.employee_account)
        OR (x.employee_name = e.employee_name)
    )
    AND DATE(v.transaction_time) >= x.effective_from
    AND (x.effective_to IS NULL OR DATE(v.transaction_time) <= x.effective_to)
WHERE (%(month)s IS NULL OR v.transaction_month = %(month)s)
    AND x.exclusion_id IS NULL
GROUP BY e.employee_id, e.employee_account, e.employee_name, s.store_name
ORDER BY net_gmv DESC
LIMIT %(limit)s;

-- name: employee_trend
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
LEFT JOIN dim_employee e ON e.employee_id = v.employee_id
LEFT JOIN cfg_employee_exclusion x
    ON x.is_active = 1
    AND (
        (x.employee_account IS NOT NULL AND x.employee_account <> '' AND x.employee_account = e.employee_account)
        OR (x.employee_name = e.employee_name)
    )
    AND DATE(v.transaction_time) >= x.effective_from
    AND (x.effective_to IS NULL OR DATE(v.transaction_time) <= x.effective_to)
WHERE (%(employee_id)s IS NULL OR v.employee_id = %(employee_id)s)
    AND x.exclusion_id IS NULL
GROUP BY v.transaction_month
ORDER BY v.transaction_month;

-- name: employee_category_mix
SELECT
    COALESCE(NULLIF(p.business_group, ''), NULLIF(p.category_l1, ''), '未分类') AS category,
    COALESCE(SUM(s.total_payment), 0) AS gmv,
    COUNT(DISTINCT COALESCE(NULLIF(s.sa_order_no, ''), CAST(s.sales_line_id AS CHAR))) AS order_count
FROM fact_sales_line s
LEFT JOIN dim_employee e ON e.employee_id = s.employee_id
LEFT JOIN dim_product p ON p.product_id = s.product_id
LEFT JOIN cfg_employee_exclusion x
    ON x.is_active = 1
    AND (
        (x.employee_account IS NOT NULL AND x.employee_account <> '' AND x.employee_account = e.employee_account)
        OR (x.employee_name = e.employee_name)
    )
    AND DATE(s.pay_time) >= x.effective_from
    AND (x.effective_to IS NULL OR DATE(s.pay_time) <= x.effective_to)
WHERE (%(employee_id)s IS NULL OR s.employee_id = %(employee_id)s)
    AND (%(month)s IS NULL OR DATE_FORMAT(s.pay_time, '%%Y-%%m') = %(month)s)
    AND x.exclusion_id IS NULL
GROUP BY category
ORDER BY gmv DESC;

-- name: active_exclusions
SELECT employee_name, employee_account, rule_code, reason
FROM cfg_employee_exclusion
WHERE is_active = 1
ORDER BY employee_name, employee_account;
