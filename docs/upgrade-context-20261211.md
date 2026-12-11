# 长资料上下文对照

默认 full 继续用于常规运行。可选 `--context-mode enhanced --local-only` 会先提供目录和快照标识，随后用 `read_source(source_id, start)` 返回最多 4,000 字符和下一页位置。资料原文保存在 Evidence Ledger。模型只收到索引和主动读取的片段。来源全文、精确摘录校验、回执和预算沿用现有机制。

调用入口是 `cli.py` / `workflow.py`，目录及持久化绑定由 `context_policy.py` 负责，`tools.py` 负责片段与完整原文间的对应。Deep Agents 继续提供图、消息和框架的上下文处理能力。应用层实现目录、分页和持久绑定。关闭进程后恢复沿用冻结策略，历史 full 和 catalog 使用原读法。分片跨过关键句时，Agent 需要读取相邻范围或选择重叠的偏移。

## 实验

三题使用真实技术文档的冻结文本，分别研究 PostgreSQL 18 表级锁及死锁、SQLite WAL 检查点和 Python 3.11 asyncio 取消。三组运行相同任务、模型、裁决器、候选 rubric 与预算，每题每组最多 7 次运行请求和 2 次独立评分请求，最多 81 次 SDK 请求，外部搜索 0。轮换策略顺序。语料保存在 `runs/upgrade-context-corpus-20261211-b`，计划与原始结果保存在 `runs/upgrade-context-ablation-20261211`。 [PostgreSQL](https://www.postgresql.org/docs/18/explicit-locking.html) · [SQLite](https://www.sqlite.org/wal.html) · [Python](https://docs.python.org/3.11/library/asyncio-task.html)

| 策略 | 三题通过 | 完成评分 | 初始字符范围 | SDK 请求 | 端到端 Token | 累计秒 |
| --- | --- | --- | --- | --- | --- | --- |
| full | 0／3 | 1／3 | 8,126–16,493 | 17 | 146,984 | 126.52 |
| catalog | 0／3 | 1／3 | 563–590 | 16 | 99,295 | 96.56 |
| enhanced | 0／3 | 0／3 | 798–821 | 21 | 90,376 | 56.64 |

Enhanced 三题都花完了运行额度，其中两题生成失败，一题生成后无额度验证。两份完成评分的报告各满足其题目 3 项要求，但均未达到引用门槛。其余七组的固定要求覆盖及引用质量缺失，无法比较任务级信息损失。较少 Token 伴随较少评分完成，不能视为等质量降本。每题每组的 `metrics.json` 记录工具成功率、阶段消耗及逐轮正文字符数，字符数不含工具 schema 等完整供应商载荷。

一次真实进程强杀使用脚本模型，在证据工具回执提交后终止。恢复复用回执，保持 enhanced、原始输入哈希和片段策略，报告及证据正常生成，外部请求为 0。材料位于 `runs/upgrade-enhanced-fault-20261211`。

```powershell
$py = ".\.venv\Scripts\python.exe"
$data = "runs/upgrade-context-corpus-20261211-b/dataset.json"
& $py -m researchdesk.context_ablation prepare $data runs/context-ablation --max-model-calls 7
& $py -m researchdesk.context_ablation execute $data runs/context-ablation
```

维护者需要掌握的部分是原始资料哈希、零基字符偏移、接近行边界的截取和原工具回执的恢复语义。最直接的替代是 catalog 全文读取。它减少逐页往返，但整文会再次进入模型消息。当前样本支持把 enhanced 保留为实验候选。
