# 数据字典

## procurement_projects（公开政府采购项目）
- `id` 项目编号；`title` 项目名称；`industry` 行业；`province` 省份；`phase` 采购阶段
- `budget_wan` 预算金额（万元）；`agency` 采购单位；`agent` 代理机构；`date` 公告日期
- `is_it` 是否信息化项目；`it_type` 信息化类型；`is_ministry` 是否部委；`winner` 中标单位

## benefit_payments（合成补贴发放记录）
- `payment_id` 发放记录号；`person_id` 人员编号；`project` 补贴项目；`amount` 金额（元）；`pay_date` 发放日期；`bank_account` 银行账号；`approver` 审核人

## persons（合成人员）
- `person_id` 人员编号；`name` 姓名；`village` 村；`status` 状态（正常/死亡）；`death_date` 死亡日期；`bank_account` 银行账号

## benefit_payment_details（视图）
- benefit_payments + name、village、status、death_date

## vehicle_usage（模拟接入）
- `record_id` 记录号（唯一）；`vehicle_id` 车辆编号；`plate_no` 车牌（虚构）；`use_date` 用车日期
- `start_time` 开始时间；`end_time` 结束时间；`purpose` 用途；`destination` 目的地
- `mileage` 里程（公里）；`driver` 驾驶员（虚构）；`approver` 审批人（虚构）；`is_weekend` 是否周末

## regulation_documents（法规内容主库）
- `doc_id` 法规编码；`title` 全称；`short_title` 简称；`source_url` 来源；`note` 备注；`file` 原始快照文件
- `status` active/retired；`version` 版本；`sort_order` 展示顺序；`updated_at` 更新时间；`updated_by` 操作人

## regulation_articles（法条主记录）
- `article_id` 法条 ID；`doc_id` 法规编码；`article_no` 条号；`article_index` 条序；`text` 条文正文
- `status` active/retired；`version` 版本；`updated_at` 更新时间；`updated_by` 操作人；`UNIQUE(doc_id, article_no)`

## regulation_change_log（法规变更记录）
- `change_id` 变更编号；`record_type` system/article/document；`doc_id`；`article_id`；`article_no`
- `action` 初始化法规库/新增法规/新增法条/修改法条/停用法条/恢复法条/回滚法条；`before_json` 旧值；`after_json` 新值；`reason` 变更说明；`operator` 操作人；`created_at` 时间

## regulation_content_updates（法规内容变更视图）
- `change_id`；`created_at`；`action`；`doc_id`；`short_title`；`article_id`；`article_no`；`reason`；`operator`
- `article_text` 变更后条文（新增/修改后）；`before_text` 变更前条文；`article_status` 变更后状态
- 说明：视图仅包含管理台维护产生的法条级变更；初始化导入的 827 条不计入“新增法条”。
