const state = { papers: [], selected: new Set(), currentSource: null, busy: false };
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const escapeHtml = (value = "") => String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try { message = (await response.json()).detail || message; } catch {}
    throw new Error(message);
  }
  if (response.status === 204) return null;
  return response.json();
}

function notify(message, tone = "") {
  const toast = $("#toast");
  toast.textContent = message;
  toast.className = `toast show ${tone}`;
  clearTimeout(notify.timer);
  notify.timer = setTimeout(() => toast.className = "toast", 3200);
}

function formatDate(value) {
  return new Date(`${value.replace(" ", "T")}Z`).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function renderPapers() {
  const query = $("#library-search").value.trim().toLowerCase();
  const papers = state.papers.filter(paper => `${paper.title} ${paper.filename}`.toLowerCase().includes(query));
  $("#nav-paper-count").textContent = state.papers.length;
  $("#stat-papers").textContent = state.papers.length;
  $("#stat-pages").textContent = state.papers.reduce((sum, paper) => sum + (paper.indexed_pages || 0), 0).toLocaleString();
  $("#stat-ready").textContent = state.papers.filter(paper => paper.status === "ready").length;
  $("#paper-count-label").textContent = state.papers.length;
  $("#library-subtitle").textContent = `${state.papers.length} ${state.papers.length === 1 ? "paper" : "papers"} · Private collection`;
  $("#empty-state").hidden = state.papers.length > 0;
  $("#upload-drop").hidden = state.papers.length === 0;
  $("#paper-list").innerHTML = papers.map(paper => `
    <article class="paper-row ${state.selected.has(paper.id) ? "is-selected" : ""}" data-paper="${paper.id}">
      <label class="paper-check-wrap" title="Select paper"><input class="paper-check" type="checkbox" data-select="${paper.id}" ${state.selected.has(paper.id) ? "checked" : ""}/><span class="custom-check"></span></label>
      <div class="paper-cover"><span>▤</span><i>PDF</i></div>
      <div class="paper-meta"><div class="paper-title-line"><button class="paper-title" data-open="${paper.id}">${escapeHtml(paper.title)}</button><span class="${paper.status === "needs_ocr" ? "missing-tag" : "ready-tag"}">${paper.status === "needs_ocr" ? "Needs OCR" : "Ready"}</span></div><div class="paper-details"><span>${escapeHtml(paper.filename)}</span><b>·</b><span>${paper.page_count} pages</span><b>·</b><span>Added ${formatDate(paper.created_at)}</span></div></div>
      <div class="paper-actions"><button class="paper-action" data-summary="${paper.id}" title="Generate paper summary">✧ <span>Summary</span></button><button class="paper-action icon-only" data-delete="${paper.id}" title="Remove paper">···</button></div>
    </article>`).join("");
  updateSelection();
}

function updateSelection() {
  const selected = state.papers.filter(paper => state.selected.has(paper.id));
  $("#selected-count").textContent = `${selected.length} ${selected.length === 1 ? "paper" : "papers"} selected`;
  $("#chat-source-label").textContent = selected.length ? selected.map(p => p.title).join(", ") : "Select papers in your library";
  $("#compare-selection").innerHTML = selected.map(paper => `<span class="selected-chip">${escapeHtml(paper.title)}<button type="button" data-unselect="${paper.id}" aria-label="Remove ${escapeHtml(paper.title)}">×</button></span>`).join("") || `<span class="muted">No papers selected yet</span>`;
  $("#compare-count-hint").textContent = selected.length < 2 ? `Select ${2 - selected.length} more paper${selected.length === 1 ? "" : "s"} to compare.` : `${selected.length} papers selected and ready.`;
  $("#compare-submit").disabled = selected.length < 2;
}

function setView(name) {
  $$(".view").forEach(view => view.classList.toggle("active", view.id === `view-${name}`));
  $$(".nav-item").forEach(button => button.classList.toggle("active", button.dataset.view === name));
  $("#breadcrumb-current").textContent = ({ library: "Library", ask: "Ask papers", compare: "Compare" })[name];
  if (name === "ask" && state.papers.length && state.selected.size === 0) {
    state.selected.add(state.papers[0].id);
    renderPapers();
  }
}

async function loadPapers() {
  try {
    state.papers = await api("/api/papers");
    state.selected = new Set([...state.selected].filter(id => state.papers.some(paper => paper.id === id)));
    if (!state.selected.size && state.papers.length) state.selected.add(state.papers[0].id);
    renderPapers();
  } catch (error) { notify(error.message, "error"); }
}

async function uploadFiles(files) {
  const pdfs = [...files].filter(file => file.name.toLowerCase().endsWith(".pdf"));
  if (!pdfs.length) return notify("Choose a PDF file to add.", "error");
  for (const file of pdfs) {
    $("#upload-message").textContent = `Adding ${file.name}…`;
    const body = new FormData(); body.append("file", file);
    try {
      const paper = await api("/api/papers", { method: "POST", body });
      if (paper.duplicate) notify(`${paper.title} is already in your library.`);
      else if (paper.needs_ocr) notify(`${paper.title} has no selectable text; OCR is not enabled yet.`, "error");
      else notify(`Added ${paper.title} — ${paper.text_pages} pages indexed.`);
      state.selected.add(paper.id);
    } catch (error) { notify(`${file.name}: ${error.message}`, "error"); }
  }
  $("#upload-message").textContent = "";
  $("#file-input").value = "";
  await loadPapers();
}

function citationButton(citation) {
  return `<button class="citation-ref" data-citation="${escapeHtml(citation.id)}">${escapeHtml(citation.title)}, p. ${citation.page_number} <span>↗</span></button>`;
}

function renderAnswer(data, question) {
  const citations = new Map(data.citations.map(item => [item.id, item]));
  const claims = data.claims.map(claim => `
    <div class="answer-claim"><p>${escapeHtml(claim.text)}</p><div class="claim-citations">${claim.evidence_ids.map(id => citations.has(id) ? citationButton(citations.get(id)) : "").join("")}</div></div>`).join("");
  const evidenceOnly = !claims && data.citations.length ? `<p class="answer-note">${escapeHtml(data.message || "Review these retrieved passages; they may be relevant but do not fully answer the question.")}</p>` : "";
  const status = data.retrieval.provider === "extractive" ? `<div class="mode-note">Showing extractive evidence snippets. Configure a model in <code>.env</code> for synthesized answers.</div>` : "";
  return `<article class="message assistant-message"><div class="assistant-avatar">✳</div><div class="message-content"><div class="message-byline"><strong>ScholarMind</strong><span>${data.status === "answered" ? "Evidence-backed response" : "Evidence check"}</span></div>${data.status === "insufficient_evidence" ? `<div class="insufficient-note">${escapeHtml(data.message)}</div>` : ""}${claims || evidenceOnly}${status}<div class="retrieval-foot">${data.retrieval.candidate_count} passages retrieved · ${escapeHtml(data.retrieval.method || "")}</div></div></article>`;
}

async function askQuestion(question) {
  if (!state.selected.size) return notify("Select at least one paper in your library first.", "error");
  const container = $("#chat-messages");
  if ($(".welcome-card")) container.innerHTML = "";
  container.insertAdjacentHTML("beforeend", `<article class="message user-message"><div class="message-content"><div class="message-byline"><strong>You</strong><span>Just now</span></div><p>${escapeHtml(question)}</p></div><div class="user-avatar">R</div></article><div class="loading-message" id="chat-loading"><span class="loader"></span> Finding relevant passages…</div>`);
  $("#chat-question").value = "";
  container.scrollTop = container.scrollHeight;
  try {
    const data = await api("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, paper_ids: [...state.selected] }) });
    state.lastCitations = new Map(data.citations.map(item => [item.id, item]));
    $("#chat-loading")?.remove();
    container.insertAdjacentHTML("beforeend", renderAnswer(data, question));
  } catch (error) {
    $("#chat-loading")?.remove();
    container.insertAdjacentHTML("beforeend", `<div class="insufficient-note">${escapeHtml(error.message)}</div>`);
  }
  container.scrollTop = container.scrollHeight;
}

async function showCitation(citationId) {
  const citation = state.lastCitations?.get(citationId);
  if (!citation) return;
  state.currentSource = citation;
  $("#source-detail").hidden = false;
  $(".evidence-placeholder").hidden = true;
  $("#source-detail").innerHTML = `<div class="source-paper-title">${escapeHtml(citation.title)}</div><div class="source-page-label">PAGE ${citation.page_number}</div><blockquote>${escapeHtml(citation.excerpt)}</blockquote><a class="source-open-link" href="/api/papers/${encodeURIComponent(citation.paper_id)}/file#page=${citation.page_number}" target="_blank" rel="noopener">Open original PDF at page ${citation.page_number} ↗</a><iframe class="pdf-frame" src="/api/papers/${encodeURIComponent(citation.paper_id)}/file#page=${citation.page_number}&view=FitH" title="${escapeHtml(citation.title)} page ${citation.page_number}"></iframe>`;
  $("#evidence-panel").classList.remove("collapsed");
}

async function runSummary(paperId) {
  setView("compare");
  const paper = state.papers.find(item => item.id === paperId);
  notify(`Preparing evidence summary for ${paper?.title || "paper"}…`);
  try {
    const data = await api(`/api/summaries/${encodeURIComponent(paperId)}`, { method: "POST" });
    const claims = data.sections.map(section => `<section class="summary-section"><h3>${escapeHtml(section.section)}</h3>${section.claims.length ? section.claims.map(claim => `<p>${escapeHtml(claim.text)} ${claim.evidence_ids.map(id => { const citation = data.citations.find(item => item.id === id); return citation ? citationButton(citation) : ""; }).join("")}</p>`).join("") : `<p class="not-found">Not found in the extracted passages.</p>`}</section>`).join("");
    $("#compare-results").innerHTML = `<div class="summary-result"><div class="result-heading"><div><span class="eyebrow">EVIDENCE SUMMARY</span><h2>${escapeHtml(data.paper.title)}</h2></div><button class="icon-button" id="close-result">×</button></div>${claims}<p class="summary-footnote">This summary reflects extracted, searchable text. Verify each cited passage in the source PDF.</p></div>`;
    state.lastCitations = new Map(data.citations.map(item => [item.id, item]));
    $("#compare-results").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) { notify(error.message, "error"); }
}

async function comparePapers() {
  const paperIds = [...state.selected];
  if (paperIds.length < 2) return;
  const button = $("#compare-submit"); button.disabled = true; button.innerHTML = `<span class="loader small"></span> Comparing…`;
  try {
    const data = await api("/api/compare", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ paper_ids: paperIds, focus: $("#compare-focus").value }) });
    state.lastCitations = new Map(data.citations.map(item => [item.id, item]));
    const rows = data.papers.map(item => `<article class="comparison-paper"><div class="comparison-paper-head"><span class="paper-cover small-cover">▤</span><div><h3>${escapeHtml(item.paper.title)}</h3><span>${item.paper.page_count} pages</span></div><span class="${item.status === "not_found" ? "missing-tag" : "ready-tag"}">${item.status === "not_found" ? "No passages found" : `${item.evidence.length} passages`}</span></div>${item.evidence.length ? item.evidence.map(evidence => `<div class="comparison-evidence"><span class="page-marker">p. ${evidence.page_number}</span><p>${escapeHtml(evidence.excerpt)}</p><button class="citation-ref" data-citation="${escapeHtml(evidence.id)}">View source ↗</button></div>`).join("") : `<p class="not-found">No matching evidence retrieved for this paper and focus.</p>`}</article>`).join("");
    const synthesis = data.synthesis.length ? `<div class="synthesis-card"><span class="eyebrow">CROSS-PAPER SYNTHESIS</span>${data.synthesis.map(claim => `<p>${escapeHtml(claim.text)} ${claim.evidence_ids.map(id => { const citation = data.citations.find(item => item.id === id); return citation ? citationButton(citation) : ""; }).join("")}</p>`).join("")}</div>` : `<div class="synthesis-card"><span class="eyebrow">SYNTHESIS</span><p>Evidence is shown paper by paper. Configure a model in <code>.env</code> to generate a cited cross-paper synthesis.</p></div>`;
    $("#compare-results").innerHTML = `<div class="result-heading"><div><span class="eyebrow">EVIDENCE COMPARISON</span><h2>${escapeHtml(data.focus)}</h2></div><span class="result-count">${data.retrieval.candidate_count} passages</span></div><p class="comparison-caveat">${escapeHtml(data.message)}</p><div class="comparison-grid">${rows}</div>${synthesis}`;
    $("#compare-results").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) { notify(error.message, "error"); }
  finally { button.disabled = state.selected.size < 2; button.innerHTML = `Build comparison <span>→</span>`; }
}

document.addEventListener("click", async event => {
  const nav = event.target.closest("[data-view]");
  if (nav) return setView(nav.dataset.view);
  const check = event.target.closest("[data-select]");
  if (check) { const id = check.dataset.select; check.checked ? state.selected.add(id) : state.selected.delete(id); renderPapers(); return; }
  const unselect = event.target.closest("[data-unselect]");
  if (unselect) { state.selected.delete(unselect.dataset.unselect); renderPapers(); return; }
  const open = event.target.closest("[data-open]");
  if (open) { const paper = state.papers.find(item => item.id === open.dataset.open); if (paper) { state.selected = new Set([paper.id]); renderPapers(); setView("ask"); showPaperSource(paper); } return; }
  const summary = event.target.closest("[data-summary]");
  if (summary) return runSummary(summary.dataset.summary);
  const citation = event.target.closest("[data-citation]");
  if (citation) return showCitation(citation.dataset.citation);
  const remove = event.target.closest("[data-delete]");
  if (remove) {
    const paper = state.papers.find(item => item.id === remove.dataset.delete);
    if (!confirm(`Remove “${paper?.title || "this paper"}” and its indexed passages?`)) return;
    try { await api(`/api/papers/${encodeURIComponent(remove.dataset.delete)}`, { method: "DELETE" }); state.selected.delete(remove.dataset.delete); await loadPapers(); notify("Paper removed from your library."); }
    catch (error) { notify(error.message, "error"); }
    return;
  }
  if (event.target.closest("#upload-trigger, #upload-trigger-main, #empty-upload, #browse-files")) $("#file-input").click();
  if (event.target.closest("#select-all")) { state.papers.forEach(paper => state.selected.add(paper.id)); renderPapers(); }
  if (event.target.closest("#clear-chat")) $("#chat-messages").innerHTML = `<div class="welcome-card"><div class="welcome-icon">✳</div><span class="eyebrow">A GOOD PLACE TO START</span><h2>What are you researching?</h2><p>Ask a question across your selected papers. Each answer will show the passages that support it.</p></div>`;
  if (event.target.closest("#close-evidence")) { $("#evidence-panel").classList.toggle("collapsed"); }
  if (event.target.closest("#close-result")) $("#compare-results").innerHTML = "";
  const suggestion = event.target.closest("[data-question]");
  if (suggestion) askQuestion(suggestion.dataset.question);
});

function showPaperSource(paper) {
  $("#source-detail").hidden = false;
  $(".evidence-placeholder").hidden = true;
  $("#evidence-panel").classList.remove("collapsed");
  $("#source-detail").innerHTML = `<div class="source-paper-title">${escapeHtml(paper.title)}</div><div class="source-page-label">FULL PAPER · ${paper.page_count} PAGES</div><a class="source-open-link" href="/api/papers/${encodeURIComponent(paper.id)}/file" target="_blank" rel="noopener">Open original PDF ↗</a><iframe class="pdf-frame full-pdf" src="/api/papers/${encodeURIComponent(paper.id)}/file#page=1&view=FitH" title="${escapeHtml(paper.title)}"></iframe>`;
}

document.addEventListener("change", event => {
  if (event.target.id === "file-input") uploadFiles(event.target.files);
});
$("#library-search").addEventListener("input", renderPapers);
$("#chat-form").addEventListener("submit", event => { event.preventDefault(); const question = $("#chat-question").value.trim(); if (question) askQuestion(question); });
$("#compare-form").addEventListener("submit", event => { event.preventDefault(); comparePapers(); });
$("#upload-drop").addEventListener("dragover", event => { event.preventDefault(); event.currentTarget.classList.add("drag-over"); });
$("#upload-drop").addEventListener("dragleave", event => event.currentTarget.classList.remove("drag-over"));
$("#upload-drop").addEventListener("drop", event => { event.preventDefault(); event.currentTarget.classList.remove("drag-over"); uploadFiles(event.dataTransfer.files); });
$("#upload-drop").addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") $("#file-input").click(); });
loadPapers();
