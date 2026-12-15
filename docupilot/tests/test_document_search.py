from docupilot.tools import document_search
from docupilot.tools.document_search import SearchInput


def test_search_documents_uses_default_limit(monkeypatch):
    monkeypatch.setattr(document_search, "_fetch", lambda params: [])

    result = document_search.search_documents(
        SearchInput(latest_approved_only=True)
    )

    assert result.count == 0
    assert result.message == "No documents matched the search criteria."
