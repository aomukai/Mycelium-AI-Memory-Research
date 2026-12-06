const state = {
  session: null, dashboard: null, threads: [], activeThread: null,
  checkpoints: [], chats: [], activeChat: null, settings: null, settingsWorking: null,
  catalogModels: [], providerCatalogs: [], catalogError: "", catalogLoading: false,
  settingsReview: null,
  observatory: null, retention: null,
  dashboardClockOffsetMs: 0,
  nextDueRefreshAt: 0,
  threadGroupOpen: {},
  threadSearchQuery: "",
};
const $ = (value) => document.querySelector(value);
const $$ = (value) => Array.from(document.querySelectorAll(value));
const BASE_TAB_TITLE = document.title;

const JOB_PRESENTATION = {
  "operations.respond": { category: "Operations", title: "On-call operator", summary: "Answer your operational threads and apply a safe repair when one is available.", help: "Choose the primary and fallback models for your direct line. The current cross-provider fallback is reserved for rate limits; short provider outages keep the exact work waiting for the on-call assistant. All state changes still pass through Mission Hub's allowlisted actions." },
  "research.decide": { category: "Research", title: "Working", summary: "Investigating, running experiments, or reviewing the latest results." },
  "research.code_change": { category: "Research", title: "Updating the experiment tools", summary: "Add or fix something the next experiment needs." },
  "research.dataset_acquire": { category: "Research", title: "Downloading a dataset", summary: "Download and check source material for an experiment." },
  "research.journal_update": { category: "Research", title: "Updating the research notes", summary: "Add the latest result to the campaign notes." },
  "model.organism_bootstrap": { category: "Research", title: "Running a Mycelium experiment", summary: "Run the experiment the research assistant selected for the current campaign." },
  "model.organism_status": { category: "Research", title: "Checking the last experiment", summary: "Check whether the experiment finished and collect its result." },
  "campaign.decide": { category: "Campaign planning", title: "Decide the next campaign step", summary: "Ask the principal strategic role to choose what Mycelium does next.", help: "The evidence-bound result is recorded as an authoritative decision. Mission Hub executes physical follow-up through its verified control paths; subordinate workflow gates cannot downgrade it into a proposal." },
  "corpus.build": { category: "Training material", title: "Build a training dataset", summary: "Assemble selected source material into a fixed, traceable dataset.", help: "This copies only declared inputs into an immutable corpus artifact and records exactly what went into it." },
  "corpus.transform": { category: "Training material", title: "Transform a training dataset", summary: "Filter, mix, or remove duplicates from an existing dataset.", help: "This performs a repeatable data operation without asking a language model to rewrite the material." },
  "corpus.validate": { category: "Training material", title: "Check a training dataset", summary: "Verify that a dataset follows its declared format and limits.", help: "This produces a validation report. It does not train a model or change the source dataset." },
  "executor.generate": { category: "Training material", title: "Generate new training material", summary: "Ask a selected model to create bounded, structured material.", help: "The model output and provider transcript are preserved together. Large mechanical data changes belong in the transform job instead." },
  "model.train": { category: "Model development", title: "Train Mycelium", summary: "Create a new checkpoint from one declared parent and dataset.", help: "This is the main GPU training job. Inputs, settings, logs, and produced checkpoint are recorded as one traceable run." },
  "model.evaluate": { category: "Model development", title: "Evaluate a checkpoint", summary: "Run behavioral chat probes and MRI activation analysis against one checkpoint.", help: "Chat behavior and MRI evidence are the evaluation basis. Loss is recorded only as telemetry and can never rank, admit, reject, continue, or roll back a checkpoint." },
  "model.chat": { category: "Model development", title: "Chat with one checkpoint", summary: "Generate a logged conversation turn from an exact Mycelium artifact.", help: "Every turn pins the checkpoint hash, complete rendered context, prompt format, generation settings, job, output, and timestamps. It never changes the checkpoint." },
  "checkpoint.certify": { category: "Model development", title: "Record a checkpoint's identity", summary: "Hash checkpoint files and create an immutable identity record.", help: "Certification proves which exact bytes exist. It deliberately does not load the model or claim that it works." },
  "checkpoint.probe": { category: "Model development", title: "Test whether a checkpoint loads", summary: "Perform a bounded compatibility check without changing checkpoint status.", help: "Use this after identity certification to learn whether the runtime can safely open and inspect the checkpoint." },
  "checkpoint.compare": { category: "Model development", title: "Compare learned checkpoint state", summary: "Check whether two checkpoints have identical learned tensors and optimizer state.", help: "Run metadata and container bytes are intentionally excluded. Campaign 34 uses this to prove that observation did not alter learning." },
  "checkpoint.publish": { category: "Model development", title: "Publish an approved checkpoint", summary: "Record that an evaluated checkpoint is an approved project artifact.", help: "This is an explicit lifecycle decision. It records the chosen checkpoint and location; it does not train anything." },
  "system.healthcheck": { category: "System & safety", title: "Check the training computer", summary: "Read bounded machine, deployment, disk, and GPU facts.", help: "This is a read-only health report. It does not change software, start training, or load a model." },
  "system.artifact_roundtrip": { category: "System & safety", title: "Test file transfer", summary: "Prove that one small registered artifact can cross the machine boundary.", help: "This commissioning test reads a known file and returns a deterministic receipt so paths and hashes can be verified." },
  "system.gpu_probe": { category: "System & safety", title: "Test the GPUs safely", summary: "Run a tightly bounded arithmetic test on selected GPUs.", help: "This checks basic CUDA execution within configured memory, time, device, and temperature limits. It never loads Mycelium." },
  "maintenance.retention_preview": { category: "System & safety", title: "Preview archive cleanup", summary: "List evidence that a retention policy would remove without deleting it.", help: "This is deliberately non-destructive. A separate approved action would be required to remove anything." },
  "visual.plan": { category: "Visual learning", title: "Design a visual lesson", summary: "Turn one teaching goal into a bounded image or multi-card specification.", help: "This defines lesson-critical visible facts, canonical text, continuity, provenance, and budgets. It does not generate an image or train Mycelium." },
  "visual.generate": { category: "Visual learning", title: "Generate image candidates", summary: "Render a bounded candidate set from an approved visual plan.", help: "The configured image generator records its exact revision, prompt, seed, dimensions, and attempt history. Generated pixels remain candidates." },
  "visual.inspect": { category: "Visual learning", title: "Inspect generated images", summary: "Run mechanical checks and a blind visual-observation model.", help: "This checks content, correctness, cleanliness, style, counts, relations, and uncertainty. The observer cannot approve an asset." },
  "visual.caption": { category: "Visual learning", title: "Propose image captions", summary: "Create grounded accessibility and teaching captions from verified facts.", help: "Captions remain separate canonical text and cannot replace or alter the pixels. Caption proposals have no acceptance authority." },
  "visual.decide": { category: "Visual learning", title: "Triage visual evidence", summary: "Propose accept, check-again, or reject from the evidence packet.", help: "This policy model reads structured evidence, not hidden pixels. Mechanical hard gates override it, and it cannot admit an image." },
  "visual.review": { category: "Visual learning", title: "Independently review pixels", summary: "Verify the image and decide its exact permitted teaching uses.", help: "The final reviewer sees pixels and evidence. It cannot rewrite whether the original image request succeeded or authorize training." },
  "visual.pack_finalize": { category: "Visual learning", title: "Finalize an accepted visual pack", summary: "Atomically assemble fully reviewed assets and canonical text.", help: "Every member must have the required independent review. This produces an immutable pack but does not train a model." },
  "visual.encode": { category: "Visual learning", title: "Encode accepted images", summary: "Derive frozen SigLIP2 features keyed by pixels, revision, and preprocessing.", help: "Features are derived data. Any encoder, processor, layer, or resampler change creates a different cache identity." },
  "visual.experience_compile": { category: "Visual learning", title: "Compile a multimodal experience", summary: "Order accepted images and canonical text into learner events.", help: "This creates observe, text, page-turn, question, correction, delay, and recall events. It does not authorize weight updates." },
  "model.visual_train": { category: "Visual learning", title: "Train visual grounding", summary: "Run an authorized projector or Cortex visual-learning block.", help: "The first scope trains only the visual projector/resampler against a frozen language baseline. Checkpoint promotion remains separate." },
};
const JOB_CATEGORY_ORDER = ["Operations", "Research", "Campaign planning", "Training material", "Visual learning", "Model development", "System & safety"];
const PROVIDER_NAMES = { "codex-headless": "OpenAI / Codex — Main connection", "codex-advisors-headless": "OpenAI / Codex — Advisor connection", "codex-librarian-headless": "OpenAI / Codex — Librarian connection", "deepseek-official": "DeepSeek — Direct API", "openrouter": "OpenRouter — API", "trainbox-local": "Trainingbox local server", "trainbox-vision": "Trainingbox visual runtime" };
const ROUTE_PRESENTATION = {
  deterministic: { title: "Fixed project code", summary: "Repeatable jobs that do not call a language model." },
  "operational-response": { title: "On-call conversation", summary: "The ordered primary and fallback models used for operational threads." },
  "local-generation": { title: "Training-material generation", summary: "The ordered model path used to generate new structured material." },
  "strategic-decision": { title: "Campaign planning", summary: "The ordered model path used to propose the next campaign step." },
  "visual-planning": { title: "Visual lesson planning", summary: "Models that turn a teaching goal into a bounded visual specification." },
  "visual-generation": { title: "Image generation", summary: "Pinned local image generators used to render candidate pixels." },
  "visual-observation": { title: "Image inspection", summary: "Vision-language models that produce blind structured visual evidence." },
  "visual-caption": { title: "Image captioning", summary: "Vision-language models that propose grounded captions from verified facts." },
  "visual-policy": { title: "Visual evidence decision", summary: "Text models that assign policy buckets without pixel authority." },
  "visual-final-review": { title: "Independent visual review", summary: "The model that inspects pixels and finalizes exact asset uses." },
  "visual-encoding": { title: "Learner visual receptor", summary: "The frozen encoder used to derive content-keyed visual features." },
};
const FALLBACK_CLASSES = {
  operational_transient: "Connection or machine temporarily unavailable",
  capability_transient: "Provider or model temporarily unavailable",
  rate_limited: "Provider rate limit reached",
  repairable_output: "Model output can receive one bounded repair",
};
const REVIEW_ISSUE_NAMES = {
  job_handler_uncommissioned: "Executor not commissioned",
  route_disabled: "Execution path is off",
  route_has_no_model: "No model selected",
  model_disabled: "Model is unavailable",
  provider_disabled: "Model service is unavailable",
  live_execution_locked: "Live-execution lock is closed",
  machine_in_maintenance: "Trainingbox maintenance is on",
  route_token_cap_lower: "Execution token ceiling is lower",
  provider_enabled_unused: "Enabled model service is unused",
  visual_shadow_mode: "Visual asset admission is in shadow mode",
};

function helpTip(text) {
  return `<button type="button" class="help-tip" aria-label="More information" data-tooltip="${escapeHTML(text)}">?</button>`;
}

function friendlyIdentifier(value) {
  return String(value || "").split(/[._-]/).filter(Boolean).map((word) => word[0]?.toUpperCase() + word.slice(1)).join(" ");
}

function cleanThreadSubject(value) {
  return String(value || "").replace(
    /^(Campaign\s+\d+[A-Z]?)\s+[—-]\s+\1\s*(?::|[—-])\s*/i,
    "$1 — ",
  );
}

function compactText(value, maximum = 420) {
  const text = String(value || "").replace(/\s+/g, " ").trim();
  if (text.length <= maximum) return text;
  const clipped = text.slice(0, maximum + 1);
  const boundary = clipped.lastIndexOf(" ");
  return `${clipped.slice(0, boundary > maximum * .7 ? boundary : maximum).trim()}…`;
}

function jobPresentation(jobType) {
  return JOB_PRESENTATION[jobType] || {
    category: "Other",
    title: friendlyIdentifier(jobType) || "Lab work",
    summary: "Complete the next scheduled task.",
  };
}

function researchFailureText(failure) {
  if (failure?.user_message) return failure.user_message;
  const detail = String(failure?.message || "").toLowerCase();
  if (failure?.code === "research_decision_context_too_large" || detail.includes("envelope")) {
    return "The request sent to the research assistant was too large. The Lab stopped this check and marked it failed instead of leaving it stuck.";
  }
  return "The research assistant couldn’t choose the next step because the Lab hit an internal error. This check is marked failed.";
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>'"]/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
  })[character]);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.session && options.method && options.method !== "GET") headers["X-CSRF-Token"] = state.session.csrf_token;
  const response = await fetch(path, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (response.status === 401) { window.location.replace("/login"); throw new Error("Authentication required"); }
  if (!response.ok) throw new Error(data.message || data.error || `Request failed (${response.status})`);
  return data;
}

function toast(message, isError = false) {
  const node = $("#toast"); node.textContent = message; node.classList.toggle("error", isError); node.classList.remove("hidden");
  window.clearTimeout(toast.timer); toast.timer = window.setTimeout(() => node.classList.add("hidden"), 3500);
}

function when(value) {
  if (!value) return "—";
  const date = new Date(value); return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function shortHash(value) { return value ? `${value.slice(0, 10)}…${value.slice(-6)}` : "—"; }
function statusClass(value) {
  if (["succeeded", "active", "online", "ready"].includes(value)) return "good";
  if (["failed", "blocked", "error", "offline"].includes(value)) return "bad";
  if (["queued", "running", "leased", "paused", "maintenance", "legacy_stopped"].includes(value)) return "warn";
  return "neutral";
}

async function navigate(name) {
  $$(".view").forEach((node) => node.classList.toggle("active", node.id === name));
  $$("[data-nav]").forEach((node) => node.classList.toggle("active", node.dataset.nav === name));
  document.body.dataset.view = name;
  history.replaceState(null, "", `#${name}`);
  try {
    if (name === "threads") await loadThreads();
    if (name === "chat") await loadChats();
    if (name === "observatory") await loadObservatory();
    if (name === "settings") await loadSettings();
  } catch (cause) { toast(cause.message, true); }
}

async function loadObservatory() {
  [state.observatory, state.retention] = await Promise.all([
    api("/lab/api/observatory"), api("/lab/api/retention"),
  ]);
  renderObservatory();
}

function scanButton(source, kind, label) {
  if (!source?.structured) return `<button class="quiet-button" type="button" disabled>${escapeHTML(label)}</button>`;
  const url = `/lab/observatory/view?artifact=${encodeURIComponent(source.id)}&view=${encodeURIComponent(kind)}`;
  return `<a class="quiet-button scan-link" href="${url}" target="_blank" rel="noopener">${escapeHTML(label)} ↗</a>`;
}

function renderScanLibrary(entries) {
  const status = $("#scanLibraryStatus");
  status.textContent = `${entries.length} scan set${entries.length === 1 ? "" : "s"}`;
  status.className = `status-pill ${entries.length ? "good" : "neutral"}`;
  if (!entries.length) {
    $("#scanLibrary").innerHTML = '<div class="panel observatory-empty">No interactive model scans have been saved yet.</div>';
    return;
  }
  const campaigns = [];
  entries.forEach((entry) => {
    let campaign = campaigns.find((item) => item.id === entry.campaign_id && item.name === entry.campaign_name);
    if (!campaign) {
      campaign = { id: entry.campaign_id, name: entry.campaign_name, entries: [] };
      campaigns.push(campaign);
    }
    campaign.entries.push(entry);
  });
  $("#scanLibrary").innerHTML = campaigns.map((campaign, campaignIndex) => {
    const rows = campaign.entries.map((entry) => {
      const source = entry.scan;
      const label = entry.branch_id || "Campaign-wide scan";
      const kind = entry.has_final_scan ? "Final scan" : "Latest scan";
      const count = `${entry.evaluation_count} saved evaluation${entry.evaluation_count === 1 ? "" : "s"}`;
      return `<article class="scan-library-row"><div class="scan-library-copy"><strong>${escapeHTML(label)}</strong><span>${escapeHTML(kind)} · ${escapeHTML(when(source.created_at))} · ${escapeHTML(count)}</span></div><div class="scan-actions">${scanButton(source, "mri", "MRI")}${scanButton(source, "atlas", "Atlas")}${scanButton(source, "map", "3D map")}</div></article>`;
    }).join("");
    return `<details class="panel scan-campaign" ${campaignIndex === 0 ? "open" : ""}><summary><span>${escapeHTML(campaign.name)}</span><em>${campaign.entries.length} scan set${campaign.entries.length === 1 ? "" : "s"}</em></summary><div>${rows}</div></details>`;
  }).join("");
}

function renderObservatory() {
  const data = state.observatory;
  const stats = data.statistics;
  $("#observatoryTaught").textContent = String(stats.things_taught);
  $("#observatoryTaughtDetail").textContent = `${stats.lesson_records} append-only lesson records · ${stats.baseline_known} known at campaign start`;
  $("#observatoryBlocks").textContent = String(stats.training_blocks);
  $("#observatoryBlockDetail").textContent = `${stats.evaluations_completed} mandatory chat + MRI evaluations completed`;
  $("#observatoryAttempts").textContent = String(stats.attempts);
  $("#observatoryAttemptDetail").textContent = stats.retry_attempts ? `${stats.retry_attempts} retry attempts recorded` : "No retries recorded";
  const scans = data.scan_library || [];
  $("#observatoryScans").textContent = String(scans.length);
  $("#observatoryScanDetail").textContent = scans.length ? "MRI, Atlas, and 3D maps are ready to open" : "No interactive scans saved yet";
  renderScanLibrary(scans);
  $("#campaignScanSection").classList.toggle("hidden", data.campaign_scan.required === 0);
  const scanStatus = $("#campaignScanStatus");
  scanStatus.textContent = data.campaign_scan.ready ? "Complete" : `${data.campaign_scan.complete}/${data.campaign_scan.required} ready`;
  scanStatus.className = `status-pill ${data.campaign_scan.ready ? "good" : "warn"}`;
  $("#campaignScanPolicy").textContent = data.campaign_scan.policy;
  $("#branchScanGrid").innerHTML = data.branches.map((branch, index) => {
    const source = branch.terminal_evaluation;
    const label = `Branch ${index + 1}`;
    const limitation = branch.scan_status === "historical_summary"
      ? "Historical chat/MRI evidence is preserved, but its full structured scan is unavailable; no details are invented."
      : branch.scan_status === "waiting" ? "Terminal chat and MRI evidence has not been recorded yet."
      : `Terminal evaluation ${shortHash(source.id)} · checkpoint ${shortHash(source.checkpoint_sha256)}`;
    return `<article class="panel branch-scan-card"><div class="branch-scan-head"><div><span>${escapeHTML(label)}</span><strong>${escapeHTML(branch.branch_id)}</strong></div><span class="status-pill ${statusClass(branch.status)}">${escapeHTML(branch.status)}</span></div><p>${escapeHTML(limitation)}</p><div class="scan-actions">${scanButton(source, "mri", "MRI")}${scanButton(source, "atlas", "Atlas")}${scanButton(source, "map", "3D map")}</div></article>`;
  }).join("") || '<div class="panel observatory-empty">No branches are declared in the active campaign contract.</div>';
  $("#observatoryTimeline").innerHTML = data.timeline.map((event) => `<article class="timeline-event"><i class="${statusClass(event.status)}"></i><div><span>${escapeHTML(when(event.at))} · ${escapeHTML(event.kind)}</span><strong>${escapeHTML(event.title)}</strong><p>${escapeHTML(event.detail)}</p></div><em class="status-pill ${statusClass(event.status)}">${escapeHTML(event.status)}</em></article>`).join("") || '<div class="observatory-empty">No campaign events recorded.</div>';
  $("#routeStatistics").innerHTML = data.route_statistics.map((route) => {
    const percent = Math.round(route.fallback_rate * 100);
    const attention = route.attention === "review_primary";
    return `<article class="panel route-card"><div><span>${escapeHTML(route.route_id)}</span><strong>${percent}% fallback use</strong></div><span class="status-pill ${attention ? "warn" : "good"}">${attention ? "Review primary" : "Normal"}</span><p>${route.jobs} routed jobs · ${route.attempts} model attempts · ${route.fallback_successes} fallback successes</p><div class="route-meter"><i style="width:${percent}%"></i></div><small>${route.models.map((model) => `${model.model_id}: ${model.attempts}`).join(" · ")}</small></article>`;
  }).join("") || '<div class="panel observatory-empty">No model-routed work has produced provider-attempt evidence yet. Deterministic training jobs are not misclassified as model-routing attempts.</div>';
  renderRetentionRegistry();
}

function byteSize(value) {
  const bytes = Number(value) || 0;
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KiB", "MiB", "GiB", "TiB"];
  let amount = bytes / 1024, unit = units[0];
  for (let index = 1; index < units.length && amount >= 1024; index += 1) { amount /= 1024; unit = units[index]; }
  return `${amount.toFixed(amount >= 10 ? 1 : 2)} ${unit}`;
}

function renderRetentionRegistry() {
  const retention = state.retention || { protected: [], eligible: [], artifact_protections: [] };
  const protections = new Map();
  retention.artifact_protections.forEach((pin) => {
    if (!protections.has(pin.artifact_id)) protections.set(pin.artifact_id, []);
    protections.get(pin.artifact_id).push(pin);
  });
  const entries = [
    ...retention.protected.map((item) => ({ ...item, protected: true })),
    ...retention.eligible.map((item) => ({ ...item, protected: false })),
  ];
  $("#retentionSummary").textContent = `${retention.protected.length} protected · ${byteSize(retention.eligible_bytes)} eligible`;
  $("#retentionSummary").className = `status-pill ${retention.eligible.length ? "warn" : "good"}`;
  $("#retentionRegistry").innerHTML = entries.map((item) => {
    const pins = protections.get(item.id) || [];
    const operatorPin = pins.find((pin) => pin.source === "operator");
    const reasons = pins.map((pin) => pin.reason).join(" · ") || "No protection reason is registered.";
    const action = operatorPin
      ? `<button class="quiet-button retention-release" data-protection-id="${escapeHTML(operatorPin.id)}">Release my pin</button>`
      : `<button class="quiet-button retention-protect" data-artifact-id="${escapeHTML(item.id)}">Protect</button>`;
    return `<article class="retention-row"><div><span>${escapeHTML(item.id)} · ${byteSize(item.byte_size)}</span><strong>${item.protected ? "Protected checkpoint" : "Eligible for cleanup"}</strong><p>${escapeHTML(reasons)}</p></div><span class="status-pill ${item.protected ? "good" : "warn"}">${item.protected ? "keep" : "unprotected"}</span>${action}</article>`;
  }).join("") || '<div class="observatory-empty">No checkpoint locations are registered on the training computer.</div>';
  $$(".retention-protect").forEach((button) => button.addEventListener("click", async () => {
    try {
      await api(`/lab/api/artifacts/${button.dataset.artifactId}/protect`, { method: "POST", body: JSON.stringify({ reason: "Operator marked this checkpoint as a keeper in The Lab." }) });
      await loadObservatory(); toast("Checkpoint protected.");
    } catch (cause) { toast(cause.message, true); }
  }));
  $$(".retention-release").forEach((button) => button.addEventListener("click", async () => {
    try {
      await api(`/lab/api/artifact-protections/${button.dataset.protectionId}/release`, { method: "POST", body: "{}" });
      await loadObservatory(); toast("Operator protection released.");
    } catch (cause) { toast(cause.message, true); }
  }));
}

function renderLabStatus(value) {
  const status = value || { state: "paused", summary: "Checking the lab." };
  const mode = ["running", "paused", "stopped"].includes(status.state) ? status.state : "stopped";
  document.documentElement.dataset.labState = mode;
  state.operationalStatus = status;
  $("#labStatusLabel").textContent = status.source === "connection" ? "Connection lost" : `Lab ${mode}`;
  $("#labStatusSummary").textContent = status.summary || "";
  $("#labStatusAction").textContent = status.action_needed ? `Your help is needed: ${status.action_needed}` : "";
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", {running:"#050806",paused:"#0f0c04",stopped:"#110506"}[mode]);
}

async function loadDashboard() {
  if (state.dashboardLoading) return;
  state.dashboardLoading = true;
  try {
    if (!state.session) { const session = await api("/lab/api/session", {signal: AbortSignal.timeout(10000)}); state.session = session.session; $("#accountName").textContent = state.session.username; }
    state.dashboard = await api("/lab/api/dashboard", {signal: AbortSignal.timeout(10000)});
    state.connectionLost = false;
    state.dashboardClockOffsetMs = (Number(state.dashboard.server_time) * 1000) - Date.now();
    renderLabStatus(state.dashboard.lab_status);
    renderDashboard();
  } catch (cause) {
    state.connectionLost = true;
    renderLabStatus({state:"stopped", source:"connection", summary:"Cannot reach the lab. Remote work may still be running; its status is unknown.", action_needed:"Check the trainbox connection. This page will reconnect automatically."});
    $("#systemKicker").textContent = "Connection lost";
    $("#systemTitle").textContent = "The lab is unreachable.";
    $("#systemDetail").textContent = "We cannot confirm whether remote work has stopped.";
    $("#pipelineControlButton").disabled = true;
    $("#pipelineControlLabel").textContent = "Status unknown";
    $("#pipelineControlDetail").textContent = "Controls return when the connection is restored.";
    $("#activeJobTitle").textContent = "Current task unknown";
    $("#activeJobMeta").textContent = "Cannot check remote execution while disconnected.";
    $("#activeJobStatus").textContent = "UNKNOWN";
    throw cause;
  } finally { state.dashboardLoading = false; }
}

function countdown(value) {
  const target = new Date(value).valueOf();
  if (!Number.isFinite(target)) return null;
  const remaining = Math.max(0, target - (Date.now() + state.dashboardClockOffsetMs));
  if (remaining <= 0) return { due: true, text: "due now" };
  const seconds = Math.ceil(remaining / 1000);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = seconds % 60;
  return { due: false, text: hours ? `${hours}h ${String(minutes).padStart(2, "0")}m ${String(rest).padStart(2, "0")}s` : `${minutes}m ${String(rest).padStart(2, "0")}s` };
}

function renderResearchActivationClock() {
  const lab = state.dashboard?.research_lab;
  const clock = $("#researchActivationClock");
  clock.classList.toggle("hidden", !lab);
  if (!lab) return null;

  const active = lab.active_activation;
  const failed = !active && lab.last_activation?.status === "failed" ? lab.last_activation : null;
  const timing = countdown(lab.next_activation_at);
  $("#researchActivationStatus").title = "";
  if (active) {
    clock.dataset.state = "active";
    $("#researchActivationAt").textContent = `Check ${active.sequence}`;
    $("#researchActivationCountdown").textContent = "Now";
    const activeLabels = {
      observing: "Checking the last result",
      deciding: "Working",
      applying: "Starting the next step",
    };
    $("#researchActivationStatus").textContent = activeLabels[active.status] || "Research is in progress";
    return { active: true, due: true, text: "now" };
  }
  if (failed) {
    const failure = failed.failure || {};
    const message = researchFailureText(failure);
    clock.dataset.state = "error";
    $("#researchActivationAt").textContent = `Check ${failed.sequence} failed`;
    $("#researchActivationCountdown").textContent = when(failed.finished_at || failed.updated_at);
    $("#researchActivationStatus").textContent = "Needs attention";
    $("#researchActivationStatus").title = message;
    return { active: false, due: false, error: true, text: message };
  }

  const pipelinePaused = ["paused", "pausing"].includes(state.dashboard?.pipeline?.effective_state);
  if (pipelinePaused) {
    clock.dataset.state = "waiting";
    $("#researchActivationAt").textContent = "Waiting for resume";
    $("#researchActivationCountdown").textContent = "Paused";
    $("#researchActivationStatus").textContent = "Will start after you resume";
    return { active: false, due: false, paused: true, text: "paused" };
  }

  if (lab.workflow_pending) {
    clock.dataset.state = "active";
    $("#researchActivationAt").textContent = "Current run continues";
    $("#researchActivationCountdown").textContent = "Follow-up pending";
    $("#researchActivationStatus").textContent = "Cooldown starts when all work finishes";
    return { active: true, due: false, text: "waiting for follow-up" };
  }

  const due = !timing || timing.due;
  clock.dataset.state = due ? "due" : "waiting";
  $("#researchActivationAt").textContent = due ? "Ready to start" : when(lab.next_activation_at);
  $("#researchActivationCountdown").textContent = timing?.text || "Ready";
  $("#researchActivationStatus").textContent = due ? "Waiting to start" : "Waiting for the next research check";
  return { active: false, due, text: timing?.text || "due now" };
}

function renderWorkflowProgress(progress) {
  const node = $("#workflowProgress");
  node.classList.toggle("hidden", !progress);
  if (!progress) return;
  const percent = Math.max(0, Math.min(100, Number(progress.percent) || 0));
  const unitLabel = progress.unit_label || "Block";
  const unitIndex = progress.unit_index ?? progress.block_index;
  const unitsTotal = progress.units_total ?? progress.blocks_total;
  $("#workflowProgressLabel").textContent = `${unitLabel} ${unitIndex}/${unitsTotal}`;
  $("#workflowProgressPercent").textContent = `${percent}%`;
  $("#workflowProgressBar").style.width = `${percent}%`;
  $("#workflowProgress .progress-track").setAttribute("aria-valuenow", String(percent));
  const visual = progress.workflow_kind === "visual";
  const campaign35 = progress.workflow_kind === "campaign35";
  const complete = ["succeeded", "shadow_complete"].includes(progress.workflow_status);
  const stageDescription = campaign35 ? "campaign tasks" : visual ? "image tasks" : "training and evaluation tasks";
  const buildSummary = campaign35 && Array.isArray(progress.builds)
    ? ` · ${progress.builds.map((item) => `${friendlyIdentifier(item.id)}: ${friendlyIdentifier(item.status)}`).join(" · ")}`
    : "";
  const activity = progress.activity ? `${progress.activity} · ` : "";
  $("#workflowProgressDetail").textContent = complete
    ? `Finished · all ${progress.total_stages} ${stageDescription} completed${buildSummary}`
    : `${friendlyIdentifier(progress.stage)} · ${activity}${progress.completed_stages}/${progress.total_stages} ${stageDescription} finished${buildSummary}`;
}

function branchLabel(progress) {
  if (progress?.workflow_kind === "campaign35") return "Campaign 35";
  const match = String(progress?.branch_id || "").match(/(?:^|[-_])0*(\d+)$/);
  return match ? `Branch ${Number(match[1])}` : "The authorized branch";
}

function nextTaskLabel(progress, job = null) {
  if (job?.job_type === "visual.generate") return "next image-generation task";
  if (job?.job_type === "visual.inspect") return "next image-review task";
  if (progress?.workflow_kind === "visual") return "next visual task";
  if (progress?.workflow_kind === "campaign35") return "next campaign task";
  if (progress?.workflow_kind === "cortex") return "next training task";
  return "next task";
}

function renderDashboardTiming() {
  const data = state.dashboard;
  if (!data || state.connectionLost) return;
  if (data.lab_status && data.lab_status.state !== "running") return;
  const activation = renderResearchActivationClock();
  if (data.current_job || data.scheduler?.activity) return;
  const pipelinePaused = ["paused", "pausing"].includes(data.pipeline.effective_state);
  // This profile executes research and experiments on its mission-hub host.
  const executor = data.machines.find((item) => item.id === "mission-hub");
  const stale = data.deployments.some((item) => item.status === "active" && item.config_snapshot_id !== data.config.active.id);
  if (pipelinePaused || executor?.maintenance_mode || stale) return;
  if (!data.next_job && activation) {
    const campaignNumber = data.research_lab.campaign_number;
    $("#systemKicker").textContent = activation.active ? "Working normally" : "All clear";
    $("#systemTitle").textContent = activation.active ? "Working." : activation.due ? "The next research check is ready." : "Waiting for the next research check.";
    $("#systemDetail").textContent = activation.active
      ? `The researcher is working on Campaign ${campaignNumber}. No action is needed; an update will appear when this work finishes.`
      : activation.due
        ? `Campaign ${campaignNumber} is ready for its next check. It will start automatically; no action is needed.`
        : `Campaign ${campaignNumber} is active. The research assistant will check it again in ${activation.text}, at ${when(data.research_lab.next_activation_at)}.`;
    if (activation.due && Date.now() >= state.nextDueRefreshAt) {
      state.nextDueRefreshAt = Date.now() + 5000;
      loadDashboard().catch(() => {});
    }
    return;
  }
  if (!data.next_job) return;
  const timing = countdown(data.next_job.available_at);
  const scheduled = timing && !timing.due;
  const pollSeconds = Number(data.scheduler?.poll_seconds) || 15;
  const lastFinished = new Date(data.last_job?.updated_at).valueOf();
  const ageSeconds = Math.max(0, Math.floor(((Date.now() + state.dashboardClockOffsetMs) - lastFinished) / 1000));
  const recentlyAdvanced = data.last_job?.status === "succeeded" && Number.isFinite(lastFinished) && ageSeconds <= Math.max(60, pollSeconds * 4);
  $("#systemKicker").textContent = scheduled ? "Waiting" : "Working normally";
  $("#systemTitle").textContent = scheduled ? `Next task starts in ${timing.text}.` : "The next task is ready.";
  $("#systemDetail").textContent = scheduled
    ? `The planned wait ends ${when(data.next_job.available_at)}. Work will continue automatically.`
    : recentlyAdvanced
      ? `A task finished ${ageSeconds < 2 ? "just now" : `${ageSeconds} seconds ago`}. The next one will start automatically; no action is needed.`
      : "The next task is listed below and will start automatically; no action is needed.";
  $("#activeJobLabel").textContent = "Next task";
  renderJobFeature(data.next_job, "active", scheduled ? `Waiting · ${timing.text}` : "Ready");
  if (!scheduled && Date.now() >= state.nextDueRefreshAt) {
    state.nextDueRefreshAt = Date.now() + 5000;
    loadDashboard().catch(() => {});
  }
}

function renderDashboard() {
  const data = state.dashboard;
  const live = data.current_job;
  const next = data.next_job;
  const pipeline = data.pipeline;
  // This profile executes research and experiments on its mission-hub host.
  const executor = data.machines.find((item) => item.id === "mission-hub");
  const maintenance = Boolean(executor?.maintenance_mode);
  const progress = data.workflow_progress;
  const schedulerActivity = !live && data.scheduler?.activity?.blocks_scheduling !== false ? data.scheduler.activity : null;
  const schedulerTask = nextTaskLabel(progress, next);
  const workflowComplete = ["succeeded", "shadow_complete"].includes(progress?.workflow_status);
  const workflowFailed = ["failed", "blocked", "cancelled"].includes(progress?.workflow_status);
  const researchFailure = !data.research_lab?.active_activation && data.research_lab?.last_activation?.status === "failed"
    ? data.research_lab.last_activation
    : null;
  const researchFailureMessage = researchFailureText(researchFailure?.failure);
  const staleDeployments = data.deployments.filter((item) => item.status === "active" && item.config_snapshot_id !== data.config.active.id);
  const hero = $("#statusHero");
  const pipelinePaused = pipeline.effective_state === "paused" || pipeline.effective_state === "pausing";
  hero.className = `status-hero ${live ? "state-live" : researchFailure || workflowFailed || staleDeployments.length ? "state-error" : pipelinePaused || maintenance ? "state-paused" : "state-idle"}`;
  let kicker;
  let title;
  let detail;
  if (live) {
    kicker = pipeline.effective_state === "pausing" ? "Pause requested" : "Running normally";
    title = jobPresentation(live.job_type).title;
    detail = pipeline.effective_state === "pausing"
      ? "This task will finish normally, then no new work will start. You can leave this page."
      : "No action is needed. You can leave this page; the Lab will save the result when the task finishes.";
  } else if (researchFailure) {
    kicker = "Needs attention";
    title = "The latest research check failed.";
    detail = researchFailureMessage + (pipelinePaused ? " No new work will start while the Lab is paused." : "");
  } else if (pipelinePaused) {
    kicker = "Paused";
    title = "No work is running.";
    detail = "New work, including the next research check, will wait here until you resume. Saved results and messages are still available.";
  } else if (maintenance) {
    kicker = "Training paused";
    title = "The training computer is in maintenance mode.";
    detail = "Other Lab work may continue, but training will wait until maintenance mode is turned off.";
  } else if (staleDeployments.length) {
    kicker = "Needs attention";
    title = "The Lab’s software and settings do not match.";
    detail = `${staleDeployments.map((item) => item.role).join(", ")} will not start work until the update is finished.`;
  } else if (schedulerActivity) {
    kicker = "Preparing the next task";
    title = next ? `${schedulerTask[0].toUpperCase()}${schedulerTask.slice(1)} is waiting.` : "Getting the next task ready.";
    detail = schedulerActivity.kind === "storage_inventory"
      ? "The Lab is checking available storage first. Work will continue automatically when that finishes."
      : "The Lab is doing a short preparation step. Work will continue automatically when it finishes.";
  } else if (next) {
    kicker = "Scheduled";
    title = "The next task is waiting to start.";
    detail = "No action is needed. The Lab will start it automatically at the planned time.";
  } else if (workflowComplete) {
    kicker = "Finished";
    title = `${branchLabel(progress)} is complete.`;
    detail = "Everything planned for this work finished successfully. Nothing else is scheduled.";
  } else if (workflowFailed) {
    kicker = "Needs attention";
    title = `${branchLabel(progress)} stopped.`;
    detail = "The latest work did not finish successfully. Its results are saved, and the research assistant will decide whether it can be fixed automatically.";
  } else {
    kicker = "All clear";
    title = "Waiting for the next task.";
    detail = "Nothing is running, and no action is needed.";
  }
  $("#systemKicker").textContent = kicker;
  $("#systemTitle").textContent = title;
  $("#systemDetail").textContent = detail;
  const pipelineButton = $("#pipelineControlButton");
  pipelineButton.textContent = pipeline.desired_state === "running" ? "Pause" : "Start";
  pipelineButton.dataset.nextState = pipeline.desired_state === "running" ? "paused" : "running";
  $("#pipelineControlLabel").textContent = pipeline.effective_state === "pausing" ? "Pausing after this task" : pipeline.effective_state === "starting" ? "Starting" : pipeline.desired_state !== "running" ? "Paused" : live ? "Running · task active" : next ? "Running · task waiting" : schedulerActivity ? "Running · preparing" : "Running · idle";
  $("#pipelineControlDetail").textContent = pipeline.effective_state === "pausing" ? "The current task will finish, then work will pause." : pipeline.effective_state === "starting" ? "The Lab will resume in a moment." : pipeline.desired_state === "running" && live ? "Pause after the current task finishes." : pipeline.desired_state === "running" && schedulerActivity ? "The Lab is preparing the next task." : pipeline.desired_state === "running" && next ? "Pause before the waiting task starts." : pipeline.desired_state === "running" ? "No task is active. Pause to stop future work from starting." : "No new work will start until you resume.";
  $("#configHash").textContent = `config ${shortHash(data.config.sha256)}`;
  updateUnread(data.unread_count);
  renderWorkflowProgress(data.workflow_progress);
  renderResearchActivationClock();

  $("#activeJobLabel").textContent = "Active task";
  renderJobFeature(live, "active");
  if (schedulerActivity) {
    $("#activeJobLabel").textContent = "Next task";
    $("#activeJobTitle").textContent = next ? jobPresentation(next.job_type).title : "Preparing the next task";
    $("#activeJobMeta").textContent = schedulerActivity.kind === "storage_inventory" ? "Waiting for the storage check to finish" : "The Lab is completing a short preparation step";
    $("#activeJobStatus").textContent = "Waiting";
    $("#activeJobStatus").className = "status-pill warn";
  }
  renderJobFeature(data.last_job, "last");
  if (data.lab_status && data.lab_status.state !== "running") {
    const condition = data.lab_status;
    $("#systemKicker").textContent = condition.state === "stopped" ? "Needs your help" : "Paused";
    $("#systemTitle").textContent = condition.state === "stopped" ? "The lab has stopped." : "Research is paused.";
    $("#systemDetail").textContent = condition.summary + (condition.action_needed ? ` ${condition.action_needed}` : "");
    if (condition.source !== "operator_pause") {
      $("#pipelineControlLabel").textContent = condition.state === "stopped" ? "Waiting for intervention" : "Recovery / waiting";
      $("#pipelineControlDetail").textContent = condition.state === "stopped" ? "Resolve the reported problem before resuming research." : "Repair and recording can continue; new experiments wait.";
    }
    if (condition.state === "stopped" && condition.id) {
      pipelineButton.textContent = "Resume after repair";
      pipelineButton.dataset.nextState = "running";
    }
  }
  pipelineButton.disabled = false;
  renderDashboardTiming();
  const researchLab = data.research_lab;
  const campaign = data.active_campaign;
  $("#campaignName").textContent = researchLab
    ? cleanThreadSubject(researchLab.subject || `Campaign ${researchLab.campaign_number}`)
    : cleanThreadSubject(campaign?.name || "No campaign");
  const trainingMode = campaign?.metadata?.campaign_contract?.mode;
  $("#campaignMode").textContent = researchLab ? "Research" : trainingMode ? friendlyIdentifier(trainingMode) : (campaign ? "Preserved campaign" : "No campaign");
  $("#campaignMode").title = researchLab ? "The active research campaign." : trainingMode ? "How this campaign uses training and evaluates its results." : "This older campaign can be viewed but not resumed directly.";
  const campaignState = researchLab?.state || campaign?.state || "none";
  $("#campaignState").textContent = friendlyIdentifier(campaignState);
  $("#campaignState").className = `status-pill ${statusClass(campaignState)}`;
  $("#campaignQuestion").textContent = researchLab?.goal || campaign?.objective || "No research question is active.";
  const latest = researchLab?.latest_update;
  $("#campaignLatest").classList.toggle("hidden", !latest);
  if (latest) {
    $("#campaignLatestBody").textContent = compactText(latest.body);
    $("#campaignLatestAt").textContent = when(latest.created_at);
  }
  const systemsNeedAttention = Boolean(researchFailure || workflowFailed || staleDeployments.length);
  $("#systemDetailsStatus").textContent = data.lab_status?.state === "stopped" ? "Intervention required" : data.lab_status?.state === "paused" ? "Paused" : systemsNeedAttention ? "Needs attention" : "Everything looks normal";
  $("#systemDetailsStatus").className = systemsNeedAttention ? "bad" : "good";

  $("#machineGrid").innerHTML = data.machines.map((machine) => {
    const observation = machine.last_observation || {};
    const online = Boolean(machine.last_seen_at);
    const deployment = data.deployments.find((item) => item.machine_id === machine.id && item.status === "active");
    const synced = deployment?.config_snapshot_id === data.config.active.id;
    return `<article class="panel machine-card"><div class="machine-head"><div><p class="card-label">${escapeHTML(machine.role)}</p><h3>${escapeHTML(machine.config.display_name || machine.id)}</h3></div><span class="status-pill ${!synced ? "bad" : machine.maintenance_mode ? "warn" : online ? "good" : "neutral"}">${!synced ? "needs update" : machine.maintenance_mode ? "maintenance" : online ? "online" : "not seen"}</span></div><div class="machine-stats"><div><span>Host</span><strong>${escapeHTML(machine.hostname)}</strong></div><div><span>Software</span><strong>${synced ? "Up to date" : "Update needed"}</strong></div><div><span>Last seen</span><strong>${escapeHTML(when(machine.last_seen_at))}</strong></div></div></article>`;
  }).join("");
  $("#jobCount").textContent = `${data.jobs.length} recent tasks`;
  $("#jobTable").innerHTML = data.jobs.slice(0, 10).map((job) => `<div class="data-row"><strong>${escapeHTML(jobPresentation(job.job_type).title)}</strong><span>${escapeHTML(jobPresentation(job.job_type).category)}</span><span>${escapeHTML(when(job.updated_at))}</span><span class="status-pill ${statusClass(job.status)}">${escapeHTML(friendlyIdentifier(job.status))}</span></div>`).join("") || `<div class="data-row"><span>No tasks recorded.</span></div>`;
  $("#artifactList").innerHTML = data.artifacts.slice(0, 5).map((item) => `<div class="compact-item"><strong>${escapeHTML(friendlyIdentifier(item.kind))}</strong><span>${escapeHTML(friendlyIdentifier(item.lifecycle))} · ${escapeHTML(when(item.created_at))}</span></div>`).join("") || `<p class="muted">No saved results yet.</p>`;
}

function renderJobFeature(job, prefix, statusOverride = null) {
  const title = $(`#${prefix}JobTitle`), meta = $(`#${prefix}JobMeta`), status = $(`#${prefix}JobStatus`);
  if (!job) { title.textContent = prefix === "active" ? "No active task" : "Nothing has finished yet"; meta.textContent = prefix === "active" ? "Nothing is running." : "Completed work will appear here."; status.textContent = prefix === "active" ? "Idle" : "None"; status.className = "status-pill neutral"; return; }
  title.textContent = jobPresentation(job.job_type).title;
  const model = job.model_names?.[0] || "Built-in task";
  meta.textContent = `${model} · ${when(job.updated_at)}`;
  status.textContent = statusOverride || friendlyIdentifier(job.status); status.className = `status-pill ${statusClass(job.status)}`;
}

function updateTabUnread(count) {
  document.title = count ? `(${count}) ${BASE_TAB_TITLE}` : BASE_TAB_TITLE;
  let icon = $("#tabIcon");
  if (!icon) {
    icon = document.createElement("link");
    icon.id = "tabIcon";
    icon.rel = "icon";
    document.head.appendChild(icon);
  }
  icon.href = count ? "/favicon-unread.svg" : "/favicon.svg";
}

function updateUnread(value) {
  const count = Math.max(0, Number(value) || 0);
  const badge = $("#unreadBadge"); badge.textContent = String(count); badge.classList.toggle("hidden", !count);
  $("#inboxTitle").textContent = count ? `${count} message${count === 1 ? "" : "s"} waiting` : "Nothing waiting";
  $("#inboxDetail").textContent = count ? "Open and mark them read" : "Open messages";
  updateTabUnread(count);
}

async function loadThreads({ openCurrent = true } = {}) {
  const data = await api("/lab/api/threads");
  state.threads = data.items;
  updateUnread(data.unread_count);
  renderThreadList();
  const currentId = state.dashboard?.research_lab?.thread_id;
  if (openCurrent && currentId && state.threads.some((thread) => thread.id === currentId)) {
    await openThread(currentId, { refreshList: false });
  }
}

function renderThreadList() {
  const query = $("#threadSearch")?.value.trim().toLowerCase() || "";
  if (!state.threadSearchQuery) {
    $$('[data-thread-group]').forEach((group) => {
      state.threadGroupOpen[group.dataset.threadGroup] = group.open;
    });
  }
  state.threadSearchQuery = query;
  const filtered = state.threads.filter((thread) => !query || [thread.subject, thread.created_by, thread.state].some((value) => String(value || "").toLowerCase().includes(query)));
  $("#threadCount").textContent = query ? `${filtered.length} of ${state.threads.length}` : `${state.threads.length} total`;
  const currentId = state.dashboard?.research_lab?.thread_id;
  const isResearch = (thread) => /^Campaign\s+\d+/i.test(thread.subject || "") || String(thread.created_by || "").includes(":research");
  const isUnread = (thread) => Boolean(thread.unread_count);
  const isFollowUp = (thread) => Boolean(thread.on_call_next_check_at || ["pending", "queued", "running"].includes(thread.on_call_status));
  const groups = [
    { title: "Current campaign", items: filtered.filter((thread) => thread.id === currentId), open: true },
    { title: "Unread", items: filtered.filter((thread) => thread.id !== currentId && isUnread(thread)), open: true },
    { title: "Other conversations", items: filtered.filter((thread) => thread.id !== currentId && !isUnread(thread) && !isFollowUp(thread) && !isResearch(thread) && !String(thread.created_by || "").startsWith("mission-hub")), open: true },
    { title: "Assistant follow-ups", items: filtered.filter((thread) => thread.id !== currentId && !isUnread(thread) && isFollowUp(thread)), open: false },
    { title: "Previous campaigns", items: filtered.filter((thread) => thread.id !== currentId && !isUnread(thread) && !isFollowUp(thread) && isResearch(thread)), open: false },
    { title: "System notices", items: filtered.filter((thread) => thread.id !== currentId && !isUnread(thread) && !isFollowUp(thread) && !isResearch(thread) && String(thread.created_by || "").startsWith("mission-hub")), open: false },
  ].filter((group) => group.items.length);
  const threadHTML = (thread) => {
    const waiting = Boolean(thread.on_call_next_check_at);
    const invoked = ["pending", "queued", "running"].includes(thread.on_call_status);
    const badge = waiting
      ? '<span class="status-pill warn">Waiting</span>'
      : invoked ? '<span class="status-pill good">Replying</span>' : "";
    const waitDetail = waiting
      ? `<p>The on-call assistant will reply after the current task. Next check: ${escapeHTML(when(thread.on_call_next_check_at))}</p>`
      : "";
    return `<button class="thread-item ${state.activeThread?.thread.id === thread.id ? "active" : ""}" data-thread-id="${escapeHTML(thread.id)}"><div class="thread-item-head"><strong>${escapeHTML(cleanThreadSubject(thread.subject))}</strong><span class="thread-item-signals">${badge}${thread.unread_count ? '<span class="unread-dot" aria-label="Unread"></span>' : ""}</span></div><p>${escapeHTML(when(thread.last_message_at || thread.created_at))} · ${thread.message_count} message${thread.message_count === 1 ? "" : "s"}</p>${waitDetail}</button>`;
  };
  $("#threadList").innerHTML = groups.map((group) => {
    const remembered = Object.prototype.hasOwnProperty.call(state.threadGroupOpen, group.title);
    const open = Boolean(query) || (remembered ? state.threadGroupOpen[group.title] : group.open);
    return `<details class="thread-group" data-thread-group="${escapeHTML(group.title)}" ${open ? "open" : ""}><summary><span>${escapeHTML(group.title)}</span><em>${group.items.length}</em></summary><div>${group.items.map(threadHTML).join("")}</div></details>`;
  }).join("") || `<div class="thread-list-empty"><strong>${query ? "No matches" : "No threads yet"}</strong><p>${query ? "Try a different campaign number or title." : "Start the first conversation with the on-call assistant."}</p></div>`;
  $$('[data-thread-group]').forEach((group) => group.addEventListener("toggle", () => {
    if (!state.threadSearchQuery) state.threadGroupOpen[group.dataset.threadGroup] = group.open;
  }));
  $$('[data-thread-id]').forEach((button) => button.addEventListener("click", () => openThread(button.dataset.threadId)));
}

async function openThread(id, { refreshList = true } = {}) {
  state.activeThread = await api(`/lab/api/threads/${id}`);
  renderThread();
  if (refreshList) await loadThreads({ openCurrent: false });
  else renderThreadList();
  $("#threads").classList.add("thread-open");
}

function renderThread() {
  const { thread, messages } = state.activeThread;
  $("#threadEmpty").classList.add("hidden"); $("#threadConversation").classList.remove("hidden");
  $("#threadSubject").textContent = cleanThreadSubject(thread.subject); $("#threadTimestamp").textContent = `Opened ${when(thread.created_at)}`;
  const research = state.activeThread.reply_recipient === "sol";
  const closed = state.activeThread.reply_recipient === "closed";
  $("#replyForm button[type=submit]").disabled = closed;
  $("#replyBody").disabled = closed;
  $("#replyBody").placeholder = closed ? "This campaign has ended. Reply in the current campaign thread." : research ? "Reply to Sol about this research…" : "Message the on-call assistant…";
  $("#replyForm button[type=submit]").textContent = research ? "Reply to Sol" : "Send to on-call";
  $("#replyOnCallLabel").hidden = !research;
  $("#replyOnCall").checked = false;
  $("#threadTimestamp").textContent += state.activeThread.operator_request ? " · Waiting for your reply" : "";
  $("#threadMessages").innerHTML = messages.map(messageHTML).join("");
  $("#threadMessages").scrollTop = $("#threadMessages").scrollHeight;
}

function messageHTML(message) {
  const label = message.display_sender || { operator: "You", mission_hub: "Mission Hub", sol: "Lab assistant", codex: "Codex", mycelium: "Mycelium", system: "System" }[message.sender || message.role] || message.sender || message.role;
  const kind = message.sender || message.role;
  const tone = ["warning", "good", "danger"].includes(message.presentation_tone) ? ` tone-${message.presentation_tone}` : "";
  const marker = "Technical details:";
  const markerAt = String(message.body || "").indexOf(marker);
  const summary = markerAt >= 0 ? message.body.slice(0, markerAt).trim() : message.body;
  const technical = markerAt >= 0 ? message.body.slice(markerAt + marker.length).trim() : "";
  const details = technical
    ? `<details class="message-technical"><summary>Technical details</summary><div>${escapeHTML(technical)}</div></details>`
    : "";
  const delivery = message.research_delivery === "pending" ? " · Queued for Sol" : message.research_delivery === "delivered" ? " · Delivered to Sol" : "";
  return `<article class="message ${escapeHTML(kind)}${tone}"><div class="message-meta"><strong>${escapeHTML(label)}</strong><span>${escapeHTML(when(message.created_at))}${delivery}</span></div><div class="message-body"><div>${escapeHTML(summary)}</div>${details}</div></article>`;
}

async function loadChats() {
  const [chats, checkpoints] = await Promise.all([api("/lab/api/chats"), api("/lab/api/checkpoints")]);
  state.chats = chats.items; state.checkpoints = checkpoints.items; renderChatList(); renderCheckpointOptions();
}

function renderChatList() {
  $("#chatList").innerHTML = state.chats.map((chat) => `<button class="thread-item ${state.activeChat?.thread.id === chat.id ? "active" : ""}" data-chat-id="${escapeHTML(chat.id)}"><div class="thread-item-head"><strong>${escapeHTML(chat.title)}</strong></div><p>${escapeHTML(shortHash(chat.checkpoint_sha256))} · ${chat.message_count || 0} turns</p></button>`).join("") || `<div class="empty-state"><h2>No chats yet</h2><p>Saved checkpoints will be listed here.</p></div>`;
  $$('[data-chat-id]').forEach((button) => button.addEventListener("click", () => openChat(button.dataset.chatId)));
}

function renderCheckpointOptions() {
  const eligible = state.checkpoints;
  $("#checkpointSelect").innerHTML = eligible.map((item) => `<option value="${escapeHTML(item.id)}">${escapeHTML(item.manifest.lineage_label || item.id)} · ${escapeHTML(shortHash(item.sha256))}</option>`).join("");
  $("#checkpointHelp").textContent = eligible.length ? `${eligible.length} exact checkpoint artifact${eligible.length === 1 ? "" : "s"}. Byte certification and compatibility status remain visible evidence, not a listing filter.` : "No checkpoint artifacts are registered yet.";
  $("#chatCreateForm button[type=submit]").disabled = !eligible.length;
}

async function openChat(id) { state.activeChat = await api(`/lab/api/chats/${id}`); renderChat(); renderChatList(); }
function renderChat() {
  const { thread, messages, invocations } = state.activeChat; $("#chatEmpty").classList.add("hidden"); $("#chatConversation").classList.remove("hidden");
  $("#chatTitle").textContent = thread.title; $("#chatCheckpoint").textContent = `${thread.checkpoint_artifact_id} · sha256 ${thread.checkpoint_sha256}`;
  $("#chatMessages").innerHTML = messages.map(messageHTML).join("") || `<div class="empty-state"><p>No turns recorded yet.</p></div>`;
  const pending = invocations.some((item) => ["queued", "running"].includes(item.status));
  $("#chatForm button[type=submit]").textContent = pending ? "Generating…" : "Send";
  $("#chatForm button[type=submit]").disabled = pending;
  if (pending) setTimeout(async () => {
    if (state.activeChat?.thread.id !== thread.id) return;
    await openChat(thread.id);
  }, 5000);
}

async function loadSettings() {
  if (!state.settings) { state.settings = await api("/lab/api/settings"); state.settingsWorking = structuredClone(state.settings.pending || state.settings.active); }
  await refreshModelCatalog();
}

async function refreshModelCatalog() {
  if (state.catalogLoading) return;
  state.catalogLoading = true;
  state.catalogError = "";
  renderSettings();
  try {
    const catalog = await api("/lab/api/providers/models");
    state.providerCatalogs = catalog.providers || [];
    const failedProviders = new Set(state.providerCatalogs.filter((provider) => !provider.available).map((provider) => provider.provider_id));
    state.catalogModels = [...(catalog.items || []), ...state.catalogModels.filter((model) => failedProviders.has(model.provider))];
    const unavailable = state.providerCatalogs.filter((provider) => !provider.available && state.settingsWorking.providers.some((item) => item.id === provider.provider_id && item.enabled && item.kind !== "local_subprocess"));
    if (unavailable.length) state.catalogError = `Some model catalogs could not be refreshed: ${unavailable.map((provider) => PROVIDER_NAMES[provider.provider_id] || friendlyIdentifier(provider.provider_id)).join(", ")}. Configured and previously loaded models remain selectable.`;
  } catch (cause) {
    state.catalogError = "Model discovery failed. New models may be missing; configured and previously loaded models remain selectable. Retry to refresh the list.";
  }
  state.catalogLoading = false;
  renderSettings();
}

function ensureCatalogModel(modelId) {
  const existing = state.settingsWorking.models.find((item) => item.id === modelId);
  if (existing) { existing.enabled = true; return; }
  const catalog = state.catalogModels.find((item) => item.id === modelId);
  if (!catalog) return;
  const fields = ["id", "provider", "exact_name", "enabled", "local", "context_tokens", "output_tokens", "structured_output", "runtime", "weights", "device", "modality", "revision"];
  const model = Object.fromEntries(fields.map((field) => [field, structuredClone(catalog[field])]));
  const defaults = state.settingsWorking.model_defaults;
  model.context_tokens = catalog.provider_context_tokens || defaults.unlisted_context_tokens;
  model.output_tokens = catalog.provider_output_tokens || defaults.unlisted_output_tokens;
  model.enabled = true;
  state.settingsWorking.models.push(model);
}

function modelSupportsRoute(model, route) {
  if (!route?.model_modalities?.length) return true;
  const compatible = { text: ["text", "vision_language"], vision_language: ["text", "vision_language"], image_generation: ["image_generation"], vision_encoder: ["vision_encoder"] };
  return route.model_modalities.some((required) => (compatible[required] || [required]).includes(model.modality || "text"));
}

function modelSupportsJob(model, route, job) {
  if (!modelSupportsRoute(model, route)) return false;
  if (!String(job?.handler || "").startsWith("mission_hub.handlers.visual:")) return true;
  const provider = state.settingsWorking.providers.find((item) => item.id === model.provider);
  if (["visual.generate", "visual.encode"].includes(job.id)) return provider?.kind === "local_subprocess";
  if (["visual.inspect", "visual.caption", "visual.review"].includes(job.id)) {
    return job.executor_role === "mission_hub"
      ? ["codex_cli", "openai_compatible", "local_openai_compatible"].includes(provider?.kind)
      : ["local_subprocess", "codex_cli"].includes(provider?.kind);
  }
  return provider?.kind === "local_subprocess";
}

function allSelectableModels() {
  const result = [...state.settingsWorking.models];
  state.catalogModels.forEach((catalog) => { if (!result.some((model) => model.id === catalog.id || (model.provider === catalog.provider && model.exact_name === catalog.exact_name))) result.push(catalog); });
  return result.sort(compareModels);
}

function providerLabel(id) { return PROVIDER_NAMES[id] || friendlyIdentifier(id); }
function compareProviders(a, b) {
  return providerLabel(a).localeCompare(providerLabel(b), undefined, { numeric: true, sensitivity: "base" }) || a.localeCompare(b);
}
function compareModels(a, b) {
  return compareProviders(a.provider, b.provider)
    || (a.exact_name || a.id).localeCompare(b.exact_name || b.id, undefined, { numeric: true, sensitivity: "base" })
    || a.id.localeCompare(b.id);
}
function modelOptions(selected, route, job) {
  const groups = new Map();
  allSelectableModels().filter((model) => modelSupportsJob(model, route, job)).forEach((model) => {
    if (!groups.has(model.provider)) groups.set(model.provider, []);
    groups.get(model.provider).push(model);
  });
  return `<option value="">No model</option>${[...groups].map(([provider, models]) =>
    `<optgroup label="${escapeHTML(providerLabel(provider))}">${models.map((model) =>
      `<option value="${escapeHTML(model.id)}" ${model.id === selected ? "selected" : ""}>${escapeHTML(model.exact_name || model.name || model.id)} · ${escapeHTML(providerLabel(provider))}</option>`
    ).join("")}</optgroup>`
  ).join("")}`;
}

function isCommissionedModelJob(job, routes = state.settingsWorking.routes) {
  if (!job) return false;
  const route = routes.find((item) => item.id === job.provider_route);
  return route?.id !== "deterministic" && job.handler !== "mission_hub.handlers.disabled:DisabledHandler";
}

function prepareModelRoutingForSave() {
  const routes = new Map(state.settingsWorking.routes.map((route) => [route.id, route]));
  const models = new Map(state.settingsWorking.models.map((model) => [model.id, model]));
  const providers = new Map(state.settingsWorking.providers.map((provider) => [provider.id, provider]));
  const prompts = new Map(state.settingsWorking.prompts.map((prompt) => [prompt.id, prompt]));
  state.settingsWorking.jobs.filter((job) => isCommissionedModelJob(job, state.settingsWorking.routes)).forEach((job) => {
    const route = routes.get(job.provider_route);
    const available = Boolean(route?.ordered_model_ids?.length);
    job.enabled = available;
    route.enabled = available;
    if (available && job.prompt_id) {
      const prompt = prompts.get(job.prompt_id);
      if (prompt) prompt.enabled = true;
    }
    route?.ordered_model_ids?.forEach((modelId) => {
      const model = models.get(modelId);
      if (!model) return;
      model.enabled = true;
      const provider = providers.get(model.provider);
      if (provider) provider.enabled = true;
    });
  });
}

function resolveMaximumModelLimits() {
  const defaultFields = {
    unlisted_context_tokens: "context_tokens",
    unlisted_output_tokens: "output_tokens",
  };
  Object.entries(defaultFields).forEach(([defaultField]) => {
    if (state.settingsWorking.model_defaults[defaultField] !== 0) return;
    const input = $(`[data-model-default-field="${defaultField}"]`);
    state.settingsWorking.model_defaults[defaultField] = Number(input?.dataset.maxValue) || 1;
  });
  state.settingsWorking.models.forEach((model) => {
    const card = $(`[data-model-card="${CSS.escape(model.id)}"]`);
    const catalog = state.catalogModels.find((item) => item.provider === model.provider && item.exact_name === model.exact_name);
    for (const field of ["context_tokens", "output_tokens"]) {
      if (model[field] !== 0) continue;
      const providerField = field === "context_tokens" ? "provider_context_tokens" : "provider_output_tokens";
      const input = card?.querySelector(`[data-model-field="${field}"]`);
      const defaultField = field === "context_tokens" ? "unlisted_context_tokens" : "unlisted_output_tokens";
      const saved = state.settings?.models?.find((item) => item.id === model.id)?.[field];
      model[field] = Number(catalog?.[providerField]) || Number(saved) || state.settingsWorking.model_defaults[defaultField];
    }
  });
}

function renderSettings() {
  const data = state.settingsWorking;
  const pending = Boolean(state.settings.activity?.pending_settings_id);
  $("#draftState").textContent = pending ? "Saved · applies after step" : "Saved · active";
  $("#draftState").className = `status-pill ${pending ? "warn" : "good"}`;
  const models = data.models;
  const options = modelOptions;
  const jobCards = data.jobs.filter((job) => isCommissionedModelJob(job, data.routes)).map((job) => {
    const route = data.routes.find((item) => item.id === job.provider_route);
    const primary = route?.ordered_model_ids?.[0] || "", fallback = route?.ordered_model_ids?.[1] || "";
    const presentation = JOB_PRESENTATION[job.id] || { category: "Other", title: friendlyIdentifier(job.id), summary: job.description, help: job.description };
    const modelControls = `<div class="setting-grid"><label>Try this model first ${helpTip("The first compatible model Mission Hub will ask for this job.")}<select data-field="primary_model">${options(primary, route, job)}</select></label><label>If that model fails ${helpTip("Mission Hub may try this second compatible model only for allowed failure types.")}<select data-field="fallback_model">${options(fallback, route, job)}</select></label><label>Execution path ${helpTip("The internal safety route that controls fallback and resource limits. It is shown for traceability and edited elsewhere.")}<input value="${escapeHTML(job.provider_route)}" disabled></label></div>`;
    return { category: presentation.category, html: `<article class="setting-card" data-job-card="${escapeHTML(job.id)}"><div class="setting-head"><div><p class="technical-id">${escapeHTML(job.id)} · runs on ${escapeHTML(job.executor_role === "trainbox" ? "trainingbox" : "this computer")}</p><h2>${escapeHTML(presentation.title)} ${helpTip(presentation.help)}</h2><p class="muted">${escapeHTML(presentation.summary)}</p></div><span class="status-pill good">Configured</span></div>${modelControls}</article>` };
  });
  $("#settingsJobs").innerHTML = `<div class="settings-notice" role="status">${escapeHTML(state.catalogError || (state.catalogLoading ? "Refreshing model catalogs… Configured models are ready to select." : "Model choices include configured models and the latest available provider catalogs."))} <button type="button" id="refreshModelCatalogButton" class="quiet-button" ${state.catalogLoading ? "disabled" : ""}>Refresh models</button></div><div class="settings-notice"><strong>Models are grouped by connection.</strong> OpenAI / Codex uses your ChatGPT login; OpenRouter is a separate API service, even when a model has the same name. Main, Advisor and Librarian are Lab connections with separate concurrency limits, not different model families. Choices are sorted by connection and exact model name.</div><div class="settings-notice"><strong>Built-in stages are automatic.</strong> Scripted pipeline steps, safety checks, and commissioning utilities are managed by Mission Hub and are not user settings. Choosing models here makes the corresponding commissioned capability available.</div>${[...JOB_CATEGORY_ORDER, "Other"].map((category) => {
    const cards = jobCards.filter((item) => item.category === category);
    return cards.length ? `<details class="settings-group"><summary><span>${escapeHTML(category)}</span><em>${cards.length} job${cards.length === 1 ? "" : "s"}</em></summary><div class="settings-group-body">${cards.map((item) => item.html).join("")}</div></details>` : "";
  }).join("")}`;
  const budgetCard = `<div class="settings-actionbar sub"><div><h2>External-model budget</h2><p>External calls remain locked until this switch is commissioned. A zero money value means no limit is set.</p></div></div><article class="setting-card" data-budget-card><div class="setting-grid"><label>Allow external calls<select data-budget-field="external_calls_enabled"><option value="false" ${!data.budget.external_calls_enabled ? "selected" : ""}>No</option><option value="true" ${data.budget.external_calls_enabled ? "selected" : ""}>Yes</option></select></label><label>Monthly ceiling (USD) ${helpTip("Zero means no monthly limit.")}<input type="number" min="0" step="0.01" data-budget-field="monthly_limit" value="${data.budget.monthly_limit}"></label><label>Weekly ceiling (USD) ${helpTip("Zero means no weekly limit.")}<input type="number" min="0" step="0.01" data-budget-field="weekly_limit" value="${data.budget.weekly_limit}"></label><label>Require per-run approval above (USD) ${helpTip("Zero means no automatic cost-threshold approval gate.")}<input type="number" min="0" step="0.01" data-budget-field="per_run_approval_above" value="${data.budget.per_run_approval_above}"></label><label>Emergency reserve (USD)<input type="number" min="0" step="0.01" data-budget-field="emergency_reserve" value="${data.budget.emergency_reserve}"></label><label>Warning fraction<input type="number" min="0" max="1" step="0.01" data-budget-field="warning_fraction" value="${data.budget.warning_fraction}"></label><label>Restriction fraction<input type="number" min="0" max="1" step="0.01" data-budget-field="restriction_fraction" value="${data.budget.restriction_fraction}"></label><label>Hard-stop fraction<input type="number" min="0" max="1" step="0.01" data-budget-field="hard_stop_fraction" value="${data.budget.hard_stop_fraction}"></label></div></article>`;
  $("#settingsRoutes").innerHTML = `<div class="settings-actionbar"><div><h2>Campaign pacing</h2><p>This quiet period starts after a complete research run, including all follow-up work.</p></div></div><article class="setting-card" data-orchestration-card><div class="setting-grid two"><label>Cooldown between complete research runs (minutes) ${helpTip("Starts after the final follow-up finishes. Pending experiments and filing keep the current run open. Changes recalculate the cooldown from the final completion time.")}<input type="number" min="0" max="1440" step="1" data-orchestration-field="strategic_boundary_cooldown_seconds" value="${data.orchestration.strategic_boundary_cooldown_seconds / 60}"></label><div class="deterministic-note"><strong>Current contract</strong><span>One run includes its experiments, reviews and filing. A new run waits until all follow-ups finish and the selected cooldown expires.</span></div></div></article><div class="settings-actionbar sub"><div><h2>Visual pipeline limits</h2><p>Hard ceilings for one visual pack. Independent pixel review cannot be disabled here.</p></div></div><article class="setting-card" data-visual-card><div class="setting-grid"><label>Shadow mode ${helpTip("Runs may produce evidence but cannot admit assets for training while shadow mode is on.")}<select data-visual-field="shadow_mode"><option value="true" ${data.visual.shadow_mode ? "selected" : ""}>On</option><option value="false" ${!data.visual.shadow_mode ? "selected" : ""}>Off</option></select></label><label>Maximum pack items<input type="number" min="1" data-visual-field="max_pack_items" value="${data.visual.max_pack_items}"></label><label>Candidates per item<input type="number" min="1" data-visual-field="max_candidates_per_item" value="${data.visual.max_candidates_per_item}"></label><label>Maximum width<input type="number" min="1" data-visual-field="max_width" value="${data.visual.max_width}"></label><label>Maximum height<input type="number" min="1" data-visual-field="max_height" value="${data.visual.max_height}"></label><label>Generation steps<input type="number" min="1" data-visual-field="max_generation_steps" value="${data.visual.max_generation_steps}"></label><label>Stage timeout (seconds)<input type="number" min="1" data-visual-field="max_stage_seconds" value="${data.visual.max_stage_seconds}"></label><label>Pack byte ceiling<input type="number" min="1" data-visual-field="max_pack_bytes" value="${data.visual.max_pack_bytes}"></label><label>Required free disk bytes<input type="number" min="1" data-visual-field="minimum_free_bytes" value="${data.visual.minimum_free_bytes}"></label></div></article>${budgetCard}<div class="settings-actionbar sub"><div><h2>Execution paths</h2><p>These paths govern fallback, token ceilings, and spending. Their availability follows the model choices above.</p></div></div><div class="settings-card-stack">${data.routes.filter((route) => route.id !== "deterministic").map((route) => {
    const presentation = ROUTE_PRESENTATION[route.id] || { title: friendlyIdentifier(route.id), summary: "A bounded Mission Hub execution path." };
    const selected = route.ordered_model_ids.map((id) => models.find((model) => model.id === id)?.exact_name || id).join(" → ") || "No language model";
    const fallback = route.id === "deterministic" ? "" : `<div class="fallback-grid"><p>Try the fallback model only after:</p>${Object.entries(FALLBACK_CLASSES).map(([value, label]) => `<label class="toggle"><input type="checkbox" data-route-fallback="${escapeHTML(value)}" ${route.fallback_failure_classes.includes(value) ? "checked" : ""}> ${escapeHTML(label)}</label>`).join("")}</div>`;
    return `<article class="setting-card" data-route-card="${escapeHTML(route.id)}"><div class="setting-head"><div><p class="technical-id">${escapeHTML(route.id)}</p><h2>${escapeHTML(presentation.title)} ${helpTip(presentation.summary)}</h2><p class="muted">Current order: ${escapeHTML(selected)}. Choose primary and fallback models on the relevant model-routing card.</p></div></div><div class="setting-grid two"><label>Maximum answer tokens ${helpTip("Caps one response. Enter 0 to use each model's largest provider-reported or declared output allowance. Prompt capacity is calculated separately from the context window.")}<input type="number" min="0" data-route-field="max_total_tokens" value="${route.max_total_tokens}"></label><label>Maximum cost in USD ${helpTip("The spending reservation for one request. Zero means no per-request cost limit is set.")}<input type="number" min="0" step="0.01" data-route-field="max_cost_usd" value="${route.max_cost_usd}"></label></div>${fallback}</article>`;
  }).join("")}</div>`;
  const visualGrid = $("[data-visual-card] .setting-grid");
  visualGrid?.querySelector("label:nth-child(2)")?.insertAdjacentHTML("beforebegin", `<label>Wait between stages (minutes) ${helpTip("Starts when a visual stage finishes. This is the configurable budget and pacing buffer before the machinery may create the next stage.")}<input type="number" min="0" max="1440" step="1" data-visual-field="stage_cooldown_seconds" data-unit="minutes" value="${data.visual.stage_cooldown_seconds / 60}"></label>`);
  const providerCards = [...data.providers].sort((a, b) => compareProviders(a.id, b.id)).map((provider) => {
    const local = ["local_openai_compatible", "local_subprocess"].includes(provider.kind);
    const codex = provider.kind === "codex_cli";
    const auth = codex ? "Existing ChatGPT login used by Codex CLI" : provider.credential_env ? `API key read from ${provider.credential_env}` : "No credential configured";
    const location = codex ? "A non-interactive Codex process on this computer." : local ? "A model server running inside the private machine boundary." : auth;
    const endpointLabel = codex ? "Codex program" : provider.kind === "local_subprocess" ? "Runtime program" : "API address";
    const endpointHelp = codex ? "The exact executable Mission Hub starts in non-interactive mode after settings are saved." : "The exact network endpoint Mission Hub contacts after settings are saved.";
    const providerCatalog = state.providerCatalogs.find((item) => item.provider_id === provider.id);
    const providerCatalogNote = providerCatalog ? `<p class="provider-note">Live catalog: ${escapeHTML(providerCatalog.message)}</p>` : '<p class="provider-note">Live catalog has not been loaded.</p>';
    const codexCatalog = codex ? `<details class="codex-catalog"><summary class="catalog-heading"><strong>Models available to this Codex login</strong><span>${escapeHTML(providerCatalog?.message || "Catalog unavailable")} Open to browse the complete catalog.</span></summary>${state.catalogModels.filter((model) => model.provider === provider.id).sort(compareModels).map((model) => `<div class="catalog-model"><div><strong>${escapeHTML(model.name)}</strong><span>${escapeHTML(model.description)}</span><em>${escapeHTML(model.reasoning_levels?.length ? `Reasoning: ${model.reasoning_levels.join(", ")}` : "Available in Model routing")}</em></div></div>`).join("") || '<p class="muted">No selectable models were returned.</p>'}</details>` : "";
    return `<article class="setting-card" data-provider-card="${escapeHTML(provider.id)}"><div class="setting-head"><div><p class="technical-id">${escapeHTML(provider.id)}</p><h2>${escapeHTML(PROVIDER_NAMES[provider.id] || friendlyIdentifier(provider.id))}</h2><p class="muted">${escapeHTML(location)}</p></div><label class="toggle"><input type="checkbox" data-provider-field="enabled" ${provider.enabled ? "checked" : ""}> Available for use</label></div><div class="setting-grid two"><label>${endpointLabel} ${helpTip(endpointHelp)}<input data-provider-field="endpoint" value="${escapeHTML(provider.endpoint)}"></label><label>Authentication ${helpTip(codex ? "Codex keeps and refreshes the ChatGPT account credential outside the Lab. The Lab never displays or copies it." : "Secrets are supplied to the service as environment variables and are never shown or saved in the Lab.")}<input value="${escapeHTML(auth)}" disabled></label></div>${codex ? '<p class="provider-note">Runs with <code>codex exec</code>, without an interactive terminal. Each job still supplies its own bounded prompt, output contract, timeout, sandbox, and model.</p>' : ""}${providerCatalogNote}${codexCatalog}</article>`;
  }).join("");
  const modelCards = [...data.models].sort(compareModels).map((model) => { const textModel = (model.modality || "text") === "text" || model.modality === "vision_language"; const catalog = state.catalogModels.find((item) => item.provider === model.provider && item.exact_name === model.exact_name); const contextMax = catalog?.provider_context_tokens || model.context_tokens; const outputMax = catalog?.provider_output_tokens || model.output_tokens; const limits = textModel ? `<label>Maximum context ${helpTip("The largest combined prompt and conversation the model can accept. Enter 0 to use the largest provider-reported or currently declared value.")}<input type="number" min="0" data-model-field="context_tokens" data-max-value="${contextMax}" value="${model.context_tokens}"></label><label>Maximum answer ${helpTip("The most tokens Mission Hub may allow in one response. Enter 0 to use the largest provider-reported or currently declared value.")}<input type="number" min="0" data-model-field="output_tokens" data-max-value="${outputMax}" value="${model.output_tokens}"></label>` : `<label>Immutable revision<input data-model-field="revision" value="${escapeHTML(model.revision)}"></label><label>Model role<input value="${escapeHTML(friendlyIdentifier(model.modality))}" disabled></label>`; return `<article class="setting-card" data-model-card="${escapeHTML(model.id)}"><div class="setting-head"><div><p class="technical-id">${escapeHTML(model.id)} · ${escapeHTML(PROVIDER_NAMES[model.provider] || friendlyIdentifier(model.provider))}</p><h2>${escapeHTML(model.exact_name || model.id)}</h2><p class="muted">${escapeHTML(friendlyIdentifier(model.modality || "text"))} model${model.revision ? ` · pinned ${model.revision.slice(0, 12)}…` : ""}</p></div><label class="toggle"><input type="checkbox" data-model-field="enabled" ${model.enabled ? "checked" : ""}> Available for use</label></div><div class="setting-grid"><label>Provider's exact model name ${helpTip("Copy this identifier exactly from the provider. Similar-looking names may refer to different models.")}<input data-model-field="exact_name" value="${escapeHTML(model.exact_name)}"></label>${limits}</div></article>`; }).join("");
  $("#settingsProviders").innerHTML = `<div class="settings-actionbar"><div><h2>Model services</h2><p>Connections tell Mission Hub where models live. Secrets stay outside the Lab.</p></div><button id="addProviderButton" class="quiet-button">Add a service</button></div><div class="settings-card-stack">${providerCards}</div><div class="settings-actionbar sub"><div><h2>Models not listed</h2><p>These limits are used only when a service does not report its own maximum. Enter 0 to keep the current declared maximum.</p></div></div><article class="setting-card" data-model-defaults-card><div class="setting-grid two"><label>Context tokens ${helpTip("Used for manually named models when the provider reports no context maximum. Enter 0 to keep the current declared value.")}<input type="number" min="0" data-model-default-field="unlisted_context_tokens" data-max-value="${data.model_defaults.unlisted_context_tokens}" value="${data.model_defaults.unlisted_context_tokens}"></label><label>Output tokens ${helpTip("Used for manually named models when the provider reports no output maximum. Enter 0 to keep the current declared value.")}<input type="number" min="0" data-model-default-field="unlisted_output_tokens" data-max-value="${data.model_defaults.unlisted_output_tokens}" value="${data.model_defaults.unlisted_output_tokens}"></label></div></article><div class="settings-actionbar sub"><div><h2>Configured models</h2><p>Catalog models do not need to be added; choosing one in Model routing configures it automatically.</p></div><button id="addModelButton" class="quiet-button">Add a model not listed</button></div><div class="settings-card-stack">${modelCards || '<p class="muted">No models configured.</p>'}</div>`;
  $("#settingsPrompts").innerHTML = data.prompts.filter((prompt) => prompt.id !== "none" && isCommissionedModelJob(data.jobs.find((job) => job.id === prompt.job_type), data.routes)).map((prompt) => { const presentation = JOB_PRESENTATION[prompt.job_type]; return `<article class="setting-card" data-prompt-card="${escapeHTML(prompt.id)}"><div class="setting-head"><div><p class="technical-id">${escapeHTML(prompt.id)} · version ${prompt.version}</p><h2>${escapeHTML(presentation?.title || friendlyIdentifier(prompt.job_type))}</h2><p class="muted">These are the instructions sent when this job asks a language model for help.</p></div></div><div class="prompt-fields"><label>Role and rules ${helpTip("Stable instructions that define the task's role, boundaries, and required behavior.")}<textarea data-prompt-field="system">${escapeHTML(prompt.system)}</textarea></label><label>Task template ${helpTip("The job-specific request. Placeholders are filled from the approved job input when it runs.")}<textarea data-prompt-field="template">${escapeHTML(prompt.template)}</textarea></label></div></article>`; }).join("");
  bindSettingsInputs();
  applySettingsSearch();
}

function applySettingsSearch() {
  const query = $("#settingsSearch")?.value.trim().toLowerCase() || "";
  const active = $(".settings-section.active");
  if (!active) return;
  active.querySelectorAll(".setting-card").forEach((card) => {
    card.classList.toggle("filter-hidden", Boolean(query) && !card.textContent.toLowerCase().includes(query));
  });
  active.querySelectorAll(".settings-group").forEach((group) => {
    const matches = Array.from(group.querySelectorAll(".setting-card")).some((card) => !card.classList.contains("filter-hidden"));
    group.classList.toggle("filter-hidden", Boolean(query) && !matches);
    if (query && matches) group.open = true;
  });
}

function reviewValue(value) {
  if (value === null || value === undefined || value === "") return "none";
  if (typeof value === "boolean") return value ? "on" : "off";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function reviewSettingRecord(pointer) {
  const section = state.settingsWorking?.[pointer.section];
  return Array.isArray(section) ? section.find((item) => item.id === pointer.id) : section;
}

function reviewModelOptions(selected, route) {
  return `<option value="">No model</option>${allSelectableModels().filter((model) => modelSupportsRoute(model, route)).map((model) => `<option value="${escapeHTML(model.id)}" ${model.id === selected ? "selected" : ""}>${escapeHTML(model.name || model.exact_name || friendlyIdentifier(model.id))} · ${escapeHTML(PROVIDER_NAMES[model.provider] || friendlyIdentifier(model.provider))}</option>`).join("")}`;
}

function reviewSettingHTML(item) {
  const pointer = item.setting;
  if (!pointer) return `<div class="review-managed-note">This is an operational safety state. It cannot be changed by a configuration draft.</div>`;
  const record = reviewSettingRecord(pointer);
  if (!record) return `<div class="review-managed-note">The referenced setting is no longer present in this draft.</div>`;
  const path = `${pointer.section}/${pointer.id}.${pointer.field}`;
  const common = `data-review-section="${escapeHTML(pointer.section)}" data-review-id="${escapeHTML(pointer.id)}" data-review-field="${escapeHTML(pointer.field)}"`;
  let control;
  if (pointer.field === "ordered_model_ids") {
    control = `<div class="review-model-pair"><label>Try first<select ${common} data-review-model-position="0">${reviewModelOptions(record.ordered_model_ids[0] || "", record)}</select></label><label>Fallback<select ${common} data-review-model-position="1">${reviewModelOptions(record.ordered_model_ids[1] || "", record)}</select></label></div>`;
  } else if (typeof record[pointer.field] === "boolean") {
    control = `<label class="toggle review-toggle"><input type="checkbox" ${common} ${record[pointer.field] ? "checked" : ""}> ${escapeHTML(pointer.label)}</label>`;
  } else if (typeof record[pointer.field] === "number") {
    control = `<label>${escapeHTML(pointer.label)}<input type="number" min="0" ${common} value="${record[pointer.field]}"></label>`;
  } else {
    control = `<label>${escapeHTML(pointer.label)}<input ${common} value="${escapeHTML(record[pointer.field])}"></label>`;
  }
  const explanation = item.code === "job_handler_uncommissioned"
    ? "Keep this on to preserve the job as commissioning work, or turn it off to remove it from this draft. A switch cannot create the missing executor."
    : "Changing this control saves the draft and recalculates the review immediately.";
  return `<div class="review-inline-setting"><div><code>${escapeHTML(path)}</code><span>${escapeHTML(explanation)}</span></div>${control}</div>`;
}

async function saveReviewSetting(input) {
  const pointer = { section: input.dataset.reviewSection, id: input.dataset.reviewId, field: input.dataset.reviewField };
  const record = reviewSettingRecord(pointer);
  if (!record) return;
  const previous = structuredClone(record[pointer.field]);
  if (pointer.field === "ordered_model_ids") {
    const controls = Array.from(document.querySelectorAll(`[data-review-section="${CSS.escape(pointer.section)}"][data-review-id="${CSS.escape(pointer.id)}"][data-review-field="ordered_model_ids"]`));
    record.ordered_model_ids = controls.sort((a, b) => Number(a.dataset.reviewModelPosition) - Number(b.dataset.reviewModelPosition)).map((control) => control.value).filter((value, index, values) => value && values.indexOf(value) === index);
    record.ordered_model_ids.forEach(ensureCatalogModel);
  } else if (input.type === "checkbox") record[pointer.field] = input.checked;
  else if (input.type === "number") record[pointer.field] = Number(input.value);
  else record[pointer.field] = input.value;
  $$('[data-review-field]').forEach((control) => { control.disabled = true; });
  try {
    const result = await api("/lab/api/settings/draft", { method: "POST", body: JSON.stringify(state.settingsWorking) });
    state.settings.draft = result.draft;
    state.settingsWorking = structuredClone(result.draft.payload);
    state.settingsReview = await api("/lab/api/settings/review");
    renderSettings();
    renderSettingsReview();
    toast(result.rebased ? "Draft updated to the current configuration and saved; your choices were preserved." : "Draft saved; commissioning review recalculated.");
  } catch (cause) {
    record[pointer.field] = previous;
    renderSettingsReview();
    toast(cause.message, true);
  }
}

function renderSettingsReview() {
  const review = state.settingsReview;
  $("#reviewSummary").innerHTML = `<div><span>Draft</span><strong>${escapeHTML(review.draft.id.replace("draft-", ""))}</strong></div><div><span>Changed values</span><strong>${review.change_count}</strong></div><div><span>Activation readiness</span><strong>${review.ready_for_activation ? "Ready for release work" : `${review.blockers.length} blocker${review.blockers.length === 1 ? "" : "s"}`}</strong></div>`;
  const issues = (items, empty) => items.map((item) => `<div class="review-item"><strong>${escapeHTML(REVIEW_ISSUE_NAMES[item.code] || friendlyIdentifier(item.code))}</strong><span>${escapeHTML(item.message)}</span>${reviewSettingHTML(item)}</div>`).join("") || `<div class="review-empty">${escapeHTML(empty)}</div>`;
  $("#reviewBlockers").innerHTML = issues(review.blockers, "No semantic blockers found.");
  $("#reviewWarnings").innerHTML = issues(review.warnings, "No warnings found.");
  $("#reviewBlockerCount").textContent = String(review.blockers.length);
  $("#reviewWarningCount").textContent = String(review.warnings.length);
  $("#reviewChanges").innerHTML = review.changes.map((change) => `<div class="review-change"><strong>${escapeHTML(`${change.section}/${change.id}.${change.field}`)}</strong><span>${escapeHTML(reviewValue(change.before))} → ${escapeHTML(reviewValue(change.after))}</span></div>`).join("");
  $("#reviewRequirements").innerHTML = review.requirements.map((item) => `<div class="review-requirement">${escapeHTML(item.label)}</div>`).join("");
  $("#reviewAcknowledgement").checked = false;
  $$('[data-review-field]').forEach((input) => input.addEventListener("change", () => saveReviewSetting(input)));
}

async function openSettingsReview() {
  state.settingsReview = await api("/lab/api/settings/review");
  renderSettingsReview();
  $("#reviewDialog").showModal();
}

function bindSettingsInputs() {
  $("#refreshModelCatalogButton")?.addEventListener("click", async (event) => { event.currentTarget.disabled = true; await refreshModelCatalog(); });
  $$('[data-job-card]').forEach((card) => card.addEventListener("change", (event) => {
    const job = state.settingsWorking.jobs.find((item) => item.id === card.dataset.jobCard); const field = event.target.dataset.field;
    if (field === "enabled") job.enabled = event.target.checked;
    if (field === "primary_model" || field === "fallback_model") { const route = state.settingsWorking.routes.find((item) => item.id === job.provider_route); if (!route) return; const primary = card.querySelector('[data-field="primary_model"]').value, fallback = card.querySelector('[data-field="fallback_model"]').value; ensureCatalogModel(primary); ensureCatalogModel(fallback); route.ordered_model_ids = [primary, fallback].filter((item, index, values) => item && values.indexOf(item) === index); }
  }));
  $$('[data-provider-card]').forEach((card) => card.addEventListener("change", (event) => { const item = state.settingsWorking.providers.find((value) => value.id === card.dataset.providerCard); const field = event.target.dataset.providerField; if (field) item[field] = field === "enabled" ? event.target.checked : event.target.value; }));
  $$('[data-route-card]').forEach((card) => card.addEventListener("change", (event) => {
    const item = state.settingsWorking.routes.find((value) => value.id === card.dataset.routeCard);
    const field = event.target.dataset.routeField;
    if (field) item[field] = field === "enabled" ? event.target.checked : Number(event.target.value);
    if (event.target.dataset.routeFallback) item.fallback_failure_classes = Array.from(card.querySelectorAll('[data-route-fallback]')).filter((input) => input.checked).map((input) => input.dataset.routeFallback);
  }));
  $$('[data-model-card]').forEach((card) => card.addEventListener("change", (event) => { const item = state.settingsWorking.models.find((value) => value.id === card.dataset.modelCard); const field = event.target.dataset.modelField; if (field) item[field] = field === "enabled" ? event.target.checked : ["context_tokens","output_tokens"].includes(field) ? Number(event.target.value) : event.target.value; }));
  $$('[data-prompt-card]').forEach((card) => card.addEventListener("change", (event) => { const item = state.settingsWorking.prompts.find((value) => value.id === card.dataset.promptCard); const field = event.target.dataset.promptField; if (field) item[field] = field === "enabled" ? event.target.checked : event.target.value; }));
  $$('[data-orchestration-field]').forEach((input) => input.addEventListener("change", () => { state.settingsWorking.orchestration[input.dataset.orchestrationField] = Math.round(Number(input.value) * 60); }));
  $$('[data-visual-field]').forEach((input) => input.addEventListener("change", () => { state.settingsWorking.visual[input.dataset.visualField] = input.dataset.visualField === "shadow_mode" ? input.value === "true" : input.dataset.unit === "minutes" ? Math.round(Number(input.value) * 60) : Number(input.value); }));
  $$('[data-budget-field]').forEach((input) => input.addEventListener("change", () => { state.settingsWorking.budget[input.dataset.budgetField] = input.dataset.budgetField === "external_calls_enabled" ? input.value === "true" : Number(input.value); }));
  $$('[data-model-default-field]').forEach((input) => input.addEventListener("change", () => { state.settingsWorking.model_defaults[input.dataset.modelDefaultField] = Number(input.value); }));
  $("#addProviderButton")?.addEventListener("click", () => $("#providerDialog").showModal());
  $("#addModelButton")?.addEventListener("click", () => { $("#modelProviderInput").innerHTML = state.settingsWorking.providers.map((provider) => `<option value="${escapeHTML(provider.id)}">${escapeHTML(PROVIDER_NAMES[provider.id] || friendlyIdentifier(provider.id))}</option>`).join(""); $("#modelContextInput").value = 0; $("#modelOutputInput").value = 0; $("#modelDialog").showModal(); });
}

async function initialize() {
  window.setInterval(() => loadDashboard().catch(() => {}), 15000);
  window.setInterval(renderDashboardTiming, 1000);
  try {
    const data = await api("/lab/api/session", {signal: AbortSignal.timeout(10000)}); state.session = data.session; $("#accountName").textContent = state.session.username;
    await loadDashboard();
    const requested = location.hash.slice(1); await navigate(["overview","threads","chat","observatory","settings"].includes(requested) ? requested : "overview");

  } catch (cause) { toast(cause.message, true); }
}

$$('[data-nav]').forEach((node) => node.addEventListener("click", () => navigate(node.dataset.nav)));
$("#refreshButton")?.addEventListener("click", () => loadDashboard().then(() => toast("Mission Hub state refreshed.")).catch((cause) => toast(cause.message, true)));
$("#refreshObservatoryButton").addEventListener("click", () => loadObservatory().then(() => toast("Observatory evidence refreshed.")).catch((cause) => toast(cause.message, true)));
$("#pipelineControlButton").addEventListener("click", async (event) => { const button = event.currentTarget; const desiredState = button.dataset.nextState; button.disabled = true; try { if (desiredState === "running" && state.dashboard?.lab_status?.id && state.dashboard.lab_status.state === "stopped") await api("/lab/api/condition/resolve", {method:"POST", body:JSON.stringify({id:state.dashboard.lab_status.id, reason:"Operator selected Resume after repair"})}); await api("/lab/api/pipeline", { method: "POST", body: JSON.stringify({ desired_state: desiredState }) }); await loadDashboard(); toast(desiredState === "paused" ? "Pause requested. Active work will finish safely." : "Pipeline start requested."); } catch (cause) { toast(cause.message, true); } finally { button.disabled = false; } });
$("#logoutButton").addEventListener("click", async () => { await api("/lab/api/logout", { method: "POST", body: "{}" }); window.location.replace("/login"); });
$("#newThreadButton").addEventListener("click", () => $("#threadDialog").showModal());
$("#threadForm").addEventListener("submit", async (event) => { event.preventDefault(); try { const created = await api("/lab/api/threads", { method: "POST", body: JSON.stringify({ subject: $("#threadSubjectInput").value, body: $("#threadBodyInput").value }) }); $("#threadDialog").close(); event.target.reset(); state.activeThread = created; renderThread(); await loadThreads({ openCurrent: false }); toast("Message sent. The on-call assistant has been invoked."); } catch (cause) { toast(cause.message, true); } });
$("#replyForm").addEventListener("submit", async (event) => { event.preventDefault(); if (!state.activeThread) return; try { const sent = await api(`/lab/api/threads/${state.activeThread.thread.id}/messages`, { method: "POST", body: JSON.stringify({ body: $("#replyBody").value, notify_on_call: $("#replyOnCall").checked }) }); $("#replyBody").value = ""; await openThread(state.activeThread.thread.id); toast(sent.recipient === "sol" ? "Reply queued for Sol’s next research turn." : "Message queued for the on-call assistant."); } catch (cause) { toast(cause.message, true); } });
$("#threadBack").addEventListener("click", () => $("#threads").classList.remove("thread-open"));
$("#newChatButton").addEventListener("click", async () => { if (!state.checkpoints.length) await loadChats(); $("#chatDialog").showModal(); });
$("#chatCreateForm").addEventListener("submit", async (event) => { event.preventDefault(); try { const created = await api("/lab/api/chats", { method: "POST", body: JSON.stringify({ title: $("#chatTitleInput").value, checkpoint_artifact_id: $("#checkpointSelect").value }) }); $("#chatDialog").close(); event.target.reset(); state.activeChat = created; renderChat(); await loadChats(); } catch (cause) { toast(cause.message, true); } });
$("#chatForm").addEventListener("submit", async (event) => { event.preventDefault(); if (!state.activeChat) return; try { state.activeChat = await api(`/lab/api/chats/${state.activeChat.thread.id}/messages`, { method: "POST", body: JSON.stringify({ body: $("#chatBody").value }) }); $("#chatBody").value = ""; renderChat(); toast("Turn preserved and generation queued."); } catch (cause) { toast(cause.message, true); } });
$("#reviewDraftButton")?.addEventListener("click", () => openSettingsReview().catch((cause) => toast(cause.message, true)));
$$('[data-close-dialog]').forEach((button) => button.addEventListener("click", () => $(`#${button.dataset.closeDialog}`).close()));
$("#providerForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const id = $("#providerIdInput").value.trim().toLowerCase();
  if (state.settingsWorking.providers.some((item) => item.id === id)) { toast("That service name is already in use.", true); return; }
  const local = $("#providerLocalInput").checked;
  state.settingsWorking.providers.push({ id, kind: local ? "local_openai_compatible" : "openai_compatible", enabled: false, endpoint: $("#providerEndpointInput").value.trim(), credential_env: $("#providerCredentialInput").value.trim(), timeout_seconds: 3600, max_attempts: 1, concurrency: 1 });
  $("#providerDialog").close(); event.target.reset(); renderSettings(); toast("Service added. Press Save settings to apply it.");
});
$("#modelForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const id = $("#modelIdInput").value.trim().toLowerCase();
  if (state.settingsWorking.models.some((item) => item.id === id)) { toast("That model name is already in use.", true); return; }
  const provider = $("#modelProviderInput").value;
  const local = state.settingsWorking.providers.find((item) => item.id === provider)?.kind === "local_openai_compatible";
  state.settingsWorking.models.push({ id, provider, exact_name: $("#modelExactNameInput").value.trim(), enabled: false, local, context_tokens: Number($("#modelContextInput").value), output_tokens: Number($("#modelOutputInput").value), structured_output: true, runtime: local ? "openai-compatible local service" : "api", weights: "", device: local ? "local-service" : "remote", modality: "text", revision: "" });
  $("#modelDialog").close(); event.target.reset(); renderSettings(); toast("Model added. Press Save settings to apply it.");
});
$("#threadSearch")?.addEventListener("input", renderThreadList);
$("#settingsSearch")?.addEventListener("input", applySettingsSearch);
$$('[data-settings-tab]').forEach((button) => button.addEventListener("click", () => { $$('[data-settings-tab]').forEach((node) => node.classList.toggle("active", node === button)); $$(".settings-section").forEach((node) => node.classList.toggle("active", node.id === `settings${button.dataset.settingsTab[0].toUpperCase()}${button.dataset.settingsTab.slice(1)}`)); applySettingsSearch(); }));
function syncRenderedSettings() {
  const selectors = [
    "[data-field]", "[data-provider-field]", "[data-route-field]", "[data-route-fallback]",
    "[data-model-field]", "[data-prompt-field]", "[data-orchestration-field]", "[data-visual-field]",
    "[data-budget-field]", "[data-model-default-field]",
  ];
  $$(`#settings :is(${selectors.join(",")})`).forEach((control) => {
    control.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

async function saveSettings(action = null) {
  const button = $("#saveDraftButton");
  const choiceButtons = [$("#settingsRestartButton"), $("#settingsLaterButton")];
  const choosing = action !== null;
  syncRenderedSettings();
  resolveMaximumModelLimits();
  prepareModelRoutingForSave();
  button.disabled = true;
  if (choosing) {
    choiceButtons.forEach((node) => { node.disabled = true; });
    $("#settingsSaveError").classList.add("hidden");
  }
  try {
    const result = await api("/lab/api/settings/save", { method: "POST", body: JSON.stringify({ settings: state.settingsWorking, action }) });
    if (result.requires_choice) {
      const step = result.current_step;
      $("#settingsSaveDetail").textContent = `${friendlyIdentifier(step.job_type)} is running. Restarting stops this attempt and performs the step again from the beginning with the new settings.`;
      $("#settingsSaveError").classList.add("hidden");
      $("#settingsSaveDialog").showModal();
      return;
    }
    $("#settingsSaveDialog").close();
    state.settings.active = structuredClone(state.settingsWorking);
    state.settings.activity = {
      ...(state.settings.activity || {}),
      pending_settings_id: result.state === "waiting_for_step" ? result.settings_id : null,
      pending_after_run_id: result.state === "waiting_for_step" ? result.current_step?.run_id : null,
    };
    renderSettings();
    toast(result.state === "waiting_for_step" ? "Settings saved. They will apply as soon as this step finishes." : result.state === "restarting_step" ? "Settings saved. The current step is stopping and will restart from the beginning." : "Settings saved and active.");
  } catch (cause) {
    $("#draftState").textContent = "Save failed";
    $("#draftState").className = "status-pill bad";
    if (choosing && $("#settingsSaveDialog").open) {
      $("#settingsSaveError").textContent = `Settings were not saved: ${cause.message}`;
      $("#settingsSaveError").classList.remove("hidden");
    }
    toast(`Settings were not saved: ${cause.message}`, true);
  } finally {
    button.disabled = false;
    choiceButtons.forEach((node) => { node.disabled = false; });
  }
}

$("#saveDraftButton").addEventListener("click", () => saveSettings());
$("#settingsRestartButton").addEventListener("click", () => saveSettings("restart_step"));
$("#settingsLaterButton").addEventListener("click", () => saveSettings("apply_after_step"));
$("#settingsDiscardButton").addEventListener("click", () => {
  $("#settingsSaveDialog").close();
  state.settingsWorking = structuredClone(state.settings.active);
  renderSettings();
  toast("Changes discarded.");
});

initialize();
