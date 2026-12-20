from atlas import config, rag


def test_each_section_gives_one_chunk():
    sections = sum(
        line.startswith("## ")
        for path in config.DOCS_DIR.glob("*.md")
        for line in path.read_text(encoding="utf-8").splitlines()
    )
    chunks = rag.load_chunks()
    assert len(chunks) == sections
    assert "grille-tarifaire > Cartes" in [chunk["source"] for chunk in chunks]


def test_chunks_fit_the_model():
    # The embedding model reads 512 tokens at most, so a longer section would be cut.
    for chunk in rag.load_chunks():
        words = len(chunk["text"].split())
        assert 0 < words <= 200, chunk["source"]
