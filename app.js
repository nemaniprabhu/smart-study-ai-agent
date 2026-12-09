let currentState = null;
let selectedTopicId = null;

const el = (id) => document.getElementById(id);

function showToast(msg) {
  const toast = el("toast");
  toast.textContent = msg;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 3200);
}

function getPerceptionParams() {
  return {
    hours: parseFloat(el("input-hours").value || "4"),
    energy: el("input-energy").value || "medium",
    mode: el("input-mode").value || "balanced",
    subject_id: parseInt(el("input-subject").value || "0", 10),
  };
}

async function fetchState() {
  const p = getPerceptionParams();
  const qs = new URLSearchParams({
    hours: p.hours,
    energy: p.energy,
    mode: p.mode,
    subject_id: p.subject_id,
  });
  const res = await fetch(`/api/state?${qs.toString()}`);
  currentState = await res.json();
  renderAll();
}

function renderAll() {
  if (!currentState) return;
  renderKPIs();
  renderSubjectSelectors();
  renderSchedule();
  renderSubjects();
  renderEvaluations();
  renderKnowledgeGraph();
  renderLogs();

  if (!selectedTopicId && currentState.evaluations.length > 0) {
    selectedTopicId = currentState.evaluations[0].topic_id;
  }
  if (selectedTopicId) {
    loadForgettingCurve(selectedTopicId);
  }
}

function renderKPIs() {
  const m = currentState.metrics;
  el("kpi-readiness").textContent = `${m.overall_readiness}%`;
  el("kpi-critical").textContent = m.critical_count;
  el("kpi-risk").textContent = m.at_risk_count;
  el("kpi-mastered").textContent = `${m.mastered_count}/${m.total_topics}`;
  el("kpi-dag").textContent = `DAG Integrity: ${m.dag_valid ? "Valid Acyclic" : "Cycle Alert"}`;
}

function renderSubjectSelectors() {
  const focusSelect = el("input-subject");
  const prevFocus = focusSelect.value;
  focusSelect.innerHTML = `<option value="0">All Subjects (Interleaved)</option>`;
  currentState.subjects.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = `${s.code} — ${s.name}`;
    focusSelect.appendChild(opt);
  });
  focusSelect.value = prevFocus || "0";

  const topicSubj = el("topic-subj");
  if (topicSubj) {
    const prev = topicSubj.value;
    topicSubj.innerHTML = "";
    currentState.subjects.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.id;
      opt.textContent = `${s.code} — ${s.name}`;
      topicSubj.appendChild(opt);
    });
    if (prev) topicSubj.value = prev;
  }

  const prereqSelect = el("topic-prereq");
  if (prereqSelect) {
    prereqSelect.innerHTML = `<option value="">None</option>`;
    currentState.topics.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = `${t.subject_name}: ${t.title}`;
      prereqSelect.appendChild(opt);
    });
  }

  const quizTopicSelect = el("quiz-topic-filter");
  if (quizTopicSelect) {
    const prevQ = quizTopicSelect.value;
    quizTopicSelect.innerHTML = `<option value="0">All Available Questions</option>`;
    currentState.topics.forEach((t) => {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = `${t.title} (${Math.round(t.mastery * 100)}%)`;
      quizTopicSelect.appendChild(opt);
    });
    quizTopicSelect.value = prevQ || "0";
  }
}

function renderSchedule() {
  const container = el("schedule-list");
  const blocks = currentState.schedule;
  const totalHrs = blocks.reduce((acc, b) => acc + b.duration_hours, 0);
  el("schedule-hours-badge").textContent = `${totalHrs.toFixed(1)}h Planned`;

  if (!blocks.length) {
    container.innerHTML = `<div class="empty-state">No study blocks needed right now.</div>`;
    return;
  }

  container.innerHTML = blocks
    .map((b) => {
      const factors = Object.entries(b.factor_breakdown || {})
        .map(
          ([k, v]) => `
          <div class="factor-chip">
            <div style="display:flex;justify-content:space-between;">
              <span>${k}</span><strong>${v}%</strong>
            </div>
            <div class="factor-bar"><div class="factor-fill" style="width:${Math.min(100, v)}%"></div></div>
          </div>`
        )
        .join("");

      return `
        <div class="schedule-item" style="border-left-color:${b.subject_color}">
          <div class="schedule-top">
            <div class="schedule-title">Slot ${b.slot_index}: ${b.topic_title}</div>
            <button class="btn btn-primary btn-sm" onclick="completeBlock(${b.topic_id}, ${b.duration_hours})">
              Complete Session (+${Math.round(b.expected_mastery_gain * 100)}%)
            </button>
          </div>
          <div class="schedule-meta">
            <span class="tag">${b.subject_name}</span>
            <span>${b.duration_hours}h</span>
            <span>&bull; ${b.activity_type}</span>
            <span>&bull; Diff ${b.difficulty}/5</span>
            <span>&bull; Utility <strong>${b.utility_score}</strong></span>
          </div>
          <p class="muted">${b.rationale}</p>
          <div class="factors-row">${factors}</div>
        </div>
      `;
    })
    .join("");
}

async function completeBlock(topicId, durationHours) {
  const res = await fetch("/api/study-session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      topic_id: topicId,
      score: 0.88,
      duration_hours: durationHours,
    }),
  });
  const data = await res.json();
  if (res.ok) {
    showToast(
      `Learned! ${data.topic_title}: Mastery ${data.previous_mastery}% -> ${data.new_mastery}% (Next review: ${data.next_review})`
    );
    selectedTopicId = topicId;
    await fetchState();
  }
}

function renderSubjects() {
  const container = el("subject-cards");
  container.innerHTML = currentState.subjects
    .map(
      (s) => `
      <div class="subject-item">
        <div class="subject-row">
          <div>
            <strong>${s.code} &mdash; ${s.name}</strong>
            <div class="muted">Exam in ${s.days_left} day(s) (${s.exam_date}) &bull; ${s.topic_count} topics</div>
          </div>
          <strong style="color:${s.color}">${s.avg_mastery}%</strong>
        </div>
        <div class="muted">Avg Retention: ${s.avg_retention}% | Target: ${Math.round(s.target_mastery * 100)}%</div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${s.avg_mastery}%; background:${s.color}"></div>
        </div>
      </div>
    `
    )
    .join("");
}

function statusBadgeClass(status) {
  if (status === "Critical") return "badge-critical";
  if (status === "At Risk") return "badge-risk";
  if (status === "Consolidating") return "badge-consolidating";
  if (status === "Mastered") return "badge-mastered";
  return "badge-locked";
}

function renderEvaluations() {
  const topicMap = Object.fromEntries(currentState.topics.map((t) => [t.id, t]));
  const tbody = el("evaluation-tbody");
  tbody.innerHTML = currentState.evaluations
    .map((ev) => {
      const t = topicMap[ev.topic_id] || { mastery: 0 };
      return `
        <tr>
          <td><strong>${ev.title}</strong></td>
          <td>${ev.subject_name}</td>
          <td><span class="badge ${statusBadgeClass(ev.status)}">${ev.status}</span></td>
          <td><strong>${ev.utility_score}</strong></td>
          <td>${Math.round(t.mastery * 100)}%</td>
          <td>${Math.round(ev.retention * 100)}%</td>
          <td>${ev.days_to_exam}d</td>
          <td class="muted">${ev.explanation}</td>
        </tr>
      `;
    })
    .join("");
}

function renderKnowledgeGraph() {
  const svg = el("kg-svg");
  const kg = currentState.knowledge_graph;
  const evalMap = Object.fromEntries(currentState.evaluations.map((e) => [e.topic_id, e]));

  const byLayer = {};
  kg.nodes.forEach((n) => {
    byLayer[n.layer] = byLayer[n.layer] || [];
    byLayer[n.layer].push(n);
  });

  const layers = Object.keys(byLayer).map(Number).sort((a, b) => a - b);
  const maxLayer = Math.max(1, layers.length - 1);
  const pos = {};

  layers.forEach((layer) => {
    const items = byLayer[layer];
    const x = 110 + (layer / maxLayer) * 630;
    items.forEach((n, idx) => {
      const y = ((idx + 1) / (items.length + 1)) * 370 + 15;
      pos[n.id] = { x, y };
    });
  });

  let markup = `
    <defs>
      <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
      </marker>
    </defs>
  `;

  kg.edges.forEach((edge) => {
    const a = pos[edge.source];
    const b = pos[edge.target];
    if (!a || !b) return;
    markup += `<line x1="${a.x + 68}" y1="${a.y}" x2="${b.x - 74}" y2="${b.y}" stroke="#475569" stroke-width="2" marker-end="url(#arrow)" />`;
  });

  kg.nodes.forEach((n) => {
    const p = pos[n.id];
    const ev = evalMap[n.id];
    let fill = "#0ea5e9";
    if (!n.prerequisites_met) fill = "#475569";
    else if (ev && (ev.status === "Critical" || ev.status === "At Risk")) fill = "#ef4444";
    else if (ev && ev.status === "Mastered") fill = "#10b981";

    const shortTitle = n.title.length > 20 ? n.title.slice(0, 19) + "…" : n.title;
    markup += `
      <g style="cursor:pointer" onclick="selectGraphTopic(${n.id})">
        <rect x="${p.x - 70}" y="${p.y - 22}" width="140" height="44" rx="10" fill="#1e293b" stroke="${fill}" stroke-width="2.5"></rect>
        <text x="${p.x}" y="${p.y - 3}" text-anchor="middle" fill="#f1f5f9" font-size="11" font-weight="600">${shortTitle}</text>
        <text x="${p.x}" y="${p.y + 13}" text-anchor="middle" fill="#94a3b8" font-size="10">Mastery ${Math.round(n.mastery * 100)}%</text>
      </g>
    `;
  });

  svg.innerHTML = markup;
}

function selectGraphTopic(topicId) {
  selectedTopicId = topicId;
  loadForgettingCurve(topicId);
}

async function loadForgettingCurve(topicId) {
  const res = await fetch(`/api/forgetting-curve/${topicId}`);
  if (!res.ok) return;
  const data = await res.json();
  el("curve-subtitle").textContent = `${data.topic_title} (Stability S = ${data.stability_days} days)`;
  el("curve-meta").innerHTML = `
    <span class="tag">R(t) = e^(-t / ${data.stability_days})</span>
    <span class="tag tag-accent">Day 3: ${data.series[3]?.retention ?? "--"}%</span>
    <span class="tag">Day 7: ${data.series[7]?.retention ?? "--"}%</span>
  `;
  drawCurveCanvas(data.series);
}

function drawCurveCanvas(series) {
  const canvas = el("curve-canvas");
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const padL = 42, padR = 18, padT = 20, padB = 30;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  ctx.strokeStyle = "#1e293b";
  ctx.lineWidth = 1;
  [0, 25, 50, 75, 100].forEach((pct) => {
    const y = padT + plotH * (1 - pct / 100);
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(w - padR, y);
    ctx.stroke();
    ctx.fillStyle = "#94a3b8";
    ctx.font = "11px Segoe UI";
    ctx.fillText(`${pct}%`, 6, y + 4);
  });

  // 50% recall threshold line
  const y50 = padT + plotH * 0.5;
  ctx.strokeStyle = "rgba(239, 68, 68, 0.5)";
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(padL, y50);
  ctx.lineTo(w - padR, y50);
  ctx.stroke();
  ctx.setLineDash([]);

  // Retention curve
  ctx.strokeStyle = "#06b6d4";
  ctx.lineWidth = 3;
  ctx.beginPath();
  series.forEach((pt, idx) => {
    const x = padL + (pt.day / 14) * plotW;
    const y = padT + plotH * (1 - pt.retention / 100);
    if (idx === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  ctx.fillStyle = "#94a3b8";
  [0, 3, 7, 10, 14].forEach((d) => {
    const x = padL + (d / 14) * plotW;
    ctx.fillText(`D${d}`, x - 7, h - 10);
  });
}

async function loadQuizzes() {
  const topicId = el("quiz-topic-filter").value;
  const url = topicId && topicId !== "0" ? `/api/quizzes?topic_id=${topicId}` : "/api/quizzes";
  const res = await fetch(url);
  const data = await res.json();
  const box = el("quiz-box");

  if (!data.questions.length) {
    box.innerHTML = `<div class="empty-state">No quiz questions available for this filter.</div>`;
    return;
  }

  box.innerHTML = data.questions
    .slice(0, 4)
    .map(
      (q) => `
      <div class="quiz-question-card">
        <div class="schedule-meta" style="margin-top:0">
          <span class="tag">${q.subject_name}</span>
          <span>${q.topic_title}</span>
          <span>&bull; Diff ${q.difficulty}/5</span>
        </div>
        <strong>${q.question}</strong>
        <div class="quiz-options">
          ${q.options
            .map(
              (opt, idx) =>
                `<button class="quiz-opt-btn" onclick="submitQuiz(${q.id}, ${idx})">${String.fromCharCode(65 + idx)}. ${opt}</button>`
            )
            .join("")}
        </div>
      </div>
    `
    )
    .join("");
}

async function submitQuiz(questionId, selectedIndex) {
  const confidence = el("quiz-confidence").value;
  const res = await fetch("/api/quiz/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question_id: questionId,
      selected_index: selectedIndex,
      confidence,
    }),
  });
  const data = await res.json();
  if (!res.ok) return;

  const u = data.learning_update;
  selectedTopicId = u.topic_id;
  el("quiz-feedback").classList.remove("empty-state");
  el("quiz-feedback").innerHTML = `
    <div style="margin-bottom:10px;">
      <span class="badge ${data.is_correct ? "badge-mastered" : "badge-critical"}">
        ${data.is_correct ? "Correct Answer" : "Needs Review"} (Recorded Score: ${data.score_recorded}%)
      </span>
    </div>
    <p><strong>Explanation:</strong> ${data.explanation}</p>
    <hr class="divider" />
    <p><strong>Bayesian &amp; SM-2 Agent Update (${u.topic_title}):</strong></p>
    <ul style="margin:8px 0 0 18px;font-size:0.88rem;color:#cbd5e1;">
      <li>Mastery Belief: <strong>${u.previous_mastery}% &rarr; ${u.new_mastery}%</strong></li>
      <li>Memory Stability (S): <strong>${u.previous_stability}d &rarr; ${u.new_stability}d</strong></li>
      <li>SM-2 Ease Factor: <strong>${u.new_ease_factor}</strong> (Streak: ${u.repetitions})</li>
      <li>Next Optimal Review Date: <strong>${u.next_review}</strong></li>
    </ul>
  `;
  await fetchState();
}

function renderLogs() {
  const list = el("logs-list");
  if (!currentState.recent_logs.length) {
    list.innerHTML = `<div class="empty-state">No study events logged yet.</div>`;
    return;
  }
  list.innerHTML = currentState.recent_logs
    .map(
      (l) => `
      <div class="log-item">
        <div style="display:flex;justify-content:space-between;">
          <strong>${l.topic_title} (${l.subject_name})</strong>
          <span class="tag">${l.event_type.toUpperCase()}</span>
        </div>
        <div class="muted">
          Score: ${Math.round(l.score * 100)}% &bull; Mastery: ${Math.round(l.previous_mastery * 100)}% &rarr; ${Math.round(l.new_mastery * 100)}% &bull; ${l.timestamp}
        </div>
      </div>
    `
    )
    .join("");
}

async function sendCoachMessage(message) {
  const hist = el("chat-history");
  hist.innerHTML += `<div class="chat-msg msg-user">${message}</div>`;
  const p = getPerceptionParams();
  const res = await fetch("/api/coach", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, hours: p.hours, energy: p.energy, mode: p.mode }),
  });
  const data = await res.json();
  hist.innerHTML += `<div class="chat-msg msg-agent"><strong>StudyMind Coach [${data.intent}]:</strong>\n${data.reply}</div>`;
  hist.scrollTop = hist.scrollHeight;

  if (data.suggested_perception) {
    if (data.suggested_perception.energy_level) {
      el("input-energy").value = data.suggested_perception.energy_level;
    }
    if (data.suggested_perception.available_hours) {
      el("input-hours").value = data.suggested_perception.available_hours;
      el("hours-val").textContent = `${data.suggested_perception.available_hours}h`;
    }
    if (data.suggested_perception.study_mode) {
      el("input-mode").value = data.suggested_perception.study_mode;
    }
    showToast("Agent automatically adapted sensor parameters based on your message.");
    await fetchState();
  }
}

document.addEventListener("DOMContentLoaded", () => {
  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      el(btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "tab-quiz") loadQuizzes();
    });
  });

  // Sensors listeners
  el("input-hours").addEventListener("input", (e) => {
    el("hours-val").textContent = `${parseFloat(e.target.value).toFixed(1)}h`;
    fetchState();
  });
  ["input-energy", "input-mode", "input-subject"].forEach((id) => {
    el(id).addEventListener("change", fetchState);
  });

  el("quiz-topic-filter").addEventListener("change", loadQuizzes);

  // Coach chat
  el("coach-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const msg = el("coach-input").value.trim();
    if (!msg) return;
    el("coach-input").value = "";
    sendCoachMessage(msg);
  });
  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => sendCoachMessage(chip.dataset.prompt));
  });

  // Add Subject
  el("form-subject").addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/subjects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: el("subj-name").value,
        code: el("subj-code").value,
        exam_date: el("subj-date").value,
      }),
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message);
      e.target.reset();
      await fetchState();
    } else {
      showToast(data.error || "Failed to add subject");
    }
  });

  // Add Topic
  el("form-topic").addEventListener("submit", async (e) => {
    e.preventDefault();
    const prereqVal = el("topic-prereq").value;
    const res = await fetch("/api/topics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        subject_id: parseInt(el("topic-subj").value, 10),
        title: el("topic-title").value,
        difficulty: parseInt(el("topic-diff").value, 10),
        estimated_hours: parseFloat(el("topic-hours").value),
        mastery: parseFloat(el("topic-mastery").value),
        prereq_ids: prereqVal ? [parseInt(prereqVal, 10)] : [],
      }),
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message);
      e.target.reset();
      await fetchState();
    } else {
      showToast(data.error || "Failed to add topic");
    }
  });

  // Reset demo
  el("btn-reset").addEventListener("click", async () => {
    await fetch("/api/reset", { method: "POST" });
    showToast("Demo curriculum reset!");
    selectedTopicId = null;
    await fetchState();
  });

  fetchState();
});
