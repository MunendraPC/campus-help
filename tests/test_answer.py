from app import answer

PASSAGES = [
    {"url": "https://example.edu/a", "title": "A", "passage": "Permits cost ten dollars."},
    {"url": "https://example.edu/b", "title": "B", "passage": "Other text."},
]


def fake(**reply):
    return lambda prompt: reply


def test_answer_keeps_only_real_sources():
    result = answer.write_answer("cost?", PASSAGES, fake(answered=True, answer="Ten dollars.", sources=[1, 1, 9]))
    assert result["sources"] == [{"url": "https://example.edu/a", "title": "A"}]


def test_answer_without_a_source_is_refused():
    result = answer.write_answer("cost?", PASSAGES, fake(answered=True, answer="A guess.", sources=[]))
    assert result == {"answered": False, "answer": answer.DONT_KNOW, "sources": []}


def test_model_is_not_called_when_search_finds_nothing():
    def explode(prompt):
        raise AssertionError("should not be called")

    assert answer.write_answer("cost?", [], explode)["answered"] is False


def test_source_numbers_are_removed_from_the_text():
    result = answer.write_answer("cost?", PASSAGES, fake(answered=True, answer="Ten dollars (Source [1]).", sources=[1]))
    assert result["answer"] == "Ten dollars."


def test_source_mentions_leave_no_fragments():
    clean = answer.remove_source_numbers
    assert clean("Yes, both are needed. Sources [1], [2], and [3] all confirm this.") == "Yes, both are needed."
    assert clean("No. According to source [2], walking is not graduating.") == "No. Walking is not graduating."
    assert clean("Yes, according to source [4], the bookstore counts.") == "Yes, the bookstore counts."
    assert clean("The plan is binding. Source [3] states: 'x'") == "The plan is binding."
    assert clean("Up to 12 months. (Sources [1], [2])") == "Up to 12 months."
    assert clean("Email them. Sources: [1], [2]") == "Email them."
