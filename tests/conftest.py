import json
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


@pytest.fixture
def master_sample() -> pd.DataFrame:
    return pd.read_csv(os.path.join(ROOT, "data", "master.csv"), parse_dates=["date"])


@pytest.fixture
def fake_lakehouse(tmp_path, master_sample):
    """A folder laid out like a Lakehouse, with raw API responses as the pipelines would land them."""
    files = tmp_path / "Files" / "bronze"
    df = master_sample

    def dump(rel, payload):
        path = files / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    # BCB: daily Selic (two readings per month; the last one must win), monthly IPCA.
    selic = []
    for d, v in zip(df["date"], df["selic"]):
        selic.append({"data": d.strftime("01/%m/%Y"), "valor": f"{v - 0.25:.2f}"})
        selic.append({"data": (d + pd.offsets.MonthEnd(0)).strftime("%d/%m/%Y"), "valor": f"{v:.2f}"})
    dump("bcb/sgs_432/carga_1.json", selic)
    dump("bcb/sgs_13522/carga_1.json",
         [{"data": d.strftime("01/%m/%Y"), "valor": str(v).replace(".", ",")} for d, v in zip(df["date"], df["ipca_yoy"])])
    dump("bcb/sgs_24369/carga_1.json",
         [{"data": d.strftime("01/%m/%Y"), "valor": str(v)} for d, v in zip(df["date"], df["desemprego_br"])])

    # FRED: one file per series.
    for col in ("FEDFUNDS", "UNRATE", "CPIAUCSL"):
        dump(f"fred/{col}/carga_1.json",
             {"observations": [{"date": d.strftime("%Y-%m-%d"), "value": str(v)} for d, v in zip(df["date"], df[col])]})

    # BLS: one multi-series response, newest first like the real API.
    ids = {"CES0000000001": "payrolls_total", "CES0500000001": "payrolls_private",
           "CES0600000001": "payrolls_goods", "CES0800000001": "payrolls_private_services"}
    dump("bls/carga_1.json", {"status": "REQUEST_SUCCEEDED", "Results": {"series": [
        {"seriesID": sid, "data": [{"year": str(d.year), "period": f"M{d.month:02d}", "value": str(int(v))}
                                   for d, v in zip(df["date"][::-1], df[col][::-1])]}
        for sid, col in ids.items()]}})

    config = json.loads(open(os.path.join(ROOT, "fabric", "lakehouse_sources.example.json"), encoding="utf-8").read())
    config["base_path"] = str(tmp_path)
    config_path = tmp_path / "lakehouse_sources.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    return tmp_path, config_path
