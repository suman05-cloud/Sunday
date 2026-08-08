import argparse
from pathlib import Path
import json
import ollama
from .settings import get_settings
from .memory import MemoryStore
from .tools import ToolService, schemas

def ask_confirmation(text: str, automatic: bool) -> bool:
    if automatic: return True
    return input(f"Approve: {text}? [y/N] ").strip().lower() in {"y", "yes"}

def main():
    parser = argparse.ArgumentParser(description="Sunday: local Ollama terminal agent")
    parser.add_argument("prompt", nargs="*", help="One prompt; omit for interactive chat")
    parser.add_argument("--auto-approve", action="store_true", help="Do not ask before workspace changes")
    args = parser.parse_args()
    settings = get_settings()
    prompt_file = Path(__file__).resolve().parents[1] / "config" / "base_prompt.txt"
    system = prompt_file.read_text(encoding="utf-8") + f"\nConfigured workspace: {settings.workspace}"
    client = ollama.Client(host=settings.ollama_host)
    try:
        capabilities = set(client.show(settings.model).capabilities or [])
    except Exception as exc:
        parser.error(f"Cannot reach Ollama or load '{settings.model}': {exc}")
    if "tools" not in capabilities:
        parser.error(
            f"Model '{settings.model}' does not support native tool calling. "
            "Set OLLAMA_MODEL=qwen2.5:7b in .env, then restart Sunday."
        )
    memory = MemoryStore(settings)
    service = ToolService(settings, memory, lambda text: ask_confirmation(text, args.auto_approve or settings.auto_approve))
    messages = [{"role":"system", "content":system}]

    def run(user_text: str):
        try:
            saved_context = memory.context()
            messages.append({"role":"system", "content": f"Saved durable memories:\n{saved_context}"})
        except Exception as exc:
            print(f"[memory unavailable: {exc}]")
        messages.append({"role":"user", "content":user_text})
        for _ in range(12):
            response = client.chat(model=settings.model, messages=messages, tools=schemas())
            msg = response.message
            messages.append(msg)
            if not msg.tool_calls:
                print(msg.content)
                return
            for call in msg.tool_calls:
                try: result = service.dispatch(call.function.name, dict(call.function.arguments))
                except Exception as exc: result = f"Tool error: {exc}"
                if settings.debug_tools:
                    print(f"[tool: {call.function.name}] {result}")
                messages.append({"role":"tool", "tool_name":call.function.name, "content":result})
        print("Stopped after 12 tool calls to prevent a loop.")

    if args.prompt: run(" ".join(args.prompt)); return
    print(f"Sunday ready. Model: {settings.model}. Type 'exit' to quit.")
    while True:
        try: line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt): print(); break
        if line.lower() in {"exit", "quit"}: break
        if line: run(line)

if __name__ == "__main__": main()
