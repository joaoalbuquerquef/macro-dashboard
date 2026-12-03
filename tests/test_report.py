"""Standalone HTML report: renders the same panel as the Flask page, with no server."""

from datetime import datetime

from services.report import build_html, write_html


def test_report_has_cards_charts_and_data(master_sample):
    html = build_html(master_sample, embed_plotly=False, collected=datetime(2026, 10, 5, 9, 30),
                      now=datetime(2026, 10, 6, 8, 0))
    for chart in ("rates", "inflation", "payrolls", "sector", "selic"):
        assert f'id="chart-{chart}"' in html
        assert f'id="data-{chart}"' in html
    assert "Taxa Selic" in html and "IPCA em 12 meses" in html
    assert "Coletados em 05/10/2026 09:30" in html
    assert "Arquivo gerado em 06/10/2026 08:00" in html
    assert "renderChart(" in html          # chart script is inlined
    assert '<script src="https://cdn.plot.ly' in html  # embed_plotly=False loads Plotly from the CDN
    # Nothing that only makes sense with the Flask server behind it.
    assert "csrf" not in html.lower()
    assert "Gerar comentário" not in html
    assert "/static/" not in html


def test_report_embeds_plotly_and_writes_file(master_sample, tmp_path):
    out = tmp_path / "sub" / "painel.html"
    write_html(master_sample, str(out))
    html = out.read_text(encoding="utf-8")
    assert "<script src=" not in html      # works offline: no external script
    assert len(html) > 1_000_000           # Plotly.js is inside the file
    assert not (tmp_path / "sub" / "painel.html.tmp").exists()


def test_brazil_unemployment_card_compares_with_a_year_earlier(master_sample):
    from services.stats import get_stats
    stats = get_stats(master_sample)
    last = master_sample.dropna(subset=["desemprego_br"]).iloc[-1]
    assert stats["desemprego_br"] == f"{last['desemprego_br']:.1f}%".replace(".", ",")
    # Not seasonally adjusted: the change is against the same month one year before (e.g. "vs set/25").
    year_ago = last["date"] - __import__("pandas").DateOffset(years=1)
    assert f"/{year_ago.year % 100:02d}" in stats["desemprego_br_delta"]["label"]
    html = build_html(master_sample, embed_plotly=False)
    assert "Desemprego (Brasil)" in html


def test_brazil_unemployment_card_without_data(master_sample):
    from services.stats import get_stats
    stats = get_stats(master_sample.drop(columns=["desemprego_br"]))
    assert stats["desemprego_br"] == "Indisponível"


def test_report_without_commentary_has_no_ai_section(master_sample):
    html = build_html(master_sample, embed_plotly=False)
    assert "Comentário macro" not in html
    assert "inteligência artificial" not in html


def test_report_with_commentary_is_escaped_and_labelled(master_sample):
    from services.report import generate_commentary

    class FakeMessages:
        def create(self, **kwargs):
            self.kwargs = kwargs
            text = "**Estados Unidos**\nJuro real positivo.\n\n**Brasil**\nSelic alta <script>x</script>."
            return type("M", (), {"content": [type("B", (), {"text": text})()],
                                  "usage": type("U", (), {"input_tokens": 600, "output_tokens": 20})()})()

    client = type("C", (), {"messages": FakeMessages()})()
    commentary = generate_commentary(master_sample, client=client)
    html = build_html(master_sample, embed_plotly=False, commentary=commentary)
    assert '<span class="c-section-title">Estados Unidos</span>Juro real positivo.' in html
    assert "<script>x</script>" not in html and "&lt;script&gt;" in html
    assert "Gerado por IA em" in html and "inteligência artificial" in html


def test_report_commentary_skipped_when_not_configured(master_sample, monkeypatch):
    from services import commentary
    from services.report import generate_commentary
    monkeypatch.setattr(commentary, "PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert generate_commentary(master_sample) is None
