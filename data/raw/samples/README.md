# 数据接入示例

- `project_budget.csv`：用于“数据接入 → 新增数据表”的演示数据（6 行、7 字段）。
- 演示重点：`project_code` 可通过值重叠关联到 `procurement_projects.id`；`owner_person_id` 可通过字段名相近 + 值重叠关联到 `persons.person_id`。
- 该文件不会自动写入数据库；在“数据接入”勾选“使用示例 CSV”或上传该文件后，按向导确认关联并发布语义配置即可试跑“各部门的预算合计是多少”等问题。
