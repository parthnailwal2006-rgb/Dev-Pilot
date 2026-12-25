from app.rag.chunker import chunk_source, should_index_file


def test_should_index_file_filters_excluded_hidden_and_traversal():
    assert should_index_file("app/auth.py", 120) is True
    assert should_index_file("db/schema.sql", 500) is True
    assert should_index_file("node_modules/a.js", 10) is False
    assert should_index_file("package-lock.json", 10) is False
    assert should_index_file("app/big.py", 300_000) is False
    assert should_index_file(".github/workflows/ci.py", 100) is False
    assert should_index_file(".hidden/secret.py", 100) is False
    assert should_index_file("../outside.py", 100) is False
    assert should_index_file("/etc/passwd.py", 100) is False
    assert should_index_file("C:\\Windows\\system.py", 100) is False


def test_chunk_source_python_function_and_class_methods():
    src = (
        "class AuthService:\n"
        "    def login(self, user):\n"
        "        return True\n\n"
        "def helper():\n"
        "    return 1\n"
    )
    chunks = chunk_source("auth.py", src)
    names = [c.symbol_name for c in chunks]
    assert "AuthService" in names
    assert "login" in names
    assert "helper" in names
    assert all(len(c.content_hash) == 64 for c in chunks)


def test_chunk_source_js_arrow_functions():
    src = (
        "const greet = (name) => `hi ${name}`;\n"
        "const handlers = {\n"
        "  onClick: () => 42,\n"
        "};\n"
        "items.map((x) => x + 1);\n"
    )
    chunks = chunk_source("app.js", src)
    names = [c.symbol_name for c in chunks]
    assert "greet" in names
    assert "onClick" in names
    assert "" in names  # anonymous callback still captured cleanly with empty symbol_name


def test_chunk_source_rejects_binary_nul_bytes():
    assert chunk_source("fake.py", "ELF\x00\x01\x02binary") == []


def test_chunk_source_sql_uses_overlapping_line_windows():
    lines = [f"SELECT {i};" for i in range(1, 101)]
    chunks = chunk_source("queries.sql", "\n".join(lines))
    assert len(chunks) == 2
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 80
    # Overlaps by 15 lines (starts at 66) and ends at 100
    assert chunks[1].start_line == 66
    assert chunks[1].end_line == 100


def test_chunk_source_splits_oversized_ast_symbol_and_captures_nested_functions():
    from app.rag.chunker import MAX_CHUNK_CHARS

    big_body = "\n".join(f"    value_{i} = {i}" for i in range(500))
    source = (
        "def outer():\n"
        "    def inner_helper():\n"
        "        return 42\n"
        f"{big_body}\n"
    )
    chunks = chunk_source("big.py", source)
    assert all(len(c.content) <= MAX_CHUNK_CHARS for c in chunks)
    assert any(c.symbol_name == "outer" and "value_499" in c.content for c in chunks)
    assert any(c.symbol_name == "inner_helper" for c in chunks)
