from dataclasses import dataclass
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    model: str
    ollama_host: str
    mysql_host: str
    mysql_port: int
    mysql_user: str
    mysql_password: str
    mysql_database: str
    workspace: Path
    auto_approve: bool
    debug_tools: bool

def get_settings() -> Settings:
    project_root = Path(__file__).resolve().parents[1]
    workspace = Path(os.getenv("SUNDAY_WORKSPACE", str(project_root))).expanduser().resolve()
    return Settings(
        model=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
        ollama_host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"),
        mysql_host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        mysql_port=int(os.getenv("MYSQL_PORT", "3306")),
        mysql_user=os.getenv("MYSQL_USER", "root"),
        mysql_password=os.getenv("MYSQL_PASSWORD", ""),
        mysql_database=os.getenv("MYSQL_DATABASE", "sunday"),
        workspace=workspace,
        auto_approve=os.getenv("SUNDAY_AUTO_APPROVE", "false").lower() == "true",
        debug_tools=os.getenv("SUNDAY_DEBUG_TOOLS", "false").lower() == "true",
    )
