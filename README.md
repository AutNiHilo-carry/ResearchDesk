# ResearchDesk

[![Offline verification](https://github.com/AutNiHilo-carry/ResearchDesk/actions/workflows/offline-ci.yml/badge.svg)](https://github.com/AutNiHilo-carry/ResearchDesk/actions/workflows/offline-ci.yml)

ResearchDesk 是面向开发者的**技术研究与选型 Agent**。给它一个问题和本地资料，或允许它搜索网页，它会整理证据、比较方案，并生成一份可以回查原文的报告。长任务中断后，可从检查点恢复并沿用原有请求预算。

基于 Python、Deep Agents、LangGraph 和 SQLite，提供命令行和本地 FastAPI 工作台。

[查看 SQLite 报告](docs/portfolio-demo-v1.md#精简报告全文) · [25 秒工作台演示](docs/portfolio-demo-v1.md#25-秒工作台演示) · [零 API 快速开始](#零-api-快速开始) · [文档导航](docs/index.md)

## 一个真实案例

**SQLite WAL 库持续写入时，每天只复制主数据库文件，能作为可靠备份吗？**

报告结论是**不稳妥**。主文件和 WAL 分离可能丢失已提交事务或造成数据库损坏。报告给出 Online Backup API 与 `VACUUM INTO` 两种备份选择，并指出锁等待和断电恢复还需要验证。[报告全文与六条引文](docs/portfolio-demo-v1.md#精简报告全文)

这次 Web 运行用了 **6/8 次模型请求**，完成一轮修订，模型评分支持 **19/19 条纳入评分的引文**，覆盖 **13/17 个事实单元**。作者同意使用离线编辑后的精简版作作品集展示。评分对应原始 Web 输出，独立人工验收仍待完成。[运行与复核记录](docs/portfolio-demo-v1.md#sqlite-在线备份工作台案例) · [逐条引用的修订对照](docs/portfolio-demo-v1.md#逐条引用的修订对照)

## 核心机制

Deep Agents 和 LangGraph 提供 Agent 运行时、工具调用、上下文管理和检查点。ResearchDesk 在应用层实现下面的策略。

| 机制 | ResearchDesk 做了什么 |
| --- | --- |
| 证据台账与引用验证 | 记录结论、来源、原文摘录及位置，核对引用能否找到原文。受检工作流进一步评估摘录能否支撑陈述。 [证据验证](docs/evidence-verification.md) |
| 工具与模型预算 | 检查参数和权限，限制超时、重试和请求次数，持久化预算扣减及已完成的工具回执。 [工具控制](docs/tool-policy.md) · [模型预算](docs/model-call-budget.md) |
| 中断与恢复 | 复用检查点和已完成回执。通过强杀实验验证恢复后的状态与预算，遇到结果未知的验证请求时停止自动重发。 [恢复策略](docs/recovery-policy.md) · [故障矩阵](docs/recovery-ci.md) |
| 报告发布与修订 | 拦截已知截断输出。候选修订只尝试一轮，证据退化或删改原事实句会回退原稿，保留候选供复核。 [发布检查](docs/final-body-gate-guide.md) · [修订规则](docs/report-repair.md) |
| 评测与交付 | 记录业务评分、引文指标与运行用量，导出报告、证据和复核材料，支持离线验证交付包。 [任务评测](docs/task-evaluation.md) · [可验证交付包](docs/delivery-v1.md) |

## 零 API 快速开始

以下命令已在 Windows / Python 3.11 环境验证。安装依赖需要联网，离线演示无需 API Key。

```powershell
git clone https://github.com/AutNiHilo-carry/ResearchDesk.git
cd ResearchDesk
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m researchdesk.acceptance_demo
```

打开命令打印的 `summary.md`，查看权限拦截、摘录核对、预算、回执复用和引用缺口等七项检查。[演示说明](docs/offline-acceptance.md)

### 本地网页

安装完成后，运行以下命令，打开 [本地工作台](http://127.0.0.1:8765)。

```powershell
.\.venv\Scripts\python.exe -m researchdesk.web
```

在工作台可以运行离线示例、点击引用查看证据，或选「报告写入后」体验中断恢复。 [网页操作与恢复复验](docs/quickstart.md#本地网页) · [五分钟讲解路线](docs/portfolio-demo-v1.md#五分钟讲解路线)

## 真实研究

真实研究使用 DeepSeek，网页搜索另需 Tavily。请求次数可设上限，运行会产生费用。 [配置、命令与恢复](docs/quickstart.md#可选真实研究)

### 修订复核

受检工作流完成后，打开 `summary.md`。若结果是 `needs_review`，从摘要进入 `repair-review.md`，对照原稿里被改写或删去的事实、候选位置和证据摘录。诊断使用已有评分，可离线生成。审阅时检查纠错是否得到原文支持，以及原来成立的限定条件是否保留。

命令行可用 `--report-policy split-v1` 试用事实与建议分行的写作策略，默认策略仍为 `v1`。也可用 `--report-policy direct-v1` 试用直接作答策略。两种策略的候选修订均受事实保留门槛约束。 [修订规则与离线诊断](docs/report-repair.md)

[最终升级报告与源码学习路线](docs/upgrade-final-20261211.md) · [交接、简历与第三方复现](docs/final-handoff.md)

## 验证与边界

- **工程验证。** Windows / Python 3.11 上，提交 `a79979b` 的离线 CI 已通过。 [GitHub Actions](https://github.com/AutNiHilo-carry/ResearchDesk/actions/runs/49102932239) · [wheel 验收](docs/wheel-installation.md)
- **研究质量。** `direct-v1` 在五题开发集过门槛 1/5，`split-v1` 为 0/5。在三道新题中分别为 2/3 和 1/3，但 `direct-v1` 的汇总证据覆盖较低。新题的六份报告均按保存评分完成离线复验，策略仍需更多样本和人工复核。 [两轮实际对照](docs/upgrade-quality-20261211.md#直接作答开发集对照结果) · [评分与验收边界](docs/model-assessment-boundary.md)
- **恢复范围。** 已完成的回执可以复用。部分未提交检查点的模型步骤可能重执行。外部写操作的恰好一次语义需要业务工具提供独立保证。 [模型响应与检查点间隙](docs/model-response-gap.md) · [评分落盘间隙](docs/workflow-verification-gap.md)

仓库公开源码、固定资料与案例文档，原始运行和审阅材料保存在本地 `runs/`。
