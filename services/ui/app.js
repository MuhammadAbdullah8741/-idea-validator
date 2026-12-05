const API_URL = window.IDEA_VALIDATOR_CONFIG?.apiUrl || `${window.location.protocol}//${window.location.hostname}:8000`;
let latestVerdict = null;
let latestEvidence = [];
let accessToken = sessionStorage.getItem("idea-validator-token");
let currentProfile = null;
const dimensions = [
  ["demand_pain", "Demand and pain", "Repeated, meaningful problem"],
  ["competition", "Competition", "Room to enter"],
  ["differentiation", "Differentiation", "Clear underserved gap"],
  ["feasibility", "Feasibility", "Fits this team and timeline"],
  ["risk", "Risk", "No legal or safety blocker"],
  ["learning", "Learning value", "Useful skills and portfolio value"],
];
const preset = { demand_pain: 4, competition: 3, differentiation: 4, feasibility: 4, risk: 4, learning: 5 };

const scoreContainer = document.querySelector("#score-inputs");
for (const [key, label, help] of dimensions) {
  scoreContainer.insertAdjacentHTML("beforeend", `
    <div class="score-row">
      <label for="score-${key}">${label}<small>${help}</small></label>
      <input id="score-${key}" type="number" min="0" max="5" step="0.5" value="${preset[key]}" />
    </div>`);
}

document.querySelector("#balanced-preset").addEventListener("click", () => {
  for (const [key] of dimensions) document.querySelector(`#score-${key}`).value = preset[key];
});

async function checkApi() {
  const state = document.querySelector("#api-state");
  try {
    const response = await fetch(`${API_URL}/health`);
    if (!response.ok) throw new Error("Not ready");
    state.className = "api-state online";
    state.innerHTML = "<span></span> API online";
  } catch {
    state.className = "api-state offline";
    state.innerHTML = "<span></span> Start API on port 8000";
  }
}

function payload() {
  return {
    title: document.querySelector("#title").value,
    description: document.querySelector("#description").value,
    profile: {
      user_id: "demo-user",
      skills: currentProfile?.skills || ["python", "javascript"],
      hours_per_week: Number(document.querySelector("#hours").value),
      weeks_available: Number(document.querySelector("#weeks").value),
      team_size: Number(document.querySelector("#team").value),
      compute: currentProfile?.compute || "laptop",
      goal: document.querySelector("#goal").value,
      interests: currentProfile?.interests || ["education"],
    },
    gates: {
      independent_sources: Number(document.querySelector("#sources").value),
      platforms: Number(document.querySelector("#platforms").value),
      estimated_build_hours: Number(document.querySelector("#estimated-hours").value),
      legal_or_safety_blocker: null,
      duplicate_product: null,
    },
    scores: dimensions.map(([key]) => ({
      dimension: key,
      score: Number(document.querySelector(`#score-${key}`).value),
      confidence: 0.8,
      evidence_ids: [`demo_${key}#c0`],
      features: {},
      reason: "Demo score supplied by the user.",
      rubric_version: `${key}@v1`,
      model: "manual-demo",
    })),
  };
}

function renderResult(data) {
  const result = data.result;
  latestVerdict = result;
  if (data.evidence) latestEvidence = data.evidence;
  const evidenceUrls = new Map(latestEvidence.map(item => {
    try {
      const url = new URL(item.url);
      return [item.evidence_id, ["https:", "http:"].includes(url.protocol) ? url.href : null];
    } catch { return [item.evidence_id, null]; }
  }));
  const gateRows = Object.entries(result.gates)
    .filter(([key]) => key !== "reason")
    .map(([key, value]) => `<div class="gate"><span>${key}</span><span class="${value}">${value}</span></div>`)
    .join("");
  const dimensionRows = result.scores.map(item => `
    <div class="dimension">
      <div class="dimension-top"><span>${item.dimension.replaceAll("_", " ")}</span><strong>${item.score.toFixed(1)} / 5</strong></div>
      <div class="bar"><i style="width:${item.score * 20}%"></i></div>
      <div class="evidence-links">${item.evidence_ids.slice(0, 3).map(id => evidenceUrls.get(id)
        ? `<a href="${escapeHtml(evidenceUrls.get(id))}" target="_blank" rel="noopener noreferrer">${escapeHtml(id)}</a>`
        : `<span>${escapeHtml(id)}</span>`).join(" ")}
        ${item.evidence_ids.length > 3 ? `<details><summary>Show ${item.evidence_ids.length - 3} more citations</summary>
        ${item.evidence_ids.slice(3).map(id => evidenceUrls.get(id)
          ? `<a href="${escapeHtml(evidenceUrls.get(id))}" target="_blank" rel="noopener noreferrer">${escapeHtml(id)}</a>`
          : `<span>${escapeHtml(id)}</span>`).join(" ")}</details>` : ""}</div>
    </div>`).join("");
  const suggestions = result.what_would_make_go.length
    ? result.what_would_make_go.map(item => `<div class="suggestion">${item.change} → ${item.new_verdict} at ${item.new_score}</div>`).join("")
    : '<p class="suggestion">This idea already meets the current GO rules.</p>';

  document.querySelector("#empty-result").hidden = true;
  const container = document.querySelector("#result");
  container.hidden = false;
  container.innerHTML = `
    <div class="result-head">
      <p class="step">Deterministic verdict · version ${result.version}</p>
      <div class="verdict-line">
        <strong class="verdict">${result.verdict.replaceAll("_", " ")}</strong>
        <div class="score-circle">${result.score}<small>of 100</small></div>
      </div>
    </div>
    <div class="result-body">
      <div class="metric-strip">
        <div class="metric"><span>Confidence</span><strong>${Math.round(result.confidence * 100)}%</strong></div>
        <div class="metric"><span>Stability</span><strong>${result.stability}</strong></div>
        <div class="metric"><span>Sensitivity</span><strong>${result.sensitivity.flipped}/${result.sensitivity.runs} flips</strong></div>
      </div>
      ${result.gates.reason ? `<div class="suggestion">${result.gates.reason}</div>` : ""}
      <div class="result-section"><h3>Hard gates</h3>${gateRows}</div>
      <div class="result-section"><h3>Dimension scores</h3>${dimensionRows}</div>
      <div class="result-section"><h3>What would make this GO?</h3>${suggestions}</div>
      <div class="result-actions">
        <label>Revised build estimate (hours)<input id="scenario-hours" type="number" min="1"></label>
        <button class="secondary-button" data-action="effort" type="button">Rescore this estimate</button>
        ${result.verdict !== "GO" ? '<button class="secondary-button" data-action="whatif" type="button">Apply a one-point what-if</button>' : ""}
        <label>Dimension to challenge<select id="challenge-dimension">${dimensions.map(([key,label]) => `<option value="${key}">${label}</option>`).join("")}</select></label>
        <label>Objection<select id="challenge-objection"><option value="single_card">Only one distinct card supports this score</option><option value="low_confidence">Original confidence was below 50%</option></select></label>
        <button class="secondary-button" data-action="challenge" type="button">Challenge the score</button>
      </div>
      <p class="action-result" id="verdict-action-result"></p>
    </div>`;
  document.querySelector("#result-panel").scrollIntoView({ behavior: "smooth", block: "start" });
}

document.querySelector("#validation-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (event.submitter?.id === "agent-submit") {
    const button = event.submitter;
    const summary = document.querySelector("#agent-summary");
    const { title, description, profile, gates } = payload();
    const duplicateProduct = document.querySelector("#duplicate-product").value.trim();
    const duplicateEvidenceId = document.querySelector("#duplicate-evidence-id").value.trim();
    if (Boolean(duplicateProduct) !== Boolean(duplicateEvidenceId)) {
      summary.textContent = "Enter both the existing product name and its retrieved evidence ID.";
      return;
    }
    button.disabled = true;
    summary.textContent = "Retrieving evidence and scoring the idea…";
    try {
      const response = await fetch(`${API_URL}/validate/agents`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ idea_id: crypto.randomUUID(), run_id: crypto.randomUUID(),
          title, description, profile, estimated_hours: gates.estimated_build_hours,
          duplicate_product: duplicateProduct || null,
          duplicate_evidence_id: duplicateEvidenceId || null }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail?.[0]?.msg || data.detail || "Validation failed");
      const decision = data.verdict;
      if (decision) {
        renderResult({ result: decision, evidence: data.evidence });
      } else {
        latestVerdict = null;
        latestEvidence = data.evidence;
        document.querySelector("#empty-result").hidden = true;
        const resultPanel = document.querySelector("#result");
        resultPanel.hidden = false;
        const reasons = [...new Set(data.scores.filter(s => s.score == null).map(s => s.reason))];
        resultPanel.innerHTML = `<div class="result-head"><p class="step">Evidence review</p>
          <strong class="verdict">Insufficient evidence</strong></div>
          <div class="result-body"><h3>What is missing?</h3>
          <p>${escapeHtml(reasons.join(" ") || "The available evidence does not support a complete score.")}</p>
          <p>Retrieved ${data.evidence.length} relevant cards. Add specific sources for this idea and try again.</p></div>`;
      }
      summary.textContent = [
        decision ? `${decision.verdict} · ${decision.score}/100 · ${decision.stability}` : data.status.replaceAll("_", " "),
        decision?.gates?.reason,
        `Retrieved ${data.evidence.length} cited cards. First five IDs: ${data.evidence.slice(0, 5).map(e => e.evidence_id).join(", ")}.`,
        decision ? "Open the score citations for source links." : "Add specific sources and try again.",
      ].filter(Boolean).join("\n");
    } catch (error) { summary.textContent = error.message; }
    finally { button.disabled = false; }
    return;
  }
  const button = document.querySelector("#submit-button");
  const error = document.querySelector("#form-error");
  error.textContent = "";
  button.disabled = true;
  button.textContent = "Checking gates and thresholds…";
  try {
    const response = await fetch(`${API_URL}/validate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload()),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail?.[0]?.msg || data.detail || "Validation failed");
    renderResult({ ...data, evidence: [] });
  } catch (reason) {
    error.textContent = reason.message === "Failed to fetch"
      ? "The API is offline. Start it on port 8000 using the README instructions."
      : reason.message;
  } finally {
    button.disabled = false;
    button.textContent = "Try the manual scores";
  }
});

for (const tab of document.querySelectorAll("[data-tab]")) {
  tab.addEventListener("click", () => {
    const selected = tab.dataset.tab;
    for (const item of document.querySelectorAll("[data-tab]")) {
      item.classList.toggle("active", item === tab);
    }
    document.querySelector("#validate-workspace").hidden = selected !== "validate";
    document.querySelector("#discover-workspace").hidden = selected !== "discover";
    document.querySelector("#history-workspace").hidden = selected !== "history";
    document.querySelector("#profile-workspace").hidden = selected !== "profile";
    if (selected === "history") loadHistory();
    if (selected === "profile" && accessToken) {
      loadProfile().catch(reason => { document.querySelector("#auth-message").textContent = reason.message; });
    }
  });
}

function commaList(selector) {
  return document.querySelector(selector).value.split(",").map(value => value.trim()).filter(Boolean);
}

function escapeHtml(value) {
  return String(value).replace(/[&<>'"]/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
  })[character]);
}

function discoverPayload() {
  const niche = document.querySelector("#discover-niche").value.trim();
  return {
    profile: {
      skills: commaList("#discover-skills"),
      hours_per_week: Number(document.querySelector("#discover-hours").value),
      weeks_available: Number(document.querySelector("#discover-weeks").value),
      team_size: Number(document.querySelector("#discover-team").value),
      compute: "laptop",
      goal: document.querySelector("#discover-goal").value,
      interests: commaList("#discover-interests"),
    },
    niche: niche || null,
    max_ideas: Number(document.querySelector("#discover-max-ideas").value),
    max_debate_rounds: 3,
    deep_search: document.querySelector("#discover-deep").checked,
    budget: { max_steps: 30,
      max_cost_usd: Number(document.querySelector("#discover-budget").value),
      max_retrieved_items: 20 },
  };
}

function renderDiscover(run) {
  document.querySelector("#discover-empty").hidden = true;
  const target = document.querySelector("#discover-result");
  target.hidden = false;
  if (run.status === "running") {
    const steps = run.trace.map(item => `<li><strong>${escapeHtml(item.agent)}</strong> — ${escapeHtml(item.output_summary)}</li>`).join("");
    target.innerHTML = `<div class="result-head"><p class="step">Agents working live</p>
      <strong class="verdict">${escapeHtml(run.state.replaceAll("_", " "))}</strong></div>
      <div class="result-body"><div class="metric-strip">
      <div class="metric"><span>Steps</span><strong>${run.trace.length}</strong></div>
      <div class="metric"><span>Spend</span><strong>$${run.usage.cost_usd.toFixed(4)}</strong></div>
      <div class="metric"><span>Retries</span><strong>${run.trace.reduce((n, item) => n + item.retries, 0)}</strong></div>
      </div><h3>Agent activity</h3><ul class="trace-list">${steps}</ul></div>`;
    return;
  }
  if (run.status === "failed") {
    target.innerHTML = `<div class="result-head"><p class="step">Discover stopped</p>
      <strong class="verdict">No extra search was run</strong></div>
      <div class="result-body"><p>${escapeHtml(run.approval_reason || "The workflow stopped before completion.")}</p></div>`;
    return;
  }
  if (run.status === "waiting_for_approval") {
    target.innerHTML = `
      <div class="result-head"><p class="step">Approval required</p><strong class="verdict">Paused</strong></div>
      <div class="result-body">
        <p>${escapeHtml(run.approval_reason)}</p>
        <div class="suggestion">Additional estimated cost: $${run.requested_additional_cost_usd.toFixed(4)}</div>
        <button class="primary" data-approve-run="${run.run_id}" type="button">Approve and continue</button>
        <button class="secondary-button" data-decline-run="${run.run_id}" type="button">Decline extra search</button>
      </div>`;
    return;
  }
  const ideas = run.ideas.map(idea => `
    <article class="idea-card">
      <h3>${escapeHtml(idea.title)}</h3>
      <p>${escapeHtml(idea.description)}</p>
      <div class="idea-meta">
        <span>Fit ${idea.fit_score}/100</span>
        <span>${idea.estimated_hours} hours</span>
        <span>${idea.evidence_ids.length} evidence IDs</span>
        <span>${idea.status.replaceAll("_", " ")}</span>
        ${idea.validation?.verdict ? `<span>${escapeHtml(idea.validation.verdict.verdict)} ${idea.validation.verdict.score}/100</span>` : ""}
      </div>
    </article>`).join("");
  const trace = run.trace.slice(-5).map(item => `<li><strong>${escapeHtml(item.agent)}</strong> — ${escapeHtml(item.output_summary)}</li>`).join("");
  target.innerHTML = `
    <div class="result-head">
      <p class="step">Discover result</p>
      <div class="verdict-line"><strong class="verdict">${run.ideas.length} ideas</strong><div class="score-circle">${run.dropped_ideas.length}<small>dropped</small></div></div>
    </div>
    <div class="result-body">
      <div class="metric-strip">
        <div class="metric"><span>Niche</span><strong>${escapeHtml(run.selected_niche || "Automatic")}</strong></div>
        <div class="metric"><span>Steps</span><strong>${run.usage.steps}</strong></div>
        <div class="metric"><span>Cost</span><strong>$${run.usage.cost_usd.toFixed(4)}</strong></div>
      </div>
      <div class="result-section">${ideas || '<p class="suggestion">All candidates were defeated by evidence.</p>'}</div>
      <div class="result-section"><h3>Latest trace events</h3><ul class="trace-list">${trace}</ul></div>
    </div>`;
}

async function decideDiscover(runId, approved) {
  const response = await fetch(`${API_URL}/discover/runs/${runId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved }),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Approval failed");
  renderDiscover(data);
}

document.querySelector("#discover-result").addEventListener("click", async event => {
  const button = event.target.closest("[data-approve-run], [data-decline-run]");
  if (!button) return;
  button.disabled = true;
  try {
    await decideDiscover(button.dataset.approveRun || button.dataset.declineRun,
      Boolean(button.dataset.approveRun));
  } catch (reason) {
    document.querySelector("#discover-error").textContent = reason.message;
  }
});

document.querySelector("#discover-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = document.querySelector("#discover-button");
  const error = document.querySelector("#discover-error");
  error.textContent = "";
  button.disabled = true;
  button.textContent = "Agents are debating…";
  try {
    const response = await fetch(`${API_URL}/discover/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(discoverPayload()),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Discover workflow failed");
    renderDiscover(data);
    for (let attempt = 0; data.status === "running" && attempt < 240; attempt++) {
      await new Promise(resolve => setTimeout(resolve, 500));
      const progress = await fetch(`${API_URL}/discover/runs/${data.run_id}`);
      if (!progress.ok) throw new Error("Could not read live Discover progress");
      Object.assign(data, await progress.json());
      renderDiscover(data);
    }
    if (data.status === "running") throw new Error("Discover is still running. Refresh its run later.");
  } catch (reason) {
    error.textContent = reason.message === "Failed to fetch"
      ? "Start the API, Orchestrator, Knowledge Base, and Analyst services first."
      : reason.message;
  } finally {
    button.disabled = false;
    button.textContent = "Run Discover workflow";
  }
});

checkApi();

async function applyWhatIf() {
  if (!latestVerdict?.weakest_dimension) throw new Error("No weak dimension is available for a what-if change.");
  const scores = latestVerdict.scores.map(item => ({
    ...item,
    score: item.dimension === latestVerdict.weakest_dimension ? Math.min(5, item.score + 1) : item.score,
  }));
  const response = await fetch(`${API_URL}/ideas/${latestVerdict.idea_id}/whatif`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ scores }),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.detail || "What-if failed");
  renderResult({ result });
}

async function challengeVerdict() {
  if (!latestVerdict) throw new Error("Run a validation first.");
  const response = await fetch(`${API_URL}/ideas/${latestVerdict.idea_id}/challenge`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      dimension: document.querySelector("#challenge-dimension").value,
      objection: document.querySelector("#challenge-objection").value,
      version: latestVerdict.version,
    }),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.detail || "Challenge failed");
  if (result.verdict) renderResult({ result: result.verdict });
  document.querySelector("#verdict-action-result").textContent = `${result.accepted ? "Supported" : "Rejected"}: ${result.reason}`;
}

document.querySelector("#result").addEventListener("click", async event => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  button.disabled = true;
  try {
    if (button.dataset.action === "effort") {
      const estimated_hours = Number(document.querySelector("#scenario-hours").value);
      if (!(estimated_hours > 0)) throw new Error("Enter a positive build estimate.");
      const response = await fetch(`${API_URL}/ideas/${latestVerdict.idea_id}/whatif/effort`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ estimated_hours }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Rescoring failed");
      renderResult({ result });
      return;
    }
    if (button.dataset.action === "whatif") await applyWhatIf();
    else await challengeVerdict();
  } catch (reason) {
    const target = document.querySelector("#verdict-action-result");
    if (target) target.textContent = reason.message;
  } finally {
    button.disabled = false;
  }
});

async function loadHistory() {
  const target = document.querySelector("#history-list");
  const error = document.querySelector("#history-error");
  error.textContent = "";
  try {
    const response = await fetch(`${API_URL}/ideas`);
    const ideas = await response.json();
    if (!response.ok) throw new Error(ideas.detail || "History failed");
    target.innerHTML = ideas.length ? ideas.map(item => `
      <label class="history-item">
        <input type="checkbox" value="${escapeHtml(item.idea_id)}" data-version="${item.version}" />
        <span><strong>${escapeHtml(item.idea_id)}</strong><small>Version ${item.version} · ${escapeHtml(item.verdict)} · ${item.score}/100 · ${escapeHtml(item.stability)}</small></span>
      </label>`).join("") : '<p class="suggestion">No validations have been saved yet.</p>';
    updateCompareButton();
  } catch (reason) {
    error.textContent = reason.message;
  }
}

function selectedHistoryIds() {
  return [...document.querySelectorAll('#history-list input[type="checkbox"]:checked')].map(item => item.value);
}

function updateCompareButton() {
  document.querySelector("#compare-button").disabled = selectedHistoryIds().length !== 2;
}

document.querySelector("#history-list").addEventListener("change", updateCompareButton);
document.querySelector("#refresh-history").addEventListener("click", loadHistory);
document.querySelector("#compare-button").addEventListener("click", async () => {
  const query = new URLSearchParams();
  for (const row of document.querySelectorAll('#history-list input:checked')) {
    query.append("idea_id", row.value);
    query.append("version", row.dataset.version);
  }
  try {
    const response = await fetch(`${API_URL}/ideas/compare?${query}`);
    const ideas = await response.json();
    if (!response.ok) throw new Error(ideas.detail || "Comparison failed");
    const dimensionsByIdea = ideas.map(idea => Object.fromEntries(idea.scores.map(score => [score.dimension, score.score])));
    document.querySelector("#compare-result").innerHTML = `
      <h3 class="compare-title">Dimension comparison</h3>
      <div class="compare-grid compare-head"><span>Dimension</span>${ideas.map(item => `<span>Version ${item.version} · ${escapeHtml(item.verdict)} ${item.score}/100</span>`).join("")}</div>
      ${dimensions.map(([key, label]) => `<div class="compare-grid"><span>${escapeHtml(label)}</span>${dimensionsByIdea.map(scores => `<strong>${Number(scores[key]).toFixed(1)}</strong>`).join("")}</div>`).join("")}`;
  } catch (reason) {
    document.querySelector("#history-error").textContent = reason.message;
  }
});

function profilePayload() {
  return {
    user_id: "current-user",
    skills: commaList("#profile-skills"),
    hours_per_week: Number(document.querySelector("#profile-hours").value),
    weeks_available: Number(document.querySelector("#profile-weeks").value),
    team_size: Number(document.querySelector("#profile-team").value),
    compute: document.querySelector("#profile-compute").value,
    goal: document.querySelector("#profile-goal").value,
    interests: commaList("#profile-interests"),
  };
}

function fillProfile(profile) {
  currentProfile = profile;
  document.querySelector("#profile-skills").value = profile.skills.join(", ");
  document.querySelector("#profile-interests").value = profile.interests.join(", ");
  document.querySelector("#profile-hours").value = profile.hours_per_week;
  document.querySelector("#profile-weeks").value = profile.weeks_available;
  document.querySelector("#profile-team").value = profile.team_size;
  document.querySelector("#profile-goal").value = profile.goal;
  document.querySelector("#profile-compute").value = profile.compute;
}

function applyProfileToWorkflows(profile) {
  for (const [target, value] of [
    ["#hours", profile.hours_per_week], ["#weeks", profile.weeks_available],
    ["#team", profile.team_size], ["#goal", profile.goal],
    ["#discover-hours", profile.hours_per_week], ["#discover-weeks", profile.weeks_available],
    ["#discover-team", profile.team_size], ["#discover-goal", profile.goal],
    ["#discover-skills", profile.skills.join(", ")], ["#discover-interests", profile.interests.join(", ")],
  ]) document.querySelector(target).value = value;
}

async function authenticate(path) {
  const response = await fetch(`${API_URL}/auth/${path}`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: document.querySelector("#auth-email").value,
      password: document.querySelector("#auth-password").value,
    }),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Authentication failed");
  accessToken = data.access_token;
  sessionStorage.setItem("idea-validator-token", accessToken);
  document.querySelector("#auth-message").textContent = "Authenticated. Your profile is ready.";
  await loadProfile();
}

async function loadProfile() {
  if (!accessToken) return;
  const response = await fetch(`${API_URL}/profile`, { headers: { Authorization: `Bearer ${accessToken}` } });
  const profile = await response.json();
  if (response.status === 401) {
    accessToken = null;
    sessionStorage.removeItem("idea-validator-token");
    throw new Error("Your session expired. Log in again.");
  }
  if (!response.ok) throw new Error(profile.detail || "Profile could not be loaded");
  fillProfile(profile);
  applyProfileToWorkflows(profile);
}

document.querySelector("#auth-form").addEventListener("submit", async event => {
  event.preventDefault();
  try { await authenticate("login"); }
  catch (reason) { document.querySelector("#auth-message").textContent = reason.message; }
});
document.querySelector("#register-button").addEventListener("click", async () => {
  try { await authenticate("register"); }
  catch (reason) { document.querySelector("#auth-message").textContent = reason.message; }
});
document.querySelector("#profile-form").addEventListener("submit", async event => {
  event.preventDefault();
  const message = document.querySelector("#profile-message");
  if (!accessToken) { message.textContent = "Log in before saving a profile."; return; }
  try {
    const response = await fetch(`${API_URL}/profile`, {
      method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
      body: JSON.stringify(profilePayload()),
    });
    const profile = await response.json();
    if (!response.ok) throw new Error(profile.detail || "Profile save failed");
    fillProfile(profile);
    applyProfileToWorkflows(profile);
    message.textContent = "Profile saved and applied to Validate and Discover.";
  } catch (reason) { message.textContent = reason.message; }
});
