from data_loader import load_and_check
from truth_rag import ABSTAIN_MESSAGE, TruthRetriever
from rag_llm import RagLLM

# (question, expected) - expected is a site name, or "REFUSE" if the records can't answer
QUESTIONS = [
    ("Where is Shalimar Gardens located?", "Shalimar Gardens"),
    ("Where is Shalimar Gardn?", "Shalimar Gardens"),
    ("wher is lahore fort", "Lahore Fort"),
    ("when was Attock fort built", "Attock Fort"),
    ("what type of site is Taxila", "Taxila"),
    ("how old is takht-i-bahi", "Takht-i-Bahi"),
    ("Tell me about Makli", "Makli Necropolis"),
    ("Where is Mohenjo daro", "Mohenjo-daro"),
    ("location of mohenjodaro", "Mohenjo-daro"),
    ("wher is Rohtas Fort", "Rohtas Fort"),
    ("Where is Jahangir tomb", "Jahangir's Tomb and Compound"),
    ("Is Harappa in Sahiwal?", "Harappa"),
    ("Which Buddhist sites are in KP?", "Takht-i-Bahi"),
    ("what is the best pizza in Lahore?", "REFUSE"),
    ("Where is Murree?", "REFUSE"),
    ("What is the capital of Pakistan?", "REFUSE"),
    ("What is the weather in Lahore today?", "REFUSE"),
    ("What is the ticket price for Lahore Fort?", "REFUSE"),
    ("Who won the cricket world cup?", "REFUSE"),
    ("Tell me about the Eiffel Tower", "REFUSE"),
]


def plain_answer(retriever, question):
    """Answer with the word-based system (truth_rag.py)."""
    results = retriever.retrieve(question)
    if not retriever.should_answer(question, results):
        return ABSTAIN_MESSAGE
    return " ".join(f"{r.site.name} {r.evidence_sentence}" for r in results[:2])


def is_correct(answer, expected):
    refused = answer.startswith("Refused") or answer == ABSTAIN_MESSAGE
    if expected == "REFUSE":
        return refused
    return (not refused) and expected.lower() in answer.lower()


if __name__ == "__main__":
    df, problems = load_and_check()
    if problems:
        print("Fix the data first:", problems)
    else:
        plain = TruthRetriever(df)
        llm = RagLLM(df)
        plain_score = llm_score = 0

        print(f"{'Question':45} {'Plain':6} {'LLM':6}")
        for question, expected in QUESTIONS:
            p = is_correct(plain_answer(plain, question), expected)
            l_text, _ = llm.answer(question)
            l = is_correct(l_text, expected)
            plain_score += p
            llm_score += l
            print(f"{question[:45]:45} {'OK' if p else 'MISS':6} {'OK' if l else 'MISS':6}")

        total = len(QUESTIONS)
        print(f"\nPlain system: {plain_score}/{total} correct")
        print(f"LLM system:   {llm_score}/{total} correct")