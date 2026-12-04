# 快速开始：先体验离线机制

以下步骤已在 Windows / Python 3.11 上验证。 [工程验收与质量边界](../README.md#验证与边界)

## 安装

在PowerShell中确认 `python --version` 为3.11.x，然后执行：

```powershell
git clone https://github.com/AutNiHilo-carry/ResearchDesk.git
cd ResearchDesk
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m pip check
```

此步骤需要从包仓库下载依赖。运行依赖有锁定版本；构建后端依赖范围见pyproject，不保证逐字节重建。

## 运行无需密钥的演示

```powershell
.\.venv\Scripts\python.exe -m researchdesk.acceptance_demo
```

命令自动创建新的 `runs/offline-acceptance/<ID>/`，打印summary.md路径。查看顺序：

1. summary.md：七项预期机制检查是否通过。
2. research/report.md：固定报告及证据台账。
3. fixture-quality.json：固定标签下的缺口定位。
4. result.json：预算、回执复用计数和演示范围。

预期为mechanism_checks_passed；质量覆盖率50%是故意保留的无引用事实，不是演示失败，也不是模型实测成绩。演示不加载.env、不需要API Key。它只验证应用SQLite关闭/重开的回执复用，不能替代LangGraph进程中断恢复测试。

若指定 `--output`，必须使用不存在的新目录；再次运行时不要删除失败现场来重用同一个目录。详见[演示合同](offline-acceptance.md)。

## 本地网页

安装完成后启动工作台，并打开 [本地工作台](http://127.0.0.1:8765)。

```powershell
.\.venv\Scripts\python.exe -m researchdesk.web
```

- **运行离线示例。** 点击报告中的引用查看原文。使用「下载报告与证据」获取 `report.md`、`evidence.json` 和 `run-summary.json`。
- **离线恢复演示。** 选「报告写入后」，在「已中断」状态下点击「恢复运行」。核对运行 ID、模型额度和工具次数。该场景使用固定资料和脚本模型，外部模型与搜索请求均为零。
- **复验恢复批次。** 「运行全部离线场景」可重跑五种故障与预算组合，并导出可离线校验的 ZIP。 [五分钟讲解与复验命令](portfolio-demo-v1.md#五分钟讲解路线) · [恢复复验包说明](recovery-ci.md)

工作台绑定本机回环地址，运行记录保存在 `runs/web`。下载恢复复验包后，用 `python -m researchdesk.recovery_bundle candidate.zip` 校验完整性和引用，或加 `--baseline baseline.zip` 对比两次恢复结果。

## 可选：运行全部测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

离线测试覆盖固定资料、测试桩和故障场景。真实报告的质量另由业务评分、证据核查和人工复核记录。 [评测与验收口径](model-assessment-boundary.md)

## 可选：真实研究

复制 `.env.example` 为本地 `.env`，填写 DeepSeek 密钥。需要网页搜索时再填写 Tavily 密钥。

准备 `notes.md` 后，可以运行一个只读本地资料的受检工作流。

```powershell
.\.venv\Scripts\researchdesk.exe --doctor
.\.venv\Scripts\python.exe -m researchdesk.workflow "仅复制 SQLite 主文件能否作为持续写入时的备份？" --local-only --document ./notes.md --max-model-calls 8 --max-provider-requests 0 --tool-retries 0
```

使用网页搜索时，可以为模型、搜索服务和工具分别设置次数上限。

```powershell
.\.venv\Scripts\python.exe -m researchdesk.workflow "仅依据SQLite官方文档解释WAL是否支持多个写入者同时写入" --max-model-calls 10 --max-provider-requests 4 --max-tool-calls 12 --tool-retries 0
```

中断后用 `--resume` 加原工作流目录，资料、模型和预算随计划冻结。网页入口可通过 `python -m researchdesk.web --allow-live` 启用。请求预算按次数计算。运行诊断汇总已知 Token 和耗时，费用目前没有自动估算。[受检工作流、退出码和恢复命令](checked-workflow.md)

## 材料可用范围

源码、固定evals资料和测试随仓库发布，可按命令重建演示。真实网页历史运行、原始模型输出、审阅模板和本地审计在runs下被Git忽略，没有随首次提交公开。其他文档提到这些路径时应理解为本地实验索引，不能当成公开附件下载链接。

CI仅上传JUnit和选定的固定演示结果，保留7天；过期后可在新环境重新运行。它不打包完整历史runs。真实研究进展见[质量阶段记录](status-20261123-quality.md)。

## 可安装交付检查

除 editable 开发安装外，现有 [wheel 安装检查](wheel-installation.md) 验证普通安装、源码目录外运行、固定机制演示与历史摘要。它不代表真实研究质量或人工验收完成。
