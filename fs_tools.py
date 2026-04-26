import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx"}


def _format_metadata(filepath: str) -> Dict[str, Any]:
    path = Path(filepath)
    stat = path.stat()
    return {
        "filepath": str(path.resolve()),
        "name": path.name,
        "extension": path.suffix.lower(),
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
    }


def read_file(filepath: str) -> Dict[str, Any]:
    """Read a resume file and return extracted text plus metadata."""
    path = Path(filepath)
    if not path.exists():
        return {"success": False, "error": f"File does not exist: {filepath}"}
    if not path.is_file():
        return {"success": False, "error": f"Not a file: {filepath}"}

    ext = path.suffix.lower()
    try:
        if ext == ".txt":
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        elif ext == ".pdf":
            try:
                from PyPDF2 import PdfReader
            except ImportError as exc:
                return {"success": False, "error": "PyPDF2 is required to read PDF files. Install with pip install PyPDF2."}
            reader = PdfReader(str(path))
            pages = [page.extract_text() or "" for page in reader.pages]
            content = "\n\n".join(pages)
        elif ext == ".docx":
            try:
                import docx
            except ImportError:
                return {"success": False, "error": "python-docx is required to read DOCX files. Install with pip install python-docx."}
            document = docx.Document(str(path))
            paragraphs = [para.text for para in document.paragraphs if para.text.strip()]
            content = "\n".join(paragraphs)
        else:
            return {"success": False, "error": f"Unsupported file type: {ext}. Supported types: {', '.join(SUPPORTED_EXTENSIONS)}"}

        metadata = _format_metadata(str(path))
        return {
            "success": True,
            "content": content.strip(),
            "metadata": metadata,
        }
    except Exception as exc:
        return {"success": False, "error": f"Unable to read file {filepath}: {exc}"}


def list_files(directory: str, extension: Optional[str] = None) -> List[Dict[str, Any]]:
    """List files in a directory and optionally filter by extension."""
    path = Path(directory)
    if not path.exists() or not path.is_dir():
        return []

    normalized_ext = extension.lower() if extension else None
    if normalized_ext and not normalized_ext.startswith("."):
        normalized_ext = f".{normalized_ext}"

    files: List[Dict[str, Any]] = []
    for entry in sorted(path.iterdir()):
        if not entry.is_file():
            continue
        if normalized_ext and entry.suffix.lower() != normalized_ext:
            continue
        stat = entry.stat()
        files.append(
            {
                "filepath": str(entry.resolve()),
                "name": entry.name,
                "extension": entry.suffix.lower(),
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            }
        )
    return files


def write_file(filepath: str, content: str) -> Dict[str, Any]:
    """Write content to a file, creating directories if needed."""
    path = Path(filepath)
    try:
        if path.parent:
            path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            handle.write(content)
        return {"success": True, "filepath": str(path.resolve())}
    except Exception as exc:
        return {"success": False, "error": f"Unable to write file {filepath}: {exc}"}


def search_in_file(filepath: str, keyword: str) -> Dict[str, Any]:
    """Search inside a file for a keyword and return matches with context."""
    if not keyword:
        return {"success": False, "error": "Keyword is required."}

    result = read_file(filepath)
    if not result.get("success"):
        return result

    content = result.get("content", "")
    lowered = content.lower()
    term = keyword.lower()
    matches: List[Dict[str, Any]] = []
    index = 0
    context_radius = 40

    while True:
        index = lowered.find(term, index)
        if index == -1:
            break
        start = max(0, index - context_radius)
        end = min(len(content), index + len(term) + context_radius)
        context = content[start:end].replace("\n", " ")
        matches.append(
            {
                "match": content[index : index + len(term)],
                "position": index,
                "context": context.strip(),
            }
        )
        index += len(term)

    return {
        "success": True,
        "filepath": filepath,
        "keyword": keyword,
        "matches": matches,
    }


if __name__ == "__main__":
    from pprint import pprint

    print("fs_tools module loaded. Use read_file, list_files, write_file, and search_in_file.")
    pprint(list_files("resumes"))
