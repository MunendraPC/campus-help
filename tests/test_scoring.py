from eval.scoring import contains, found_the_page, judge


def test_whole_words_only():
    assert contains("No, you do not.", "no")
    assert not contains("I know", "no")
    assert contains("It costs $100.", "$100")
    assert not contains("It costs $1000.", "$100")


def test_verdicts():
    item = {"facts": [["12 months"]], "pages": ["opt"]}
    assert judge(item, {"answered": True, "answer": "Up to 12 months."}) == "correct"
    assert judge(item, {"answered": True, "answer": "Two years."}) == "wrong"
    assert judge(item, {"answered": False, "answer": ""}) == "missed"
    assert judge({"facts": None, "pages": []}, {"answered": True, "answer": "Paris"}) == "made_up"


def test_search_hit():
    assert found_the_page({"pages": ["opt"]}, [{"url": "https://x/opt/"}]) is True
    assert found_the_page({"pages": []}, []) is None
