import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

from fs_tools import list_files, read_file, search_in_file, write_file

TOOL_DEFINITIONS = [
    {
        "name": "read_file",
        "description": "Read a resume file and extract text with metadata.",
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to resume file to read.",
                }
            },
            "required": ["filepath"],
        },
    },
    {
        "name": "list_files",
        "description": "List files in a directory and return file metadata.",
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Directory path to scan for files.",
                },
                "extension": {
                    "type": "string",
                    "description": "Optional file extension filter such as .pdf or .txt.",
                },
            },
            "required": ["directory"],
        },
    },
    {
        "name": "search_in_file",
        "description": "Search a file for a keyword and return matching text snippets.",
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to file to search.",
                },
                "keyword": {
                    "type": "string",
                    "description": "Keyword to search for in the file.",
                },
            },
            "required": ["filepath", "keyword"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file, creating directories if needed.",
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to the file to write.",
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write to the file.",
                },
            },
            "required": ["filepath", "content"],
        },
    },
]


def call_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    if tool_name == "read_file":
        return read_file(arguments.get("filepath", ""))
    if tool_name == "list_files":
        return list_files(arguments.get("directory", ""), arguments.get("extension"))
    if tool_name == "search_in_file":
        return search_in_file(arguments.get("filepath", ""), arguments.get("keyword", ""))
    if tool_name == "write_file":
        return write_file(arguments.get("filepath", ""), arguments.get("content", ""))
    return {"success": False, "error": f"Unknown tool: {tool_name}"}


def _extract_file_targets(text: str) -> List[str]:
    return re.findall(r"[\w\-\_\.]+\.(pdf|txt|docx)", text, flags=re.IGNORECASE)


def openai_assistant(prompt: str) -> str:
    try:
        import openai
    except ImportError:
        return "OpenAI SDK is not installed. Install it with pip install openai to enable LLM integration."

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return "OPENAI_API_KEY is not set. Set the variable to enable OpenAI tool calling."
    openai.api_key = api_key
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    messages = [
        {
            "role": "system",
            "content": "You are a file assistant that can call tools to read, list, search, and write resume files.",
        },
        {"role": "user", "content": prompt},
    ]

    try:
        response = openai.ChatCompletion.create(
            model=model,
            messages=messages,
            functions=TOOL_DEFINITIONS,
            function_call="auto",
        )
    except Exception as exc:
        return f"OpenAI request failed: {exc}"

    message = response.choices[0].message
    function_call = message.get("function_call")
    if not function_call:
        return message.get("content", "No response produced.")

    function_name = function_call.get("name")
    function_args = json.loads(function_call.get("arguments") or "{}")
    tool_result = call_tool(function_name, function_args)
    messages.append({"role": "assistant", "content": None, "function_call": function_call})
    messages.append(
        {
            "role": "function",
            "name": function_name,
            "content": json.dumps(tool_result),
        }
    )

    try:
        final = openai.ChatCompletion.create(
            model=model,
            messages=messages,
        )
        return final.choices[0].message.get("content", "Tool called successfully.")
    except Exception as exc:
        return f"OpenAI follow-up request failed: {exc}"


def fallback_assistant(prompt: str) -> str:
    text = prompt.lower()
    if "read all resumes" in text or "read resumes" in text or "read all resume" in text:
        files = list_files("resumes")
        results = [read_file(file["filepath"]) for file in files]
        lines: List[str] = []
        for item in results:
            if item.get("success"):
                lines.append(f"--- {item['metadata']['name']} ---\n{item['content'][:600]}\n")
            else:
                lines.append(f"Error reading file: {item.get('error')}")
        return "\n".join(lines)

    if "find resumes" in text or "find resume" in text or "search" in text:
        keyword_match = re.search(r"mentioning\s+([\w\+\-]+)", text)
        keyword = keyword_match.group(1) if keyword_match else "python"
        files = list_files("resumes")
        matches = []
        for file in files:
            result = search_in_file(file["filepath"], keyword)
            if result.get("success") and result.get("matches"):
                matches.append(f"{file['name']}: {len(result['matches'])} match(es)")
                for match in result["matches"]:
                    matches.append(f"  - {match['context']}")
        return "\n".join(matches) if matches else f"No resumes mention {keyword}."

    if "summary" in text or "summarize" in text:
        targets = _extract_file_targets(prompt)
        if not targets:
            return "I could not detect a resume filename to summarize. Please include the exact filename."
        source_file = os.path.join("resumes", targets[0]) if not os.path.isabs(targets[0]) else targets[0]
        read_result = read_file(source_file)
        if not read_result.get("success"):
            return read_result.get("error", "Unable to read source file.")
        summary = _summarize_text(read_result["content"])
        summary_path = os.path.join("resumes", f"summary_{Path(source_file).stem}.txt")
        write_result = write_file(summary_path, summary)
        if write_result.get("success"):
            return f"Summary written to {summary_path}.\n\n{summary}"
        return f"Failed to write summary: {write_result.get('error')}"

    return "I can help read, list, search, and summarize resume files. Try a command like: \n- Read all resumes in the resumes folder\n- Find resumes mentioning Python experience\n- Create a summary file for resume_john_doe.pdf"


def _summarize_text(content: str, max_sentences: int = 5) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", content.strip())
    return " ".join(sentences[:max_sentences]).strip()


def run_query(prompt: str) -> str:
    if os.environ.get("OPENAI_API_KEY"):
        return openai_assistant(prompt)
    return fallback_assistant(prompt)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        prompt = " ".join(sys.argv[1:])
    else:
        prompt = input("Enter your resume assistant query: ")
    print(run_query(prompt))
seee    cx 