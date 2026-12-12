from data_loader import load_and_check
from truth_rag import TruthRetriever
from rag_llm import RagLLM
from evaluation_questions import plain_answer, is_correct

QUESTIONS_2 = [
    ("Where is Lahore Fort?", "Lahore Fort"),
    ("how old is Rohtas fort", "Rohtas Fort"),
    ("Tell me about Attok fort", "Attock Fort"),
    ("where is Taxilla", "Taxila"),
    ("Is Taxila in Punjab?", "Taxila"),
    ("Where is the Shah Chiragh shrine?", "Shrine of Shah Chiragh"),
    ("Tell me about Harappa", "Harappa"),
    ("When was Takht-i-Bahi founded?", "Takht-i-Bahi"),
    ("Where is Chaukhandi?", "Chaukhandi Tombs"),
    ("Which fort is in Attock?", "Attock Fort"),
    ("What is the history of Makli?", "Makli Necropolis"),
    ("Who built the Lahore Fort?", "Lahore Fort"),
    ("What is the weather in Multan?", "REFUSE"),
    ("What is the entry fee for Shalimar Gardens?", "REFUSE"),
    ("Where is Badshahi Mosque?", "REFUSE"),
    ("Who is the prime minister of Pakistan?", "REFUSE"),
    ("Tell me about the Taj Mahal", "REFUSE"),
    ("Best hotel near Lahore Fort", "REFUSE"),
    ("Where can I buy shoes in Lahore?", "REFUSE"),
    ("What time does Mohenjo-daro open?", "REFUSE"),
]

if __name__ == "__main__":
    df, problems = load_and_check()
    if problems:
        print("Fix the data first:", problems)
    else:
        plain = TruthRetriever(df)
        llm = RagLLM(df)
        p_score = l_score = 0
        print(f"{'Question':45} {'Plain':6} {'LLM':6}")
        for question, expected in QUESTIONS_2:
            p = is_correct(plain_answer(plain, question), expected)
            l_text, _ = llm.answer(question)
            l = is_correct(l_text, expected)
            p_score += p
            l_score += l
            print(f"{question[:45]:45} {'OK' if p else 'MISS':6} {'OK' if l else 'MISS':6}")
        print(f"\nPlain system: {p_score}/{len(QUESTIONS_2)} correct")
        print(f"LLM system:   {l_score}/{len(QUESTIONS_2)} correct")