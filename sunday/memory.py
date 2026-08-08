from .settings import Settings
import mysql.connector

class MemoryStore:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _connect(self):
        return mysql.connector.connect(host=self.settings.mysql_host, port=self.settings.mysql_port,
            user=self.settings.mysql_user, password=self.settings.mysql_password,
            database=self.settings.mysql_database)

    def save(self, key: str, content: str, importance: int = 5) -> str:
        importance = max(1, min(10, int(importance)))
        with self._connect() as db:
            with db.cursor() as cur:
                cur.execute("""INSERT INTO memories (memory_key, content, importance) VALUES (%s,%s,%s)
                    ON DUPLICATE KEY UPDATE content=VALUES(content), importance=VALUES(importance)""",
                    (key, content, importance))
            db.commit()
        return f"Saved memory '{key}'."

    def search(self, query: str, limit: int = 5) -> str:
        limit = max(1, min(10, int(limit)))
        with self._connect() as db:
            with db.cursor(dictionary=True) as cur:
                cur.execute("""SELECT memory_key, content, importance FROM memories
                    WHERE memory_key LIKE %s OR content LIKE %s
                    ORDER BY importance DESC, updated_at DESC LIMIT %s""", (f"%{query}%", f"%{query}%", limit))
                rows = cur.fetchall()
        return "No matching memories." if not rows else "\n".join(f"[{r['importance']}] {r['memory_key']}: {r['content']}" for r in rows)

    def context(self, limit: int = 20) -> str:
        """Return a small durable-memory context for every new user message."""
        with self._connect() as db:
            with db.cursor(dictionary=True) as cur:
                cur.execute("""SELECT memory_key, content, importance FROM memories
                    ORDER BY importance DESC, updated_at DESC LIMIT %s""", (limit,))
                rows = cur.fetchall()
        if not rows:
            return "No saved memories."
        return "\n".join(f"[{r['importance']}] {r['memory_key']}: {r['content']}" for r in rows)
