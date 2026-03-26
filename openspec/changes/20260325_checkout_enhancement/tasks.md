# 任务清单：收银台重构与增强

## 第一阶段：环境与基础
- [x] 在 `openspec/specs/` 下创建 `checkout.md` 详细功能规格。
- [x] 更新 `Sale` 模型，增加状态字段。
- [x] 新建 `SalePayment` 模型，用于支持组合支付流水。
- [x] 执行数据库迁移。

## 第二阶段：后端逻辑调整
- [x] 简化 `checkout_main` 逻辑（移除折扣计算）。
- [x] 完善 `park_order` (挂单) 和 `recall_order` (取单) API。
- [x] 实现 `refund_order` (退款) 逻辑（含原路退回）。

## 第三阶段：前端界面开发
- [x] 重构 `sale_form.html` 改为 `checkout.html` 并优化 UI。
- [x] 集成找零计算器 (JS 驱动)。
- [x] 增加挂单选择弹窗。

## 第四阶段：测试与验收
- [x] 测试完整收银闭环。
- [x] 归档提案并更新主规范。
