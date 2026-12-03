import pandas as pd
import pytest

from pipeline.transform import build_master
from pipeline.validate import ValidationError, validate_master
from services.stats import get_stats


def _split(master):
    fred = master[["date", "FEDFUNDS", "UNRATE", "CPIAUCSL"]]
    bls = master[["date", "payrolls_total", "payrolls_private", "payrolls_goods",
                  "payrolls_private_services", "unemployment_rate_bls"]]
    bcb = master[["date", "selic", "ipca_yoy", "desemprego_br"]]
    return fred, bls, bcb


def test_derived_columns(master_sample):
    m = build_master(*_split(master_sample))
    # CPI 12-month change and payroll monthly change, computed by hand for the last row
    last, year_ago = m.iloc[-1], m.iloc[-13]
    assert last["cpi_yoy"] == pytest.approx((last["CPIAUCSL"] / year_ago["CPIAUCSL"] - 1) * 100)
    assert last["payrolls_mom"] == last["payrolls_total"] - m.iloc[-2]["payrolls_total"]
    assert m["cpi_yoy"].iloc[:12].isna().all()


def test_validation_accepts_real_sample(master_sample):
    assert validate_master(build_master(*_split(master_sample)), master_sample) == []


@pytest.mark.parametrize("mutate, message", [
    (lambda m: m.assign(FEDFUNDS=m["FEDFUNDS"].where(m.index != len(m) - 1, 375.0)), "FEDFUNDS out of range"),
    (lambda m: m.iloc[:-5], "latest date went backwards"),
    (lambda m: pd.concat([m, m.iloc[[-1]]]), "duplicated dates"),
    (lambda m: m.drop(columns="CPIAUCSL"), "missing columns"),
])
def test_validation_rejects_bad_data(master_sample, mutate, message):
    with pytest.raises(ValidationError, match=message):
        validate_master(mutate(master_sample.copy()).reset_index(drop=True), master_sample)


def test_stats_cards(master_sample):
    stats = get_stats(master_sample)
    assert stats["fed_funds"] == "3,75%"
    assert stats["selic"] == "13,75% a.a."
    assert stats["fed_funds_delta"]["cls"] == "change-neg"   # rate went up
    assert stats["selic_delta"]["cls"] == "change-pos"       # rate went down
