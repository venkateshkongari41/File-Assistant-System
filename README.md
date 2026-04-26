# File Assistant System

This repository implements a small resume file assistant with structured file system tools and LLM integration.

## Setup

1. Create a Python virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Tools

- `fs_tools.py`
  - `read_file(filepath: str) -> dict`
  - `list_files(directory: str, extension: str = None) -> list`
  - `write_file(filepath: str, content: str) -> dict`
  - `search_in_file(filepath: str, keyword: str) -> dict`

- `llm_file_assistant.py`
  - Uses OpenAI function calling when `OPENAI_API_KEY` is set.
  - Falls back to local resume operations when no API key is available.

## Sample Data

The `resumes/` directory contains sample resume files for testing. Add your own resumes in `.txt`, `.docx`, or `.pdf` format.

## Usage

### Run the assistant

```bash
python llm_file_assistant.py
```

Then type a query such as:

- `Read all resumes in the resumes folder`
- `Find resumes mentioning Python experience`
- `Create a summary file for Venkatesh_Kongari_Resume - 2025.pdf`

### Use the file tools directly

```python
from fs_tools import read_file, list_files, search_in_file

print(list_files('resumes', extension='.txt'))
print(read_file('resumes/john_doe.txt'))
print(search_in_file('resumes/john_doe.txt', 'Python'))
```

## Notes

- `read_file` supports `.txt`, `.pdf`, and `.docx` input files.
- `search_in_file` performs case-insensitive keyword matching and returns context snippets.
- `write_file` creates parent directories if required.
