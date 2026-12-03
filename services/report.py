"""Standalone HTML report: the dashboard as a single file that opens in any browser.

Same cards, data-freshness strip and interactive charts as the Flask page, without the server:
no login, no refresh button, no AI commentary. Plotly.js and the CSS go inside the file by
default, so it also works on networks that block CDNs.

Run locally from the repository root:
    python -m services.report                        # data/master.csv -> data/painel_macro.html
    python -m services.report --out /tmp/painel.html --cdn
"""

import argparse
import json
import logging
import os
from datetime import datetime

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

from services import charts
from services.formatting import month_year
from services.stats import freshness, get_stats

logger = logging.getLogger(__name__)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "templates")
STATIC = os.path.join(ROOT, "static")
PLOTLY_CDN = "https://cdn.plot.ly/plotly-2.32.0.min.js"


def _read(*parts: str) -> str:
    with open(os.path.join(STATIC, *parts), encoding="utf-8") as fh:
        return fh.read()


def build_html(df: pd.DataFrame, collected: datetime | None = None, embed_plotly: bool = True,
               now: datetime | None = None) -> str:
    """Render the report for a master table.

    `collected` is when the data was collected (shown in the freshness strip); by default, the
    modification time of data/master.csv. With `embed_plotly=False` the file loads Plotly.js from
    the CDN (about 4.7 MB smaller, but needs internet to show the charts).
    """
    now = now or datetime.now()
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    plotly_js = ""
    if embed_plotly:
        from plotly.offline import get_plotlyjs
        plotly_js = get_plotlyjs()
    return env.get_template("report.html").render(
        charts={name: json.loads(fig.to_json()) for name, fig in charts.all_figures(df).items()},
        stats=get_stats(df),
        last_updated=month_year(df["date"].max()),
        freshness=freshness(df, today=now, collected=collected),
        generated_at=now.strftime("%d/%m/%Y %H:%M"),
        css=_read("css", "dashboard.css"),
        charts_js=_read("js", "charts.js"),
        plotly_js=plotly_js,
        plotly_cdn=PLOTLY_CDN,
    )


def write_html(df: pd.DataFrame, path: str, **kwargs) -> str:
    """Render the report and write it to `path` (folders are created). Returns the path."""
    html = build_html(df, **kwargs)
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(html)
    os.replace(tmp, path)
    logger.info("HTML report written to %s (%.1f MB)", path, len(html.encode("utf-8")) / 1e6)
    return path


def main(argv: list[str] | None = None) -> None:
    from services.data import load_master

    parser = argparse.ArgumentParser(description="Generate the dashboard as a single HTML file.")
    parser.add_argument("--out", default=os.path.join("data", "painel_macro.html"),
                        help="output file (default: data/painel_macro.html)")
    parser.add_argument("--cdn", action="store_true",
                        help="load Plotly.js from the CDN instead of embedding it")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
    print(write_html(load_master(), args.out, embed_plotly=not args.cdn))


if __name__ == "__main__":
    main()
