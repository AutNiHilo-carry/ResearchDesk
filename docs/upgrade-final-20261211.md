# ResearchDesk 最终升级报告

2026-12-11。工程升级覆盖质量评测、有界上下文、有限委派、研究 Skills、版本评测、Microsoft Learn MCP 和交付。候选功能可显式启用。默认运行采用单 Lead、full 上下文、v1 报告策略及关闭专项 Skills。HTTP 缓存修订稿已收到与作者一致的同学复核意见。其余保留题的人工验收、真实用户反馈和第三方复现仍待完成。

## 实验与选型结论

| 工作 | 实际结果 | 选型 |
| --- | --- | --- |
| 基线、质量与迁移 | 普通报告开发集基础组 0/5，受检 v1 和分行候选各 1/5。保留题受检 v1 和分行候选均 0/5。开发集受检 v1 与候选的固定任务要求均通过 15/15，模型事实行从 88 降至 41 | 保留原评分门槛，分行策略供试用 |
| 长资料上下文 | 全文、目录和有界片段均 0/3。片段组三次都耗完请求预算，强杀恢复复用回执 | 普通使用继续选择 full |
| 有限委派 | 原生子图、共享预算与未知结果恢复通过脚本验证。三题共六个允许委派的真实运行没有发起委派 | 可选串行和最多双任务并行。真实委派质量、并行收益及真实故障指标未建立 |
| Skills | 关闭 1/3，全量 0/3，按需无通过且有一项评分未知。三道题的按需选择都命中 evidence-verification | 保留三份 Skill 和按需候选，三类 Skill 的独立效果仍缺数据 |
| Skill 生命周期 | 引用格式失败驱动的候选执行了旧版与候选对照，目标题两版均生成失败。候选被拒绝。回滚由隔离测试验证 | 无真实人工晋升。发布入口依赖操作员提供审批材料，文件绑定不认证审批人身份 |
| MCP | Azure Blob 案例实际发出 8 个 MCP HTTP 请求，使用了 4 次模型请求和 13,685 tokens。报告引用了搜索结果，同时记录排序结论因预览截断而未解决 | 单个只读工具显式启用，阶段结论为真实调用可用，研究结论仍待复核 |

完整指标、失败记录、运行目录与复现方式见各阶段记录。质量试验使用项目编写的任务和 rubric。请求统计与 token 统计分别保留，金额未实测。 [基线与历史诊断](upgrade-baseline-20261211.md) · [P0 对照](upgrade-quality-20261211.md) · [上下文对照](upgrade-context-20261211.md) · [委派对照](upgrade-delegation-20261211.md)

## 交付与验收

CityMate 多级缓存、Java 8 GC 和框架检查点与工具回执三题使用冻结的本地公开资料摘记或项目文档，生成 3 份报告。分别保存 6、6、9 条证据，3 份均通过引文结构与摘录对应检查。合计 9 次模型请求、40,423 tokens，0 次工具外部查询。缓存与 GC 案例未执行 CityMate 压测或 JVM 实测。原始报告位于 `runs/upgrade-real-research-20261211`，其中 `plan.json` 保存原问题、资料哈希及预算，`results.json` 记录运行路径。 [Memcached](https://docs.memcached.org/userguide/) · [Redis Tracking](https://redis.io/docs/latest/develop/reference/client-side-caching/) · [Java 8 收集器](https://docs.oracle.com/javase/8/docs/technotes/guides/vm/gctuning/collectors.html)

从独立评分已完成的普通报告另生成了 PostgreSQL 队列领取、SQLite 在线备份和 HTTP 过期缓存三个可携带交付包，均通过离线验包。应用门槛分别为通过、通过和失败，空白人工审核表随包提供。本地入口位于 `runs/upgrade-final-20261211/deliveries`。交付包验收检查保存证据、标签和文件一致性。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m researchdesk.delivery verify runs/upgrade-final-20261211/deliveries/http_stale_revalidate
& $py -m researchdesk.delivery create runs/upgrade-p0-candidate-20261211/execution/sqlite_live_backup/split/evaluation --dataset evals/portfolio-cases-v1.json --output runs/reproduced-backup-delivery
```

有本地案例原始资料时，用下面命令重跑。使用计划中的完整问题和对应目录的 `sources.txt`。真实执行会调用 DeepSeek。

```powershell
& $py -m researchdesk.cli "<plan.json 中的完整问题>" --document "<案例目录>/sources.txt" --local-only --disable-generation-thinking --max-model-calls 6 --max-tool-calls 10 --max-provider-requests 0 --tool-retries 0 --report-policy split-v1 --output runs/reproduced-research
```

全量回归日志保存在 `runs/upgrade-final-20261211/pytest.log`，该轮在交付兼容性修改前通过 1,203 项。随后 86 项交付、审核和基线回归通过。历史原始运行继续保存在各自目录。

### HTTP 缓存案例的人工复核

[HTTP 缓存的引用失败与复核](portfolio-http-cache-review.md)

原报告在普通报告保留集未通过应用门槛。保存评分为 5/7 条引用完整支持、5/7 个事实单元覆盖。核心结论没有就近引用，另一行把成功验证和断连处置合写，两条引文分别只支持其中一部分。

离线候选将断连时的错误处理和成功验证后的复用条件分开，并沿用冻结的两条摘录。2026-12-12，项目作者确认两条引文均能支撑整句，两项任务要求均已回答，候选稿可作为该题交付稿。作者意见已通过离线导入校验。一位由作者介绍的同学随后对两条引文及作答完整性给出一致判断，已另行离线导入。该轮为聊天复核，未附逐项理由，身份及独立性未单独核验。修订稿尚未作为运行产物发布，原保留题门槛结果仍为失败。复核材料和收据位于本地 `runs/upgrade-final-20261211/author-reviewed-http-with-agreement/`。

## 源码学习路线

1. 从 `cli.py`、`agent.py`、`recovery.py` 跟踪输入、模型工具调用和检查点。Deep Agents/LangGraph 提供 Agent、子图和检查点，应用冻结策略并决定何时复用回执、降级或交人工处理。
2. 读 `policy.py`、`storage.py`、`model_budget.py`，沿调用标识追踪预算预留、工具回执及失败或未知请求。对照 `inspect_run.py` 的字段白名单和两次真实进程强杀记录。
3. 读 `context_policy.py` 和 `tools.py` 的分页读取。理解字符偏移、冻结资料和往返成本，再阅读 `delegation.py` 的已完成、未知及失败状态。
4. 读 `skills_policy.py` 和 `research_skills`。Deep Agents 负责发现和加载，应用负责选择、快照、版本验证。阅读 `skill_lifecycle.py` 的配对评测、人工审批材料、原子版本文件及回滚测试。这个接口目前以 Python 函数暴露。
5. 读 `learn_mcp.py` 的初始化、工具发现、schema 核对及调用。每次连接的初始化、通知、发现与业务调用均受现有外部请求预算约束。响应受限并验证来源，摘要进入上下文，已保存的成功回执可复用。 [Microsoft Learn MCP 开发参考](https://learn.microsoft.com/en-us/training/support/mcp-developer-reference)
6. 沿 `baseline_eval.py`、`task_eval.py`、`review.py` 和 `delivery.py` 对照固定任务要求、引用支持、事实行分母、复核材料及离线验包。

## 可用于简历

- 基于 Deep Agents 和 LangGraph 实现受预算约束、可恢复的技术研究 Agent，以原文证据、工具回执和质量门槛连接研究、修订与人工复核。
- 建立冻结语料的受控评测与离线回放，公开记录候选策略的成本、退化和拒绝决定，并通过真实进程中断验证隔离故障场景。
- 将只读 Microsoft Learn MCP 搜索接入现有工具策略和预算，验证从工具发现到资料引用的真实链路。

主要开发范围在本轮后进入维护。后续证据缺口包括其余案例的人工验收、审阅者理由和第三方复现、真实并行委派效果、各 Skill 的长期收益，以及 MCP 预览不足时的研究质量。可观测性变更集中在运行诊断，Web 本轮复用已有工作台和诊断入口。
