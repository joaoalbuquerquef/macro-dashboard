"""Prompt for the macro commentary: system instructions and the data block sent to the model."""

from pathlib import Path

import pandas as pd

from services.formatting import month_year

# Edit the instructions in the .md file; no code change needed.
SYSTEM_PROMPT = (Path(__file__).parent / "commentary_system.md").read_text(encoding="utf-8").strip()


def build_data_block(df: pd.DataFrame) -> str:
    def last(col):
        s = df[col].dropna()
        return s.iloc[-1] if not s.empty else None

    fedfunds = last("FEDFUNDS")
    unrate   = last("UNRATE")
    cpi      = last("CPIAUCSL")
    cpi_yoy  = last("cpi_yoy")
    pmom     = last("payrolls_mom")
    as_of    = month_year(df["date"].max())

    lines = [f"Panorama econômico dos EUA — {as_of}"]
    lines.append(f"• Federal Funds Rate: {fedfunds:.2f}%"          if fedfunds is not None else "• Federal Funds Rate: N/A")
    lines.append(f"• Unemployment Rate: {unrate:.1f}%"             if unrate   is not None else "• Unemployment Rate: N/A")
    lines.append(f"• CPI (All Urban Consumers): {cpi:.3f} (Index)" if cpi      is not None else "• CPI: N/A")
    lines.append(f"• CPI Year-over-Year: {cpi_yoy:.2f}%"           if cpi_yoy  is not None else "• CPI YoY: N/A")
    lines.append(f"• Nonfarm Payrolls (MoM change): {pmom:+,.0f}k" if pmom     is not None else "• Nonfarm Payrolls MoM: N/A")

    # Brazil section — appended only when BCB data is present
    selic    = last("selic")    if "selic"    in df.columns else None
    ipca_yoy = last("ipca_yoy") if "ipca_yoy" in df.columns else None
    if selic is not None or ipca_yoy is not None:
        lines.append("")
        lines.append("Panorama econômico do Brasil")
        lines.append(f"• Selic Rate: {selic:.2f}% p.a."  if selic    is not None else "• Selic Rate: N/A")
        lines.append(f"• IPCA (12-month YoY): {ipca_yoy:.2f}%" if ipca_yoy is not None else "• IPCA YoY: N/A")
        desemprego = last("desemprego_br") if "desemprego_br" in df.columns else None
        if desemprego is not None:
            lines.append(f"• Unemployment Rate (PNAD Contínua, not seasonally adjusted): {desemprego:.1f}%")

    return "\n".join(lines)
