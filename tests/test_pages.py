from app.pages import read_page, split_into_chunks

HTML = """<html><head><title>Housing</title></head><body>
<nav><p>Menu</p></nav>
<main><h1>Apply for housing</h1><ul><li><p>Submit the form.</p></li></ul>
<a href="/dining#hours">Dining</a></main>
<footer><p>Copyright</p></footer></body></html>"""


def test_read_page_keeps_content_and_drops_menus():
    title, lines, links = read_page(HTML, "https://example.edu/housing")
    assert title == "Housing"
    assert lines == ["Apply for housing", "Submit the form."]
    assert links == ["https://example.edu/dining"]


def test_chunks_overlap_and_lose_nothing():
    lines = [f"line {n} " + "x" * 40 for n in range(10)]
    chunks = split_into_chunks(lines, size=150)
    assert all(any(line in chunk for chunk in chunks) for line in lines)
    assert chunks[1].startswith(chunks[0].split("\n")[-1])


def test_no_extra_chunk_made_only_of_overlap():
    assert len(split_into_chunks(["a" * 100, "b" * 100], size=150)) == 1
