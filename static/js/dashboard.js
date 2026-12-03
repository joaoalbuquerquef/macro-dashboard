const PLOTLY_CONFIG = {
  responsive: true,
  displayModeBar: "hover",
  modeBarButtonsToRemove: ["select2d", "lasso2d", "autoScale2d", "zoom2d"],
  displaylogo: false,
};

// Token CSRF enviado em todo POST feito pelo JavaScript
const CSRF_TOKEN = document.querySelector('meta[name="csrf-token"]').content;
function postJSON(url) {
  return fetch(url, { method: "POST", headers: { "X-CSRFToken": CSRF_TOKEN } });
}

function getChartData(id) {
  return JSON.parse(document.getElementById(id).textContent);
}

function renderChart(elementId, fig) {
  fig.layout = Object.assign({
    margin: { t: 48, r: 24, b: 40, l: 56 },
    font: { family: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif", size: 12 },
  }, fig.layout);
  Plotly.newPlot(elementId, fig.data, fig.layout, PLOTLY_CONFIG);
}

renderChart("chart-rates",     getChartData("data-rates"));
renderChart("chart-inflation", getChartData("data-inflation"));
renderChart("chart-payrolls",  getChartData("data-payrolls"));
renderChart("chart-sector",    getChartData("data-sector"));
renderChart("chart-selic",     getChartData("data-selic"));

// ── Utilities ────────────────────────────────────────────────────
function showToast(msg, type) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.className = "show " + type;
  clearTimeout(t._timer);
  t._timer = setTimeout(() => { t.className = ""; }, 4000);
}

function setRefreshLabel(text) {
  document.getElementById("refresh-label").textContent = text;
}

function resetRefreshBtn() {
  const btn = document.getElementById("refresh-btn");
  btn.disabled = false;
  btn.innerHTML = '<span id="refresh-icon">↻</span><span id="refresh-label">Atualizar dados</span>';
}

// ── Async refresh with status polling ────────────────────────────
let _pollTimer   = null;
let _pollStart   = null;

function _stopPolling() {
  if (_pollTimer) { clearInterval(_pollTimer); _pollTimer = null; }
}

function _elapsed() {
  return Math.round((Date.now() - _pollStart) / 1000);
}

function _pollStatus() {
  fetch("/api/refresh/status")
    .then(r => r.json())
    .then(job => {
      if (job.status === "running") {
        setRefreshLabel(`${job.step} (${_elapsed()}s)`);
        return;
      }

      _stopPolling();

      if (job.status === "done") {
        showToast(`Atualizado até ${job.last_updated} — recarregando…`, "ok");
        setTimeout(() => window.location.reload(), 1400);
      } else if (job.status === "error") {
        showToast("Falha na atualização: " + (job.error || "erro desconhecido"), "err");
        resetRefreshBtn();
      } else {
        // "idle" — nothing was started; shouldn't happen in practice
        resetRefreshBtn();
      }
    })
    .catch(() => {
      _stopPolling();
      showToast("Conexão com o servidor perdida", "err");
      resetRefreshBtn();
    });
}

function _beginPolling() {
  _pollStart = Date.now();
  _pollTimer = setInterval(_pollStatus, 1500);
  _pollStatus(); // immediate first check
}

function refreshData() {
  const btn = document.getElementById("refresh-btn");
  btn.disabled = true;
  document.getElementById("refresh-icon").outerHTML =
    '<span class="spinner" id="refresh-icon"></span>';
  setRefreshLabel("Iniciando…");

  postJSON("/api/refresh")
    .then(r => {
      if (r.status === 202) { _beginPolling(); return; }
      if (r.status === 409) {
        // Already running — just attach to the existing job
        showToast("Atualização já em andamento", "ok");
        _beginPolling();
        return;
      }
      return r.json().then(d => {
        showToast("Não foi possível iniciar a atualização: " + (d.error || r.status), "err");
        resetRefreshBtn();
      });
    })
    .catch(() => {
      showToast("Erro de rede — o servidor está no ar?", "err");
      resetRefreshBtn();
    });
}

// ── Commentary ───────────────────────────────────────────────────

/**
 * Convert structured commentary text into HTML.
 *
 * Strategy:
 *   1. Convert all **text** markers to <strong>text</strong> first, so header
 *      detection works regardless of how Claude formats surrounding whitespace.
 *   2. Split on blank lines to isolate sections.
 *   3. If a section's first line is solely a <strong>…</strong> tag, pull it
 *      out as a styled .c-section-title; the rest becomes the body paragraph.
 *   4. Fall back to a plain div for any section without a recognised header.
 */
function escapeHtml(str) {
  return str.replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function renderCommentary(text) {
  // Step 0 — escape everything first: the model output is untrusted text
  // Step 1 — bold markers → HTML
  const withBold = escapeHtml(text.trim()).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');

  // Step 2 — split on blank lines
  const sections = withBold.split(/\n\n+/);

  return sections.map(section => {
    const trimmed = section.trim();
    // Step 3 — detect a leading <strong>Header</strong> line
    const m = trimmed.match(/^<strong>(.+?)<\/strong>\s*\n?([\s\S]*)/);
    if (m) {
      const title = m[1].trim();
      const body  = m[2].trim().replace(/\n/g, ' ');
      return `<div class="c-section"><span class="c-section-title">${title}</span>${body}</div>`;
    }
    // Step 4 — fallback
    return `<div class="c-section">${trimmed.replace(/\n/g, ' ')}</div>`;
  }).join('');
}

async function loadCommentary() {
  const btn  = document.getElementById("commentary-btn");
  const body = document.getElementById("commentary-body");
  const meta = document.getElementById("commentary-meta");

  btn.disabled = true;
  btn.textContent = "Gerando…";
  body.className = "commentary-body loading";
  body.innerHTML = '<span class="spinner-dark"></span>Consultando o Claude…';

  try {
    const res  = await postJSON("/api/commentary");
    const data = await res.json();

    if (!res.ok) {
      body.className = "commentary-body placeholder";
      body.textContent = "Erro: " + (data.error || "Erro desconhecido. Verifique os logs do servidor.");
      btn.textContent = "Tentar de novo";
      btn.disabled = false;
      return;
    }

    body.className = "commentary-body";
    body.innerHTML = renderCommentary(data.commentary);

    // Format timestamp in the user's local timezone
    const ts        = new Date(data.generated_at);
    const formatted = ts.toLocaleString("pt-BR", { dateStyle: "medium", timeStyle: "short" });
    const badge     = data.cached
      ? '<span class="cache-badge">em cache</span>'
      : '';
    meta.innerHTML  = `Gerado por IA em ${formatted}${badge}`;
    if (data.model) document.getElementById("ai-model").textContent = data.model;
    btn.textContent = "Gerar novamente";

  } catch (e) {
    body.className = "commentary-body placeholder";
    body.textContent = "Erro de rede — o servidor está no ar?";
    btn.textContent = "Tentar de novo";
  } finally {
    btn.disabled = false;
  }
}
