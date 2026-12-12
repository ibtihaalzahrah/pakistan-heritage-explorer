import difflib
import re
from dataclasses import dataclass, field

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.metrics.pairwise import cosine_similarity

from data_loader import load_and_check

# Provisional values. Final values come from the evaluation.
ABSTAIN_THRESHOLD = 0.10
COVERAGE_THRESHOLD = 0.6
TOP_K = 5
FUZZY_CUTOFF = 0.8
SCOPE_CUTOFF = 0.75
ABSTAIN_MESSAGE = "No verified source in the dataset answers this question."

EXTRA_STOP = {"best", "which", "what", "where", "tell", "me", "about",
              "there", "any", "show", "give", "list", "please"}
STOP_WORDS = set(ENGLISH_STOP_WORDS) | EXTRA_STOP

SYNONYMS = {
    "constructed": "built", "founded": "built", "established": "built", "made": "built",
    "situated": "located", "address": "location", "place": "location",
    "kind": "type", "category": "type",
    "age": "period", "old": "period",
    "kp": "khyber",
}
COUNT_WORDS = {"many", "number", "count", "total", "how"}
LIST_WORDS = {"which", "list", "all"}
LOCATION_WORDS = {"where", "location", "located", "coordinates", "latitude", "longitude"}
ERA_WORDS = {"when", "built", "date", "dated", "century", "era", "year", "period", "ancient"}
TYPE_WORDS = {"type", "kind"}

# Words the records can answer questions about, so they never make a question out of scope.
COVERED = {
    "location", "located", "where", "coordinate", "latitude", "longitude",
    "era", "period", "date", "dated", "century", "year", "built", "age", "old",
    "type", "site", "heritage", "history", "historical", "about", "info",
    "information", "describe", "description", "detail", "source", "name", "who",
    "made", "found", "founded", "fort", "tomb", "mosque", "garden", "temple",
    "stupa", "necropoli", "settlement", "shrine", "monument", "province", "city",
    "punjab", "sindh", "khyber", "pakhtunkhwa", "pakistan", "many", "number",
    "count", "total", "when", "how", "tell", "me", "is", "in", "the", "of", "a",
}

PROVINCE_WORDS = {
    "punjab": "Punjab",
    "sindh": "Sindh",
    "khyber": "Khyber Pakhtunkhwa",
    "pakhtunkhwa": "Khyber Pakhtunkhwa",
}

PROVENANCE = re.compile(r"^Listed in the Department of Archaeology", re.IGNORECASE)


def content_terms(text):
    """Meaningful lowercase words, with simple plural handling (forts -> fort)."""
    terms = []
    for w in re.findall(r"[a-z]+", str(text).lower()):
        if w in STOP_WORDS or len(w) < 2:
            continue
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        terms.append(w)
    return terms


def raw_words(text):
    return [w for w in re.findall(r"[a-z]+", str(text).lower())
            if w not in STOP_WORDS and len(w) >= 4]


def compact(text):
    """Letters only, lowercase: 'Mohenjo-daro' and 'mohenjodaro' both become 'mohenjodaro'."""
    return re.sub(r"[^a-z]", "", str(text).lower())


def normalise(question, vocab):
    """Fix spelling and map synonyms against the words in the records."""
    out = []
    for w in re.findall(r"[a-z]+", question.lower()):
        if w in SYNONYMS:
            w = SYNONYMS[w]
        elif w not in vocab and w not in STOP_WORDS and len(w) >= 4:
            close = difflib.get_close_matches(w, vocab, n=1, cutoff=FUZZY_CUTOFF)
            if close:
                w = close[0]
        out.append(w)
    return " ".join(out)


def requested_province(question):
    words = set(re.findall(r"[a-z]+", question.lower()))
    for key, province in PROVINCE_WORDS.items():
        if key in words:
            return province
    return None


def is_count_question(question):
    return bool(re.match(r"^\s*(how many|number of|count|total)", question.lower()))


def fmt_year(y):
    y = int(y)
    return f"{-y} BC" if y < 0 else f"{y} CE"


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", str(text).strip())
    return [p for p in parts if p]


@dataclass
class Site:
    site_id: str
    name: str
    city: str
    province: str
    era: str
    site_type: str
    source_url: str
    latitude: float
    longitude: float
    era_start: int
    era_end: int
    sentences: list
    terms: set = field(default_factory=set)


@dataclass
class Result:
    site: Site
    score: float
    evidence_sentence: str
    mode: str = "retrieval"  # "fact" for named-site answers, "retrieval" otherwise


class TruthRetriever:
    def __init__(self, df):
        self.sites = []
        docs = []
        for _, row in df.iterrows():
            sentences = [s for s in split_sentences(row["description"])
                         if not PROVENANCE.match(s)]
            site = Site(
                row["site_id"], row["name"], row["city"], row["province"],
                row["era"], row["site_type"], row["source_url"],
                float(row["latitude"]), float(row["longitude"]),
                int(row["era_start"]), int(row["era_end"]), sentences,
            )
            doc = " ".join([row["name"], row["city"], row["province"],
                            row["era"], row["site_type"]] + sentences)
            site.terms = set(content_terms(doc))
            self.sites.append(site)
            docs.append(doc)
        # The spelling list includes the question words too, so typos like 'wher' are fixed.
        self.vocab = sorted({w for d in docs for w in raw_words(d)}
                            | COVERED | LOCATION_WORDS | ERA_WORDS | TYPE_WORDS)
        self.vectorizer = TfidfVectorizer(analyzer=content_terms)
        self.matrix = self.vectorizer.fit_transform(docs)

    def clean(self, question):
        """
        First, rewrite any joined or spaced form of a site name ('mohenjodaro',
        'mohenjo daro') into the record's own name. Then fix spelling and synonyms.
        """
        q = question
        for site in self.sites:
            cname = compact(site.name)
            if not cname:
                continue
            pattern = r"[\s\-]*".join(re.escape(c) for c in cname)
            q = re.sub(pattern, site.name, q, flags=re.IGNORECASE)
        return normalise(q, self.vocab)

    def _named_match(self, question):
        """Find the site(s) the question names. Returns (sites, out_of_scope)."""
        q_clean = self.clean(question)
        q_terms = set(content_terms(q_clean))
        matched = []
        for site in self.sites:
            name_terms = set(content_terms(site.name))
            if name_terms and name_terms <= q_terms:
                matched.append((len(name_terms), site))
        if not matched:
            return [], False

        longest = max(n for n, _ in matched)
        chosen = [s for n, s in matched if n == longest][:TOP_K]

        name_words = set()
        for s in chosen:
            name_words |= set(content_terms(s.name))
        leftover = [w for w in q_terms if w not in name_words]
        out_of_scope = any(not self._explained(w, chosen) for w in leftover)
        return chosen, out_of_scope

    def _explained(self, word, sites):
        """True if the word is covered by the scope list or by the named site's record."""
        if word in COVERED:
            return True
        for s in sites:
            pool = set(s.terms) | set(content_terms(s.city)) | set(content_terms(s.province))
            if word in pool:
                return True
            if len(word) >= 4 and difflib.get_close_matches(word, list(pool), n=1,
                                                           cutoff=SCOPE_CUTOFF):
                return True
        return False

    def out_of_scope(self, question):
        """True if the question names a site but asks for something the records lack."""
        if set(re.findall(r"[a-z]+", question.lower())) & LIST_WORDS:
            return False
        chosen, oos = self._named_match(question)
        return bool(chosen) and oos

    def ungrounded(self, question, site):
        """Question words that the best matching record does not contain or cover."""
        pool = list(site.terms | COVERED)
        bad = []
        for w in set(content_terms(self.clean(question))):
            if w in site.terms or w in COVERED:
                continue
            if len(w) >= 4 and difflib.get_close_matches(w, pool, n=1, cutoff=SCOPE_CUTOFF):
                continue
            bad.append(w)
        return bad

    def retrieve(self, question, k=TOP_K):
        q_clean = self.clean(question)
        words = set(re.findall(r"[a-z]+", q_clean))

        if not (words & LIST_WORDS):
            chosen, oos = self._named_match(question)
            if chosen:
                if oos:
                    return []
                return [Result(s, 1.0, self._fact_line(s, words), mode="fact") for s in chosen]

        query = self.vectorizer.transform([q_clean])
        scores = cosine_similarity(query, self.matrix)[0]
        province = requested_province(q_clean)
        if province:
            scores = np.array([
                s if site.province == province else -1.0
                for s, site in zip(scores, self.sites)
            ])
        q_terms = set(content_terms(q_clean))
        order = scores.argsort()[::-1][:k]
        return [Result(self.sites[i], float(scores[i]),
                       self._best_sentence(self.sites[i], q_terms))
                for i in order]

    def _fact_line(self, site, words):
        loc = f"{site.city}, {site.province}"
        coords = f"{site.latitude:.4f}, {site.longitude:.4f}"
        period = f"{fmt_year(site.era_start)} to {fmt_year(site.era_end)}"
        if words & LOCATION_WORDS:
            return f"Location: {loc}. Coordinates: {coords}."
        if words & ERA_WORDS:
            return f"Period: {site.era}, {period}."
        if words & TYPE_WORDS:
            return f"Type: {site.site_type}."
        return (f"{site.site_type} in {loc}. Period: {site.era}, {period}. "
                f"Coordinates: {coords}.")

    def count_matches(self, question):
        q = self.clean(question)
        province = requested_province(q)
        subject = set(content_terms(q)) - COUNT_WORDS
        if province:
            subject -= set(content_terms(province))
        matches = []
        for site in self.sites:
            if province and site.province != province:
                continue
            if subject <= site.terms:
                matches.append(site)
        return matches

    def _best_sentence(self, site, q_terms):
        if not site.sentences:
            return ""
        return max(site.sentences, key=lambda s: len(q_terms & set(content_terms(s))))

    def coverage(self, question, results):
        if results and results[0].mode == "fact":
            return 1.0
        q = set(content_terms(self.clean(question)))
        if not q or not results:
            return 0.0
        return len(q & results[0].site.terms) / len(q)

    def should_answer(self, question, results):
        if not results:
            return False
        if results[0].mode == "fact":
            return True
        if results[0].score < ABSTAIN_THRESHOLD:
            return False
        if self.ungrounded(question, results[0].site):
            return False
        return self.coverage(question, results) >= COVERAGE_THRESHOLD


if __name__ == "__main__":
    df, problems = load_and_check()
    if problems:
        print("Fix the data first:", problems)
    else:
        retriever = TruthRetriever(df)
        print(f"Sites indexed: {len(retriever.sites)}")
        question = input("Ask a question: ")
        if is_count_question(question):
            matches = retriever.count_matches(question)
            print(f"{len(matches)} site(s) in the dataset match.")
            for s in matches:
                print(f"  - {s.name} ({s.province}) | {s.source_url}")
        else:
            results = retriever.retrieve(question)
            if not retriever.should_answer(question, results):
                print(ABSTAIN_MESSAGE)
            else:
                for r in results:
                    print(f"{r.site.name} | {r.evidence_sentence}")
                    print(f"      source: {r.site.source_url}")