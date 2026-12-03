import json

import pandas as pd
import pytest

from pipeline import run_pipeline
from pipeline.sources.lakehouse import SeriesSpec, load_sources, read_series
from pipeline.storage import DeltaStore

US_COLUMNS = ["FEDFUNDS", "UNRATE", "CPIAUCSL", "payrolls_total", "payrolls_private"]


def test_lakehouse_rebuilds_the_same_master(fake_lakehouse, master_sample):
    base, config = fake_lakehouse
    store = DeltaStore(tables_path=str(base / "Tables"))

    master = run_pipeline(store=store, sources=load_sources(str(config)))

    pd.testing.assert_series_equal(master["date"], master_sample["date"], check_names=False)
    for col in US_COLUMNS + ["selic", "ipca_yoy", "desemprego_br", "cpi_yoy", "payrolls_mom"]:
        assert master[col].tolist() == pytest.approx(master_sample[col].tolist(), nan_ok=True), col

    # Delta round trip
    saved = store.read_master()
    assert len(saved) == len(master)
    assert saved["selic"].iloc[-1] == pytest.approx(master_sample["selic"].iloc[-1])


def test_daily_series_keep_last_reading_of_the_month(fake_lakehouse, master_sample):
    base, _ = fake_lakehouse
    spec = SeriesSpec(column="selic", format="bcb_json", path="Files/bronze/bcb/sgs_432/*.json")
    selic = read_series(spec, str(base))
    assert selic["selic"].tolist() == pytest.approx(master_sample["selic"].tolist())


def test_monthly_mean_for_daily_fed_funds(tmp_path):
    (tmp_path / "dff.json").write_text(json.dumps({"observations": [
        {"date": "2026-09-01", "value": "4.00"}, {"date": "2026-09-15", "value": "3.50"},
        {"date": "2026-10-01", "value": "."},  # FRED missing value
        {"date": "2026-10-02", "value": "3.25"},
    ]}))
    spec = SeriesSpec(column="FEDFUNDS", format="fred_json", path="dff.json", monthly="mean")
    df = read_series(spec, str(tmp_path))
    assert df["FEDFUNDS"].tolist() == pytest.approx([3.75, 3.25])


def test_later_loads_win(tmp_path):
    (tmp_path / "carga_1.json").write_text(json.dumps([{"data": "01/09/2026", "valor": "4,50"}]))
    (tmp_path / "carga_2.json").write_text(json.dumps([{"data": "01/09/2026", "valor": "4,58"},
                                                       {"data": "01/10/2026", "valor": "4,70"}]))
    spec = SeriesSpec(column="ipca_yoy", format="bcb_json", path=".")
    df = read_series(spec, str(tmp_path))
    assert df["ipca_yoy"].tolist() == pytest.approx([4.58, 4.70])


def test_delta_and_csv_formats(tmp_path):
    from deltalake import write_deltalake
    long = pd.DataFrame({"serie": ["432", "432", "1"], "dt": pd.to_datetime(["2026-09-30", "2026-10-31", "2026-10-31"]),
                         "valor": [15.0, 14.75, 5.4]})
    write_deltalake(str(tmp_path / "Tables" / "bcb_series"), long)
    spec = SeriesSpec(column="selic", format="delta", path="Tables/bcb_series", date_column="dt",
                      value_column="valor", filter_column="serie", series_id="432")
    assert read_series(spec, str(tmp_path))["selic"].tolist() == [15.0, 14.75]

    long.to_csv(tmp_path / "s.csv", index=False)
    spec = SeriesSpec(column="ptax", format="csv", path="s.csv", date_column="dt", value_column="valor",
                      filter_column="serie", series_id="1", date_format="%Y-%m-%d")
    assert read_series(spec, str(tmp_path))["ptax"].tolist() == [5.4]


def test_missing_required_source_fails_and_keeps_previous_master(fake_lakehouse, master_sample):
    from pipeline import PipelineError
    base, config = fake_lakehouse
    store = DeltaStore(tables_path=str(base / "Tables"))
    run_pipeline(store=store, sources=load_sources(str(config)))

    for f in (base / "Files" / "bronze" / "bls").glob("*.json"):
        f.unlink()
    with pytest.raises(PipelineError, match="BLS"):
        run_pipeline(store=store, sources=load_sources(str(config)))
    assert len(store.read_master()) == len(master_sample)


def test_bcb_missing_keeps_previous_brazil_data(fake_lakehouse, master_sample):
    base, config = fake_lakehouse
    store = DeltaStore(tables_path=str(base / "Tables"))
    run_pipeline(store=store, sources=load_sources(str(config)))

    for f in (base / "Files" / "bronze" / "bcb").rglob("*.json"):
        f.unlink()
    master = run_pipeline(store=store, sources=load_sources(str(config)))
    assert master["selic"].notna().sum() == master_sample["selic"].notna().sum()


def test_optional_series_not_delivered_yet_is_skipped(fake_lakehouse, master_sample):
    base, config = fake_lakehouse
    for f in (base / "Files" / "bronze" / "bcb" / "sgs_24369").glob("*.json"):
        f.unlink()
    master = run_pipeline(store=DeltaStore(tables_path=str(base / "Tables")), sources=load_sources(str(config)))
    assert master["selic"].tolist() == pytest.approx(master_sample["selic"].tolist())
    assert "desemprego_br" not in master.columns


def test_bad_config_is_rejected(tmp_path):
    (tmp_path / "c.json").write_text(json.dumps({"sources": {"FRED": [{"column": "x", "format": "xml", "path": "a"}]}}))
    with pytest.raises(ValueError, match="unknown format"):
        load_sources(str(tmp_path / "c.json"))
