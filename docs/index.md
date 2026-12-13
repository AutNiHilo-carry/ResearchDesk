# 文档导航

## 从这里开始

| 想看什么 | 入口 |
| --- | --- |
| 安装与运行 | [快速开始](quickstart.md) |
| 真实研究案例 | [SQLite 在线备份报告与证据](portfolio-demo-v1.md#sqlite-在线备份工作台案例) · [HTTP 缓存的引用失败与复核](portfolio-http-cache-review.md) |
| Web 工作台 | [25 秒离线演示](portfolio-demo-v1.md#25-秒工作台演示) · [本地启动与操作](quickstart.md#本地网页) |
| 工程验收 | [离线 CI](offline-ci.md) · [故障恢复复验](recovery-ci.md) · [wheel 安装](wheel-installation.md) |
| 研究质量 | [直接作答对照与离线复验](upgrade-quality-20261211.md#直接作答开发集对照结果) · [早期阶段结果](status-20261123-quality.md) · [评分与人工验收边界](model-assessment-boundary.md) |
| 项目方向 | [方向约束](direction.md) · [交付机制快照](status-20261123.md) |

[最终升级报告与源码学习路线](upgrade-final-20261211.md)

## 运行与交付

- 两道不同任务在同一发布门槛下开启和关闭草稿检查，两组各通过 1/2。[迁移对照结果](final-gate-comparison-20261124.md)
- [保留两题真实对照](portfolio-reserved-result-20261123.md)：16次请求，四份完整评分均未过应用门槛；五题执行记录已齐，不把验包成功当作质量通过

- [五个后端研究案例演示](portfolio-demo-v1.md)、[首轮真实结果与预算](portfolio-cases-result-20261123.md)：21次SDK请求，保留评分失败，模型与应用门槛分别展示
- [后两题引用失败诊断](portfolio-citation-diagnosis-20261123.md)：4处保存评分缺口与1处混合句候选问题，零API导出待人工复核材料
- [继承预算的真实单轮修订](portfolio-citation-repair-20261123.md)：新增2次请求，候选引用退化被拒绝、另一题余额不足；两题保留原稿，完成态恢复无消费

- [受检工作流](checked-workflow.md)、[命令行全链路验收](workflow-cli-acceptance.md)
- [零 API 演示](offline-acceptance.md)、[离线 CI](offline-ci.md)、[wheel 安装](wheel-installation.md)
- [可验证研究交付包](delivery-v1.md)：统一报告、证据、保存评分／用量和空白复核材料，可携带离线验包
- [运行诊断](run-diagnostics.md)、[模型评分与最终验收](model-assessment-boundary.md)

## 工具、预算和恢复

- [工具控制](tool-policy.md)、[工作流工具预算](workflow-tool-budget.md)
- [模型请求预算](model-call-budget.md)、[尾部验证额度](tail-verification-budget.md)
- [恢复策略](recovery-policy.md)、[任务恢复评测](task-recovery-evaluation.md)、[恢复 CI 证据](recovery-ci.md)
- [模型响应/checkpoint 间隙](model-response-gap.md)、[评分结果落盘间隙](workflow-verification-gap.md)

## 证据、引用与修订

- [显式最终正文发布检查](final-body-gate-guide.md)：在发布前重新检查实际最终稿，超限／引用结构错误拒绝发布；检查回执不冒充语义验收或已发布结果

- [生成中的草稿检查工具](draft-inspection-guide.md)：显式启用精确字数及逐行摘录反馈，使用原工具预算，不作语义或最终验收
- [草稿检查off/on真实对照](draft-inspection-pilot-result.md)：17次请求，on两题过应用门槛但消耗更高，记录分母变化与最终稿未重检，不默认推广

- [来源上下文候选输入](source-context-inputs.md)：零API并列导出摘录合同与来源正文合同，保留版本边界和事实前提，不接入默认验收
- [来源上下文×事实性提示首轮实验](context-factorial-result-20261123.md)：12次真实评分，保留分母变化和历史分歧，未证明收益、不晋升策略

- [证据验证](evidence-verification.md)、[引用格式](citation-format.md)、[来源审计](source-audit.md)
- [单轮报告修订](report-repair.md)、[写作策略版本](report-writing-policy.md)、[写作对照](report-policy-experiment.md)
- [分句原文锚点](claim-granularity.md)、[正式分句策略](quality-clause-policy.md)、[粒度诊断](granularity-probe.md)
- [分句锚点 v2](clause-spans-v2.md)、[条件边界回归](clause-scope-regression.md)、[推断作用域边界](inference-scope-boundary.md)
- [验证组合管线](verification-pipeline.md)

## 任务评测与人工复核

- [最终发布拒绝的评测状态](publication-rejection-evaluation.md)：核验失败回执后区分publication_rejected，未发布候选不触发语义评分，保留已消费用量

- [整句事实前提v3真实对照](mixed-prompt-v3-pilot.md)：8次请求，两提示标签相同、不晋升；修复源码升级阻断旧材料只读审阅的问题

- [已讲解混合句固定回归](factuality-mixed-regression.md)：6条开发案例、5项机制测试，保留真实漏判现场，不计独立人工验收

- [四组实验双口径人工参考](context-reference-guide.md)：完整材料不展示模型标签，事实标签共用、摘录与来源支持分别填写，空表不能计为验收

- [任务评测](task-evaluation.md)、[人工审核协议](human-review.md)
- [技术选型8题](technical-selection-eval.md)、[开发侧审查](technical-selection-review-v1.md)、[模型首轮结果](technical-selection-pilot-v1.md)
- [评分合同校准](task-grading-calibration.md)、[长正文目标项复核](task-grading-replay.md)、[完整批次稳定性](task-grading-stability.md)
- [技术选型人工材料](technical-selection-human-review.md)、[引用评分分歧](judge-consistency.md)、[引用评分稳定性](judge-stability.md)
- [保存评分的人工复核操作指南](stability-review-guide.md)：全量上下文、另存空表、专用意见记录与未知状态

## 作用域、推断与候选参考

- [作用域侧车](scope-trace.md)、[语义检查合同](scope-check.md)、[人工参考口径](scope-reference-rubric.md)
- [推断证据链](inference-trace.md)、[独立推断判定](inference-assessment.md)、[推断合同 v2](inference-contract-v2.md)
- [推断校准](inference-calibration.md)

## Context 与历史

- [Context 对照实验](context-experiment.md)、[搜索返回预览](search-preview.md)
- [2026-11-23 当前交付](status-20261123.md)、[2026-11-22 阶段快照](status-20261122.md)、[2026-11-19 阶段快照](status-20261119.md)、[2026-11-17 阶段快照](status-20261117.md)、[2026-11-16 阶段快照](status-20261116.md)

文档中的本地 runs 路径不代表公开附件。固定样例、脚本供应商、模型评分与真实人工标签分别标识；不把任一类自动转换成另一类。

评测任务可通过 [任务 ID 选择](report-task-selection.md)准备，避免复制或改写原任务集。

## 历史策略对照与复放

- [后序三题真实对照](technical-selection-next-pilot.md)记录 PostgreSQL 并发与证据不足场景的分数、用量及待复核缺口。
- [逐行引用缺口视图](citation-gap-view.md)复用已有模型标签，离线定位具体句子与证据关系。
- [外部副作用题定向修订](targeted-repair-budget-result.md)记录反馈复用、实际预算停止和原稿保留结果。
- [候选修订预算快照](repair-budget-context.md)说明显式启用、输入冻结、恢复拒绝及与硬预算的边界。
- [修订预算提示真实对照](repair-budget-comparison.md)记录 off 与 snapshot-v1 的候选质量、用量及不晋升决定。
- [被拒候选联合推断核查](repair-inference-pilot.md)并列记录四句原逐行标签与独立模型意见，区分附件补充关联和正文引用质量。
- [前提正文单次修订](premise-body-pilot.md)记录未改善的引用指标、业务 rubric 漏检的长度约束及不晋升决定。
- [正文确定性约束](body-constraints.md)说明计数合同、独立应用检查状态、历史兼容和零 API 重检入口。
- [计数合同两题真实对照](counting-contract-pilot.md)记录15次真实请求、3份超长正文、模型与应用门槛差异及不晋升决定。
- [正文上限真实修订](body-limit-live-repair.md)记录缩短后的证据回退、预算不足停止和两次新增请求的回执。
- [保留结论标签复核材料](abstention-label-review.md)整理8组候选句对与4处保存标签差异，附完整上下文和空白人工表；事后开发选例不构成准确率结果。
- [事实性边界固定上下文探针](factuality-boundary-probe.md)记录6条构造案例、两次固定输入评分与3975返回 Token；与候选参考相同不代表独立人工准确率或原分歧已解决。
- [原报告完整批次复放](original-batch-stability.md)记录12行、8条证据的两次原输入评分：新增6529返回 Token，标签与历史一致，仍不确定语义正确性及跨报告差异原因。
- [v2正式复放与跨报告差异](v2-formal-stability.md)记录两轮新增评分、2条事实性排除变化及WAL覆盖率分母变化，保留原成绩，不把更高指标当作报告改进。
