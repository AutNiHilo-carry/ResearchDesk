# ResearchDesk 交接与复现

## 从干净环境复现

使用 Windows 和 Python 3.11，检出工程验收提交并运行无密钥演示。安装依赖需要联网。

```powershell
git clone https://github.com/AutNiHilo-carry/ResearchDesk.git
Set-Location ResearchDesk
git checkout 425fdb5f846674f2bb24721249b891abd2d8265f
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.lock.txt
& $py -m pip install --no-deps -e .
& $py -m pip check
& $py -m researchdesk.acceptance_demo --output runs/independent-reproduction
```

复现者记录提交 SHA、Python 版本、退出码和生成的 summary.md。预期状态为 mechanism_checks_passed，模型及外部搜索调用均为零。项目侧已从该提交的源码归档重放演示，复用了现有 Python 环境。第三方复现回执待提交。GitHub CI 已从干净检出完成全量回归、强杀证据归档和 wheel 验收。 [工程验收](https://github.com/AutNiHilo-carry/ResearchDesk/actions/runs/49252253530)

## 源码学习顺序

| 从这里读 | 框架提供 | 应用层贡献 |
| --- | --- | --- |
| [agent.py](../src/researchdesk/agent.py) 与 [recovery.py](../src/researchdesk/recovery.py) | Agent 循环、LangGraph 检查点及子图 | 冻结运行策略，决定已完成回执复用、未知状态处置与重新执行 |
| [policy.py](../src/researchdesk/policy.py) 与 [model_budget.py](../src/researchdesk/model_budget.py) | 工具调用机制、模型客户端 | 权限、次数、超时、有限重试与持久化父子共享预算 |
| [ledger.py](../src/researchdesk/ledger.py) 到 [review.py](../src/researchdesk/review.py) | 模型与结构化输出 | 证据台账、逐字匹配、语义判定、离线复验与人工意见绑定 |
| [delegation.py](../src/researchdesk/delegation.py) 与 [skills_policy.py](../src/researchdesk/skills_policy.py) | Deep Agents 子任务、Skill 发现与读取工具 | 委派上限、结果回执、冻结快照及只读访问范围 |
| [learn_mcp.py](../src/researchdesk/learn_mcp.py) 与 [tools.py](../src/researchdesk/tools.py) | Microsoft Learn 提供搜索服务 | HTTP 预算、响应校验、搜索摘录落盘和无额外请求的本地翻页 |

答辩时可以沿一条证据编号追踪：工具返回摘录 → 台账保存 → 主报告引用 → 语义复核。再用故障回执解释为什么遇到结果未知时暂停重发。 [实验和源码记录](upgrade-final-20261211.md)

## 实验结果与简历成果

| 实验 | 已有证据 | 适用范围 |
| --- | --- | --- |
| 基础 Agent 与受检流程 | 五题开发集的应用门槛通过数为 0/5 和 1/5。 [开发集对照](upgrade-quality-20261211.md#开发集结果) | 两组均使用证据台账，实验衡量验证和有限修订的增量。 |
| Evidence Ledger 消融 | 现有实验比较的是报告策略和受检流程，尚无关闭台账的独立对照。 [评测设计](upgrade-quality-20261211.md#实验与复现) | 可描述证据追溯与引用复核能力。台账对引用精度和覆盖率的独立贡献尚未量化。 |
| 进程中断与恢复 | 确认注入的三个强杀窗口均通过结构性恢复。三个完成态再次恢复均未增加模型调用。 [故障矩阵](recovery-ci.md) · [恢复断言](task-recovery-evaluation.md) | 使用脚本模型和真实检查点，结果适用于所测窗口。尚待完成的幂等步骤可重放。 |
| 上下文策略 | 全文、目录、分页均完成三次试验，门槛分别通过 0/3、1/3、0/3。分页组完成三题评分，累计 Token 最高。 [上下文对照](upgrade-context-20261211.md#提高请求上限后的最后一次对照) | 各组的评分完成数不同。保留全文作为默认。 |
| SubAgent 串并行 | 明确委派时两组各完成两个子任务并消耗 8 次模型请求。并行组观测到请求重叠，单次耗时为 13.6 秒，串行为 16.7 秒。 [串并行对照](upgrade-delegation-20261211.md#双资料任务的自主选择与串并行验证) | 单题单次记录可证明并发执行，稳定耗时收益和质量提升尚待验证。 |

可直接用于简历的三条表述：

- 基于 Deep Agents 和 LangGraph 构建可恢复技术研究 Agent，设计持久化预算、工具回执和恢复策略。覆盖 3 个真实进程强杀窗口，结构性恢复 3/3，完成态重复恢复未新增模型调用。
- 实现证据台账和引用复核，支持按证据编号回查来源及原文。对照评测的 6 份报告均完成离线复验，覆盖含代码块报告的复核导出及全文完整性校验。
- 实现子 Agent 证据回传与父子共享请求预算。真实双任务对照中，串并行各用 8 次模型请求，验证并行请求重叠与主报告引用子任务证据。

## 代表性报告复核

- 真实委派。子任务引用支持 integrity_check 无法排除外键违规、应使用 foreign_key_check。并行组原稿的列含义说明沿用了同一引用，超出摘录范围。展示用精简稿保留原有核心答复，去掉题目未要求的列说明。
- Microsoft Learn MCP。保存的完整摘录直接支持当前版本删除发生在关联的先前版本和快照删除之后。第二条摘录支持策略配置要求。结论针对文档的生命周期规则，运行本身验证的是取证和引用链路。
- 原报告、摘录、哈希和复核问题另行归档。上述为项目协作者逐条核对，人工答卷待收。


## Skills 同任务对照

三道题各运行一次关闭和按需模式，配对内使用相同问题、冻结摘录、模型和请求上限，顺序交替。按需组分别读到机制研究、技术选型和证据复核的冻结文件，六份报告均生成并通过逐字引用完整性检查。

| 任务 | 关闭：请求 / Token | 按需：请求 / Token | 报告核对 |
| --- | --- | --- | --- |
| Python 子进程超时 | 4 / 8,196 | 3 / 9,493 | 两组回答了清理顺序，按需组增加状态变化表和验证步骤，仍有超出摘录的细节 |
| SQLite 在线备份选型 | 3 / 6,435 | 3 / 9,850 | 两组都选择有分步证据的 Online Backup API，按需组给出更明确的对照指标，但仍有能力判断超出摘录 |
| SQLite 外键核查 | 4 / 8,275 | 3 / 8,957 | 核心结论相同，两组都存在延伸操作说明需要收窄的问题 |
| 合计 | 11 / 22,906 | 9 / 28,300 | 按需读取可用，单次对照未验证质量改善，默认关闭 |

原先的评分入口给运行问题追加含 evidence 的统一指引，导致按需组三题全命中证据复核。该轮保留为无效选路记录，消耗 29 次模型请求，有两份报告评分失败。上表来自原始问题 CLI 重跑的 20 次生成请求，采用逐句抽查，不沿用失效轮次的评分。本轮外部搜索为零。

工程验收提交通过本地全量 1,208 项、最终重点回归 56 项与干净源码副本的零 API 演示。交接更新为文档。
