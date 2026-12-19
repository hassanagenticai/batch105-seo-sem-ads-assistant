# SEO & Google Ads (SEM) Assistant

- **Course:** Agentic AI — Batch 105
- **Instructor:** Sir Zeeshan Ali (P2P Clouds, Lahore, Pakistan)

## Problem Statement

Small businesses and students often struggle to launch Google Ads and connect paid search with SEO: which campaign type to choose, how to track conversions, how to read results, and what to change next. This Streamlit app combines a guide-based chatbot with practical tools that cover the full Google Ads journey: **setup → campaigns → optimisation → results summary**.

## Features

| Tab | What it does |
|-----|--------------|
| 💬 Chat | Answers SEO and Google Ads questions from 12 written guides, with sources. Optional LLM mode for fuller, conversational answers |
| 🧭 Setup Checklist | Six-phase launch roadmap with a progress bar |
| 🧮 Budget Planner | Forecasts clicks, conversions, CPA and ROAS from budget, CPC, conversion rate and conversion value, with pessimistic / expected / optimistic scenarios |
| 📊 Results Analyzer | Upload a campaign CSV (Google Ads export works, including title rows and "Total" rows). Computes CTR, CPC, CVR, CPA and ROAS, flags each campaign (Wasted spend, Over target, Low CTR, Scale, Monitor), recommends actions and writes a downloadable summary |

## Knowledge Base Topics (`knowledge/`)

Account setup · campaign types (Search, Performance Max, AI Max, Shopping, Display/Video) · keyword research and match types · ad copy and assets · bidding and budgets · conversion tracking · Quality Score and landing pages · optimisation playbook · reporting and KPIs · on-page SEO · technical SEO and authority · SEO vs SEM strategy.

## How the Chat Works

```
question --> spelling/acronym normalisation --> TF-IDF search over guide sections
        --> top sections (score >= 0.08)
              |-- LLM_API_KEY set?  yes --> sections + chat history -> LLM -> answer
              |                      no  --> best matching guide section(s) + sources
              `-- nothing relevant  --> "could not find that" message
```

## Run Locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python evaluate.py               # retrieval check (12 questions)
python tests/test_ads_tools.py   # planner and analyzer tests
streamlit run app.py
```

## Optional: LLM Answers

Copy `.env.example` to `.env` (never commit it) and set `LLM_API_KEY`. For providers other than OpenAI, also set `LLM_BASE_URL` and `LLM_MODEL` from your provider's documentation. On Streamlit Community Cloud, add the same values under **App settings → Secrets**.

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub (public).
2. Open https://share.streamlit.io, sign in with GitHub and click **Create app**.
3. Choose this repo, branch `main`, main file `app.py`, then **Deploy**.

## Results Analyzer Rules (rules of thumb)

- **Wasted spend:** at least the minimum number of clicks and zero conversions.
- **Over target:** CPA above 130% of target CPA, or ROAS below 80% of target ROAS.
- **Low CTR:** CTR below 2% with at least 1,000 impressions.
- **Scale:** CPA at most 80% of target, or ROAS at least 120% of target.

These are starting points; judge campaigns against your own break-even numbers and enough data.

## Limitations

- The app does not connect to the Google Ads API or any live account; it analyses CSV files you upload.
- Guides were written from Google's public documentation as of late 2026. Google Ads features, names and policies change often, so verify in the Google Ads interface.
- Offline mode returns guide text rather than writing custom answers. Sample campaign data is synthetic.
- Educational guidance only, not an official Google product and not a guarantee of results.
