from pathlib import Path
from typing import BinaryIO

from pypdf import PdfReader

PROJECT_DIR = Path(__file__).resolve().parent
JD_DIR = PROJECT_DIR / "data" / "jds"


def load_jds() -> list[dict[str, str]]:
    # Read each JD in filename order so results are predictable.
    return [
        {"source": path.name, "text": path.read_text(encoding="utf-8")}
        for path in sorted(JD_DIR.glob("*.txt"))
    ]


def read_resume(path: str | Path | BinaryIO) -> str:
    # Join the text from every page in the PDF.
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def chunk(text: str, size: int = 600, overlap: int = 100) -> list[str]:
    # Keep some text from the previous chunk for context.
    if size <= 0:
        raise ValueError("size must be positive.")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be between 0 and size - 1.")

    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start : start + size])
        if start + size >= len(text):
            break
        start += size - overlap
    return chunks


if __name__ == "__main__":
    jds = load_jds()
    jd_chunks = [chunk(jd["text"]) for jd in jds]
    print(f"Number of JDs: {len(jds)}")
    print(f"Total chunks: {sum(len(chunks) for chunks in jd_chunks)}")
    print(f"First chunk from {jds[0]['source']}:")
    print(jd_chunks[0][0])

    resume_text = read_resume(PROJECT_DIR / "data" / "demo_resume.pdf")
    print(f"\nFirst 300 characters of resume:\n{resume_text[:300]}")
