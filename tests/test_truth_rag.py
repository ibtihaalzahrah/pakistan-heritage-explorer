import pytest

from data_loader import load_and_check
from truth_rag import TruthRetriever


@pytest.fixture(scope="module")
def retriever():
    df, problems = load_and_check()
    assert not problems
    return TruthRetriever(df)


def test_unanswerable_question_is_refused(retriever):
    q = "What is the best pizza in Lahore?"
    results = retriever.retrieve(q)
    assert not retriever.should_answer(q, results)


def test_mughal_forts_in_punjab_are_found(retriever):
    q = "Which Mughal forts are in Punjab?"
    names = [r.site.name for r in retriever.retrieve(q, k=3)]
    assert "Lahore Fort" in names
    assert "Attock Fort" in names


def test_named_province_is_respected(retriever):
    q = "Which forts are in Sindh?"
    results = retriever.retrieve(q, k=5)
    assert results, "expected some results"
    assert all(r.site.province == "Sindh" for r in results)
    

def test_location_of_named_site(retriever):
    q = "Where is Shalimar Gardens located?"
    results = retriever.retrieve(q)
    assert results[0].site.name == "Shalimar Gardens"
    assert "Lahore" in results[0].evidence_sentence
    assert retriever.should_answer(q, results)