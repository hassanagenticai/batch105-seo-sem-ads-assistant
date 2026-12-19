"""Chat engine for the SEO & SEM (Google Ads) assistant.

Offline mode: TF-IDF retrieval over the markdown guides in knowledge/ and an
answer built from the best matching sections. Optional LLM mode: the retrieved
sections are sent to an OpenAI-compatible model that writes the final answer.
"""
import os
import re
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"
MIN_SCORE = 0.08

SYSTEM_PROMPT = (
    "You are an expert assistant for SEO and Google Ads (SEM), helping small business owners and "
    "students from account setup through campaign optimisation and result reporting. "
    "Use the provided guide excerpts as your main source and give practical, step-by-step answers. "
    "If the excerpts do not cover the question, say what you know generally and clearly say it is "
    "general advice. Never invent Google Ads policies, prices or guaranteed results. "
    "Remind users to verify current settings in the Google Ads interface because features change."
)

_GREETING = re.compile(r"^\s*(hi|hello|hey|salam|assalam\w*|good (morning|afternoon|evening)|thanks?|thank you)\b", re.I)
_ALIASES = {"adwords": "google ads", "ppc": "paid search google ads ppc", "sem": "paid search google ads sem"}

WELCOME = (
    "Hello! I can help you with **SEO and Google Ads**: account setup, campaign types, keywords, ad copy, "
    "bidding, conversion tracking, optimisation and reporting. Ask a question, or use the other tabs for a "
    "setup checklist, budget planner and results analyzer."
)


@dataclass
class Chunk:
    doc: str
    heading: str
    text: str

    @property
    def label(self) -> str:
        return f"{self.doc} › {self.heading}"


def find_guides(folder: Path = KNOWLEDGE_DIR) -> list:
    """Guides live in knowledge/, but also accept numbered guide files placed next to the code."""
    folder = Path(folder)
    found = sorted(folder.glob("*.md")) if folder.is_dir() else []
    if not found:
        found = sorted(folder.parent.glob("[0-9][0-9]_*.md"))
    return found


def load_chunks(folder: Path = KNOWLEDGE_DIR) -> list:
    paths = find_guides(folder)
    if not paths:
        raise FileNotFoundError("No guide files found. Upload the 12 numbered .md guides (01_..., 02_..., ...) "
                                "to the repository, ideally inside a folder named knowledge.")
    chunks = []
    for path in paths:
        doc, heading, buffer = path.stem, "Overview", []
        lines = path.read_text(encoding="utf-8").splitlines()

        def flush():
            body = "\n".join(buffer).strip()
            if body:
                chunks.append(Chunk(doc, heading, body))

        for line in lines:
            if line.startswith("# "):
                doc = line[2:].strip()
            elif line.startswith("## "):
                flush()
                heading, buffer = line[3:].strip(), []
            else:
                buffer.append(line)
        flush()
    return chunks


def _spell(text: str) -> str:
    """Normalise British/American spellings so 'optimise' matches 'optimization'."""
    text = text.lower()
    for british, american in [("optimis", "optimiz"), ("prioritis", "prioritiz"), ("organis", "organiz"),
                              ("maximis", "maximiz"), ("customis", "customiz")]:
        text = text.replace(british, american)
    return text


def _expand(query: str) -> str:
    q = _spell(query)
    for short, full in _ALIASES.items():
        q = re.sub(rf"\b{short}\b", full, q)
    q = re.sub(r"\b(calculate|calculated|calculation|compute|computed|formula)\b", "formula equals divided", q)
    return q


class KnowledgeRetriever:
    def __init__(self, chunks: list):
        self.chunks = chunks
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(
            _spell(f"{c.doc}. {c.heading}. {c.heading}. {c.text}") for c in chunks
        )

    def search(self, query: str, k: int = 3) -> list:
        scores = cosine_similarity(self.vectorizer.transform([_expand(query)]), self.matrix)[0]
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [(self.chunks[i], float(scores[i])) for i in ranked]


def llm_configured() -> bool:
    return bool(os.getenv("LLM_API_KEY"))


def _llm_answer(question: str, hits: list, history: list) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=os.getenv("LLM_BASE_URL") or None)
    context = "\n\n".join(f"[{i + 1}] {c.label}\n{c.text}" for i, (c, _) in enumerate(hits))
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in history[-6:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": f"Guide excerpts:\n{context}\n\nQuestion: {question}"})
    response = client.chat.completions.create(
        model=os.getenv("LLM_MODEL") or "gpt-4o-mini", temperature=0.2, messages=messages
    )
    return response.choices[0].message.content.strip()


def answer(question: str, retriever: KnowledgeRetriever, history: list = None, use_llm: bool = True) -> dict:
    history = history or []
    if _GREETING.match(question) and len(question.split()) <= 4:
        return {"answer": WELCOME, "sources": [], "mode": "greeting"}

    hits = [(c, s) for c, s in retriever.search(question, k=4) if s >= MIN_SCORE]
    if not hits:
        return {
            "answer": "I could not find that in my SEO and Google Ads guides. Try rephrasing, or ask about "
                      "account setup, campaign types, keywords, ad copy, bidding, conversion tracking, "
                      "optimisation, reporting, on-page SEO or technical SEO.",
            "sources": [],
            "mode": "no_match",
        }
    sources = [{"source": c.label, "score": round(s, 3), "text": c.text} for c, s in hits]

    if use_llm and llm_configured():
        try:
            return {"answer": _llm_answer(question, hits, history), "sources": sources, "mode": "llm"}
        except Exception as exc:
            prefix = f"*(LLM unavailable: {type(exc).__name__}. Showing guide content instead.)*\n\n"
    else:
        prefix = ""

    best, best_score = hits[0]
    parts = [f"**{best.heading}** ({best.doc})\n\n{best.text}"]
    if len(hits) > 1 and hits[1][1] >= 0.6 * best_score:
        second = hits[1][0]
        parts.append(f"**{second.heading}** ({second.doc})\n\n{second.text}")
    related = [c.label for c, _ in hits[len(parts):]]
    if related:
        parts.append("*Related sections:* " + "; ".join(related))
    return {"answer": prefix + "\n\n---\n\n".join(parts), "sources": sources, "mode": "guide"}


def build_retriever() -> KnowledgeRetriever:
    return KnowledgeRetriever(load_chunks())
