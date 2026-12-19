"""Retrieval check: does the right guide appear in the top results?"""
from bot_core import build_retriever

CASES = [
    ("How do I create a Google Ads account?", "Google Ads Account Setup"),
    ("What is Performance Max?", "Google Ads Campaign Types"),
    ("What are negative keywords?", "Keyword Research and Match Types"),
    ("How many headlines can a responsive search ad have?", "Ad Copy and Assets"),
    ("Should I use Target CPA or maximize conversions?", "Bidding and Budgets"),
    ("How do I set up conversion tracking?", "Conversion Tracking"),
    ("How do I improve Quality Score?", "Quality Score and Landing Pages"),
    ("What should I check every week to optimise campaigns?", "Campaign Optimization Playbook"),
    ("How is ROAS calculated?", "Reporting and KPIs"),
    ("How long should a title tag be?", "SEO On-Page and Content"),
    ("What are Core Web Vitals?", "Technical SEO and Authority"),
    ("Should I do SEO or paid ads first?", "SEO vs SEM Strategy"),
]

if __name__ == "__main__":
    retriever = build_retriever()
    top1 = top3 = 0
    for question, expected in CASES:
        hits = [c.doc for c, _ in retriever.search(question, k=3)]
        top1 += hits[0] == expected
        top3 += expected in hits
        print(f"{'OK  ' if hits[0] == expected else 'MISS'} {question} -> {hits[0]}")
    n = len(CASES)
    print(f"\nTop-1: {top1}/{n}   Top-3: {top3}/{n}")
