"""Run with: python tests/test_ads_tools.py  (or pytest)"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ads_tools import analyze, build_summary, forecast, normalise_columns, read_report  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / "sample_campaigns.csv"


def test_forecast():
    f = forecast(1000, 2.0, 0.05, 80)
    assert math.isclose(f["clicks"], 500) and math.isclose(f["conversions"], 25)
    assert math.isclose(f["cpa"], 40) and math.isclose(f["roas"], 2.0)


def test_google_ads_export_format():
    text = ('Campaign report\n"January 1 - 31, 2026"\n'
            'Campaign,Impr.,Clicks,Cost,Conv.,Conv. value\n'
            'Brand,"1,000",100,"$50.00",10,"$500.00"\n'
            'Total: Account,"1,000",100,"$50.00",10,"$500.00"\n')
    df = normalise_columns(read_report(text))
    assert len(df) == 1 and df.loc[0, "impressions"] == 1000 and df.loc[0, "cost"] == 50


def test_flags():
    result = analyze(normalise_columns(read_report(str(SAMPLE))), target_cpa=35, target_roas=3.0)
    flags = dict(zip(result["campaign"], result["flag"]))
    assert flags["Competitor Terms"] == "Wasted spend"
    assert flags["Brand Search"] == "Scale"
    assert "CAMPAIGN RESULTS SUMMARY" in build_summary(result, 35, 3.0)


if __name__ == "__main__":
    test_forecast(); test_google_ads_export_format(); test_flags()
    print("All tests passed")
