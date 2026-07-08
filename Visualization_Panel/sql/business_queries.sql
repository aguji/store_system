-- name: business_summary
SELECT
    COALESCE(%(month)s, MAX(v.transaction_month)) AS month,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS total_gmv,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund_amount,
    COALESCE(SUM(v.amount), 0) AS net_gmv,
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES' AND COALESCE(p.is_mobile, 0) = 0 THEN v.amount
        ELSE 0
    END), 0) AS non_mobile_gmv,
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
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES' AND p.business_group = '生态链' THEN v.amount
        ELSE 0
    END), 0) AS ecosystem_gmv,
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES'
            AND (p.business_group IS NULL OR p.business_group = '' OR p.business_group = 'OTHER')
        THEN v.amount
        ELSE 0
    END), 0) AS unknown_gmv,
    MAX(v.transaction_time) AS data_latest_time
FROM vw_transaction_ledger v
LEFT JOIN dim_product p ON p.product_id = v.product_id
WHERE (%(month)s IS NULL OR v.transaction_month = %(month)s);

-- name: store_structure
SELECT
    v.store_id,
    COALESCE(NULLIF(s.store_name, ''), CAST(v.store_id AS CHAR)) AS store_name,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS total_gmv,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund_amount,
    COALESCE(SUM(v.amount), 0) AS net_gmv,
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES' AND COALESCE(p.is_mobile, 0) = 0 THEN v.amount
        ELSE 0
    END), 0) AS non_mobile_gmv,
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
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES'
            AND (p.business_group IS NULL OR p.business_group = '' OR p.business_group = 'OTHER')
        THEN v.amount
        ELSE 0
    END), 0) AS unknown_gmv
FROM vw_transaction_ledger v
LEFT JOIN dim_store s ON s.store_id = v.store_id
LEFT JOIN dim_product p ON p.product_id = v.product_id
WHERE (%(month)s IS NULL OR v.transaction_month = %(month)s)
GROUP BY v.store_id, s.store_name
ORDER BY net_gmv DESC
LIMIT %(limit)s;

-- name: employee_structure
SELECT
    v.employee_id,
    COALESCE(NULLIF(e.employee_name, ''), e.employee_account, '未识别员工') AS employee_name,
    COALESCE(NULLIF(s.store_name, ''), '') AS store_name,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS total_gmv,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund_amount,
    COALESCE(SUM(v.amount), 0) AS net_gmv,
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES' AND COALESCE(p.is_mobile, 0) = 0 THEN v.amount
        ELSE 0
    END), 0) AS non_mobile_gmv,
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
    COALESCE(SUM(CASE
        WHEN v.transaction_type = 'SALES'
            AND (p.business_group IS NULL OR p.business_group = '' OR p.business_group = 'OTHER')
        THEN v.amount
        ELSE 0
    END), 0) AS unknown_gmv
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
GROUP BY v.employee_id, e.employee_name, e.employee_account, s.store_name
ORDER BY net_gmv DESC
LIMIT %(limit)s;

-- name: classification_coverage
SELECT
    COUNT(*) AS sku_count,
    SUM(CASE WHEN business_group IS NULL OR business_group = '' OR business_group = 'OTHER' THEN 1 ELSE 0 END) AS unknown_sku_count,
    SUM(CASE WHEN is_mobile = 1 THEN 1 ELSE 0 END) AS mobile_sku_count,
    SUM(CASE WHEN is_large_appliance = 1 THEN 1 ELSE 0 END) AS large_appliance_flag_count
FROM dim_product;
