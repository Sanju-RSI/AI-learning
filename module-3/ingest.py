# Read .md, .txt, and .html files and turn them into plain text.

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Document:
    source: str
    kind: str
    text: str


def clean(text: str) -> str:
    # Trim each line, then collapse extra blank lines into one.
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(lines).strip()
    while "\n\n\n" in cleaned:
        cleaned = cleaned.replace("\n\n\n", "\n\n")
    return cleaned


def parse_markdown(raw: str) -> str:
    # "# Title" becomes "Title". **bold** and `code` marks are removed.
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"^#+\s*", "", line)
        line = line.replace("**", "").replace("`", "")
        lines.append(line)
    return clean("\n".join(lines))


def parse_html(raw: str) -> str:
    # Drop <script> blocks first so their text is not kept, then drop all tags.
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return clean(text)


def load_documents(root: Path) -> list[Document]:
    documents = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix not in (".md", ".txt", ".html"):
            continue
        raw = path.read_text(encoding="utf-8")
        if suffix == ".md":
            kind, text = "markdown", parse_markdown(raw)
        elif suffix == ".html":
            kind, text = "html", parse_html(raw)
        else:
            kind, text = "text", clean(raw)
        documents.append(Document(path.name, kind, text))
    return documents
