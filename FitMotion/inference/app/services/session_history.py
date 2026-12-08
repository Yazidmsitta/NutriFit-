"""Small local-only store for completed FitMotion session summaries.

Raw frames and pose landmarks are deliberately never persisted.  The history
contains only the final workout metrics needed for progress tracking.
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Dict, List, Optional


class SessionHistoryStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS session_history (
                        session_id TEXT PRIMARY KEY,
                        owner_uid TEXT,
                        ended_at REAL NOT NULL,
                        duration_seconds REAL NOT NULL,
                        exercise TEXT,
                        total_reps INTEGER NOT NULL,
                        current_set INTEGER NOT NULL,
                        sets_count INTEGER NOT NULL,
                        target_reps INTEGER NOT NULL,
                        completed_reps INTEGER NOT NULL,
                        exercise_totals TEXT NOT NULL
                    )
                    """
                )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path)

    def save(
        self,
        *,
        session_id: str,
        owner_uid: Optional[str],
        duration_seconds: float,
        metrics: Dict[str, object],
    ) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO session_history (
                        session_id, owner_uid, ended_at, duration_seconds, exercise,
                        total_reps, current_set, sets_count, target_reps,
                        completed_reps, exercise_totals
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        ended_at=excluded.ended_at,
                        duration_seconds=excluded.duration_seconds,
                        exercise=excluded.exercise,
                        total_reps=excluded.total_reps,
                        current_set=excluded.current_set,
                        sets_count=excluded.sets_count,
                        target_reps=excluded.target_reps,
                        completed_reps=excluded.completed_reps,
                        exercise_totals=excluded.exercise_totals
                    """,
                    (
                        session_id,
                        owner_uid,
                        time.time(),
                        float(duration_seconds),
                        metrics.get("exercise"),
                        int(metrics.get("total_reps", 0)),
                        int(metrics.get("current_set", 1)),
                        int(metrics.get("sets", 1)),
                        int(metrics.get("target_reps", 0)),
                        int(metrics.get("completed_reps", 0)),
                        json.dumps(metrics.get("exercise_totals") or {}, ensure_ascii=False),
                    ),
                )

    def recent(self, owner_uid: Optional[str], limit: int = 20) -> List[Dict[str, object]]:
        query = "SELECT session_id, ended_at, duration_seconds, exercise, total_reps, current_set, sets_count, target_reps, completed_reps, exercise_totals FROM session_history"
        arguments: tuple[object, ...] = ()
        if owner_uid:
            query += " WHERE owner_uid = ?"
            arguments = (owner_uid,)
        query += " ORDER BY ended_at DESC LIMIT ?"
        arguments += (limit,)
        with closing(self._connect()) as connection:
            rows = connection.execute(query, arguments).fetchall()
        return [
            {
                "session_id": row[0], "ended_at": row[1], "duration_seconds": row[2],
                "exercise": row[3], "total_reps": row[4], "current_set": row[5],
                "sets": row[6], "target_reps": row[7], "completed_reps": row[8],
                "exercise_totals": json.loads(row[9]),
            }
            for row in rows
        ]
