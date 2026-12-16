/* AI Resume Analyzer — client-side interactions.
   Two pages share this file:
   - index.html:     resume upload, optional job description, recent analyses
   - dashboard.html: score, job match, skills, suggestions, history, PDF report
*/
(function () {
  "use strict";

  const MAX_FILE_BYTES = 8 * 1024 * 1024;
  const MAX_JD_CHARS = 20000;
  const ALLOWED_EXTENSIONS = ["pdf", "docx"];

  const $ = (id) => document.getElementById(id);

  // ---------------------------------------------------------------------------
  // Small helpers
  // ---------------------------------------------------------------------------

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function fileExtension(name) {
    const value = String(name || "");
    const dot = value.lastIndexOf(".");
    return dot === -1 ? "" : value.slice(dot + 1).toLowerCase();
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "0 KB";
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KB";
    return (bytes / (1024 * 1024)).toFixed(1) + " MB";
  }

  function formatDate(iso, withTime = true) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "Unknown date";
    const options = { day: "numeric", month: "short", year: "numeric" };
    if (withTime) {
      options.hour = "numeric";
      options.minute = "2-digit";
    }
    return date.toLocaleString(undefined, options);
  }

  function scoreSlug(label) {
    return String(label || "Needs work").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  }

  function scoreSlugFromTotal(total) {
    const value = Number(total) || 0;
    if (value >= 85) return "excellent";
    if (value >= 70) return "strong";
    if (value >= 55) return "developing";
    return "needs-work";
  }

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  async function api(url, options) {
    const response = await fetch(url, options || {});
    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        data = await response.json();
      } catch (_error) {
        data = null;
      }
    }
    if (!response.ok) {
      const message = (data && data.error) || "Request failed (" + response.status + "). Please try again.";
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function setButtonLoading(button, loading, loadingText) {
    if (!button) return;
    const label = button.querySelector(".btn-label");
    if (!button.dataset.idleLabel && label) button.dataset.idleLabel = label.textContent;
    button.classList.toggle("is-loading", loading);
    button.disabled = loading;
    button.setAttribute("aria-busy", loading ? "true" : "false");
    if (label) {
      label.textContent = loading ? (loadingText || "Working…") : (button.dataset.idleLabel || label.textContent);
    }
  }

  function updateCounter(textarea, output) {
    if (!textarea || !output) return;
    const count = textarea.value.length;
    output.textContent = count.toLocaleString() + " / " + MAX_JD_CHARS.toLocaleString() + " characters";
  }

  // ---------------------------------------------------------------------------
  // Index page
  // ---------------------------------------------------------------------------

  function initIndex() {
    const form = $("analyzeForm");
    if (!form) return;

    const dropzone = $("dropzone");
    const input = $("resumeInput");
    const fileCard = $("fileCard");
    const fileTypeIcon = $("fileTypeIcon");
    const fileName = $("fileName");
    const fileMeta = $("fileMeta");
    const removeFileBtn = $("removeFileBtn");
    const fileError = $("fileError");
    const formError = $("formError");
    const analyzeBtn = $("analyzeBtn");
    const resetFormBtn = $("resetFormBtn");
    const jobDescription = $("jobDescription");
    const jdCount = $("jdCount");
    const loadSampleBtn = $("loadSampleBtn");
    const recentSection = $("recentSection");
    const recentList = $("recentList");

    let selectedFile = null;

    function showFileError(message) {
      fileError.textContent = message || "";
      fileError.hidden = !message;
    }

    function showFormError(message) {
      formError.textContent = message || "";
      formError.hidden = !message;
    }

    function clearFile() {
      selectedFile = null;
      input.value = "";
      fileCard.hidden = true;
      dropzone.hidden = false;
      showFileError("");
    }

    function acceptFile(file) {
      showFileError("");
      showFormError("");
      if (!file) return;

      const extension = fileExtension(file.name);
      if (!ALLOWED_EXTENSIONS.includes(extension)) {
        clearFile();
        showFileError("Unsupported file type. Please upload a PDF or DOCX file.");
        return;
      }
      if (file.size === 0) {
        clearFile();
        showFileError("This file is empty. Please upload a resume that contains text.");
        return;
      }
      if (file.size > MAX_FILE_BYTES) {
        clearFile();
        showFileError("This file is larger than 8 MB. Please upload a smaller PDF or DOCX file.");
        return;
      }

      selectedFile = file;
      fileTypeIcon.textContent = extension.toUpperCase();
      fileTypeIcon.className = "file-type " + extension;
      fileName.textContent = file.name;
      fileMeta.textContent = extension.toUpperCase() + " · " + formatBytes(file.size) + " · Ready to analyze";
      dropzone.hidden = true;
      fileCard.hidden = false;
    }

    dropzone.addEventListener("click", () => input.click());
    dropzone.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        input.click();
      }
    });
    input.addEventListener("change", () => {
      if (input.files && input.files[0]) acceptFile(input.files[0]);
    });
    removeFileBtn.addEventListener("click", () => {
      clearFile();
      dropzone.focus();
    });

    ["dragenter", "dragover"].forEach((eventName) => {
      dropzone.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
        dropzone.classList.add("is-dragover");
      });
    });
    ["dragleave", "dragend"].forEach((eventName) => {
      dropzone.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
        dropzone.classList.remove("is-dragover");
      });
    });
    dropzone.addEventListener("drop", (event) => {
      event.preventDefault();
      event.stopPropagation();
      dropzone.classList.remove("is-dragover");
      const files = event.dataTransfer && event.dataTransfer.files;
      if (files && files.length > 0) acceptFile(files[0]);
    });
    // Stop the browser from opening a file dropped just outside the dropzone.
    ["dragover", "drop"].forEach((eventName) => {
      window.addEventListener(eventName, (event) => event.preventDefault());
    });

    jobDescription.addEventListener("input", () => updateCounter(jobDescription, jdCount));
    updateCounter(jobDescription, jdCount);

    loadSampleBtn.addEventListener("click", async () => {
      showFormError("");
      const original = loadSampleBtn.textContent;
      loadSampleBtn.disabled = true;
      loadSampleBtn.textContent = "Loading…";
      try {
        const sample = await api("/api/sample/job-description");
        jobDescription.value = sample.text || "";
        updateCounter(jobDescription, jdCount);
        jobDescription.focus();
      } catch (error) {
        showFormError(error.message || "Could not load the sample job description.");
      } finally {
        loadSampleBtn.disabled = false;
        loadSampleBtn.textContent = original;
      }
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      showFormError("");
      showFileError("");

      if (!selectedFile) {
        showFileError("Please choose a PDF or DOCX resume to analyze.");
        dropzone.focus();
        return;
      }
      if (!ALLOWED_EXTENSIONS.includes(fileExtension(selectedFile.name))) {
        showFileError("Unsupported file type. Please upload a PDF or DOCX file.");
        return;
      }
      if (selectedFile.size === 0) {
        showFileError("This file is empty. Please upload a resume that contains text.");
        return;
      }
      if (selectedFile.size > MAX_FILE_BYTES) {
        showFileError("This file is larger than 8 MB. Please upload a smaller PDF or DOCX file.");
        return;
      }
      const jd = jobDescription.value.trim();
      if (jd.length > MAX_JD_CHARS) {
        showFormError("Job description is too long. Keep it under 20,000 characters.");
        return;
      }

      const body = new FormData();
      body.append("resume", selectedFile, selectedFile.name);
      body.append("job_description", jd);

      setButtonLoading(analyzeBtn, true, "Analyzing…");
      try {
        const analysis = await api("/api/analyze", { method: "POST", body });
        window.location.href = "/dashboard?id=" + encodeURIComponent(analysis.id);
      } catch (error) {
        showFormError(error.message || "Something went wrong while analyzing this resume. Please try again.");
        formError.scrollIntoView({ behavior: "smooth", block: "center" });
        setButtonLoading(analyzeBtn, false);
      }
    });

    resetFormBtn.addEventListener("click", () => {
      form.reset();
      clearFile();
      showFormError("");
      updateCounter(jobDescription, jdCount);
      dropzone.focus();
    });

    // Recent analyses (last three) on the landing page.
    api("/api/history?limit=3")
      .then((data) => {
        const rows = (data && data.analyses) || [];
        if (!rows.length) return;
        clearNode(recentList);
        rows.forEach((row) => recentList.appendChild(buildRecentCard(row)));
        recentSection.hidden = false;
      })
      .catch(() => {
        // A history failure must not block the upload form.
      });
  }

  function fileBadge(type) {
    const extension = String(type || "").toLowerCase() === "docx" ? "docx" : "pdf";
    return el("span", "file-type " + extension, extension.toUpperCase());
  }

  function buildRecentCard(row) {
    const link = el("a", "recent-card");
    link.href = "/dashboard?id=" + encodeURIComponent(row.id);
    link.appendChild(fileBadge(row.file_type));

    const info = el("div", "recent-info");
    info.appendChild(el("p", "recent-name", row.filename || "resume"));
    let meta = formatDate(row.created_at, false) + " · " + (row.skill_count || 0) + " skills";
    if (row.job_match !== null && row.job_match !== undefined) meta += " · " + row.job_match + "% match";
    info.appendChild(el("p", "recent-meta", meta));
    link.appendChild(info);

    const badge = el("span", "score-badge " + scoreSlugFromTotal(row.resume_score), row.resume_score + "/100");
    badge.setAttribute("aria-label", "Resume score " + row.resume_score + " out of 100");
    link.appendChild(badge);
    return link;
  }

  // ---------------------------------------------------------------------------
  // Dashboard page
  // ---------------------------------------------------------------------------

  function initDashboard() {
    if (!$("dashContent")) return;

    const state = {
      currentId: null,
      currentAnalysis: null,
      rows: [],
      requestSeq: 0,
      toastTimer: null,
    };

    const nodes = {
      title: $("dashTitle"),
      meta: $("dashMeta"),
      fileName: $("fileName"),
      analysisDate: $("analysisDate"),
      scoreMeta: $("scoreMeta"),
      actions: $("dashActions"),
      resetViewBtn: $("resetViewBtn"),
      viewPdfBtn: $("viewPdfBtn"),
      downloadPdfBtn: $("downloadPdfBtn"),
      loading: $("dashLoading"),
      error: $("dashError"),
      errorText: $("dashErrorText"),
      retryBtn: $("retryBtn"),
      empty: $("dashEmpty"),
      emptyTitle: $("emptyTitle"),
      emptyText: $("emptyText"),
      content: $("dashContent"),
      scoreLabel: $("scoreLabel"),
      scoreRing: $("scoreRing"),
      scoreNumber: $("scoreNumber"),
      scoreSummary: $("scoreSummary"),
      breakdownList: $("breakdownList"),
      jobBadge: $("jobBadge"),
      jobEmpty: $("jobEmpty"),
      jobEmptyForm: $("jobEmptyForm"),
      jobInputEmpty: $("jobInputEmpty"),
      jobResult: $("jobResult"),
      jobPercent: $("jobPercent"),
      jobHeadline: $("jobHeadline"),
      jobCounts: $("jobCounts"),
      jobProgress: $("jobProgress"),
      jobProgressBar: $("jobProgressBar"),
      jobNote: $("jobNote"),
      matchedTitle: $("matchedTitle"),
      matchedCount: $("matchedCount"),
      matchedChips: $("matchedChips"),
      missingTitle: $("missingTitle"),
      missingCount: $("missingCount"),
      missingChips: $("missingChips"),
      jobEditor: $("jobEditor"),
      jobEditForm: $("jobEditForm"),
      jobInputEdit: $("jobInputEdit"),
      skillsCountBadge: $("skillsCountBadge"),
      skillsSummary: $("skillsSummary"),
      skillsGroups: $("skillsGroups"),
      missingSkillsTitle: $("missingSkillsTitle"),
      missingSkillsBadge: $("missingSkillsBadge"),
      missingPlaceholder: $("missingPlaceholder"),
      goToJobBtn: $("goToJobBtn"),
      missingList: $("missingList"),
      suggestionsCount: $("suggestionsCount"),
      suggestionsList: $("suggestionsList"),
      educationDetails: $("educationDetails"),
      educationEmpty: $("educationEmpty"),
      certDetails: $("certDetails"),
      certEmpty: $("certEmpty"),
      expCount: $("expCount"),
      expDuration: $("expDuration"),
      projCount: $("projCount"),
      experienceList: $("experienceList"),
      experienceEmpty: $("experienceEmpty"),
      projectList: $("projectList"),
      projectEmpty: $("projectEmpty"),
      formatScoreBadge: $("formatScoreBadge"),
      formatChecks: $("formatChecks"),
      copyTextBtn: $("copyTextBtn"),
      extractedText: $("extractedText"),
      historyList: $("historyList"),
      historyEmpty: $("historyEmpty"),
      historyStats: $("historyStats"),
      clearHistoryBtn: $("clearHistoryBtn"),
      toast: $("toast"),
      jobMatchCard: $("jobMatchCard"),
      jobInputEmptyCount: document.querySelector('[data-count-for="jobInputEmpty"]'),
      jobInputEditCount: document.querySelector('[data-count-for="jobInputEdit"]'),
    };

    const missingPlaceholderTitle = nodes.missingPlaceholder.querySelector("h3");
    const missingPlaceholderText = nodes.missingPlaceholder.querySelector("p");
    const defaultMissingTitle = missingPlaceholderTitle ? missingPlaceholderTitle.textContent : "";
    const defaultMissingText = missingPlaceholderText ? missingPlaceholderText.textContent : "";
    const defaultEmptyTitle = nodes.emptyTitle ? nodes.emptyTitle.textContent : "";
    const defaultEmptyText = nodes.emptyText ? nodes.emptyText.textContent : "";

    // -------------------------------------------------------------------------
    // Toast, URL, and view states
    // -------------------------------------------------------------------------

    function showToast(message, isError) {
      if (!nodes.toast) return;
      window.clearTimeout(state.toastTimer);
      nodes.toast.textContent = message;
      nodes.toast.className = "toast" + (isError ? " toast-error" : "");
      nodes.toast.hidden = false;
      state.toastTimer = window.setTimeout(() => {
        nodes.toast.hidden = true;
      }, 3200);
    }

    function setUrl(id, mode) {
      const url = id ? "/dashboard?id=" + encodeURIComponent(id) : "/dashboard";
      if (mode === "push") window.history.pushState({ id: id || null }, "", url);
      else if (mode === "replace") window.history.replaceState({ id: id || null }, "", url);
    }

    function showEmpty(customMessage) {
      state.currentId = null;
      state.currentAnalysis = null;
      nodes.loading.hidden = true;
      nodes.error.hidden = true;
      nodes.content.hidden = true;
      nodes.actions.hidden = true;
      nodes.meta.hidden = true;
      nodes.empty.hidden = false;
      nodes.title.textContent = "Your dashboard";
      nodes.emptyTitle.textContent = defaultEmptyTitle;
      nodes.emptyText.textContent = customMessage || defaultEmptyText;
      setActiveHistoryRow(null);
    }

    function showLoading() {
      nodes.loading.hidden = false;
      nodes.error.hidden = true;
      nodes.empty.hidden = true;
      nodes.content.hidden = true;
      nodes.actions.hidden = true;
      nodes.meta.hidden = true;
      nodes.title.textContent = "Loading analysis…";
    }

    function showError(message) {
      nodes.loading.hidden = true;
      nodes.content.hidden = true;
      nodes.empty.hidden = true;
      nodes.error.hidden = false;
      nodes.actions.hidden = true;
      nodes.meta.hidden = true;
      nodes.title.textContent = "Your dashboard";
      nodes.errorText.textContent = message || "Something went wrong. Please try again.";
    }

    // -------------------------------------------------------------------------
    // History
    // -------------------------------------------------------------------------

    function setActiveHistoryRow(activeId) {
      nodes.historyList.querySelectorAll(".history-item").forEach((item) => {
        const active = item.dataset.id === activeId;
        item.classList.toggle("active", active);
        const open = item.querySelector(".history-open");
        if (open) open.setAttribute("aria-current", active ? "true" : "false");
      });
    }

    function renderHistory(rows, stats) {
      state.rows = rows;
      clearNode(nodes.historyList);

      const hasRows = rows.length > 0;
      nodes.historyEmpty.hidden = hasRows;
      nodes.clearHistoryBtn.hidden = !hasRows;
      nodes.historyList.hidden = !hasRows;

      if (nodes.historyStats) {
        if (hasRows && stats && stats.count) {
          nodes.historyStats.textContent =
            stats.count + (stats.count === 1 ? " saved analysis" : " saved analyses") +
            " · average score " + stats.average_score + "/100";
          nodes.historyStats.hidden = false;
        } else {
          nodes.historyStats.hidden = true;
        }
      }

      rows.forEach((row) => {
        const item = el("div", "history-item");
        item.dataset.id = row.id;

        const open = el("button", "history-open");
        open.type = "button";
        open.dataset.openId = row.id;
        open.setAttribute("aria-label", "Open analysis for " + (row.filename || "resume"));
        open.appendChild(fileBadge(row.file_type));

        const info = el("span", "history-info");
        info.appendChild(el("span", "history-name", row.filename || "resume"));
        let meta = formatDate(row.created_at, false) + " · " + (row.resume_score || 0) + "/100";
        if (row.job_match !== null && row.job_match !== undefined) meta += " · " + row.job_match + "% match";
        info.appendChild(el("span", "history-meta", meta));
        open.appendChild(info);

        const badge = el("span", "score-badge " + scoreSlugFromTotal(row.resume_score), row.resume_score || 0);
        badge.setAttribute("aria-label", "Resume score " + (row.resume_score || 0) + " out of 100");
        open.appendChild(badge);
        item.appendChild(open);

        const remove = el("button", "history-delete");
        remove.type = "button";
        remove.dataset.deleteId = row.id;
        remove.setAttribute("aria-label", "Delete analysis for " + (row.filename || "resume"));
        remove.title = "Delete this analysis";
        remove.innerHTML = '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 7h14M10 7V5.5A1.5 1.5 0 0 1 11.5 4h1A1.5 1.5 0 0 1 14 5.5V7m-6.5 0 .6 11a1.5 1.5 0 0 0 1.5 1.4h4.8a1.5 1.5 0 0 0 1.5-1.4l.6-11M10 11v5m4-5v5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        item.appendChild(remove);

        nodes.historyList.appendChild(item);
      });
      setActiveHistoryRow(state.currentId);
    }

    async function refreshHistory() {
      try {
        const data = await api("/api/history?limit=50");
        const rows = (data && data.analyses) || [];
        renderHistory(rows, data && data.stats);
        return rows;
      } catch (_error) {
        renderHistory([], null);
        return [];
      }
    }

    nodes.historyList.addEventListener("click", (event) => {
      const deleteBtn = event.target.closest(".history-delete");
      if (deleteBtn) {
        deleteAnalysis(deleteBtn.dataset.deleteId);
        return;
      }
      const openBtn = event.target.closest(".history-open");
      if (openBtn) loadAnalysis(openBtn.dataset.openId, "push");
    });

    async function deleteAnalysis(id) {
      if (!id) return;
      try {
        await api("/api/analysis/" + encodeURIComponent(id), { method: "DELETE" });
        showToast("Analysis deleted.");
        const rows = await refreshHistory();
        if (id === state.currentId) {
          if (rows.length > 0) {
            await loadAnalysis(rows[0].id, "replace");
          } else {
            setUrl(null, "replace");
            showEmpty();
          }
        }
      } catch (error) {
        showToast(error.message || "Could not delete the analysis.", true);
      }
    }

    nodes.clearHistoryBtn.addEventListener("click", async () => {
      if (!window.confirm("Clear all saved analyses? This cannot be undone.")) return;
      nodes.clearHistoryBtn.disabled = true;
      try {
        const result = await api("/api/history", { method: "DELETE" });
        showToast("Cleared " + (result.deleted || 0) + " saved " + ((result.deleted || 0) === 1 ? "analysis." : "analyses."));
        await refreshHistory();
        setUrl(null, "replace");
        showEmpty("Your saved analyses were cleared. Upload a resume to start a new analysis.");
      } catch (error) {
        showToast(error.message || "Could not clear the history.", true);
      } finally {
        nodes.clearHistoryBtn.disabled = false;
      }
    });

    // -------------------------------------------------------------------------
    // Loading and rendering one analysis
    // -------------------------------------------------------------------------

    async function loadAnalysis(id, historyMode) {
      if (!id) {
        setUrl(null, "replace");
        showEmpty();
        return;
      }

      const requestId = ++state.requestSeq;
      state.currentId = id;
      setActiveHistoryRow(id);
      setUrl(id, historyMode || "replace");
      showLoading();

      try {
        const analysis = await api("/api/analysis/" + encodeURIComponent(id));
        if (requestId !== state.requestSeq) return;
        state.currentAnalysis = analysis;
        renderAnalysis(analysis);
      } catch (error) {
        if (requestId !== state.requestSeq) return;
        showError(error.message || "We could not load this analysis. Please try again.");
      }
    }

    function renderAnalysis(analysis) {
      const score = analysis.score || {};
      const total = Number(score.total) || 0;
      const slug = scoreSlug(score.label);

      // Header
      nodes.title.textContent = "Resume analysis";
      nodes.fileName.textContent = analysis.filename || "resume";
      nodes.analysisDate.textContent = formatDate(analysis.created_at, true);
      nodes.scoreMeta.textContent = total + "/100 · " + (score.label || "Needs work");
      nodes.meta.hidden = false;
      nodes.actions.hidden = false;
      nodes.downloadPdfBtn.href = "/api/analysis/" + encodeURIComponent(analysis.id) + "/report.pdf";
      nodes.downloadPdfBtn.setAttribute("download", "resume-analysis-" + String(analysis.id).slice(0, 8) + ".pdf");
      if (nodes.viewPdfBtn) {
        nodes.viewPdfBtn.href = "/report/" + encodeURIComponent(analysis.id);
      }

      // Score ring and label
      nodes.scoreLabel.textContent = score.label || "Needs work";
      nodes.scoreLabel.className = "status-pill " + slug;
      nodes.scoreRing.className = "score-ring score-" + slug;
      nodes.scoreRing.style.setProperty("--score", String(total));
      nodes.scoreRing.setAttribute("aria-label", "Resume score " + total + " out of 100, " + (score.label || ""));
      nodes.scoreSummary.textContent = score.summary || "";
      animateNumber(nodes.scoreNumber, total, 900);

      renderBreakdown(score.breakdown || []);
      renderJobMatch(analysis.job_match || { provided: false });
      renderSkills(analysis.skills || {});
      renderMissingSkills(analysis.job_match || { provided: false });
      renderSuggestions(analysis.suggestions || []);
      renderDetails(analysis);

      nodes.loading.hidden = true;
      nodes.error.hidden = true;
      nodes.empty.hidden = true;
      nodes.content.hidden = false;
    }

    function animateNumber(node, target, duration) {
      if (!node) return;
      // Put the final value in place first. The count-up is only an enhancement,
      // so a paused tab or reduced-motion setting never leaves a wrong number.
      node.textContent = String(target);
      window.clearTimeout(node._numberTimer);
      if (prefersReducedMotion() || document.hidden) return;

      const start = performance.now();
      function frame(now) {
        const progress = Math.min(1, (now - start) / duration);
        if (progress >= 1) {
          node.textContent = String(target);
          return;
        }
        const eased = 1 - Math.pow(1 - progress, 3);
        node.textContent = String(Math.round(target * eased));
        window.requestAnimationFrame(frame);
      }
      window.requestAnimationFrame(frame);
      node._numberTimer = window.setTimeout(() => {
        node.textContent = String(target);
      }, duration + 250);
    }

    function renderBreakdown(items) {
      clearNode(nodes.breakdownList);
      items.forEach((item) => {
        const max = Number(item.max) || 0;
        const value = Number(item.score) || 0;
        const percent = max > 0 ? Math.max(0, Math.min(100, (value / max) * 100)) : 0;

        const wrap = el("div", "breakdown-item" + (max > 0 && value / max < 0.5 ? " is-low" : ""));
        const top = el("div", "breakdown-top");
        top.appendChild(el("span", "breakdown-name", item.label || "Area"));
        const score = el("span", "breakdown-score", value + " ");
        score.appendChild(el("span", "", "/ " + max));
        top.appendChild(score);
        wrap.appendChild(top);

        const bar = el("div", "bar");
        bar.setAttribute("role", "progressbar");
        bar.setAttribute("aria-label", (item.label || "Area") + " score");
        bar.setAttribute("aria-valuemin", "0");
        bar.setAttribute("aria-valuemax", String(max));
        bar.setAttribute("aria-valuenow", String(value));
        const fill = el("span", "bar-fill");
        fill.style.width = percent.toFixed(1) + "%";
        bar.appendChild(fill);
        wrap.appendChild(bar);

        if (item.note) wrap.appendChild(el("p", "breakdown-note", item.note));
        nodes.breakdownList.appendChild(wrap);
      });
    }

    function renderJobMatch(job) {
      const provided = Boolean(job.provided);
      const methodNone = provided && job.method === "none";

      if (!provided) {
        nodes.jobBadge.hidden = true;
        nodes.jobEmpty.hidden = false;
        nodes.jobResult.hidden = true;
        nodes.jobEditor.open = false;
        nodes.jobInputEmpty.value = "";
        updateCounter(nodes.jobInputEmpty, nodes.jobInputEmptyCount);
        showJobFormError(nodes.jobEmptyForm, "");
        return;
      }

      const compatibility = Number(job.compatibility) || 0;
      const label = job.label === "key terms" ? "key terms" : "skills";
      const matched = job.matching_skills || [];
      const missing = job.missing_skills || [];

      nodes.jobEmpty.hidden = true;
      nodes.jobResult.hidden = false;
      nodes.jobBadge.hidden = false;
      nodes.matchedTitle.textContent = "Matched " + label;
      nodes.missingTitle.textContent = "Missing " + label;
      nodes.jobNote.textContent = job.note || "";

      if (methodNone) {
        nodes.jobBadge.className = "status-pill neutral";
        nodes.jobBadge.textContent = "No match data";
        nodes.jobPercent.textContent = "—";
        nodes.jobHeadline.textContent = "No match data yet";
        nodes.jobCounts.textContent = "No recognizable skills or key terms were found in the job description.";
        nodes.jobProgress.setAttribute("aria-valuenow", "0");
        nodes.jobProgressBar.style.width = "0%";
      } else {
        const band = compatibility >= 75 ? "great" : compatibility >= 50 ? "good" : compatibility >= 25 ? "partial" : "low";
        const headline = compatibility >= 80
          ? "Strong overlap with this role"
          : compatibility >= 60
            ? "Good overlap with this role"
            : compatibility >= 40
              ? "Some overlap with this role"
              : "Low overlap with this role";
        nodes.jobBadge.className = "status-pill " + band;
        nodes.jobBadge.textContent = compatibility + "% match";
        nodes.jobPercent.textContent = String(compatibility);
        nodes.jobHeadline.textContent = headline;
        nodes.jobCounts.textContent =
          job.matched_count + " of " + job.required_count + " recognized " + label + " found in your resume.";
        nodes.jobProgress.setAttribute("aria-valuenow", String(compatibility));
        nodes.jobProgressBar.style.width = Math.max(0, Math.min(100, compatibility)) + "%";
      }

      // Matched chips
      clearNode(nodes.matchedChips);
      nodes.matchedCount.textContent = String(matched.length);
      if (matched.length) {
        matched.forEach((item) => {
          const chip = el("span", "chip chip-matched", item.name);
          chip.title = item.category || item.kind || "";
          nodes.matchedChips.appendChild(chip);
        });
      } else {
        nodes.matchedChips.appendChild(el("span", "chip chip-muted", "No matching " + label + " found"));
      }

      // Missing chips
      clearNode(nodes.missingChips);
      nodes.missingCount.textContent = String(missing.length);
      if (missing.length) {
        missing.forEach((item) => {
          const chip = el("span", "chip chip-missing", item.name);
          chip.title = item.category || item.kind || "";
          nodes.missingChips.appendChild(chip);
        });
      } else {
        nodes.missingChips.appendChild(
          el("span", "chip chip-muted", methodNone ? "Add more detail to the job description" : "No missing " + label + " found")
        );
      }

      // Editable copy of the job description
      nodes.jobInputEdit.value = job.job_description || "";
      updateCounter(nodes.jobInputEdit, nodes.jobInputEditCount);
      const editError = nodes.jobEditForm.querySelector(".form-error");
      if (editError) editError.hidden = true;
    }

    function renderMissingSkills(job) {
      const provided = Boolean(job.provided);
      const methodNone = provided && job.method === "none";
      clearNode(nodes.missingList);

      if (missingPlaceholderTitle) missingPlaceholderTitle.textContent = defaultMissingTitle;
      if (missingPlaceholderText) missingPlaceholderText.textContent = defaultMissingText;
      nodes.goToJobBtn.hidden = false;

      if (!provided) {
        nodes.missingSkillsTitle.textContent = "Missing skills";
        nodes.missingSkillsBadge.hidden = true;
        nodes.missingPlaceholder.hidden = false;
        nodes.missingList.hidden = true;
        return;
      }

      const label = job.label === "key terms" ? "key terms" : "skills";
      const missing = job.missing_skills || [];
      nodes.missingSkillsTitle.textContent = "Missing " + label;

      if (methodNone) {
        if (missingPlaceholderTitle) missingPlaceholderTitle.textContent = "No match data yet";
        if (missingPlaceholderText) {
          missingPlaceholderText.textContent =
            "We could not recognize skills or key terms in that job description. Add the duties and requirements sections, then update the match.";
        }
        nodes.goToJobBtn.hidden = true;
        nodes.missingSkillsBadge.hidden = true;
        nodes.missingPlaceholder.hidden = false;
        nodes.missingList.hidden = true;
        return;
      }

      nodes.missingPlaceholder.hidden = true;
      nodes.missingList.hidden = false;
      nodes.missingSkillsBadge.hidden = false;
      nodes.missingSkillsBadge.textContent = missing.length === 0 ? "None missing" : missing.length + " missing";
      nodes.missingSkillsBadge.className = missing.length === 0 ? "card-tag" : "card-tag amber-tag";

      if (missing.length === 0) {
        const good = el("div", "missing-empty-good");
        good.appendChild(el("span", "", "✓"));
        good.appendChild(el("p", "", "No missing " + label + " found. Your resume covers every recognized " + label + " item in this job description."));
        nodes.missingList.appendChild(good);
        return;
      }

      missing.forEach((item) => {
        const row = el("div", "missing-item");
        row.appendChild(el("span", "missing-item-dot"));
        const info = el("div", "missing-item-info");
        info.appendChild(el("span", "missing-item-name", item.name));
        let kind = "Key term";
        if (item.kind === "technical") kind = "Technical skill" + (item.category ? " · " + item.category : "");
        else if (item.kind === "soft") kind = "Soft skill";
        info.appendChild(el("span", "missing-item-kind", kind));
        row.appendChild(info);
        nodes.missingList.appendChild(row);
      });
    }

    function renderSkills(skills) {
      clearNode(nodes.skillsGroups);
      const technical = skills.technical || [];
      const soft = skills.soft || [];
      const total = skills.total_count !== undefined ? skills.total_count : technical.length + soft.length;
      const categories = skills.by_category || {};

      nodes.skillsCountBadge.textContent = total + " found";
      const categoryCount = Object.keys(categories).length;
      nodes.skillsSummary.textContent = total
        ? technical.length + " technical " + (technical.length === 1 ? "skill" : "skills") + " and " +
          soft.length + " soft " + (soft.length === 1 ? "skill" : "skills") + " detected" +
          (categoryCount ? " across " + categoryCount + " technical " + (categoryCount === 1 ? "category" : "categories") + "." : ".")
        : "No recognized skills were found. Add a Skills section with exact tool and skill names.";

      if (!total) {
        nodes.skillsGroups.appendChild(
          el("div", "skills-empty", "No recognized technical or soft skills were detected in the resume text.")
        );
        return;
      }

      function addGroup(title, names, count, isSoft) {
        if (!names.length) return;
        const group = el("div", "skill-group");
        const head = el("div", "skill-group-head");
        head.appendChild(el("span", "skill-group-title", title));
        head.appendChild(el("span", "skill-count", count + (count === 1 ? " skill" : " skills")));
        group.appendChild(head);
        const row = el("div", "chip-row");
        names.forEach((name) => row.appendChild(el("span", "chip" + (isSoft ? " chip-soft" : ""), name)));
        group.appendChild(row);
        nodes.skillsGroups.appendChild(group);
      }

      Object.keys(categories).forEach((category) => addGroup(category, categories[category] || [], (categories[category] || []).length, false));
      addGroup("Soft Skills", soft.map((item) => item.name), soft.length, true);
    }

    function renderSuggestions(suggestions) {
      clearNode(nodes.suggestionsList);
      nodes.suggestionsCount.textContent = suggestions.length + (suggestions.length === 1 ? " action" : " actions");
      if (!suggestions.length) {
        nodes.suggestionsList.appendChild(el("p", "muted-note", "No suggestions were generated for this resume."));
        return;
      }
      suggestions.forEach((item, index) => {
        const row = el("div", "suggestion-item");
        row.appendChild(el("span", "suggestion-num", String(index + 1).padStart(2, "0")));

        const body = el("div", "suggestion-body");
        const meta = el("div", "suggestion-meta");
        const priority = String(item.priority || "Low").toLowerCase();
        meta.appendChild(el("span", "priority-badge " + priority, item.priority || "Low"));
        meta.appendChild(el("span", "suggestion-category", String(item.category || "").toUpperCase()));
        body.appendChild(meta);
        body.appendChild(el("h3", "suggestion-title", item.title || "Suggestion"));
        body.appendChild(el("p", "suggestion-detail", item.detail || ""));
        row.appendChild(body);
        nodes.suggestionsList.appendChild(row);
      });
    }

    function renderDetails(analysis) {
      const education = analysis.education || {};
      const certifications = analysis.certifications || {};
      const experience = analysis.experience || {};
      const projects = analysis.projects || {};
      const formatting = analysis.formatting || {};

      // Education and certifications
      clearNode(nodes.educationDetails);
      const eduDetails = education.details || [];
      eduDetails.forEach((detail) => nodes.educationDetails.appendChild(el("span", "chip", detail)));
      nodes.educationEmpty.hidden = eduDetails.length > 0;

      clearNode(nodes.certDetails);
      const certs = certifications.entries || [];
      certs.forEach((entry) => nodes.certDetails.appendChild(el("span", "chip chip-soft", entry)));
      nodes.certEmpty.hidden = certs.length > 0;

      // Experience and projects
      nodes.expCount.textContent = String(experience.entry_count || 0);
      nodes.expDuration.textContent = experience.duration_label || "0 months";
      nodes.projCount.textContent = String(projects.count || 0);

      clearNode(nodes.experienceList);
      const titles = experience.titles || [];
      titles.forEach((title) => nodes.experienceList.appendChild(el("li", "", title)));
      nodes.experienceList.hidden = titles.length === 0;
      nodes.experienceEmpty.hidden = titles.length > 0;

      clearNode(nodes.projectList);
      const entries = projects.entries || [];
      entries.forEach((entry) => nodes.projectList.appendChild(el("li", "", entry)));
      nodes.projectList.hidden = entries.length === 0;
      nodes.projectEmpty.hidden = entries.length > 0;

      // Formatting checks
      const checks = formatting.checks || [];
      nodes.formatScoreBadge.textContent = (formatting.score !== undefined ? formatting.score : 0) + " / 20";
      clearNode(nodes.formatChecks);
      checks.forEach((check) => {
        const status = ["pass", "partial", "miss"].includes(check.status) ? check.status : "miss";
        const item = el("li", "check-item");
        const mark = status === "pass" ? "✓" : status === "partial" ? "–" : "×";
        const icon = el("span", "check-status " + status, mark);
        icon.title = status === "pass" ? "Passed" : status === "partial" ? "Partly passed" : "Missing";
        item.appendChild(icon);

        const body = el("div", "check-body");
        const top = el("div", "check-top");
        top.appendChild(el("span", "check-label", check.label || "Check"));
        top.appendChild(el("span", "check-points", (check.score || 0) + " / " + (check.max || 0)));
        body.appendChild(top);
        body.appendChild(el("p", "check-detail", check.detail || ""));
        item.appendChild(body);
        nodes.formatChecks.appendChild(item);
      });

      // Extracted text
      nodes.extractedText.textContent = analysis.extracted_text || "";
    }

    // -------------------------------------------------------------------------
    // Job description forms
    // -------------------------------------------------------------------------

    function formErrorNode(form) {
      return form.querySelector(".form-error");
    }

    function showJobFormError(form, message) {
      const node = formErrorNode(form);
      if (!node) return;
      node.textContent = message || "";
      node.hidden = !message;
    }

    async function submitJobDescription(form, textarea, button, loadingText) {
      if (!state.currentId) return;
      const value = textarea.value.trim();
      showJobFormError(form, "");

      if (!value) {
        showJobFormError(form, "Paste a job description before checking the match.");
        textarea.focus();
        return;
      }
      if (value.length > MAX_JD_CHARS) {
        showJobFormError(form, "Job description is too long. Keep it under 20,000 characters.");
        return;
      }

      setButtonLoading(button, true, loadingText);
      try {
        const updated = await api("/api/analysis/" + encodeURIComponent(state.currentId) + "/job", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ job_description: value }),
        });
        state.currentAnalysis = updated;
        renderAnalysis(updated);
        await refreshHistory();
        showToast(updated.job_match && updated.job_match.provided ? "Job match updated." : "Job description saved.");
      } catch (error) {
        showJobFormError(form, error.message || "We could not update the job match. Please try again.");
      } finally {
        setButtonLoading(button, false);
      }
    }

    nodes.jobInputEmpty.addEventListener("input", () => updateCounter(nodes.jobInputEmpty, nodes.jobInputEmptyCount));
    nodes.jobInputEdit.addEventListener("input", () => updateCounter(nodes.jobInputEdit, nodes.jobInputEditCount));

    nodes.jobEmptyForm.addEventListener("submit", (event) => {
      event.preventDefault();
      submitJobDescription(
        nodes.jobEmptyForm,
        nodes.jobInputEmpty,
        nodes.jobEmptyForm.querySelector(".job-submit-btn"),
        "Checking…"
      );
    });

    nodes.jobEditForm.addEventListener("submit", (event) => {
      event.preventDefault();
      submitJobDescription(
        nodes.jobEditForm,
        nodes.jobInputEdit,
        nodes.jobEditForm.querySelector(".job-submit-btn"),
        "Updating…"
      );
    });

    nodes.goToJobBtn.addEventListener("click", () => {
      if (!nodes.jobEmpty.hidden) {
        nodes.jobMatchCard.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
        nodes.jobInputEmpty.focus({ preventScroll: true });
      } else {
        nodes.jobEditor.open = true;
        nodes.jobMatchCard.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
        nodes.jobInputEdit.focus({ preventScroll: true });
      }
    });

    // -------------------------------------------------------------------------
    // Dashboard toolbar
    // -------------------------------------------------------------------------

    async function copyExtractedText() {
      const text = (state.currentAnalysis && state.currentAnalysis.extracted_text) || "";
      if (!text) return;
      let copied = false;
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
          copied = true;
        }
      } catch (_error) {
        copied = false;
      }
      if (!copied) {
        const helper = document.createElement("textarea");
        helper.value = text;
        helper.setAttribute("readonly", "");
        helper.style.position = "fixed";
        helper.style.opacity = "0";
        document.body.appendChild(helper);
        helper.select();
        try {
          copied = document.execCommand("copy");
        } catch (_error) {
          copied = false;
        }
        document.body.removeChild(helper);
      }

      const label = nodes.copyTextBtn.querySelector(".btn-label");
      if (label) {
        const original = label.dataset.idleText || label.textContent;
        label.dataset.idleText = original;
        label.textContent = copied ? "Copied" : "Copy failed";
        window.setTimeout(() => {
          label.textContent = original;
        }, 1800);
      }
      showToast(copied ? "Resume text copied." : "Could not copy automatically. Select the text and copy it.", !copied);
    }

    nodes.copyTextBtn.addEventListener("click", copyExtractedText);

    nodes.downloadPdfBtn.addEventListener("click", async (event) => {
      event.preventDefault();
      if (!state.currentAnalysis || !state.currentAnalysis.id) return;
      if (nodes.downloadPdfBtn.dataset.busy === "1") return;
      nodes.downloadPdfBtn.dataset.busy = "1";
      nodes.downloadPdfBtn.setAttribute("aria-busy", "true");
      const id = state.currentAnalysis.id;
      const url = "/api/analysis/" + encodeURIComponent(id) + "/report.pdf";
      try {
        const response = await fetch(url, { cache: "no-store" });
        if (!response.ok) {
          let message = "We could not build the PDF report. Please try again.";
          try {
            const data = await response.json();
            if (data && data.error) message = data.error;
          } catch (_error) {
            // Keep the default message when the error body is not JSON.
          }
          throw new Error(message);
        }
        const blob = await response.blob();
        const blobUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = blobUrl;
        link.download = "resume-analysis-" + String(id).slice(0, 8) + ".pdf";
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.setTimeout(() => URL.revokeObjectURL(blobUrl), 30000);
        showToast("PDF report generated. Check your downloads.");
      } catch (error) {
        showToast(error.message || "Could not download the PDF report.", true);
      } finally {
        delete nodes.downloadPdfBtn.dataset.busy;
        nodes.downloadPdfBtn.removeAttribute("aria-busy");
      }
    });

    nodes.resetViewBtn.addEventListener("click", () => {
      setUrl(null, "replace");
      showEmpty("The view was reset. Pick an analysis from the history panel or upload a new resume.");
    });

    nodes.retryBtn.addEventListener("click", () => {
      if (state.currentId) loadAnalysis(state.currentId);
      else window.location.href = "/";
    });

    window.addEventListener("popstate", () => {
      const params = new URLSearchParams(window.location.search);
      const id = params.get("id");
      if (id) loadAnalysis(id, null);
      else showEmpty();
    });

    // -------------------------------------------------------------------------
    // Boot
    // -------------------------------------------------------------------------

    (async function boot() {
      const params = new URLSearchParams(window.location.search);
      const requested = params.get("id");
      const rows = await refreshHistory();

      if (requested) {
        await loadAnalysis(requested, null);
      } else if (rows.length > 0) {
        // Opening "Dashboard" without an id shows the most recent saved analysis.
        await loadAnalysis(rows[0].id, "replace");
      } else {
        setUrl(null, "replace");
        showEmpty();
      }
    })();
  }

  // ---------------------------------------------------------------------------
  // Start
  // ---------------------------------------------------------------------------

  document.addEventListener("DOMContentLoaded", () => {
    const page = document.body ? document.body.dataset.page : "";
    if (page === "dashboard") initDashboard();
    else initIndex();
  });
})();
