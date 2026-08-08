from pathlib import Path
from typing import Callable
import json
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from .memory import MemoryStore
from .settings import Settings

Confirm = Callable[[str], bool]

class ToolService:
    def __init__(self, settings: Settings, memory: MemoryStore, confirm: Confirm):
        self.settings, self.memory, self.confirm = settings, memory, confirm

    def _path(self, raw: str) -> Path:
        candidate = (self.settings.workspace / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
        try:
            candidate.relative_to(self.settings.workspace)
        except ValueError:
            raise ValueError("Path is outside the configured SUNDAY_WORKSPACE.")
        return candidate

    def list_files(self, path: str = ".") -> str:
        target = self._path(path)
        if not target.is_dir(): raise ValueError("Not a directory.")
        return "\n".join(f"{'[dir] ' if p.is_dir() else ''}{p.relative_to(self.settings.workspace)}" for p in sorted(target.iterdir())) or "(empty)"

    def read_file(self, path: str) -> str:
        target = self._path(path)
        if not target.is_file(): raise ValueError("Not a file.")
        if target.stat().st_size > 1_000_000: raise ValueError("Refusing to read files larger than 1 MB.")
        return target.read_text(encoding="utf-8", errors="replace")

    def write_file(self, path: str, content: str, overwrite: bool = False) -> str:
        target = self._path(path)
        action = "overwrite" if target.exists() else "create"
        if target.exists() and not overwrite: raise ValueError("File exists; pass overwrite=true to replace it.")
        if not self.confirm(f"{action} file '{target.relative_to(self.settings.workspace)}'"): return "Cancelled by user."
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"File {action}d: {target.relative_to(self.settings.workspace)}"

    def create_directory(self, path: str) -> str:
        target = self._path(path)
        if not self.confirm(f"create directory '{target.relative_to(self.settings.workspace)}'"): return "Cancelled by user."
        target.mkdir(parents=True, exist_ok=True)
        return f"Directory ready: {target.relative_to(self.settings.workspace)}"

    def delete_path(self, path: str) -> str:
        target = self._path(path)
        if not target.exists(): raise ValueError("Path does not exist.")
        if target.is_dir() and any(target.iterdir()): raise ValueError("Refusing to delete a non-empty directory.")
        if not self.confirm(f"DELETE '{target.relative_to(self.settings.workspace)}'"): return "Cancelled by user."
        target.rmdir() if target.is_dir() else target.unlink()
        return f"Deleted: {target.relative_to(self.settings.workspace)}"

    @staticmethod
    def _keywords(query: str) -> list[str]:
        ignored = {"a", "an", "and", "are", "for", "from", "how", "in", "is", "latest", "me", "new", "of", "on", "summary", "tell", "the", "to", "what", "with"}
        return [word.lower() for word in query.replace("-", " ").split() if len(word) > 2 and word.lower() not in ignored]

    def _bing_results(self, query: str, size: int) -> list[dict]:
        response = requests.get("https://www.bing.com/search", params={"q": query, "format": "rss"}, timeout=20,
            headers={"User-Agent": "Mozilla/5.0 (compatible; SundayAgent/1.0)"})
        response.raise_for_status()
        root = ET.fromstring(response.content)
        return [{"source": "Bing", "title": (item.findtext("title") or "").strip(),
                 "url": (item.findtext("link") or "").strip(),
                 "snippet": (item.findtext("description") or "").strip()}
                for item in root.findall("./channel/item")[:size]]

    def _google_news_results(self, query: str, size: int) -> list[dict]:
        response = requests.get("https://news.google.com/rss/search", params={"q": query}, timeout=20,
            headers={"User-Agent": "Mozilla/5.0 (compatible; SundayAgent/1.0)"})
        response.raise_for_status()
        root = ET.fromstring(response.content)
        return [{"source": "Google News", "title": (item.findtext("title") or "").strip(),
                 "url": (item.findtext("link") or "").strip(),
                 "snippet": (item.findtext("description") or "").strip()}
                for item in root.findall("./channel/item")[:size]]

    def _relevance_score(self, result: dict, keywords: list[str]) -> int:
        text = f"{result['title']} {result['snippet']}".lower()
        return sum(keyword in text for keyword in keywords)

    def _log_search(self, payload: dict) -> None:
        history = self.settings.workspace / "data" / "search_history.jsonl"
        history.parent.mkdir(parents=True, exist_ok=True)
        with history.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def web_search(self, query: str, max_results: int = 5) -> str:
        """Aggregate public search sources, persist JSON, and return ranked JSON to the model."""
        size = max(1, min(10, int(max_results)))
        gathered, errors = [], []
        for source in (self._bing_results, self._google_news_results):
            try: gathered.extend(source(query, size * 2))
            except Exception as exc: errors.append(f"{source.__name__}: {exc}")
        keywords = self._keywords(query)
        unique = {result["url"]: result for result in gathered if result["url"]}
        ranked = sorted(unique.values(), key=lambda item: self._relevance_score(item, keywords), reverse=True)
        relevant = [item for item in ranked if self._relevance_score(item, keywords) > 0][:size]
        payload = {"timestamp": datetime.now(timezone.utc).isoformat(), "query": query,
                   "result_count": len(relevant), "results": relevant, "errors": errors}
        self._log_search(payload)
        return json.dumps(payload, ensure_ascii=False)

    def dispatch(self, name: str, args: dict) -> str:
        actions = {"list_files": self.list_files, "read_file": self.read_file, "write_file": self.write_file,
            "create_directory": self.create_directory, "delete_path": self.delete_path, "web_search": self.web_search,
            "save_memory": self.memory.save, "search_memory": self.memory.search}
        if name not in actions: raise ValueError(f"Unknown tool: {name}")
        return actions[name](**args)

def schemas() -> list[dict]:
    return [
      {"type":"function","function":{"name":"list_files","description":"List files in a workspace directory.","parameters":{"type":"object","properties":{"path":{"type":"string"}}}}},
      {"type":"function","function":{"name":"read_file","description":"Read a UTF-8 text file in the workspace.","parameters":{"type":"object","properties":{"path":{"type":"string"}},"required":["path"]}}},
      {"type":"function","function":{"name":"write_file","description":"Create or write a text file. Requires terminal confirmation.","parameters":{"type":"object","properties":{"path":{"type":"string"},"content":{"type":"string"},"overwrite":{"type":"boolean"}},"required":["path","content"]}}},
      {"type":"function","function":{"name":"create_directory","description":"Create a workspace directory. Requires terminal confirmation.","parameters":{"type":"object","properties":{"path":{"type":"string"}},"required":["path"]}}},
      {"type":"function","function":{"name":"delete_path","description":"Delete an empty file or directory; only when explicitly asked. Requires confirmation.","parameters":{"type":"object","properties":{"path":{"type":"string"}},"required":["path"]}}},
      {"type":"function","function":{"name":"web_search","description":"Search the public web for current information. Returns JSON with title, URL, and snippet fields; use those results to answer the user.","parameters":{"type":"object","properties":{"query":{"type":"string"},"max_results":{"type":"integer"}},"required":["query"]}}},
      {"type":"function","function":{"name":"save_memory","description":"Persist a user-approved durable non-secret fact.","parameters":{"type":"object","properties":{"key":{"type":"string"},"content":{"type":"string"},"importance":{"type":"integer"}},"required":["key","content"]}}},
      {"type":"function","function":{"name":"search_memory","description":"Search durable memories.","parameters":{"type":"object","properties":{"query":{"type":"string"},"limit":{"type":"integer"}},"required":["query"]}}}
    ]
