// Draws the five charts from the JSON data islands in the page.
// Used by the Flask page and inlined in the standalone HTML report.
const PLOTLY_CONFIG = {
  responsive: true,
  displayModeBar: "hover",
  modeBarButtonsToRemove: ["select2d", "lasso2d", "autoScale2d", "zoom2d"],
  displaylogo: false,
};

function getChartData(id) {
  return JSON.parse(document.getElementById(id).textContent);
}

// Breaks a title into lines of at most `max` characters (Plotly does not wrap titles).
function wrapTitle(text, max) {
  const lines = [];
  let line = "";
  for (const word of text.split(" ")) {
    if (line && (line + " " + word).length > max) { lines.push(line); line = word; }
    else { line = line ? line + " " + word : word; }
  }
  if (line) lines.push(line);
  return lines.join("<br>");
}

// Phone-width tweaks: wrapped, smaller titles; tighter margins; fewer date ticks.
function adaptToSmallScreen(layout) {
  const width = document.documentElement.clientWidth;
  if (width >= 640) return;
  const maxChars = Math.max(24, Math.floor((width - 40) / 8));
  if (layout.title) {
    const title = typeof layout.title === "string" ? { text: layout.title } : layout.title;
    const lines = (title.text || "").replace(/<br>/g, " ");
    title.text = wrapTitle(lines, maxChars);
    title.font = Object.assign({}, title.font, { size: 13 });
    layout.title = title;
    const n = title.text.split("<br>").length;
    layout.margin = Object.assign({}, layout.margin, { t: 30 + 18 * n, l: 48, r: 48 });
  }
  for (const key of Object.keys(layout)) {
    if (key.startsWith("xaxis")) layout[key] = Object.assign({}, layout[key], { nticks: 5 });
    if (key.startsWith("yaxis") && layout[key].title) {
      const t = layout[key].title;
      layout[key].title = Object.assign({}, typeof t === "string" ? { text: t } : t, { font: { size: 11 } });
    }
  }
  for (const a of layout.annotations || []) a.font = Object.assign({}, a.font, { size: 11 });
}

function renderChart(elementId, fig) {
  fig.layout = Object.assign({
    margin: { t: 48, r: 24, b: 40, l: 56 },
    font: { family: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif", size: 12 },
  }, fig.layout);
  adaptToSmallScreen(fig.layout);
  Plotly.newPlot(elementId, fig.data, fig.layout, PLOTLY_CONFIG);
}

renderChart("chart-rates",     getChartData("data-rates"));
renderChart("chart-inflation", getChartData("data-inflation"));
renderChart("chart-payrolls",  getChartData("data-payrolls"));
renderChart("chart-sector",    getChartData("data-sector"));
renderChart("chart-selic",     getChartData("data-selic"));
