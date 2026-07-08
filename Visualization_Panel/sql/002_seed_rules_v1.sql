-- Initial employee exclusion rules.

USE xiaomi_store;

INSERT INTO cfg_employee_exclusion (
  employee_account,
  employee_name,
  rule_code,
  reason,
  effective_from,
  effective_to,
  is_active
) VALUES
  (NULL, '朱蔷薇', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1),
  (NULL, '黄桂斌', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1),
  (NULL, '刘烨', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1),
  (NULL, '冯伟志', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1),
  (NULL, '钟秋香', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1),
  (NULL, '董基宇', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1),
  (NULL, '伍浩彬', 'EXCLUDE_FROM_RANKING', 'Initial exclusion list', '2026-01-01', NULL, 1)
ON DUPLICATE KEY UPDATE
  reason = VALUES(reason),
  effective_to = VALUES(effective_to),
  is_active = VALUES(is_active),
  updated_at = CURRENT_TIMESTAMP;
