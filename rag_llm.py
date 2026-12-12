import re

import numpy as np
import ollama
from sentence_transformers import SentenceTransformer

from data_loader import load_and_check
from truth_rag import ABSTAIN_MESSAGE, TruthRetriever, is_count_question, requested_province

LLM_MODEL = "llama3.2:3b"
EMBED_MODEL = "all-MiniLM-L6-v2"
SEARCH_THRESHOLD = 0.35  # provisional, tuned during evaluation
TOP_N = 4
NUMBER = re.compile(r"\d+")

SYSTEM_PROMPT = (
    "You answer questions about Pakistani heritage sites for tourists. "
    "Use ONLY the facts provided below. Do not use any outside knowledge. "
    "If the facts do not answer the question, reply with exactly: NOT_IN_RECORDS. "
    "Keep the answer short and clear. Name the site you used in square brackets."
)


def numbers_supported(text, facts):
    """Every number in the answer must appear in the facts, as a whole number."""
    for n in NUMBER.findall(text):
        if not re.search(rf"(?<!\d){n}(?!\d)", facts):
            return False
    return True


class RagLLM:
    def __init__(self, df):
        self.retriever = TruthRetriever(df)
        self.sites = self.retriever.sites
        self.embedder = SentenceTransformer(EMBED_MODEL)
        docs = [f"{s.name}. {s.city}, {s.province}. {s.era}. {s.site_type}. "
                + " ".join(s.sentences) for s in self.sites]
        self.doc_vectors = self.embedder.encode(docs, normalize_embeddings=True)

    def evidence(self, site):
        return (f"Name: {site.name}. Location: {site.city}, {site.province}. "
                f"Coordinates: {site.latitude:.4f}, {site.longitude:.4f}. "
                f"Period: {site.era}, from {site.era_start} to {site.era_end} "
                f"(negative numbers are BC). Type: {site.site_type}. "
                f"Description: {' '.join(site.sentences)} Source: {site.source_url}")

    def search(self, question):
        q_vec = self.embedder.encode([question], normalize_embeddings=True)[0]
        scores = self.doc_vectors @ q_vec
        province = requested_province(question)
        if province:
            scores = np.array([s if site.province == province else -1.0
                               for s, site in zip(scores, self.sites)])
        order = np.argsort(scores)[::-1][:TOP_N]
        return [self.sites[i] for i in order if scores[i] >= SEARCH_THRESHOLD]

    def answer(self, question):
        """Returns (answer_text, sites_used)."""
        if is_count_question(question):
            matches = self.retriever.count_matches(question)
            if not matches:
                return ABSTAIN_MESSAGE, []
            lines = [f"{len(matches)} site(s) in the verified dataset match:"]
            lines += [f"- {s.name} ({s.province})" for s in matches]
            return "\n".join(lines), matches

        # Scope guard: a named site plus something the records do not contain is refused.
        if self.retriever.out_of_scope(question):
            return ABSTAIN_MESSAGE, []

        fact = self.retriever.retrieve(question)
        if fact and fact[0].mode == "fact":
            r = fact[0]
            return f"{r.site.name}: {r.evidence_sentence} Source: {r.site.source_url}", [r.site]

        sites = self.search(question)
        if not sites:
            return ABSTAIN_MESSAGE, []

        facts = "\n\n".join(self.evidence(s) for s in sites)
        response = ollama.chat(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Facts:\n{facts}\n\nQuestion: {question}"},
            ],
            options={"temperature": 0},
        )
        text = response["message"]["content"].strip()
        if not text or text.startswith("NOT_IN_RECORDS"):
            return ABSTAIN_MESSAGE, []
        if not numbers_supported(text, facts):
            return ("Refused: the draft answer contained a number that is not in "
                    "the verified sources."), []
        return text, sites


if __name__ == "__main__":
    df, problems = load_and_check()
    if problems:
        print("Fix the data first:", problems)
    else:
        rag = RagLLM(df)
        while True:
            question = input("\nAsk a question (press Enter to stop): ").strip()
            if not question:
                break
            text, sites = rag.answer(question)
            print("\n" + text)
            for s in sites:
                print(f"  source: {s.source_url}")