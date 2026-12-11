# P0 普通报告质量对照

**开发集通过数为基础组 0/5、受检组 1/5、分行候选 1/5。** 候选改善了 SQLite 在线备份，在 PostgreSQL 队列题出现退化。三组实验均保存原稿、运行用量、评分输入和返回。独立人工复核 pending。

## 实验与复现

两组以同一 Deep Agents Lead 应用为起点，使用相同的本地导入、读取与记录引文工具、模型、资料、任务、评分标准及每题 6 次运行请求上限。基础组直接评估生成报告，受检组在同一额度内加入原稿验证和最多一次修订，再评估最终选择。两组各另有一次 rubric 评分和一次引用评分。基础组具备完整引用能力，因此这轮隔离的是受检与修订路径的增量。基础组已用预算由生成决定，受检组的修订只能花剩余预算。模型温度 0、思考关闭、SDK 重试 0，交替执行顺序，外部搜索 0。普通正文合同没有历史 200 字门槛。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m researchdesk.baseline_eval prepare evals/portfolio-cases-v1.json runs/quality-comparison --max-model-calls 6
& $py -m researchdesk.baseline_eval execute evals/portfolio-cases-v1.json runs/quality-comparison
```

候选对照在 prepare 时选择 `--arm-set candidate`。迁移实验用 `evals/upgrade-holdout-v1.json` 及 `--arm-set transfer`，两组分别为受检 v1 和受检 split-v1。计划冻结代码、依赖、Prompt、任务与资料哈希。三个批次上限分别为 80、40、80 次 SDK 请求。执行目录只创建一次。原始目录位于 `runs/upgrade-p0-development-20261211`、`runs/upgrade-p0-candidate-20261211` 和 `runs/upgrade-p0-transfer-20261211`。每题的 `metrics.json` 区分生成、修订生成、内部修订评分及外部评分。

## 开发集结果

| 任务 | 基础组 | 受检 v1 | 受检 split-v1 |
| --- | --- | --- | --- |
| SQLite 在线备份 | 未过 | 未过 | 通过 |
| PostgreSQL 队列领取 | 生成失败 | 通过 | 未过 |
| Stripe API v1 重试键 | 未过 | 未过 | 未过 |
| PostgreSQL 快照 | 未过 | 未过 | 未过 |
| SQLite 连接池外键 | 未过 | 未过 | 未过 |

| 组 | 固定 rubric 要求通过／总量 | 模型判未覆盖／事实行 | SDK 请求 | 端到端 Token | 累计秒 |
| --- | --- | --- | --- | --- | --- |
| 基础 | 12／15，另有 3 项因生成失败未评分 | 39／78，来自 4 份可评分报告 | 23 | 73,949 | 104.78 |
| 受检 v1 | 15／15 | 49／88 | 36 | 139,455 | 180.05 |
| 受检 split-v1 | 15／15 | 17／41 | 37 | 111,442 | 132.34 |

固定分母包括原任务的适用边界要求。事实行分母是模型在不同正文上给出的标签，88→41 的变化需结合人为复核解释。PostgreSQL 队列领取题的基础组失败是正文引文分隔符错误。受检 v1 的其余四题都保留了原稿，两题因为修订额度与验证预留冲突，两题因为候选未过门槛。普通报告里观察到的多事实合写、个别引文只能支撑半句、重复概括和来源元信息，与 200 字上限是不同问题。采用分行候选只针对前两项，经保留题复验再确定长期去留。

四个历史批次的人工审核材料已重新导出到本地 `runs/upgrade-p0-history-20261211/`，原结果哈希核对一致。新对照每个任务和组也单独输出 `human-review/reading.md` 和空白表单。开发集 14 份有完整评分的报告通过保存标签离线核对，包含未达门槛的结果。

## 五道保留题

| 指标 | 受检 v1 | 受检 split-v1 |
| --- | --- | --- |
| 任务通过 | 0／5 | 0／5 |
| rubric 要求通过 | 6／10，另 4 项未评分 | 10／10 |
| 模型判未覆盖／事实行 | 32／40，仅 3 份可评分任务 | 18／37，5 份可评分任务 |
| SDK 请求 | 35 | 40 |
| 端到端 Token | 125,287 | 105,699 |

v1 的 TaskGroup 和 Git 条件更新两个任务生成了原稿，修订验证因为输入过大中止。按原合同保留失败，不补跑评分。其余三题有完整评分，但未达到引用阈值。候选五题均完成评分，引用精度仍全部低于 0.9。候选与默认在通过率上持平，不晋升。Token 总量来自不同完成路径，应连同各阶段消耗和失败一起读。

保留题基于项目核对过的官方资料，人工裁决仍 pending。 [Python 3.11 TaskGroup](https://docs.python.org/3.11/library/asyncio-task.html#task-groups) · [Git 条件引用更新](https://git-scm.com/docs/git-update-ref) · [SQLite busy_timeout](https://sqlite.org/pragma.html#pragma_busy_timeout) · [PostgreSQL 18 PITR](https://www.postgresql.org/docs/18/continuous-archiving.html) · [RFC 9111 must-revalidate](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.2)
