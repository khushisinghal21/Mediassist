from typing import List, Dict

from app.db import get_conn


class ReminderRepository:
    def add(self, user_id: str, text: str, time: str) -> int:
        with get_conn() as con:
            cur = con.execute(
                "INSERT INTO reminders (user_id, text, time) VALUES (?, ?, ?)",
                (user_id, text, time),
            )
            return int(cur.lastrowid)

    def list(self, user_id: str) -> List[Dict]:
        with get_conn() as con:
            rows = con.execute(
                "SELECT id, text, time, created_at FROM reminders WHERE user_id=? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [
            {"id": r[0], "text": r[1], "time": r[2], "created_at": r[3]}
            for r in rows
        ]

    def delete(self, user_id: str, reminder_id: int) -> int:
        with get_conn() as con:
            cur = con.execute(
                "DELETE FROM reminders WHERE user_id=? AND id=?",
                (user_id, reminder_id),
            )
            return int(cur.rowcount)


