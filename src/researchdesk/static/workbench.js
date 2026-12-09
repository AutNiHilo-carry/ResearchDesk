import { renderMarkdown } from "./report.mjs";

const byId = (id) => document.getElementById(id);
const states = {
  running: "运行中", completed: "已完成", interrupted: "已中断",
  failed: "失败", budget_exhausted: "额度用尽", needs_review: "待复核",
};
const historyDate = new Intl.DateTimeFormat("zh-CN", {
  year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
const percent = new Intl.NumberFormat("zh-CN", { style: "percent", maximumFractionDigits: 1 });
const recoveryBoundaries = {
  report: "报告写入后",
  receipt: "工具结果写入后",
  evidence: "证据写入后、工具结果提交前",
  model_response: "模型响应返回后、写入检查点前",
};
const modes = { recovery_demo: "离线恢复演示", demo: "离线示例", local: "本地资料", web: "网页研究" };
const messages = {
  403: "真实研究未启用，请使用离线示例或重新启动服务。",
  404: "找不到这次运行。",
  409: "当前无法执行该操作，请查看运行状态。",
  422: "请检查问题、资料和模型调用上限。",
};
let selection = location.hash.slice(1) || null;
let navigationVersion = 0;
let latest = null;
let renderedReport = null;
let renderedActivity = null;
let activeCitation = null;
let renderedHistory = null;
let historyRecords = null;
let recoverySuite = null;
let loadedComparisonBatch = null;
let comparisonRefreshQueued = false;
let suiteSubmitting = false;
let refreshing = false;
let refreshQueued = false;
let connected = false;
let submitting = false;
let active = false;

class ConnectionError extends Error {}

async function request(path, options = { signal: AbortSignal.timeout(8000) }) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ConnectionError("无法连接本地服务");
  }
  if (!response.ok) throw new Error(messages[response.status] || "操作失败，请重试。");
  return response.json();
}

function showError(error = null) {
  byId("error").hidden = !error;
  byId("error").textContent = error?.message || "";
}

function showRefreshError(message = "") {
  const warning = byId("refresh-error");
  warning.hidden = !message;
  if (warning.textContent !== message) warning.textContent = message;
}

function setConnectionLabel(message) {
  const label = byId("connection");
  if (label.textContent !== message) label.textContent = message;
}

function syncRunActions() {
  const suiteBusy = suiteSubmitting || recoverySuite?.status === "running";
  byId("start").disabled = !connected || submitting || active || suiteBusy;
  byId("stop").disabled = !connected || submitting || suiteBusy || !latest?.can_stop;
  byId("resume").disabled = !connected || submitting || suiteBusy || !latest?.can_resume;
  const suiteDisabled = !connected || submitting || active || suiteBusy;
  byId("start-recovery-suite").disabled = suiteDisabled;
  byId("resume-recovery-suite").hidden = recoverySuite?.status !== "interrupted";
  byId("resume-recovery-suite").disabled = suiteDisabled;
  const runPath = latest ? "/api/runs/" + encodeURIComponent(latest.id) : null;
  syncDownload("download-summary", runPath && runPath + "/run-summary.json");
  syncDownload("download-report", latest?.status === "completed" && latest.report ? runPath + "/report.zip" : null);
  const reviewable = latest?.can_review && latest.report;
  syncDownload("download-independent-review", reviewable ? runPath + "/review.zip" : null);
  const uploadReview = byId("upload-independent-review");
  uploadReview.hidden = !reviewable || (latest.quality.human_review === "recorded" &&
    latest.quality.human_review_scope !== "cited_sources_only");
  uploadReview.disabled = !connected || submitting;
  const selectedBatch = byId("comparison-batch").value;
  const downloadableBatch = selectedBatch
    ? (loadedComparisonBatch === selectedBatch ? selectedBatch : null)
    : recoverySuite?.status === "completed" ? recoverySuite.id : null;
  const suitePath = downloadableBatch ? "/api/recovery-suite/" + encodeURIComponent(downloadableBatch) + "/review.zip" : null;
  syncDownload("download-recovery-suite", suitePath);
}

function syncDownload(elementId, path) {
  const download = byId(elementId);
  download.hidden = !path;
  if (download.hidden || !connected) {
    download.removeAttribute("href");
    download.setAttribute("aria-disabled", "true");
  } else {
    download.href = path;
    download.removeAttribute("aria-disabled");
  }
}

function setMode() {
  const mode = byId("mode").value;
  const live = mode === "local" || mode === "web";
  byId("recovery-point-fields").hidden = mode !== "recovery_demo";
  byId("recovery-budget-fields").hidden = mode !== "recovery_demo" ||
    byId("recovery-point").value !== "model_response";
  byId("question-fields").hidden = !live;
  byId("question").required = live;
  byId("source-fields").hidden = mode !== "local";
  byId("notes").required = mode === "local";
  const checked = live && byId("checked-workflow").checked;
  byId("final-body-limit").disabled = checked;
  byId("repair-unknown-citations").disabled = checked;
  byId("mode-help").textContent = {
    recovery_demo: "使用固定资料和离线模型，自动中断进程后可手动恢复。",
    demo: "使用固定资料演示报告与证据，无外部 API 请求。",
    local: "由模型分析你粘贴的资料，不发起网页搜索。",
    web: "提交后会调用模型服务和搜索服务。",
  }[mode];
  byId("start").textContent = {
    demo: "运行离线示例",
    recovery_demo: "开始恢复演示",
  }[mode] || "开始研究";
  syncRunActions();
}

function renderHistory() {
  if (!historyRecords) return;
  const query = byId("history-search").value.trim().toLowerCase();
  const status = byId("history-status").value;
  const records = historyRecords.filter((run) =>
    (!status || run.status === status) &&
    (run.question.toLowerCase().includes(query) || run.id.includes(query)));
  const filtering = Boolean(query || status);
  const key = JSON.stringify([selection, filtering, records]);
  if (key === renderedHistory) return;
  renderedHistory = key;
  const nav = byId("history");
  nav.replaceChildren();
  if (!records.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = filtering ? "没有匹配的运行记录" : "暂无运行记录";
    nav.append(empty);
  }
  for (const run of records) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "history-item";
    button.setAttribute("aria-current", String(selection === run.id));
    const title = document.createElement("span");
    title.className = "history-title";
    title.textContent = run.question;
    const meta = document.createElement("span");
    meta.className = "history-meta";
    meta.textContent = `${modes[run.mode]} · ${runStatusLabel(run)}`;
    button.append(title, meta);
    const created = new Date(run.created_at);
    if (Number.isFinite(created.getTime())) {
      const timestamp = document.createElement("time");
      timestamp.className = "history-meta";
      timestamp.dateTime = run.created_at;
      timestamp.textContent = historyDate.format(created);
      button.append(timestamp);
    }
    button.addEventListener("click", () => showRun(run.id));
    nav.append(button);
  }
}

const citationIssues = {
  invalid: "核对未通过",
  missing: "缺少证据",
};
const issueSelector = "#report .citation[data-issue]";

function showEvidence(id, evidence, button) {
  activeCitation?.setAttribute("aria-pressed", "false");
  activeCitation = button;
  button.setAttribute("aria-pressed", "true");
  byId("evidence-prompt").hidden = true;
  byId("evidence-content").hidden = false;
  byId("evidence-id").textContent = id;
  const title = byId("source-title");
  title.hidden = !evidence;
  title.textContent = evidence?.title || "来源摘录";
  byId("evidence-integrity").textContent = button.dataset.issue
    ? citationIssues[button.dataset.issue]
    : "摘录与保存的来源快照匹配";
  const origin = byId("source-origin");
  origin.hidden = !evidence;
  origin.textContent = {
    local_document: "本地资料",
    search_snippet: "搜索结果片段",
    extracted_body: "网页正文抽取快照",
    both: "搜索和正文抽取均返回同一快照",
    unknown: "来源类型未确认",
  }[evidence?.source_origin] || "来源类型未确认";
  const snippet = byId("snippet");
  snippet.hidden = !evidence;
  snippet.textContent = evidence?.snippet || "";
  const location = evidence?.location || "";
  byId("source-name").textContent = location;
  const link = byId("source-link");
  link.hidden = !/^https?:\/\//i.test(location);
  if (link.hidden) link.removeAttribute("href");
  else link.href = location;
  const heading = byId("evidence-title");
  heading.focus({ preventScroll: true });
  heading.scrollIntoView({ block: "start", inline: "nearest" });
}

function renderReport(run) {
  const key = JSON.stringify([run.id, run.report, run.evidence, run.status, run.exit_code, run.error_type]);
  if (key === renderedReport) return;
  renderedReport = key;
  activeCitation = null;
  byId("evidence-prompt").hidden = false;
  byId("evidence-content").hidden = true;
  const report = byId("report");
  report.replaceChildren();
  if (!run.report) {
    const placeholder = document.createElement("p");
    placeholder.className = "muted";
    placeholder.textContent = run.status === "running" ? "研究进行中，报告完成后会自动显示。"
      : "当前没有完成的报告。";
    report.append(placeholder);
    return;
  }
  renderMarkdown(report, run.report, (id) => {
    const evidence = run.evidence[id];
    const issue = evidence ? (evidence.integrity === "invalid" ? "invalid" : null) : "missing";
    const citation = document.createElement("button");
    citation.type = "button";
    citation.className = "citation";
    citation.textContent = issue ? id + " · " + citationIssues[issue] : id;
    if (issue) citation.dataset.issue = issue;
    citation.setAttribute("aria-label", "查看引用 " + citation.textContent);
    citation.setAttribute("aria-pressed", "false");
    citation.setAttribute("aria-controls", "evidence-content");
    citation.addEventListener("click", () => showEvidence(id, evidence, citation));
    return citation;
  });
}

const activityLabels = {
  model_started: "已发起模型请求", model_completed: "模型请求完成",
  model_failed: "模型请求失败", model_budget_denied: "模型请求受预算限制",
  started: "工具开始", completed: "工具完成", failed: "工具失败",
  rejected: "工具请求被拒绝", attempt_failed: "工具尝试失败",
  cache_hit: "命中缓存", replayed: "复用已记录的工具结果",
};

function renderActivity(run) {
  const events = run.activity ?? [];
  const key = JSON.stringify([run.id, events]);
  if (key === renderedActivity) return;
  renderedActivity = key;
  const panel = byId("run-activity");
  panel.hidden = !events.length;
  const list = byId("activity-events");
  list.replaceChildren();
  if (!events.length) return;
  const label = (item) => [activityLabels[item.event] || "记录运行事件", item.tool]
    .filter(Boolean).join(" · ");
  byId("activity-summary").textContent = "最近活动 · " + label(events[0]);
  for (const event of events) {
    const row = document.createElement("li");
    const time = new Date(event.timestamp);
    const timestamp = Number.isFinite(time.getTime()) ? time.toLocaleTimeString("zh-CN", { hour12: false }) : "";
    row.textContent = [timestamp, label(event), event.error_code, event.will_retry ? "将重试" : ""]
      .filter(Boolean).join(" · ");
    list.append(row);
  }
}

const comparisonMetrics = ["model_calls", "tool_calls", "retry_count", "recovery_replays", "evidence_count"];

async function refreshComparison() {
  const button = byId("refresh-comparison");
  if (button.disabled) {
    comparisonRefreshQueued = true;
    return;
  }
  const select = byId("comparison-batch");
  button.disabled = true;
  select.disabled = true;
  if (loadedComparisonBatch !== select.value) {
    byId("comparison-scroll").hidden = true;
    syncRunActions();
  }
  const message = byId("comparison-message");
  message.hidden = false;
  message.textContent = "正在读取演示记录…";
  try {
    const selected = select.value;
    const { suites } = await request("/api/recovery-suites");
    select.options.length = 1;
    for (const suite of suites) {
      const date = historyDate.format(new Date(suite.finished_at));
      select.add(new Option(date + " · " + suite.id.slice(0, 8), suite.id));
    }
    select.value = suites.some((suite) => suite.id === selected) ? selected : "";
    const path = select.value ? "/api/recovery-suite/" + encodeURIComponent(select.value) + "/comparison"
      : "/api/recovery-comparison";
    const { cases } = await request(path);
    const rows = byId("comparison-rows");
    rows.replaceChildren();
    for (const scenario of cases) {
      const row = rows.insertRow();
      const label = document.createElement("th");
      label.scope = "row";
      label.textContent = recoveryBoundaries[scenario.boundary];
      row.append(label);
      row.insertCell().textContent = scenario.model_limit;
      const status = row.insertCell();
      if (scenario.run) {
        const link = document.createElement("a");
        link.href = "#" + scenario.run.id;
        link.textContent = states[scenario.run.status];
        status.append(link);
      } else {
        status.textContent = "尚无已结束的恢复记录";
      }
      for (const key of comparisonMetrics) {
        row.insertCell().textContent = scenario.run
          ? (scenario.run.before?.[key] ?? "—") + " → " + (scenario.run.after[key] ?? "—")
          : "—";
      }
    }
    loadedComparisonBatch = select.value;
    byId("comparison-help").textContent = (loadedComparisonBatch
      ? "显示所选批次的五条原运行。"
      : "每种场景显示最近一条已结束的恢复演示。")
      + "数值按中断前 → 恢复后显示。";
    byId("comparison-scroll").hidden = false;
    message.hidden = true;
  } catch {
    message.textContent = "暂时无法读取对照记录，请刷新重试。";
  } finally {
    button.disabled = false;
    select.disabled = false;
    syncRunActions();
    if (comparisonRefreshQueued) {
      comparisonRefreshQueued = false;
      void refreshComparison();
    }
  }
}

function renderRecoverySuite(suite) {
  const wasRunning = recoverySuite?.status === "running";
  recoverySuite = suite;
  const state = byId("recovery-suite-state");
  state.hidden = !suite;
  if (!suite) return;
  const finished = suite.cases.filter((item) => item.phase === "finished" || item.phase === "failed").length;
  const status = states[suite.status];
  const current = suite.cases.find((item) => item.phase === "injecting" || item.phase === "resuming");
  const phase = current?.phase === "resuming" ? "正在恢复" : "正在触发中断";
  const description = status + " · " + finished + "/" + suite.cases.length +
    (suite.status === "running" && current ? " · " + phase + "：" + recoveryBoundaries[current.boundary] : "");
  if (state.textContent !== description) state.textContent = description;
  if (wasRunning && suite.status !== "running" && byId("recovery-comparison").open) void refreshComparison();
}

async function startRecoverySuite(resume = false) {
  if (byId(resume ? "resume-recovery-suite" : "start-recovery-suite").disabled) return;
  suiteSubmitting = true;
  showError();
  syncRunActions();
  try {
    const suite = await request(resume ? "/api/recovery-suite/resume" : "/api/recovery-suite", { method: "POST" });
    renderRecoverySuite(suite);
  } catch (error) {
    showError(error);
  } finally {
    suiteSubmitting = false;
    syncRunActions();
    void refresh({ queueIfBusy: true });
  }
}

function runStatusLabel(run) {
  if (run.status === "completed" && ["local", "web"].includes(run.mode)) {
    return run.quality ? "模型证据门槛通过" : "已生成";
  }
  return states[run.status];
}

function renderOutcome(run) {
  const panel = byId("run-outcome");
  panel.hidden = !["failed", "interrupted", "budget_exhausted", "needs_review"].includes(run.status);
  if (panel.hidden) return;
  let reason;
  if (run.status === "interrupted") {
    reason = run.stopped_by_workbench ? "工作台已中断运行。"
      : run.recovery_demo_injected && !run.resume_count
        ? "演示已在" + (recoveryBoundaries[run.recovery_demo_boundary] || recoveryBoundaries.report) + "终止进程。"
      : "运行已中断。";
    reason += run.can_resume ? "可从已保存的状态继续。" : "当前无可用的网页恢复入口。";
  } else if (run.status === "budget_exhausted") {
    reason = run.report_assurance === "review_only"
      ? "模型额度已用完，语义核查未完成。原稿仍可预览并提交人工复核。"
      : "已达到模型调用上限。";
  } else if (run.status === "needs_review") {
    if (run.quality?.status === "verification_input_too_large") {
      reason = "报告超出自动语义核查的输入上限。";
      if (run.can_review) reason += "可预览原稿并导出人工复核包。";
    } else if (run.quality?.status === "verification_outcome_uncertain") {
      reason = "没有可复用的模型验证结果，已停止自动重发。";
      if (run.can_review) reason += "可复核已保存的原稿。";
    } else {
      reason = run.quality ? "报告保留为待复核稿，未通过模型证据门槛。"
        : "引用修订尚未核实。草稿已保留，报告未发布。";
    }
  } else if (run.exit_code === 2) {
    reason = "启动时未通过配置或参数检查。";
  } else if (run.error_type === "CitationValidationError") {
    reason = "报告未通过引用校验。";
  } else if (run.error_type === "RecoveryError") {
    reason = "已保存的运行状态未通过检查。";
  } else {
    reason = "研究运行失败。";
  }
  byId("outcome-reason").textContent = reason;
  const details = byId("outcome-details");
  const fields = [];
  if (Number.isInteger(run.exit_code)) fields.push("退出码 " + run.exit_code);
  if (/^[A-Za-z][A-Za-z0-9_]{0,79}$/.test(run.error_type ?? "")) fields.push(run.error_type);
  details.hidden = !fields.length;
  details.textContent = fields.join(" · ");
}

function renderRun(run) {
  latest = run;
  byId("run-id").textContent = run.id;
  byId("run-title").textContent = run.question;
  byId("run-status").textContent = runStatusLabel(run);
  byId("run-status").dataset.state = run.status;
  byId("stop").hidden = !run.can_stop;
  byId("resume").hidden = !run.can_resume;
  byId("resume-count").hidden = !run.resume_count;
  byId("resume-count").textContent = run.resume_count ? `已恢复 ${run.resume_count} 次` : "";
  const modelBudget = run.metrics.model_budget;
  byId("model-calls-label").textContent = run.model_limit == null && !modelBudget ? "模型调用" : "模型额度";
  byId("model-calls").textContent = modelBudget
    ? `${modelBudget.reserved} / ${modelBudget.limit}`
    : run.model_limit == null ? run.metrics.model_calls ?? "—" : `— / ${run.model_limit}`;
  byId("tool-calls").textContent = run.metrics.tool_calls ?? "—";
  byId("provider-requests").textContent = run.metrics.provider_requests ?? "—";
  const { tool_success_rate, tool_successes, tool_outcomes, retry_count, recovery_replays } = run.metrics;
  byId("tool-success-rate").textContent = Number.isFinite(tool_success_rate) ? percent.format(tool_success_rate) : "—";
  byId("tool-outcomes").textContent = tool_outcomes ? tool_successes + " / " + tool_outcomes + " 已计入" : "";
  byId("tool-retries").textContent = retry_count ?? "—";
  byId("tool-replays").textContent = recovery_replays ?? "—";
  syncRunActions();
  const check = run.citation_check;
  const summary = byId("citation-check");
  summary.hidden = !run.report || !check;
  if (!summary.hidden) {
    summary.textContent = "引用原文核对 " +
      "· 匹配 " + check.matched + "/" + check.total +
      " · 未通过 " + check.mismatched + " · 缺失 " + check.missing;
  }
  const repair = run.metrics.citation_repair;
  const repairSummary = byId("citation-repair");
  repairSummary.hidden = !repair;
  if (repair) {
    repairSummary.textContent = repair.replacement_count
      ? `已记录 ${repair.replacement_count} 个引用编号替换`
      : {
          reserved: "引用修订已占用一次模型额度，结果尚未记录",
          failed: "引用修订请求失败",
          completed: "引用修订已返回，未记录可用的替换编号",
        }[repair.request_state];
  }
  const demo = byId("recovery-demo-state");
  demo.hidden = run.mode !== "recovery_demo";
  if (!demo.hidden) {
    const boundary = recoveryBoundaries[run.recovery_demo_boundary] || recoveryBoundaries.report;
    demo.textContent = "离线恢复演示 · " + boundary + "中断";
    if (run.resume_count && ["completed", "budget_exhausted"].includes(run.status)) {
      demo.textContent += run.status === "completed"
        ? "。已用原运行 ID 恢复并发布报告。"
        : "。原运行的模型预算已用完，恢复在发起下一次请求前停止。";
      const before = run.recovery_demo_before;
      if (before) {
        const labels = {
          model_calls: "模型调用", tool_calls: "工具调用", retry_count: "工具再次执行",
          recovery_replays: "已记录结果复用", evidence_count: "台账证据",
        };
        const comparison = Object.entries(labels)
          .filter(([key]) => Number.isInteger(before[key]) && Number.isInteger(run.metrics[key]))
          .map(([key, label]) => label + " " + before[key] + " → " + run.metrics[key]);
        if (comparison.length) demo.textContent += comparison.join("，") + "。";
      }
    }
  }
  renderOutcome(run);
  renderActivity(run);
  const quality = run.quality;
  const qualityResult = byId("quality-workflow-result");
  const integrityOnly = run.report_assurance === "citation_integrity_only";
  qualityResult.hidden = !quality && !integrityOnly;
  byId("report-heading").textContent = run.report_assurance === "review_only" ? "待复核稿"
    : integrityOnly ? "已生成报告" : "研究报告";
  if (integrityOnly) qualityResult.textContent = "已生成 · 整篇报告未经语义核查";
  if (quality) {
    const labels = {
      model_support_gate_passed: "模型证据门槛通过",
      needs_review: "模型证据门槛未通过",
      verification_outcome_uncertain: "没有可复用的验证结果，待人工复核",
      verification_input_too_large: "超出自动核查上限，待人工复核",
      research_running: "正在研究",
      repair_running: "正在核查引文并执行必要修订",
      repair_completed: "正在核对验证结果",
    };
    qualityResult.textContent = labels[quality.status] || "整篇引用核查尚未完成";
    if (Number.isInteger(quality.repair_rounds)) {
      qualityResult.textContent += ` · 已修订 ${quality.repair_rounds} 轮`;
    }
    if (quality.human_review_result) {
      qualityResult.textContent += quality.human_review_result.business_passed
        ? " · 已记录人工复核，业务要求通过"
        : " · 已记录人工复核，业务要求未全通过";
      if (quality.human_review_scope === "cited_sources_only") {
        qualityResult.textContent += " · 旧复核仅覆盖已引用来源";
      }
    } else if (quality.human_review === "invalid") {
      qualityResult.textContent += " · 已保存的人工复核无法校验";
    } else if (run.can_review) {
      qualityResult.textContent += " · 人工复核待记录";
    }
  }
  renderReport(run);
  byId("locate-citation-issue").hidden = !document.querySelector(issueSelector);
  byId("run-loading").hidden = true;
  byId("editor").hidden = true;
  byId("detail").hidden = false;
}

async function refresh({ queueIfBusy = false } = {}) {
  if (refreshing) {
    if (queueIfBusy) refreshQueued = true;
    return;
  }
  refreshing = true;
  let selected = null;
  let version = navigationVersion;
  const reconnecting = !connected;
  try {
    const snapshot = await request("/api/runs");
    connected = true;
    setConnectionLabel(snapshot.allow_live ? "本地 · 支持真实研究" : "本地 · 离线模式");
    for (const option of byId("mode").options) {
      if (option.value === "local" || option.value === "web") option.disabled = !snapshot.allow_live;
    }
    active = snapshot.runs.some((run) => run.status === "running");
    renderRecoverySuite(snapshot.recovery_suite ?? null);
    setMode();
    historyRecords = snapshot.runs;
    renderHistory();
    selected = selection;
    version = navigationVersion;
    const selectedRecord = historyRecords.find((run) => run.id === selected);
    // A completed report stays readable from the last response until the user
    // reopens it, the connection returns, or its status changes.
    const reuseReport = !reconnecting && latest?.id === selected &&
      latest.status === "completed" && selectedRecord?.status === "completed";
    if (selected && !reuseReport) {
      const run = await request(`/api/runs/${encodeURIComponent(selected)}`);
      if (version !== navigationVersion) return;
      renderRun(run);
    }
    showRefreshError();
  } catch (error) {
    if (!selected || error instanceof ConnectionError) {
      connected = false;
      setConnectionLabel("连接中断");
      showRefreshError("暂时无法刷新运行记录，正在自动重连。");
    } else if (version === navigationVersion) {
      byId("run-loading").hidden = true;
      showRefreshError(error.message);
    }
  } finally {
    syncRunActions();
    refreshing = false;
    if (refreshQueued) {
      refreshQueued = false;
      void refresh();
    }
  }
}

function showPendingRun() {
  byId("editor").hidden = Boolean(selection);
  byId("run-loading").hidden = !selection;
  byId("detail").hidden = true;
}

function showRun(id, updateHistory = true) {
  if (id === selection) {
    latest = null;
    void refresh({ queueIfBusy: true });
    return;
  }
  navigationVersion += 1;
  selection = id;
  latest = null;
  showError();
  showRefreshError();
  syncRunActions();
  if (updateHistory) {
    history.pushState(null, "", id ? `#${id}` : location.pathname + location.search);
  }
  showPendingRun();
  renderHistory();
  void refresh({ queueIfBusy: true });
}

async function changeRun(path, data) {
  if (!connected || submitting) return;
  submitting = true;
  const version = navigationVersion;
  showError();
  setMode();
  try {
    const run = await request(path, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data ?? {}) });
    if (version === navigationVersion) showRun(run.id);
    else void refresh({ queueIfBusy: true });
  } catch (error) {
    if (version === navigationVersion) showError(error);
  } finally {
    submitting = false;
    setMode();
  }
}

byId("start-recovery-suite").addEventListener("click", () => startRecoverySuite());
byId("resume-recovery-suite").addEventListener("click", () => startRecoverySuite(true));
byId("refresh-comparison").addEventListener("click", refreshComparison);
byId("comparison-batch").addEventListener("change", refreshComparison);
byId("recovery-comparison").addEventListener("toggle", (event) => {
  if (event.currentTarget.open) void refreshComparison();
});
byId("locate-citation-issue").addEventListener("click", () => document.querySelector(issueSelector)?.focus());
byId("back-to-citation").addEventListener("click", () => activeCitation?.focus());
byId("history-search").addEventListener("input", renderHistory);
const historyStatus = byId("history-status");
for (const [status, label] of Object.entries(states)) {
  historyStatus.add(new Option(label, status));
}
historyStatus.addEventListener("change", renderHistory);
byId("compose").addEventListener("click", () => showRun(null));
byId("mode").addEventListener("change", setMode);
byId("checked-workflow").addEventListener("change", setMode);
byId("recovery-point").addEventListener("change", setMode);
byId("research-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const mode = byId("mode").value;
  let data = { mode };
  if (mode === "recovery_demo") {
    data.recovery_point = byId("recovery-point").value;
    if (data.recovery_point === "model_response") data.recovery_budget = Number(byId("recovery-budget").value);
  } else if (mode !== "demo") {
    const bodyLimit = byId("final-body-limit").value;
    const checked = byId("checked-workflow").checked;
    data = { mode, question: byId("question").value, notes: mode === "local" ? byId("notes").value : "",
      max_model_calls: Number(byId("budget").value),
      final_body_limit: checked || bodyLimit === "" ? null : Number(bodyLimit),
      repair_unknown_citations: !checked && byId("repair-unknown-citations").checked,
      checked_workflow: checked };
  }
  void changeRun("/api/runs", data);
});
byId("stop").addEventListener("click", () => latest && changeRun(`/api/runs/${latest.id}/stop`));
byId("resume").addEventListener("click", () => latest && changeRun(`/api/runs/${latest.id}/resume`));
byId("upload-independent-review").addEventListener("click", () => byId("independent-review-file").click());
byId("independent-review-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  const id = latest?.id;
  event.target.value = "";
  if (!file || !id) return;
  try {
    const submission = JSON.parse(await file.text());
    if (latest?.id === id) await changeRun(`/api/runs/${id}/review`, submission);
  } catch {
    if (latest?.id === id) showError(new Error("无法读取复核表，请选择填写好的 review.json。"));
  }
});
window.addEventListener("hashchange", () => showRun(location.hash.slice(1) || null, false));
showPendingRun();
setMode();
void refresh();
setInterval(refresh, 1500);
