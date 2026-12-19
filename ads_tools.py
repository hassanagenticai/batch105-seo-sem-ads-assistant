"""Budget planner and campaign results analyzer for Google Ads style data."""
import io
import re

import numpy as np
import pandas as pd

_ALIASES = {
    "campaign": ["campaign", "campaign name"],
    "impressions": ["impressions", "impr.", "impr", "impression"],
    "clicks": ["clicks", "click"],
    "cost": ["cost", "spend", "amount spent"],
    "conversions": ["conversions", "conv.", "conv", "results"],
    "conversion_value": ["conversion_value", "conv. value", "conversion value", "revenue", "all conv. value"],
}


# ---------------------------------------------------------------- planner
def forecast(budget: float, cpc: float, cvr: float, value_per_conversion: float) -> dict:
    """Project monthly results from budget, CPC, conversion rate (0-1) and conversion value."""
    clicks = budget / cpc if cpc > 0 else 0.0
    conversions = clicks * cvr
    cpa = budget / conversions if conversions > 0 else float("nan")
    revenue = conversions * value_per_conversion
    roas = revenue / budget if budget > 0 else float("nan")
    return {"clicks": clicks, "conversions": conversions, "cpa": cpa, "revenue": revenue,
            "roas": roas, "profit_before_costs": revenue - budget}


def scenario_table(budget: float, cpc: float, cvr: float, value: float) -> pd.DataFrame:
    rows = []
    for name, c_mult, v_mult in [("Pessimistic (CPC +20%, CVR -20%)", 1.2, 0.8),
                                 ("Expected", 1.0, 1.0),
                                 ("Optimistic (CPC -20%, CVR +20%)", 0.8, 1.2)]:
        f = forecast(budget, cpc * c_mult, cvr * v_mult, value)
        rows.append({"Scenario": name, "Clicks": round(f["clicks"]), "Conversions": round(f["conversions"], 1),
                     "CPA": round(f["cpa"], 2) if f["cpa"] == f["cpa"] else None,
                     "ROAS": round(f["roas"], 2), "Revenue": round(f["revenue"], 2)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------- analyzer
def _to_number(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.replace(r"[^\d.\-]", "", regex=True).replace("", np.nan)
    return pd.to_numeric(cleaned, errors="coerce")


def read_report(source) -> pd.DataFrame:
    """Read a CSV (path, file-like or text), skipping title lines of Google Ads exports."""
    text = source if isinstance(source, str) and "\n" in source else None
    if text is None:
        raw = source.read() if hasattr(source, "read") else open(source, "rb").read()
        text = raw.decode("utf-8-sig", errors="replace") if isinstance(raw, bytes) else raw
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if re.search(r"campaign", l, re.I) and re.search(r"click", l, re.I)), 0)
    return pd.read_csv(io.StringIO("\n".join(lines[start:])))


def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    lookup = {a: canon for canon, names in _ALIASES.items() for a in names}
    renamed = {c: lookup[c.strip().lower()] for c in df.columns if c.strip().lower() in lookup}
    out = df.rename(columns=renamed)
    missing = [c for c in ["campaign", "impressions", "clicks", "cost", "conversions"] if c not in out.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    out = out[~out["campaign"].astype(str).str.strip().str.lower().str.startswith(("total", "--"))].copy()
    for col in ["impressions", "clicks", "cost", "conversions", "conversion_value"]:
        if col in out.columns:
            out[col] = _to_number(out[col]).fillna(0)
    if "conversion_value" not in out.columns:
        out["conversion_value"] = np.nan
    return out.reset_index(drop=True)


def _safe_div(a, b):
    return a / b if b else float("nan")


def analyze(df: pd.DataFrame, target_cpa: float = 0.0, target_roas: float = 0.0,
            min_clicks: int = 100, ctr_floor: float = 0.02) -> pd.DataFrame:
    """Add metrics, a flag and a recommended action to each campaign row."""
    out = df.copy()
    out["ctr"] = [_safe_div(c, i) for c, i in zip(out["clicks"], out["impressions"])]
    out["cpc"] = [_safe_div(c, k) for c, k in zip(out["cost"], out["clicks"])]
    out["cvr"] = [_safe_div(v, k) for v, k in zip(out["conversions"], out["clicks"])]
    out["cpa"] = [_safe_div(c, v) for c, v in zip(out["cost"], out["conversions"])]
    out["roas"] = [_safe_div(v, c) for v, c in zip(out["conversion_value"], out["cost"])]

    flags, actions = [], []
    for _, r in out.iterrows():
        cpa_bad = target_cpa > 0 and r["cpa"] == r["cpa"] and r["cpa"] > 1.3 * target_cpa
        roas_bad = target_roas > 0 and r["roas"] == r["roas"] and r["roas"] < 0.8 * target_roas
        cpa_good = target_cpa > 0 and r["cpa"] == r["cpa"] and r["cpa"] <= 0.8 * target_cpa
        roas_good = target_roas > 0 and r["roas"] == r["roas"] and r["roas"] >= 1.2 * target_roas
        if r["clicks"] >= min_clicks and r["conversions"] == 0:
            flags.append("Wasted spend")
            actions.append("Check conversion tracking, then review search terms and landing page; pause or restructure if still zero.")
        elif cpa_bad or roas_bad:
            flags.append("Over target")
            actions.append("Lower bids or budget, add negative keywords, and review the worst search terms and devices.")
        elif r["impressions"] >= 1000 and r["ctr"] == r["ctr"] and r["ctr"] < ctr_floor:
            flags.append("Low CTR")
            actions.append("Rewrite headlines to mirror keywords, add assets, tighten match types and add negatives.")
        elif cpa_good or roas_good:
            flags.append("Scale")
            actions.append("Raise budget in 10-20% steps and expand keywords or assets while watching CPA/ROAS.")
        else:
            flags.append("Monitor")
            actions.append("Keep running; test new ad copy and review search terms weekly.")
    out["flag"], out["action"] = flags, actions
    return out


def overall(analyzed: pd.DataFrame) -> dict:
    cost, clicks = analyzed["cost"].sum(), analyzed["clicks"].sum()
    impressions, conv = analyzed["impressions"].sum(), analyzed["conversions"].sum()
    value = analyzed["conversion_value"].sum(min_count=1)
    return {
        "cost": cost, "impressions": impressions, "clicks": clicks, "conversions": conv,
        "ctr": _safe_div(clicks, impressions), "cpc": _safe_div(cost, clicks),
        "cvr": _safe_div(conv, clicks), "cpa": _safe_div(cost, conv),
        "roas": _safe_div(value, cost) if value == value else float("nan"),
    }


def build_summary(analyzed: pd.DataFrame, target_cpa: float = 0.0, target_roas: float = 0.0) -> str:
    o = overall(analyzed)
    lines = [
        "CAMPAIGN RESULTS SUMMARY",
        f"Total spend ${o['cost']:,.2f} produced {o['clicks']:,.0f} clicks and {o['conversions']:,.1f} conversions "
        f"(CTR {o['ctr']:.2%}, CPC ${o['cpc']:.2f}, conversion rate {o['cvr']:.2%}).",
        f"Blended CPA is ${o['cpa']:.2f}" + (f" versus a target of ${target_cpa:.2f}." if target_cpa else "."),
    ]
    if o["roas"] == o["roas"]:
        lines.append(f"Blended ROAS is {o['roas']:.2f}" + (f" versus a target of {target_roas:.2f}." if target_roas else "."))

    converting = analyzed[analyzed["conversions"] > 0]
    if not converting.empty:
        best = converting.sort_values("cpa").iloc[0]
        worst = converting.sort_values("cpa").iloc[-1]
        lines.append(f"Best CPA: {best['campaign']} at ${best['cpa']:.2f}. Highest CPA: {worst['campaign']} at ${worst['cpa']:.2f}.")

    wasted = analyzed[analyzed["flag"] == "Wasted spend"]
    if not wasted.empty:
        lines.append(f"Wasted spend: ${wasted['cost'].sum():,.2f} went to campaigns with clicks but no conversions "
                     f"({', '.join(wasted['campaign'])}).")
    counts = analyzed["flag"].value_counts().to_dict()
    lines.append("Campaign status: " + ", ".join(f"{n} {f}" for f, n in counts.items()) + ".")

    lines.append("\nPRIORITY ACTIONS")
    order = {"Wasted spend": 0, "Over target": 1, "Low CTR": 2, "Scale": 3, "Monitor": 4}
    top = analyzed[analyzed["flag"] != "Monitor"].sort_values(
        by="flag", key=lambda s: s.map(order)).head(5)
    if top.empty:
        lines.append("1. No urgent issues. Keep testing ad copy and reviewing search terms weekly.")
    for i, (_, r) in enumerate(top.iterrows(), 1):
        lines.append(f"{i}. {r['campaign']} [{r['flag']}]: {r['action']}")
    lines.append("\nNote: thresholds are rules of thumb. Judge campaigns against your own break-even numbers and enough data.")
    return "\n".join(lines)
