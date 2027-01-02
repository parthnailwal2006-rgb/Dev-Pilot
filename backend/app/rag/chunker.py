import hashlib
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

import tree_sitter_javascript as tsjs
import tree_sitter_python as tspython
import tree_sitter_typescript as tsts
from tree_sitter import Language, Parser

EXCLUDED_DIRS = {"node_modules", ".git", "dist", "build", "__pycache__", ".venv", "venv", "coverage"}
EXCLUDED_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock"}
MAX_FILE_BYTES = 250_000
MAX_CHUNK_CHARS = 6_000

# Language objects are immutable and thread-safe; Parser instances are created per call.
_LANGUAGES: dict[str, tuple[str, Language]] = {
    ".py": ("python", Language(tspython.language())),
    ".js": ("javascript", Language(tsjs.language())),
    ".jsx": ("javascript", Language(tsjs.language())),
    ".ts": ("typescript", Language(tsts.language_typescript())),
    ".tsx": ("typescript", Language(tsts.language_tsx())),
}
_SYMBOL_TYPES = {
    "function_definition",
    "class_definition",
    "function_declaration",
    "class_declaration",
    "method_definition",
    "arrow_function",
}


@dataclass
class CodeChunk:
    """A single AST- or line-window-extracted code chunk ready for embedding and indexing."""

    file_path: str
    language: str
    symbol_name: str
    symbol_type: str
    start_line: int
    end_line: int
    content: str
    content_hash: str


def should_index_file(rel_path: str, size_bytes: int) -> bool:
    """Return True if a repository-relative path is eligible for indexing."""
    if not rel_path or size_bytes > MAX_FILE_BYTES or "\\" in rel_path:
        return False
    p = Path(rel_path)
    if rel_path.startswith("/") or p.is_absolute() or PureWindowsPath(rel_path).drive or ".." in p.parts:
        return False
    if p.name in EXCLUDED_FILES:
        return False
    if any(part in EXCLUDED_DIRS or (part.startswith(".") and part not in {".", ".."}) for part in p.parts):
        return False
    return p.suffix.lower() in {".py", ".js", ".jsx", ".ts", ".tsx", ".sql"}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_ARROW_SCOPE_STOPS = {
    "function_declaration",
    "function_expression",
    "function_definition",
    "method_definition",
    "arrow_function",
    "class_declaration",
    "class_definition",
    "variable_declarator",
    "pair",
    "object",
}
_JSX_ATTR_NAME_TYPES = {"property_identifier", "jsx_namespace_name", "identifier"}


def _extract_symbol_name(node, data: bytes) -> str:
    name_node = node.child_by_field_name("name")
    if name_node is not None:
        return data[name_node.start_byte:name_node.end_byte].decode("utf-8", errors="ignore")

    if node.type == "arrow_function" and node.parent is not None:
        for field in ("name", "key", "property"):
            name_node = node.parent.child_by_field_name(field)
            if name_node is not None:
                return data[name_node.start_byte:name_node.end_byte].decode("utf-8", errors="ignore")

        parent = node.parent
        while parent is not None:
            if parent.type == "jsx_attribute":
                attr_name = parent.child_by_field_name("name")
                if attr_name is None:
                    attr_name = next(
                        (child for child in parent.named_children if child.type in _JSX_ATTR_NAME_TYPES),
                        None,
                    )
                if attr_name is not None:
                    return data[attr_name.start_byte:attr_name.end_byte].decode("utf-8", errors="ignore")
                break
            if parent.type in _ARROW_SCOPE_STOPS:
                break
            parent = parent.parent

    return ""


def chunk_source(file_path: str, source: str) -> list[CodeChunk]:
    """Chunk source code by AST symbols (with overlapping line-window fallback)."""
    if "\x00" in source:
        return []

    ext = Path(file_path).suffix.lower()
    if ext not in _LANGUAGES:
        return _line_fallback(file_path, "sql" if ext == ".sql" else "text", source)

    lang, language = _LANGUAGES[ext]
    parser = Parser(language)
    data = source.encode("utf-8")
    tree = parser.parse(data)
    chunks: list[CodeChunk] = []
    covered_lines: set[int] = set()

    def walk(node) -> None:
        if node.type in _SYMBOL_TYPES:
            symbol_name = _extract_symbol_name(node, data)
            snippet = data[node.start_byte:node.end_byte].decode("utf-8", errors="ignore")
            start_line = node.start_point[0] + 1
            end_line = node.end_point[0] + 1
            covered_lines.update(range(start_line, end_line + 1))
            if len(snippet) > MAX_CHUNK_CHARS:
                chunks.extend(
                    _line_fallback(
                        file_path,
                        lang,
                        snippet,
                        start_line_offset=start_line - 1,
                        symbol_name=symbol_name,
                        symbol_type=node.type,
                    )
                )
            else:
                chunks.append(
                    CodeChunk(
                        file_path=file_path,
                        language=lang,
                        symbol_name=symbol_name,
                        symbol_type=node.type,
                        start_line=start_line,
                        end_line=end_line,
                        content=snippet,
                        content_hash=_hash(snippet),
                    )
                )
        for child in node.children:
            walk(child)

    walk(tree.root_node)
    if not chunks:
        return _line_fallback(file_path, lang, source)

    # Preserve non-symbol top-level code (constants, routers, SQL, module setup).
    all_lines = source.splitlines()
    gap_start: int | None = None
    for idx in range(len(all_lines)):
        line_no = idx + 1
        is_covered = line_no in covered_lines
        if not is_covered and gap_start is None:
            gap_start = line_no
        elif is_covered and gap_start is not None:
            gap_text = "\n".join(all_lines[gap_start - 1 : line_no - 1])
            if gap_text.strip():
                chunks.extend(
                    _line_fallback(
                        file_path,
                        lang,
                        gap_text,
                        start_line_offset=gap_start - 1,
                        symbol_name="",
                        symbol_type="module",
                    )
                )
            gap_start = None
    if gap_start is not None:
        gap_text = "\n".join(all_lines[gap_start - 1 :])
        if gap_text.strip():
            chunks.extend(
                _line_fallback(
                    file_path,
                    lang,
                    gap_text,
                    start_line_offset=gap_start - 1,
                    symbol_name="",
                    symbol_type="module",
                )
            )
    chunks.sort(key=lambda c: (c.start_line, c.end_line))
    return chunks


def _line_fallback(
    file_path: str,
    language: str,
    source: str,
    window: int = 80,
    overlap: int = 15,
    start_line_offset: int = 0,
    symbol_name: str = "",
    symbol_type: str = "block",
) -> list[CodeChunk]:
    """Split source into overlapping line windows when AST symbols are unavailable or oversized."""
    lines = source.splitlines()
    if not lines:
        return []
    step = max(1, window - max(0, overlap))
    out: list[CodeChunk] = []

    def _emit_chunk(start_ln: int, end_ln: int, text: str) -> None:
        if not text.strip():
            return
        if len(text) <= MAX_CHUNK_CHARS:
            out.append(
                CodeChunk(
                    file_path=file_path,
                    language=language,
                    symbol_name=symbol_name,
                    symbol_type=symbol_type,
                    start_line=start_ln,
                    end_line=end_ln,
                    content=text,
                    content_hash=_hash(text),
                )
            )
            return
        # Cap oversized/minified blocks strictly to MAX_CHUNK_CHARS with small overlap.
        char_overlap = min(200, MAX_CHUNK_CHARS // 4)
        char_step = max(1, MAX_CHUNK_CHARS - char_overlap)
        cur_offset = 0
        cur_line = start_ln
        for offset in range(0, len(text), char_step):
            end_offset = min(offset + MAX_CHUNK_CHARS, len(text))
            piece = text[offset:end_offset]
            cur_line += text.count("\n", cur_offset, offset)
            cur_offset = offset
            if piece.strip():
                # Exclude leading/trailing bare newlines so boundary '\n' does not shift line bounds.
                lead_nl = len(piece) - len(piece.lstrip("\n"))
                trail_nl = len(piece) - len(piece.rstrip("\n"))
                piece_start = cur_line + lead_nl
                piece_end = cur_line + piece.count("\n") - trail_nl
                out.append(
                    CodeChunk(
                        file_path=file_path,
                        language=language,
                        symbol_name=symbol_name,
                        symbol_type=symbol_type,
                        start_line=piece_start,
                        end_line=piece_end,
                        content=piece,
                        content_hash=_hash(piece),
                    )
                )
            if end_offset >= len(text):
                break

    for start in range(0, len(lines), step):
        end = min(start + window, len(lines))
        block = "\n".join(lines[start:end])
        _emit_chunk(start_line_offset + start + 1, start_line_offset + end, block)
        if end >= len(lines):
            break
    return out
