# ResearchDesk

[![Offline verification](https://github.com/AutNiHilo-carry/ResearchDesk/actions/workflows/offline-ci.yml/badge.svg)](https://github.com/AutNiHilo-carry/ResearchDesk/actions/workflows/offline-ci.yml)

ResearchDesk 是面向开发者的**技术研究与选型 Agent**。给它一个问题和本地资料，或允许它搜索网页，它会整理证据、比较方案，并生成一份可以回查原文的报告。长任务中断后，可从检查点恢复并沿用原有请求预算。

基于 Python、Deep Agents、LangGraph 和 SQLite，提供命令行和本地 FastAPI 工作台。

[查看 SQLite 报告](docs/portfolio-demo-v1.md#精简报告全文) · [25 秒工作台演示](docs/portfolio-demo-v1.md#25-秒工作台演示) · [五分钟演示路线](docs/portfolio-demo-v1.md#五分钟讲解路线) · [零 API 快速开始](#零-api-快速开始)

## 一个真实案例

**SQLite WAL 库持续写入时，每天只复制主数据库文件，能作为可靠备份吗？**

报告结论是**不稳妥**。主文件和 WAL 分离可能丢失已提交事务或造成数据库损坏。报告给出 Online Backup API 与 `VACUUM INTO` 两种备份选择，并指出锁等待和断电恢复还需要验证。[报告全文与六条引文](docs/portfolio-demo-v1.md#精简报告全文)

这次 Web 运行用了 **6/8 次模型请求**，完成一轮修订，模型评分支持 **19/19 条纳入评分的引文**，覆盖 **13/17 个事实单元**。作者同意使用离线编辑后的精简版作作品集展示。评分对应原始 Web 输出，独立人工验收仍待完成。[运行与复核记录](docs/portfolio-demo-v1.md#sqlite-在线备份工作台案例)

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

- **运行离线示例。** 点击报告中的引用查看原文。使用「下载报告与证据」获取 `report.md`、`evidence.json` 和 `run-summary.json`。
- **离线恢复演示。** 选「报告写入后」，在「已中断」状态下点击「恢复运行」。核对运行 ID、模型额度和工具次数。该场景使用固定资料和脚本模型，外部模型与搜索请求均为零。
- **复验恢复批次。** 「运行全部离线场景」可重跑五种故障与预算组合，并导出可离线校验的 ZIP。 [五分钟讲解与复验命令](docs/portfolio-demo-v1.md#五分钟讲解路线) · [恢复复验包说明](docs/recovery-ci.md)

工作台绑定本机回环地址，运行记录保存在 `runs/web`。下载恢复复验包后，用 `python -m researchdesk.recovery_bundle candidate.zip` 校验完整性和引用，或加 `--baseline baseline.zip` 对比两次恢复结果。

## 真实研究

按快速开始配置本地 `.env`。DeepSeek 用于模型推理，使用网页搜索时另配 Tavily。真实运行会产生费用，请设置请求上限。[凭证和配置](docs/quickstart.md#可选真实研究)

准备 `notes.md` 后，可以运行一个只读本地资料的受检工作流。

```powershell
.\.venv\Scripts\researchdesk.exe --doctor
.\.venv\Scripts\python.exe -m researchdesk.workflow "仅复制 SQLite 主文件能否作为持续写入时的备份？" --local-only --document ./notes.md --max-model-calls 8 --max-provider-requests 0 --tool-retries 0
```

中断后用 `--resume` 加原工作流目录，资料、模型和预算随计划冻结。网页入口可通过 `python -m researchdesk.web --allow-live` 启用。请求预算按次数计算。运行诊断汇总已知 Token 和耗时，费用目前没有自动估算。[受检工作流、退出码和恢复命令](docs/checked-workflow.md)

## 验证与边界

- **工程验证。** Windows / Python 3.11 上的代码快照 `6e795a0` 通过 1,165 项离线测试和源码目录外的 wheel 安装检查。CI 归档 JUnit、故障实验和安装检查结果。 [GitHub Actions](https://github.com/AutNiHilo-carry/ResearchDesk/actions/runs/47108604033) · [wheel 验收](docs/wheel-installation.md)
- **研究质量。** 现有真实案例能展示一份报告的证据、门槛和失败路径。独立人工验收仍待完成，现有样本还不足以判断策略是否普遍改善研究质量。 [评测集与阶段结果](docs/status-20261123-quality.md) · [评分与验收边界](docs/model-assessment-boundary.md)
- **恢复范围。** 已完成的回执可以复用。部分未提交检查点的模型步骤可能重执行。外部写操作的恰好一次语义需要业务工具提供独立保证。 [模型响应与检查点间隙](docs/model-response-gap.md) · [评分落盘间隙](docs/workflow-verification-gap.md)

仓库公开源码、固定资料与案例文档，原始运行和审阅材料保存在本地 `runs/`。其他复现命令、策略对照和交付包校验入口见[文档导航](docs/index.md)。
