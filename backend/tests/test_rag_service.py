from langchain_core.documents import Document

from app.services.rag_service import REFUSAL, RAGService


class FakeVectorStore:
    def __init__(self, results):
        self.results = list(results)
        self.queries = []

    def similarity_search_with_score(self, query, k):
        self.queries.append((query, k))
        if not self.results:
            return []
        return self.results.pop(0)


class FakeRAGService(RAGService):
    def __init__(self, vector_db, responses, **kwargs):
        super().__init__(vector_db=vector_db, **kwargs)
        self.responses = list(responses)

    def _generate_text(self, _prompt):
        return self.responses.pop(0)


def test_answer_critique_rewrites_and_retries_before_returning_grounded_answer():
    evidence = Document(
        page_content="The annual report lists 42 active locations.",
        metadata={"source": "annual-report.pdf", "page": 2},
    )
    vector_db = FakeVectorStore([[(evidence, 0.2)], [(evidence, 0.15)]])
    service = FakeRAGService(
        vector_db,
        [
            "There are 43 active locations.",
            "RETRY: The answer conflicts with the evidence.",
            "active locations in the annual report",
            "The report lists 42 active locations [annual-report.pdf, page 2].",
            "PASS",
        ],
        max_retries=1,
    )

    result = service.ask_question("How many locations are active?")

    assert result["status"] == "answered"
    assert result["retry_count"] == 1
    assert "42 active locations" in result["answer"]
    assert result["sources"] == [
        {"source": "annual-report.pdf", "page": 2, "relevance": 0.833}
    ]
    assert [query for query, _ in vector_db.queries] == [
        "How many locations are active?",
        "active locations in the annual report",
    ]
    assert [step["result"] for step in result["trace"]] == [
        "retry requested",
        "grounded",
    ]


def test_empty_retrieval_refuses_without_calling_generation():
    vector_db = FakeVectorStore([[]])
    service = FakeRAGService(vector_db, [], max_retries=0)

    result = service.ask_question("What is in the missing file?")

    assert result["answer"] == REFUSAL
    assert result["status"] == "insufficient_evidence"
    assert result["sources"] == []
    assert result["retry_count"] == 0


def test_only_user_and_assistant_history_is_kept():
    history = [
        {"role": "system", "content": "discard"},
        {"role": "user", "content": "Previous question"},
        {"role": "assistant", "content": "Previous answer"},
    ]

    assert RAGService._format_history(history) == (
        "user: Previous question\nassistant: Previous answer"
    )

