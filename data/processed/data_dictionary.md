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
