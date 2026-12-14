import os
import json
import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path
from mutagen import File as MutagenFile

from translations import HISTORY_ACTION_KEYS, LEGACY_ACTION_MAP

AUDIO_EXT = {".mp3", ".m4a", ".opus", ".ogg", ".oga", ".wav", ".flac", ".aac", ".wma", ".mp4", ".m4b"}
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "AudioNotes"
DB_PATH = APP_DIR / "data.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS audios(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT UNIQUE NOT NULL,
    path TEXT NOT NULL,
    name TEXT NOT NULL,
    size INTEGER DEFAULT 0,
    duration_ms INTEGER DEFAULT 0,
    note TEXT DEFAULT '',
    note_updated_at TEXT,
    play_count INTEGER DEFAULT 0,
    last_position_ms INTEGER DEFAULT 0,
    added_at TEXT NOT NULL,
    last_played_at TEXT
);
CREATE TABLE IF NOT EXISTS bookmarks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id INTEGER NOT NULL REFERENCES audios(id) ON DELETE CASCADE,
    position_ms INTEGER NOT NULL,
    comment TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS note_revisions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id INTEGER NOT NULL REFERENCES audios(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id INTEGER REFERENCES audios(id) ON DELETE SET NULL,
    audio_name TEXT DEFAULT '',
    action TEXT NOT NULL,
    details TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS saved_folders(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tags(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    name TEXT DEFAULT '',
    color TEXT NOT NULL,
    shortcut TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS audio_tags(
    audio_id INTEGER NOT NULL REFERENCES audios(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY(audio_id, tag_id)
);
CREATE TABLE IF NOT EXISTS settings(
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookmarks_audio ON bookmarks(audio_id);
CREATE INDEX IF NOT EXISTS idx_history_date ON history(created_at);
"""

LIST_MODES = {
    "library": ("", "name COLLATE NOCASE ASC"),
    "added": ("", "added_at DESC"),
    "last_played": ("last_played_at IS NOT NULL", "last_played_at DESC"),
    "most_played": ("play_count > 0", "play_count DESC, last_played_at DESC"),
    "incomplete": (
        "last_position_ms > 2000 AND (duration_ms = 0 OR last_position_ms < duration_ms - 3000)",
        "last_played_at DESC",
    ),
}


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fmt_ms(ms):
    seconds = max(0, int(ms // 1000))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def fingerprint(path):
    size = os.path.getsize(path)
    digest = hashlib.sha1()
    digest.update(str(size).encode())
    with open(path, "rb") as handle:
        digest.update(handle.read(1048576))
        if size > 2097152:
            handle.seek(-1048576, os.SEEK_END)
            digest.update(handle.read(1048576))
    return digest.hexdigest()


def like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def normalize_action(action):
    if action in HISTORY_ACTION_KEYS:
        return action
    return LEGACY_ACTION_MAP.get(action, action)


class Database:
    def __init__(self, path):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self.seed_default_tags()
        self.sync_existing_folders()

    def q(self, sql, args=()):
        return self.conn.execute(sql, args).fetchall()

    def x(self, sql, args=()):
        cursor = self.conn.execute(sql, args)
        self.conn.commit()
        return cursor

    def seed_default_tags(self):
        if self.q("SELECT COUNT(*) AS c FROM tags")[0]["c"] == 0:
            defaults = [
                ("C", "Continue", "#3B82F6", "C"),
                ("F", "Finished", "#10B981", "F"),
                ("T", "To Listen", "#F59E0B", "T"),
            ]
            for code, name, color, sc in defaults:
                self.x(
                    "INSERT INTO tags(code, name, color, shortcut) VALUES(?,?,?,?)",
                    (code, name, color, sc),
                )

    def list_tags(self):
        return self.q("SELECT * FROM tags ORDER BY id ASC")

    def add_tag(self, code, name, color, shortcut):
        self.x(
            "INSERT INTO tags(code, name, color, shortcut) VALUES(?,?,?,?)",
            (code, name, color, shortcut.upper()),
        )

    def update_tag(self, tag_id, code, name, color, shortcut):
        self.x(
            "UPDATE tags SET code=?, name=?, color=?, shortcut=? WHERE id=?",
            (code, name, color, shortcut.upper(), tag_id),
        )

    def delete_tag(self, tag_id):
        self.x("DELETE FROM tags WHERE id=?", (tag_id,))

    def get_audio_tags_map(self):
        rows = self.q(
            "SELECT at.audio_id, t.id, t.code, t.name, t.color, t.shortcut "
            "FROM audio_tags at JOIN tags t ON t.id=at.tag_id ORDER BY t.id ASC"
        )
        result = {}
        for r in rows:
            result.setdefault(r["audio_id"], []).append(dict(r))
        return result

    def toggle_audio_tag(self, audio_id, tag_id):
        exists = self.q("SELECT 1 FROM audio_tags WHERE audio_id=? AND tag_id=?", (audio_id, tag_id))
        tag = self.q("SELECT * FROM tags WHERE id=?", (tag_id,))[0]
        if exists:
            self.x("DELETE FROM audio_tags WHERE audio_id=? AND tag_id=?", (audio_id, tag_id))
            self.log("tag", f"- [{tag['code']}] {tag['name']}", audio_id)
            return False, tag
        else:
            self.x("INSERT INTO audio_tags(audio_id, tag_id) VALUES(?,?)", (audio_id, tag_id))
            self.log("tag", f"+ [{tag['code']}] {tag['name']}", audio_id)
            return True, tag

    def get_setting(self, key, default=None):
        rows = self.q("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0]["value"] if rows else default

    def set_setting(self, key, value):
        self.x(
            "INSERT INTO settings(key, value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )

    def get_json_setting(self, key, default):
        raw = self.get_setting(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    def set_json_setting(self, key, value):
        self.set_setting(key, json.dumps(value))

    def sync_existing_folders(self):
        rows = self.q("SELECT path FROM audios")
        for row in rows:
            folder = os.path.dirname(row["path"])
            if folder:
                self.save_folder(folder, log_action=False)

    def save_folder(self, folder_path, log_action=True):
        folder_path = os.path.abspath(folder_path)
        if not folder_path:
            return
        name = os.path.basename(folder_path) or folder_path
        exists = self.q("SELECT 1 FROM saved_folders WHERE path=?", (folder_path,))
        if not exists:
            self.x(
                "INSERT OR IGNORE INTO saved_folders(path, name, added_at) VALUES(?,?,?)",
                (folder_path, name, now()),
            )
            if log_action:
                self.log("folder", folder_path, audio_name=name)

    def remove_saved_folder(self, folder_path):
        self.x("DELETE FROM saved_folders WHERE path=?", (folder_path,))

    def list_saved_folders(self):
        return self.q("SELECT * FROM saved_folders ORDER BY name COLLATE NOCASE ASC")

    def log(self, action, details="", audio_id=None, audio_name=""):
        if audio_id and not audio_name:
            row = self.q("SELECT name FROM audios WHERE id=?", (audio_id,))
            audio_name = row[0]["name"] if row else ""
        self.x(
            "INSERT INTO history(audio_id, audio_name, action, details, created_at) VALUES(?,?,?,?,?)",
            (audio_id, audio_name, action, details, now()),
        )

    def get_audio(self, audio_id):
        rows = self.q("SELECT * FROM audios WHERE id=?", (audio_id,))
        return rows[0] if rows else None

    def get_last_played_audio(self):
        rows = self.q("SELECT * FROM audios WHERE last_played_at IS NOT NULL ORDER BY last_played_at DESC LIMIT 1")
        return rows[0] if rows else None

    def known_paths_set(self):
        return {os.path.normcase(r["path"]) for r in self.q("SELECT path FROM audios")}

    def add_audio(self, path):
        path = os.path.abspath(path)
        self.save_folder(os.path.dirname(path), log_action=False)
        fp = fingerprint(path)
        name = os.path.basename(path)
        rows = self.q("SELECT * FROM audios WHERE fingerprint=?", (fp,))
        if rows:
            row = rows[0]
            if os.path.normcase(row["path"]) != os.path.normcase(path):
                old_path = row["path"]
                self.x("UPDATE audios SET path=?, name=? WHERE id=?", (path, name, row["id"]))
                self.log("relink", f"{old_path} -> {path}", row["id"])
                return row["id"], "relinked"
            return row["id"], "existing"
        duration = 0
        try:
            meta = MutagenFile(path)
            duration = int(meta.info.length * 1000)
        except Exception:
            duration = 0
        cursor = self.x(
            "INSERT INTO audios(fingerprint, path, name, size, duration_ms, added_at) VALUES(?,?,?,?,?,?)",
            (fp, path, name, os.path.getsize(path), duration, now()),
        )
        self.log("add_file", path, cursor.lastrowid)
        return cursor.lastrowid, "new"

    def relink(self, audio_id, new_path, action="relink"):
        old = self.get_audio(audio_id)
        new_path = os.path.abspath(new_path)
        self.save_folder(os.path.dirname(new_path), log_action=False)
        self.x("UPDATE audios SET path=?, name=? WHERE id=?", (new_path, os.path.basename(new_path), audio_id))
        self.log(action, f"{old['path']} -> {new_path}", audio_id)

    def remove_audio(self, audio_id, action="remove"):
        row = self.get_audio(audio_id)
        if row:
            self.log(action, row["path"], audio_id, row["name"])
            self.x("DELETE FROM audios WHERE id=?", (audio_id,))

    def list_audios(self, mode, text="", folder_path=None, tag_id=None):
        where, order = LIST_MODES[mode]
        clauses = [where] if where else []
        args = []
        if text:
            clauses.append("name LIKE ? ESCAPE '\\'")
            args.append(like_pattern(text))
        if tag_id is not None:
            clauses.append("id IN (SELECT audio_id FROM audio_tags WHERE tag_id=?)")
            args.append(tag_id)
        sql = "SELECT * FROM audios"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += f" ORDER BY {order}"
        rows = self.q(sql, args)
        if folder_path:
            norm_folder = os.path.normcase(os.path.abspath(folder_path))
            rows = [
                r for r in rows
                if os.path.normcase(os.path.dirname(r["path"])) == norm_folder
            ]
        return rows

    def set_duration(self, audio_id, duration_ms):
        self.x("UPDATE audios SET duration_ms=? WHERE id=?", (duration_ms, audio_id))

    def set_position(self, audio_id, position_ms):
        self.x("UPDATE audios SET last_position_ms=? WHERE id=?", (int(position_ms), audio_id))

    def touch_played(self, audio_id):
        self.x("UPDATE audios SET last_played_at=? WHERE id=?", (now(), audio_id))

    def increment_play(self, audio_id):
        self.x("UPDATE audios SET play_count=play_count+1, last_played_at=? WHERE id=?", (now(), audio_id))
        return self.get_audio(audio_id)["play_count"]

    def save_note(self, audio_id, text):
        stamp = now()
        self.x("UPDATE audios SET note=?, note_updated_at=? WHERE id=?", (text, stamp, audio_id))
        self.x(
            "INSERT INTO note_revisions(audio_id, content, created_at) VALUES(?,?,?)",
            (audio_id, text, stamp),
        )
        self.log("save_note", text[:80].replace("\n", " "), audio_id)
        return stamp

    def note_revisions(self, audio_id):
        return self.q("SELECT * FROM note_revisions WHERE audio_id=? ORDER BY created_at DESC, id DESC", (audio_id,))

    def add_bookmark(self, audio_id, position_ms, comment):
        stamp = now()
        self.x(
            "INSERT INTO bookmarks(audio_id, position_ms, comment, created_at, updated_at) VALUES(?,?,?,?,?)",
            (audio_id, int(position_ms), comment, stamp, stamp),
        )
        self.log("add_bookmark", f"{fmt_ms(position_ms)} — {comment}", audio_id)

    def update_bookmark(self, bookmark_id, comment):
        row = self.q("SELECT * FROM bookmarks WHERE id=?", (bookmark_id,))[0]
        self.x("UPDATE bookmarks SET comment=?, updated_at=? WHERE id=?", (comment, now(), bookmark_id))
        self.log("edit_bookmark", f"{fmt_ms(row['position_ms'])} — {row['comment']} -> {comment}", row["audio_id"])

    def delete_bookmark(self, bookmark_id):
        row = self.q("SELECT * FROM bookmarks WHERE id=?", (bookmark_id,))[0]
        self.x("DELETE FROM bookmarks WHERE id=?", (bookmark_id,))
        self.log("delete_bookmark", f"{fmt_ms(row['position_ms'])} — {row['comment']}", row["audio_id"])

    def bookmarks(self, audio_id):
        return self.q("SELECT * FROM bookmarks WHERE audio_id=? ORDER BY position_ms ASC, id ASC", (audio_id,))

    def history(self, text="", audio_id=None, d_from=None, d_to=None, limit=3000):
        sql = "SELECT * FROM history WHERE 1=1"
        args = []
        if audio_id:
            sql += " AND audio_id=?"
            args.append(audio_id)
        if text:
            pattern = like_pattern(text)
            sql += " AND (action LIKE ? ESCAPE '\\' OR details LIKE ? ESCAPE '\\' OR audio_name LIKE ? ESCAPE '\\')"
            args += [pattern, pattern, pattern]
        if d_from:
            sql += " AND created_at >= ?"
            args.append(d_from + " 00:00:00")
        if d_to:
            sql += " AND created_at <= ?"
            args.append(d_to + " 23:59:59")
        sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
        args.append(limit)
        return self.q(sql, args)

    def search(self, text, in_names, in_notes, in_marks, d_from, d_to):
        results = []
        pattern = like_pattern(text)

        def date_clause(column):
            clause = ""
            values = []
            if d_from:
                clause += f" AND {column} >= ?"
                values.append(d_from + " 00:00:00")
            if d_to:
                clause += f" AND {column} <= ?"
                values.append(d_to + " 23:59:59")
            return clause, values

        if in_names:
            clause, values = date_clause("added_at")
            rows = self.q(
                f"SELECT id, name, added_at FROM audios WHERE name LIKE ? ESCAPE '\\'{clause}",
                [pattern] + values,
            )
            for row in rows:
                results.append(("type_name", row["id"], row["name"], row["name"], None, row["added_at"]))
        if in_notes:
            clause, values = date_clause("note_updated_at")
            rows = self.q(
                f"SELECT id, name, note, note_updated_at FROM audios WHERE note LIKE ? ESCAPE '\\' AND note<>''{clause}",
                [pattern] + values,
            )
            for row in rows:
                snippet = row["note"].replace("\n", " ")[:160]
                results.append(("type_note", row["id"], row["name"], snippet, None, row["note_updated_at"]))
        if in_marks:
            clause, values = date_clause("b.created_at")
            rows = self.q(
                "SELECT b.audio_id, a.name, b.comment, b.position_ms, b.created_at "
                "FROM bookmarks b JOIN audios a ON a.id=b.audio_id "
                f"WHERE b.comment LIKE ? ESCAPE '\\'{clause}",
                [pattern] + values,
            )
            for row in rows:
                results.append(("type_mark", row["audio_id"], row["name"], row["comment"], row["position_ms"], row["created_at"]))
        results.sort(key=lambda item: item[5] or "", reverse=True)
        return results

    def export_all(self, path):
        audios = [dict(row) for row in self.q("SELECT * FROM audios")]
        fp = {a["id"]: a["fingerprint"] for a in audios}
        data = {
            "app": "AudioNotes",
            "version": 3,
            "exported_at": now(),
            "audios": [{k: v for k, v in a.items() if k != "id"} for a in audios],
            "tags": [dict(row) for row in self.q("SELECT code, name, color, shortcut FROM tags")],
            "audio_tags": [
                {"fingerprint": fp[r["audio_id"]], "shortcut": r["shortcut"]}
                for r in self.q(
                    "SELECT at.audio_id, t.shortcut FROM audio_tags at JOIN tags t ON t.id=at.tag_id"
                )
                if r["audio_id"] in fp
            ],
            "bookmarks": [
                {
                    "fingerprint": fp[row["audio_id"]],
                    "position_ms": row["position_ms"],
                    "comment": row["comment"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in self.q("SELECT * FROM bookmarks")
            ],
            "note_revisions": [
                {
                    "fingerprint": fp[row["audio_id"]],
                    "content": row["content"],
                    "created_at": row["created_at"],
                }
                for row in self.q("SELECT * FROM note_revisions")
            ],
            "history": [
                {
                    "fingerprint": fp.get(row["audio_id"]),
                    "audio_name": row["audio_name"],
                    "action": row["action"],
                    "details": row["details"],
                    "created_at": row["created_at"],
                }
                for row in self.q("SELECT * FROM history")
            ],
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        self.log("backup", str(path))
        return {key: len(value) for key, value in data.items() if isinstance(value, list)}

    def import_all(self, path):
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if data.get("app") != "AudioNotes":
            raise ValueError("INVALID_BACKUP")
        stats = {"audios": 0, "bookmarks": 0, "revisions": 0, "history": 0}
        id_map = {}
        for item in data.get("audios", []):
            rows = self.q("SELECT * FROM audios WHERE fingerprint=?", (item["fingerprint"],))
            if rows:
                row = rows[0]
                id_map[item["fingerprint"]] = row["id"]
                note, note_date = row["note"], row["note_updated_at"]
                if (item.get("note_updated_at") or "") > (note_date or ""):
                    note, note_date = item.get("note", ""), item.get("note_updated_at")
                last_played = max(row["last_played_at"] or "", item.get("last_played_at") or "") or None
                self.x(
                    "UPDATE audios SET note=?, note_updated_at=?, play_count=?, last_played_at=?, added_at=? WHERE id=?",
                    (
                        note,
                        note_date,
                        max(row["play_count"], item.get("play_count", 0)),
                        last_played,
                        min(row["added_at"], item.get("added_at", row["added_at"])),
                        row["id"],
                    ),
                )
            else:
                cursor = self.x(
                    "INSERT INTO audios(fingerprint, path, name, size, duration_ms, note, note_updated_at, "
                    "play_count, last_position_ms, added_at, last_played_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        item["fingerprint"],
                        item.get("path", ""),
                        item.get("name", ""),
                        item.get("size", 0),
                        item.get("duration_ms", 0),
                        item.get("note", ""),
                        item.get("note_updated_at"),
                        item.get("play_count", 0),
                        item.get("last_position_ms", 0),
                        item.get("added_at", now()),
                        item.get("last_played_at"),
                    ),
                )
                id_map[item["fingerprint"]] = cursor.lastrowid
                stats["audios"] += 1
        for item in data.get("tags", []):
            if not self.q("SELECT 1 FROM tags WHERE shortcut=?", (item["shortcut"],)):
                self.x(
                    "INSERT INTO tags(code, name, color, shortcut) VALUES(?,?,?,?)",
                    (item["code"], item["name"], item["color"], item["shortcut"]),
                )
        tag_by_sc = {r["shortcut"]: r["id"] for r in self.list_tags()}
        for item in data.get("audio_tags", []):
            aid = id_map.get(item.get("fingerprint"))
            tid = tag_by_sc.get(item.get("shortcut"))
            if aid and tid:
                self.x("INSERT OR IGNORE INTO audio_tags(audio_id, tag_id) VALUES(?,?)", (aid, tid))
        for item in data.get("bookmarks", []):
            audio_id = id_map.get(item["fingerprint"])
            if not audio_id:
                continue
            exists = self.q(
                "SELECT 1 FROM bookmarks WHERE audio_id=? AND position_ms=? AND comment=? AND created_at=?",
                (audio_id, item["position_ms"], item["comment"], item["created_at"]),
            )
            if not exists:
                self.x(
                    "INSERT INTO bookmarks(audio_id, position_ms, comment, created_at, updated_at) VALUES(?,?,?,?,?)",
                    (audio_id, item["position_ms"], item["comment"], item["created_at"], item.get("updated_at")),
                )
                stats["bookmarks"] += 1
        for item in data.get("note_revisions", []):
            audio_id = id_map.get(item["fingerprint"])
            if not audio_id:
                continue
            exists = self.q(
                "SELECT 1 FROM note_revisions WHERE audio_id=? AND created_at=? AND content=?",
                (audio_id, item["created_at"], item["content"]),
            )
            if not exists:
                self.x(
                    "INSERT INTO note_revisions(audio_id, content, created_at) VALUES(?,?,?)",
                    (audio_id, item["content"], item["created_at"]),
                )
                stats["revisions"] += 1
        for item in data.get("history", []):
            exists = self.q(
                "SELECT 1 FROM history WHERE created_at=? AND action=? AND details=? AND audio_name=?",
                (item["created_at"], item["action"], item["details"], item["audio_name"]),
            )
            if not exists:
                self.x(
                    "INSERT INTO history(audio_id, audio_name, action, details, created_at) VALUES(?,?,?,?,?)",
                    (
                        id_map.get(item.get("fingerprint")),
                        item["audio_name"],
                        item["action"],
                        item["details"],
                        item["created_at"],
                    ),
                )
                stats["history"] += 1
        self.sync_existing_folders()
        self.log("backup", str(path))
        return stats
