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
