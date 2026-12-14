# ResearchDesk 最终升级报告

2026-12-11。工程升级覆盖质量评测、有界上下文、有限委派、研究 Skills、版本评测、Microsoft Learn MCP 和交付。候选功能可显式启用。默认运行采用单 Lead、full 上下文、v1 报告策略及关闭专项 Skills。HTTP 缓存修订稿已收到与作者一致的同学复核意见。其余保留题的人工验收、真实用户反馈和第三方复现仍待完成。

## 实验与选型结论

| 工作 | 实际结果 | 选型 |
| --- | --- | --- |
| 基线、质量与迁移 | 普通报告开发集基础组 0/5，受检 v1 和分行候选各 1/5。保留题受检 v1 和分行候选均 0/5。开发集受检 v1 与候选的固定任务要求均通过 15/15，模型事实行从 88 降至 41 | 保留原评分门槛，分行策略供试用 |
| 长资料上下文 | 首轮三组均 0/3。较高预算复测中目录 1/3，全文和分页 0/3。分页完成三题评分，累计请求与 Token 最高 | 默认 full，目录与分页按需试用 |
| 有限委派 | 明确委派时，真实串行与并行各完成两个子任务，主报告引用子任务证据，并行组观察到模型请求重叠。脚本故障实验验证未知结果恢复 | 默认单 Lead。自主试验未触发委派，报告附加说明仍有引用缺口，稳定收益待验证 |
| Skills | 修复冻结 Skill 正文读取权限，三类均在真实运行中读到对应文件并继续生成报告 | 默认关闭。真实读取已验证，各 Skill 的质量收益待对照 |
| Skill 生命周期 | 引用格式失败驱动的候选执行了旧版与候选对照，目标题两版均生成失败。候选被拒绝。回滚由隔离测试验证 | 无真实人工晋升。发布入口依赖操作员提供审批材料，文件绑定不认证审批人身份 |
| MCP | 原 Azure Blob 案例的排序句被预览截断。新版本在真实复跑中从已保存摘录找到完整句并引用，分页未增加外部请求 | 显式启用只读搜索。摘录不足以回答时保留结论 |

完整指标、失败记录、运行目录与复现方式见各阶段记录。质量试验使用项目编写的任务和 rubric。请求统计与 token 统计分别保留，金额未实测。 [基线与历史诊断](upgrade-baseline-20261211.md) · [P0 对照](upgrade-quality-20261211.md) · [上下文对照](upgrade-context-20261211.md) · [委派对照](upgrade-delegation-20261211.md)

## 三类 Skill 的真实读取验证

2026-12-14 核对发现，旧实验能够完成 Skill 发现和快照，但应用工具白名单没有开放正文所需的 read_file。修复后仅允许读取本次冻结的 /<skill>/SKILL.md，成功传回内容时记录 skill_file_read。回归测试验证未选文件、路径越界和其他文件均被拒绝。

三类专项各选一道任务：Python 子进程超时机制、SQLite 在线备份选型、SQLite 外键检查证据复核。明确要求先读专项指引后作答。选型与证据复核在首次运行成功读取。机制题首次误把研究资料当专项文件，读取被拒，但仍生成了报告。补充准确的专项路径后，机制题也取得成功读取事件。三个成功案例的后续模型请求均发生在读取之后，报告的引用编号和摘录完整性通过校验。

四次运行共 14 次模型请求，外部搜索为零。部分报告仍有超出摘录的推论或重复说明。本轮验证按需选中、读取和后续生成链路，质量变化留待同题关闭 Skill 的对照。

## Microsoft Learn 摘录截断验证

2026-12-14 为新运行启用 learn-search-v2。搜索结果仍先给预览，read_source 可以按字符偏移读取本地保存的摘录。分页继续计入工具预算，不发起 HTTP 请求。报告应将这些内容视作搜索摘录，并在摘录不足时明确保留判断。旧运行继续按冻结的 learn-search-v1 策略和回执恢复。

用 Azure Blob 版本删除顺序复跑后，完整排序句出现在保存摘录的字符区间 [554, 715)，超过 600 字符预览。模型读取了 1,859 字符的保存摘录，登记完整句并在报告中引用。链路用了 4 次模型请求和 4 次 MCP HTTP 请求，HTTP 计数在分页前后均为 4。离线回归还验证了超出第一页的证据在外部请求预算用完后仍可读取，以及重开账本后复用原搜索回执。该实验验证了由预览造成的遗漏，供应商摘录本身的完整性仍取决于搜索返回。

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
5. 读 `learn_mcp.py` 的初始化、工具发现、schema 核对及调用。每次连接的初始化、通知、发现与业务调用均受现有外部请求预算约束。响应受限并验证来源，预览进入上下文，保存的摘录可在本地分页读取，成功回执可复用。 [Microsoft Learn MCP 开发参考](https://learn.microsoft.com/en-us/training/support/mcp-developer-reference)
6. 沿 `baseline_eval.py`、`task_eval.py`、`review.py` 和 `delivery.py` 对照固定任务要求、引用支持、事实行分母、复核材料及离线验包。

## 可用于简历

- 基于 Deep Agents 和 LangGraph 实现受预算约束、可恢复的技术研究 Agent，以原文证据、工具回执和质量门槛连接研究、修订与人工复核。
- 建立冻结语料的受控评测与离线回放，公开记录候选策略的成本、退化和拒绝决定，并通过真实进程中断验证隔离故障场景。
- 将只读 Microsoft Learn MCP 搜索接入现有工具策略和预算，验证从工具发现到资料引用的真实链路。

主要开发范围在本轮后进入维护。后续证据缺口包括其余案例的人工验收、审阅者理由和第三方复现、真实并行委派的稳定收益、各 Skill 的长期收益，以及 MCP 预览不足时的研究质量。可观测性变更集中在运行诊断，Web 本轮复用已有工作台和诊断入口。
