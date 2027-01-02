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


def test_chunk_source_preserves_line_ranges_for_char_split_windows():
    from app.rag.chunker import MAX_CHUNK_CHARS

    # 60 lines inside a function starting at line 10; each line is ~150 chars (~9,000 chars total),
    # forcing _emit_chunk to character-split a single 80-line window.
    prefix_lines = [f"# header {i}" for i in range(1, 10)]
    body_lines = [f"    line_{i:02d} = '{'x' * 135}'" for i in range(1, 61)]
    source = "\n".join(prefix_lines + ["def huge_window():"] + body_lines)

    chunks = chunk_source("huge_window.py", source)
    fn_chunks = [c for c in chunks if c.symbol_name == "huge_window"]

    assert len(fn_chunks) >= 2
    assert all(len(c.content) <= MAX_CHUNK_CHARS for c in fn_chunks)
    assert fn_chunks[0].start_line == 10
    assert fn_chunks[-1].end_line == 70
    # Each split piece gets its own narrower range instead of repeating (10, 70).
    assert fn_chunks[0].end_line < fn_chunks[-1].end_line
    assert fn_chunks[1].start_line > fn_chunks[0].start_line
    # Overlapping characters allow adjacent pieces to share at most a boundary line,
    # and the second piece's start line must match where its first non-newline text lives.
    src_lines = source.splitlines()
    for c in fn_chunks:
        first_text_line = next(ln for ln in c.content.splitlines() if ln)
        last_text_line = next(ln for ln in reversed(c.content.splitlines()) if ln)
        assert first_text_line in src_lines[c.start_line - 1]
        assert last_text_line in src_lines[c.end_line - 1]


def test_chunk_source_extracts_jsx_and_tsx_arrow_attribute_names():
    src = (
        "const handleSubmit = (e) => e;\n"
        "const obj = { onHover: () => 1 };\n"
        "export function App() {\n"
        "  return (\n"
        "    <button\n"
        "      onClick={() => handleSubmit(event)}\n"
        "      onKeyDown={(e) => items.map((x) => x + 1)}\n"
        "      onFocus={useCallback(() => doFocus(), [])}\n"
        "      onBlur={cond ? () => a() : () => b()}\n"
        "      ns:attr={() => 1}\n"
        "    />\n"
        "  );\n"
        "}\n"
    )
    for filename in ("App.jsx", "App.tsx"):
        chunks = chunk_source(filename, src)
        arrows = [(c.symbol_name, c.content) for c in chunks if c.symbol_type == "arrow_function"]
        arrow_names = [name for name, _ in arrows]
        # Preserves variable-assigned and object-property arrow names.
        assert "handleSubmit" in arrow_names
        assert "onHover" in arrow_names
        # Extracts JSX attribute names (direct, wrapped, ternary, namespaced).
        assert "onClick" in arrow_names
        assert "onKeyDown" in arrow_names
        assert "onFocus" in arrow_names
        assert arrow_names.count("onBlur") == 2
        assert "ns:attr" in arrow_names
        # Nested callback inside onKeyDown must not inherit "onKeyDown".
        inner_map = [name for name, content in arrows if content.strip() == "(x) => x + 1"]
        assert inner_map == [""]
