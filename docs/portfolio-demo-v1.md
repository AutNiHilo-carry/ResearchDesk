# 实习展示：新案例与可复现演示

新读者可直接从[3–5 分钟讲解路线](#五分钟讲解路线)开始。演示采用一份真实研究交付和一个可离线重现的发布失败，五题批次供进一步查看评分和局限。

[首轮真实执行结果](portfolio-cases-result-20261123.md)已记录：实际21次SDK请求；v1评分格式失败，v2模型与应用门槛通过1/3，人工审核pending。不是成功率提升证明。

失败讲解可结合[逐句引用诊断](portfolio-citation-diagnosis-20261123.md)，展示结论引用不完整、推断缺引用和混合句排除问题；开发诊断与待人工表分别保留。

首轮把已有可靠性机制应用到5个后端技术研究场景，执行前3题的固定v1→v2对照，后2题当时保留未执行。后续[独立批次已完成后两题](portfolio-reserved-result-20261123.md)，五题完整状态见[阶段汇总](status-20261123-quality.md)。任务与候选rubric由项目编写，资料是公开官方文档的局部中文转述，不是独立人工金标或独立held-out benchmark。

| 场景 | 研究问题 | 首轮安排 |
| --- | --- | --- |
| sqlite_live_backup | 持续写入的SQLite WAL库怎样备份，能否只复制主文件 | 执行v1/v2 |
| postgres_queue_claim | PostgreSQL 18队列表能否用SKIP LOCKED，锁与一致性边界是什么 | 执行v1/v2 |
| api_v1_retry_key | Stripe API v1返回500后如何选择幂等键，不能外推哪些保证 | 执行v1/v2 |
| postgres_read_snapshot | Read Committed事务中两次普通SELECT是否保证同一结果 | not_executed |
| sqlite_pool_foreignkeys | 连接池外键开关与事务内设置是否真的生效 | not_executed |

资料见evals/portfolio-cases-v1.json及portfolio-sources-v1.json，6份摘记逐文件绑定SHA256，核对日期2026-11-23。PostgreSQL限定18；SQLite未固定版本／编译配置；Stripe明确限定API v1，不能把同页API v2规则混入。未执行数据库压测、支付或外部Stripe API。

## 三步复现

项目环境已安装时，在仓库根目录执行：

```powershell
.\.venv\Scripts\python.exe scripts/portfolio_demo.py prepare
```

prepare零API、不加载凭证，会打印新的冻结计划目录。任务、顺序、语料、模型、预算、计数合同、源代码与演示脚本进入校验。实际模型默认为deepseek-flash；每题每组最多4次生成、每组最多2次批量评分，共最多28次SDK请求，无SDK自动重试。该上限不是Token或金额上限。

确认使用打印的计划目录，显式执行付费步骤：

```powershell
.\.venv\Scripts\python.exe scripts/portfolio_demo.py execute <冻结计划目录>
```

只有execute会加载本地.env并使用DEEPSEEK_API_KEY。生成向配置的DeepSeek接口发送问题与公开资料；业务评分另外包含rubric及报告，引用评分包含报告行和证据摘录。本轮本地资料模式，Tavily请求预算0。实验默认写作v1/v2固定顺序、同一body-length-v1计数合同、相同评分器及阈值；不自动修订或选择最好的一轮，不晋升默认策略。

已有execution目录（包括中断或评分失败）会在加载凭证前拒绝，不能用同一计划重复付费。需要重新整理已有结果时使用离线步骤：

```powershell
.\.venv\Scripts\python.exe scripts/portfolio_demo.py package <冻结计划目录> --output <新的展示目录>
```

package不重新生成或评分；只有完整评分的组才会导出可验证交付包，评分失败／缺失保持unknown／not_packaged，原报告与失败产物仍保留。展示首页列出全部5题，未执行的两题不进入通过率。原计划、源文档或脚本变化时拒绝，不手改冻结hash绕过验证。

execute返回0仅在两组应用门槛都通过时成立；存在未通过／未知返回3；操作错误返回1，参数错误返回2。package返回0仅代表离线整理完成，具体质量看首页与原记录。人工复核始终pending，未知Token不填0，金额未测。

## 25 秒工作台演示

动图取自本地工作台的浏览器实跑。先打开报告引用查看摘录，再在「报告写入后」中断并恢复。恢复沿用原运行 ID，模型额度保持 2/3，工具调用保持 1 次，报告与证据可以下载。演示使用固定资料和脚本模型，外部模型与搜索请求均为零。

![工作台动图：查看引用证据，以及中断后恢复同一运行并下载报告](assets/workbench-offline-demo.gif)

## 五分钟讲解路线

演示前在安装好 Web 依赖的环境中启动工作台，然后打开 [本地工作台](http://127.0.0.1:8765)。[安装方法](../README.md#本地网页)

```powershell
.\.venv\Scripts\python.exe -m researchdesk.web
```

1. **30 秒介绍项目。** ResearchDesk 面向开发者的技术研究和选型问题。Deep Agents 与 LangGraph 提供模型编排和检查点，ResearchDesk 实现证据记录、工具和模型请求控制、恢复决策与评测。
2. **60 秒讲真实案例。** 先展示「只复制主文件不稳妥」的结论，再打开 WAL 摘记，说明为什么要切换到在线备份，以及资料为何不足以承诺零阻塞或断电安全。工作台复验使用 6 次模型调用，模型证据门槛通过。项目作者同意展示经过离线编辑的精简版。 [真实运行和复核记录](#sqlite-在线备份工作台案例) · [精简报告全文](#精简报告全文)
3. **60 秒演示报告与引文。** 点击「运行离线示例」，在报告里点击引用，核对引文是否出现在原文里。点击「下载报告与证据」，打开 ZIP 内的 `report.md` 和 `run-summary.json`。
4. **90 秒演示中断恢复。** 选择「离线恢复演示」和「报告写入后」，点击「开始恢复演示」。出现「已中断」时记下运行 ID、模型额度和工具调用数，再点「恢复运行」。本次实跑沿用同一运行 ID，模型额度保持 2/3，工具调用保持 1 次，并成功下载报告。
5. **30 秒说明验收范围。** 两种演示都用固定资料，恢复演示使用脚本模型。外部模型与搜索请求均为 0。真实 SQLite 案例的作者意见、模型证据评分和独立人工验收各有记录，独立验收仍待完成。

如果被追问发布失败的恢复，可展示 214/200 字候选被拒绝后回退到 190 字预检稿的实验。两个强杀窗口分别覆盖选择回执写入后和报告写入后，恢复时模型与工具调用次数均未增加。 [发布与回退对照](final-body-gate-guide.md#同一次历史运行的发布对照) · [强杀测试](../tests/test_overflow_publication_kill.py)

### 命令行复验

仓库根目录安装依赖后，可运行以下零 API 验证。

```powershell
.\.venv\Scripts\python.exe -m researchdesk.acceptance_demo
.\.venv\Scripts\python.exe -m researchdesk.fault_eval --scripted --timeout 120
.\.venv\Scripts\python.exe -m pytest -q tests/test_overflow_publication_kill.py
```

公开仓库提供源码、证据摘记和实验记录。已有本地评测包时，可另演示 `python -m researchdesk.delivery verify <包目录>`；新克隆可直接运行上述零 API 验证。

2026-11-25 在 Windows 上复跑了上述命令行验证。机制检查 7/7，恢复矩阵确认注入并恢复 3/3，回退发布的两项强杀测试通过。本地回执位于 `runs/portfolio-closeout/20261125-a/`。

## 作者复核发现了什么

189 字符的原报告通过了模型辅助门槛。项目作者逐项复核时发现，原报告写了主文件与 WAL 分离的风险，也提出复制时保留 WAL，但漏写了「WAL 属于数据库持久状态」。这个要求是业务验收的一部分，因此作者复核中三项通过两项。 [原运行与模型评分](final-turn-pilot-20261124.md)

未发布样稿只修订这一行，补写持久状态说明并沿用同一条摘录，正文增至 197/200 字符。作者确认新增陈述及其引用，其余未改行沿用前一次作者判断。离线复算得到三项业务要求通过，六处引用均获作者完整支持。本轮不调用外部 API；原报告与历史评分继续保留，样稿的独立人工复核仍待完成。

## SQLite 在线备份工作台案例

2026-12-02，用 Web 工作台评估 SQLite WAL 库在持续写入时，每天只复制主 `.db` 文件做备份是否稳妥。研究只使用仓库中的两份资料摘记。 [WAL 文件摘记](../evals/fixtures/sqlite-wal-backup-portfolio-v1.md) · [在线备份摘记](../evals/fixtures/sqlite-backup-portfolio-v1.md)

| 运行 | 模型调用 | 结果 |
| --- | ---: | --- |
| 初次运行 | 3 | 最后一次模型调用的 4,096 个输出 token 全用于推理，正文为空，报告未发布 |
| 接入生成设置后的工作台复验 | 6/8 | 生成正文，经一轮修订后通过模型证据门槛，工作台可下载报告与证据 |

复验的模型评分为 19/19 条纳入评分的引用支持对应陈述，13/17 条事实行有证据覆盖，两次运行均未发起外部搜索。Web 受检工作流已将关闭生成推理的设置随新运行保存，恢复和修订沿用该设置。 [工作台工作流](checked-workflow.md)

### 结论与证据

**只复制主文件不稳妥。** 原报告建议对持续写入的 WAL 库采用分步 Online Backup API，也列出 `VACUUM INTO` 作为备选。下表保留原报告的证据编号，读者可以直接对照仓库中的资料。

| 业务要求 | 报告结论 | 对应证据 |
| --- | --- | --- |
| 说明 WAL 风险 | WAL 属于数据库持久状态。将主文件与 WAL 分离可能丢失已提交事务或损坏数据库。 | `E64e1c1c3499958e6`、`Eeafaed41e9253538`。[WAL 摘记](../evals/fixtures/sqlite-wal-backup-portfolio-v1.md) |
| 给出在线备份方案 | Online Backup API 可分步复制在线源库，成功完成后得到源库快照。`VACUUM INTO` 也可以将在线库复制到另一文件。 | `E0cace6eb8be63f87`、`E956a4eb2f1fb230e`。[在线备份摘记](../evals/fixtures/sqlite-backup-portfolio-v1.md) |
| 保留风险边界 | 资料未测备份延迟、锁等待或断电恢复率，也未证明活动库分别复制主文件和 WAL 会得到一致备份。 | `Eff85a48a7fb36c0c`、`E32c7fe9f46c4c89a`。[在线备份摘记](../evals/fixtures/sqlite-backup-portfolio-v1.md) · [WAL 摘记](../evals/fixtures/sqlite-wal-backup-portfolio-v1.md) |

### 复核发现

Codex 离线预审确认原报告覆盖三项业务要求，也定位了两处需要修改的具体表述。

1. 原报告在说明分步备份锁行为后，推测 checkpoint 与备份读锁的交互可能造成等待。引文只能支持短暂锁定源库及等待时间未测。本地候选稿删去该机制推测。
2. 原报告用「未测延迟、锁等待或断电恢复率」的摘录支持「未固定 SQLite 版本、未做数据库实验」。本地候选稿改用明确说明版本与实验范围的来源文字。

前述运行次数和模型评分绑定实际 Web 输出。下载报告在同一正文后附了六条去重证据，复核包保存原正文与空白量表。原报告正文的 SHA-256 为 `d6cf57c939b1cf8f07ece5bfc3dc2e75f1731b3a47c1b376c741a7d49388b1b8`。两处文字调整先在长候选稿中验证，随后整理为包含六处引用的精简版。

### 精简报告全文

#### SQLite WAL 在线备份

> **每天只复制主 `.db` 文件不稳妥。** 将数据库主文件与 WAL 分离，可能丢失已提交事务或导致数据库损坏。[Eeafaed41e9253538]
>
> WAL 属于数据库的持久状态。复制或移动数据库时应保留相应 WAL。[E64e1c1c3499958e6]
>
> 建议使用 SQLite Online Backup API。它可以分步复制在线源库，分步时只在读取期间短暂锁定源库。[E0cace6eb8be63f87]
>
> 备份成功完成后可得到源库快照。也可选用 `VACUUM INTO`，将在线数据库复制到另一文件。[E956a4eb2f1fb230e]
>
> 资料未测量备份延迟、锁等待或断电恢复率，无法据此承诺零阻塞或已验证断电安全。[Eff85a48a7fb36c0c]
>
> 现有资料不足以证明活动数据库分别复制主文件和 WAL 会得到一致备份。[E32c7fe9f46c4c89a]

[Eeafaed41e9253538]: ../evals/fixtures/sqlite-wal-backup-portfolio-v1.md
[E64e1c1c3499958e6]: ../evals/fixtures/sqlite-wal-backup-portfolio-v1.md
[E0cace6eb8be63f87]: ../evals/fixtures/sqlite-backup-portfolio-v1.md
[E956a4eb2f1fb230e]: ../evals/fixtures/sqlite-backup-portfolio-v1.md
[Eff85a48a7fb36c0c]: ../evals/fixtures/sqlite-backup-portfolio-v1.md
[E32c7fe9f46c4c89a]: ../evals/fixtures/sqlite-wal-backup-portfolio-v1.md

### 精简版的作者意见

2026-12-04，项目作者在对话中回复「可以」，同意将精简版用于作品集展示。精简版由 Codex 基于冻结摘记离线编辑。其正文 SHA-256 为 `35b6f88aa812b18dbf023789dc5543e4845c66fdd2c246437727d0b1037b82c4`，对应的复核材料内容指纹（SHA-256）为 `f4d2d2062f0dc377c96d277822c37a2c3999526826ae340b88a77cba1b72663c`。作者意见覆盖整篇的展示决定，逐条人工评分和独立验收仍待完成。

## 逐条引用的修订对照

以 SQLite 在线备份和 PostgreSQL 队列领取两份原报告为起点，沿用各自冻结的项目摘记，离线把可核查事实逐条绑定引文，并单列推断和建议。再用历史评测中的 PostgreSQL 18 快照题检验这一写法。快照题未参与前两份稿件的写法调整。

SQLite 原报告的同一行同时描述锁定时机、快照和测量范围。作者按单条引文是否支持整行评审，三条均判为部分支持。修订稿沿用这三条摘录，改成三行，作者逐句均判为整句支持。

| 拆开后的事实 | 对应摘记 |
| --- | --- |
| 分步模式只在读取时短暂锁定源库。 | Online Backup API 的分步锁定说明 |
| 备份成功完成后得到源库快照。 | 成功完成备份的结果说明 |
| 摘记未测量备份延迟、锁等待或断电恢复率。 | 项目摘记的测量范围说明 |

[在线备份摘记](../evals/fixtures/sqlite-backup-portfolio-v1.md)

| 离线修订稿 | 首轮整句支持 | 最新版整句支持 | 答全原题 | 守住证据边界 |
| --- | ---: | ---: | --- | --- |
| SQLite 在线备份 | 9/9 | 9/9 | 是 | 是 |
| PostgreSQL 队列领取 | 8/8 | 8/8 | 是 | 是 |
| PostgreSQL 18 查询快照 | 2/3 | 3/3 | 是 | 是 |

快照题第 1 条在补上「查询开始前已提交的数据」后，作者仍判为部分支持。单条摘录支持查询可见性，PostgreSQL 18 的版本范围写在同一份资料页首。后续候选把版本移到资料范围行并指向摘记页首，行为句只描述普通 SELECT 的可见性。新版正文为 175 字符，低于 200 字符上限。作者复核改写句后确认整句支持，另两条沿用先前逐句判断，因此新版为 3/3。 [快照题摘记](../evals/fixtures/postgresql18-snapshot-portfolio-v1.md)

表中三份离线稿的首轮作者复核合计 **19/20**。纳入快照题新版后，三份稿件的最新作者复核合计 **20/20**。项目方反馈独立复核与首轮作者复核一致，独立复核原表尚未归档。前后两版的引用条数和陈述粒度有变化。三份稿件的改写与复核使用了零次模型和搜索请求，自动生成策略的效果待验证。

## 作品集版结项范围

作品集版以可复现的工程演示和 SQLite 主案例的作者复核为结项范围。作者在对话中确认三项业务要求和六处引用，复核记录绑定到未发布的 197 字符样稿。其余案例沿用各自的已保存结果，独立人工质量验收继续记录为待完成。 [五题阶段汇总](status-20261123-quality.md)

## 面试中需要本人讲清楚

- 为什么引用精度、证据覆盖率和业务rubric要分开看？
- 模型评分通过但正文超长，应用为什么仍拒绝？
- 为什么预算耗尽、未知副作用与已经发布的结果采取不同恢复策略？
- 相同模型与固定顺序对照能说明什么，不能说明什么？
- 哪些是Deep Agents／LangGraph primitive，哪些是自己的策略、存储及实验？

本页的准备和打包测试使用明确的注入评分，不会变成人工参考答案。真实执行成绩另行记录后再用于简历，不预填通过率或性能提升。
