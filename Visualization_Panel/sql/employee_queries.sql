-- name: employees_rank
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(v.amount) DESC) AS ranking,
    e.employee_account,
    COALESCE(NULLIF(e.employee_name, ''), e.employee_account, '未识别员工') AS employee,
    COALESCE(SUM(CASE WHEN v.transaction_type = 'SALES' THEN v.amount ELSE 0 END), 0) AS gmv,
    ABS(COALESCE(SUM(CASE WHEN v.transaction_type = 'RETURN' THEN v.amount ELSE 0 END), 0)) AS refund,
    COALESCE(SUM(v.amount), 0) AS net_gmv,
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
WHERE (%(month)s IS NULL OR v.transaction_month = %(month)s)
    AND x.exclusion_id IS NULL
GROUP BY e.employee_account, e.employee_name
ORDER BY net_gmv DESC
LIMIT %(limit)s;
