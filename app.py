"""Streamlit app: SEO & Google Ads (SEM) assistant."""
from pathlib import Path

import pandas as pd
import streamlit as st

import ads_tools as tools
from bot_core import WELCOME, answer, build_retriever, llm_configured

st.set_page_config(page_title="SEO & Google Ads Assistant", page_icon="📈", layout="wide")

_HERE = Path(__file__).parent
SAMPLE_CSV = next((p for p in (_HERE / "sample_data" / "sample_campaigns.csv", _HERE / "sample_campaigns.csv")
                   if p.exists()), _HERE / "sample_data" / "sample_campaigns.csv")
QUICK_QUESTIONS = [
    "How do I create a Google Ads account?",
    "Which campaign type should I start with?",
    "How do I set up conversion tracking?",
    "What should I check every week to optimise campaigns?",
    "How is ROAS calculated?",
    "Should I do SEO or paid ads first?",
]
CHECKLIST = {
    "1. Plan": ["Choose one goal: sales, leads or calls", "Set a monthly budget", "Work out value per conversion and max CPA",
                "Prepare a fast, mobile-friendly landing page"],
    "2. Account": ["Create the account in Expert Mode", "Set country, time zone and currency correctly",
                   "Add billing and a second admin", "Link GA4 and Search Console"],
    "3. Tracking": ["Install the Google tag", "Create conversion actions (primary vs secondary)",
                    "Test with Tag Assistant and a real test conversion", "Set up enhanced conversions / consent mode"],
    "4. Campaign": ["Research keywords in Keyword Planner", "Group keywords into tight ad groups",
                    "Write 8-15 RSA headlines and 3-4 descriptions", "Add sitelinks, callouts and call assets",
                    "Add starter negative keywords", "Pick bidding: Maximize Conversions to start"],
    "5. Optimize": ["Review search terms weekly", "Check budget-limited campaigns", "Test new ad copy monthly",
                    "Review device, location and hour segments", "Change bids and budgets in 10-20% steps"],
    "6. Report": ["Compare spend, CPA and ROAS with targets", "List best and worst campaigns",
                  "Write next-period actions"],
}


@st.cache_resource
def get_retriever():
    return build_retriever()


try:
    get_retriever()
except FileNotFoundError as exc:
    st.error(str(exc))
    st.stop()


def ask(question: str) -> None:
    history = list(st.session_state.messages)
    st.session_state.messages.append({"role": "user", "content": question})
    result = answer(question, get_retriever(), history=history)
    st.session_state.messages.append({"role": "assistant", "content": result["answer"],
                                      "sources": result["sources"], "mode": result["mode"]})


if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": WELCOME, "sources": [], "mode": "greeting"}]

st.title("📈 SEO & Google Ads Assistant")
st.caption("Agentic AI — Batch 105 · setup → campaigns → optimisation → results summary")
with st.sidebar:
    st.write("**Answer mode:**", "LLM + guides (API key found)" if llm_configured() else "Offline guide mode")
    if st.button("Clear chat"):
        st.session_state.messages = [{"role": "assistant", "content": WELCOME, "sources": [], "mode": "greeting"}]
        st.rerun()
    st.caption("Educational guidance only. Not an official Google product. Google Ads features and policies "
               "change, so verify settings in the Google Ads interface.")

tab_chat, tab_check, tab_plan, tab_results = st.tabs(
    ["💬 Chat", "🧭 Setup Checklist", "🧮 Budget Planner", "📊 Results Analyzer"])

# ------------------------------------------------------------------ chat
with tab_chat:
    st.write("Quick questions:")
    cols = st.columns(3)
    for i, q in enumerate(QUICK_QUESTIONS):
        cols[i % 3].button(q, key=f"quick_{i}", on_click=ask, args=(q,), width="stretch")
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander("Sources"):
                    for s in msg["sources"]:
                        st.write(f"**{s['source']}** (match score {s['score']})")
    if prompt := st.chat_input("Ask about Google Ads or SEO..."):
        ask(prompt)
        st.rerun()

# ------------------------------------------------------------- checklist
with tab_check:
    st.subheader("Google Ads launch roadmap")
    total = sum(len(v) for v in CHECKLIST.values())
    done = 0
    for phase, items in CHECKLIST.items():
        with st.expander(phase, expanded=phase.startswith("1")):
            for j, item in enumerate(items):
                done += st.checkbox(item, key=f"chk_{phase}_{j}")
    st.progress(done / total, text=f"{done} of {total} steps complete")

# --------------------------------------------------------------- planner
with tab_plan:
    st.subheader("Monthly budget planner")
    c1, c2, c3, c4 = st.columns(4)
    budget = c1.number_input("Monthly budget ($)", 100.0, 1_000_000.0, 1500.0, 100.0)
    cpc = c2.number_input("Average CPC ($)", 0.05, 500.0, 1.50, 0.05)
    cvr = c3.number_input("Conversion rate (%)", 0.1, 100.0, 4.0, 0.1) / 100
    value = c4.number_input("Value per conversion ($)", 1.0, 1_000_000.0, 60.0, 5.0)
    f = tools.forecast(budget, cpc, cvr, value)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Clicks", f"{f['clicks']:,.0f}")
    m2.metric("Conversions", f"{f['conversions']:,.1f}")
    m3.metric("CPA", f"${f['cpa']:,.2f}")
    m4.metric("ROAS", f"{f['roas']:.2f}")
    st.dataframe(tools.scenario_table(budget, cpc, cvr, value), hide_index=True, width="stretch")
    st.caption("Forecasts are estimates from your inputs. Real CPC and conversion rate vary by keyword, "
               "competition and landing page. Use Keyword Planner for CPC ranges.")

# --------------------------------------------------------------- results
with tab_results:
    st.subheader("Campaign results analyzer")
    st.write("Upload a campaign report CSV (Google Ads export or any file with campaign, impressions, clicks, "
             "cost, conversions and optionally conversion value).")
    t1, t2, t3 = st.columns(3)
    target_cpa = t1.number_input("Target CPA ($, 0 = none)", 0.0, 100000.0, 35.0, 1.0)
    target_roas = t2.number_input("Target ROAS (0 = none)", 0.0, 100.0, 3.0, 0.1)
    min_clicks = t3.number_input("Min clicks before judging zero conversions", 10, 5000, 100, 10)
    upload = st.file_uploader("CSV report", type="csv")
    use_sample = st.checkbox("Use sample data", value=upload is None)

    source = upload if upload is not None else (str(SAMPLE_CSV) if use_sample else None)
    if source is not None:
        try:
            analyzed = tools.analyze(tools.normalise_columns(tools.read_report(source)),
                                     target_cpa, target_roas, int(min_clicks))
        except Exception as exc:
            st.error(f"Could not read the report: {exc}")
        else:
            o = tools.overall(analyzed)
            k = st.columns(5)
            k[0].metric("Spend", f"${o['cost']:,.0f}")
            k[1].metric("Conversions", f"{o['conversions']:,.0f}")
            k[2].metric("CPA", f"${o['cpa']:,.2f}")
            k[3].metric("ROAS", f"{o['roas']:.2f}" if o["roas"] == o["roas"] else "n/a")
            k[4].metric("CTR", f"{o['ctr']:.2%}")
            show = analyzed[["campaign", "cost", "clicks", "conversions", "ctr", "cpc", "cvr", "cpa", "roas", "flag", "action"]]
            st.dataframe(show.style.format({"cost": "${:,.0f}", "ctr": "{:.2%}", "cpc": "${:.2f}",
                                            "cvr": "{:.2%}", "cpa": "${:.2f}", "roas": "{:.2f}"}),
                         hide_index=True, width="stretch")
            st.bar_chart(analyzed.set_index("campaign")["cpa"], y_label="CPA ($)")
            summary = tools.build_summary(analyzed, target_cpa, target_roas)
            st.text_area("Summary report", summary, height=300)
            d1, d2 = st.columns(2)
            d1.download_button("Download summary (.txt)", summary, "results_summary.txt")
            d2.download_button("Download analysis (.csv)", analyzed.to_csv(index=False), "campaign_analysis.csv")
