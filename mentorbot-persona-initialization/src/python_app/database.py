# SQLite database management for AudioNotesPlayer.
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

APP_ID = "AudioNotesPlayer"

HISTORY_TYPES = [
    "played",
    "resumed",
    "completed",
    "bookmark_added",
    "bookmark_edited",
    "bookmark_deleted",
    "note_added",
    "note_edited",
    "note_deleted",
    "tag_added",
    "tag_removed",
    "file_added",
    "file_renamed",
    "file_moved",
    "file_missing",
    "file_deleted",
    "folder_added",
    "folder_removed",
    "backup_exported",
    "backup_imported",
]

DEFAULT_SETTINGS = {
    "language": "en",
    "seek_step": 5,
    "volume_step": 5,
    "volume": 80,
    "muted": False,
    "speed": 1.0,
    "ask_resume": True,
    "ask_bookmark_comment": False,
    "autoplay_next": True,
    "auto_backup": True,
    "scan_interval": 30,
    "hidden_history_types": ["file_added"],
    "recent_mode": "played",
    "show_extra": False,
    "last_page": 0,
    "last_track_id": 0,
    "last_dir": "",
    "tags_seeded": False,
    "theme": "indigo_night",
    "accent_color": "",
    "font_size": 13,
    "density": "comfortable",
    "layout_style": "studio",
    "end_mode": "next",
    "custom_themes": {},
    "theme_overrides": {},
    "icon_pack": "auto",
    "custom_icons": {},
    "track_view": "auto",
    "playing_prefix": "\u25B6  ",
}

DEFAULT_TAGS = [
    ("c", "Continue", "C", "#f59e0b", 1),
    ("f", "Finished", "F", "#22c55e", 2),
    ("t", "To listen", "T", "#3b82f6", 3),
]

TABLES = [
    "folders",
    "tracks",
    "bookmarks",
    "notes",
    "tag_defs",
    "track_tags",
    "history",
    "settings",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE NOT NULL,
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    title TEXT DEFAULT '',
    artist TEXT DEFAULT '',
    duration_ms INTEGER DEFAULT 0,
    size INTEGER DEFAULT 0,
    mtime REAL DEFAULT 0,
    fingerprint TEXT DEFAULT '',
    added_at TEXT NOT NULL,
    missing INTEGER DEFAULT 0,
    play_count INTEGER DEFAULT 0,
    last_played_at TEXT,
    last_position_ms INTEGER DEFAULT 0,
    completed INTEGER DEFAULT 0,
    completed_at TEXT,
    path_changed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_tracks_fp ON tracks(fingerprint);
CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id INTEGER NOT NULL,
    position_ms INTEGER NOT NULL,
    comment TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookmarks_track ON bookmarks(track_id);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_track ON notes(track_id);
CREATE TABLE IF NOT EXISTS tag_defs (
    key TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    letter TEXT NOT NULL,
    color TEXT NOT NULL,
    sort_order INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS track_tags (
    track_id INTEGER NOT NULL,
    tag_key TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (track_id, tag_key)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    type TEXT NOT NULL,
    track_id INTEGER,
    track_name TEXT DEFAULT '',
    details TEXT DEFAULT '',
    position_ms INTEGER
);
CREATE INDEX IF NOT EXISTS idx_history_ts ON history(ts);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def app_dir():
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / ".local" / "share"
    path = root / APP_ID
    path.mkdir(parents=True, exist_ok=True)
    return path


def like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return "%" + escaped + "%"


def path_under(path, folder):
    p = os.path.normcase(os.path.normpath(path))
    f = os.path.normcase(os.path.normpath(folder)).rstrip("\\/") + os.sep
    return p.startswith(f)


class Database:
    def __init__(self, path=None):
        self.path = Path(path) if path else app_dir() / "library.db"
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self._batch = 0
        self.conn.executescript(SCHEMA)
        self.settings = dict(DEFAULT_SETTINGS)
        self._load_settings()
        self._seed_tags()

    def close(self):
        try:
            self.conn.commit()
            self.conn.close()
        except sqlite3.Error:
            pass

    def _done(self):
        if not self._batch:
            self.conn.commit()

    @contextmanager
    def batch(self):
        self._batch += 1
        try:
            yield
        finally:
            self._batch -= 1
            if self._batch == 0:
                self.conn.commit()

    def _load_settings(self):
        self.settings = dict(DEFAULT_SETTINGS)
        for row in self.conn.execute("SELECT key, value FROM settings"):
            try:
                self.settings[row["key"]] = json.loads(row["value"])
            except (TypeError, ValueError):
                pass

    def get(self, key):
        return self.settings.get(key, DEFAULT_SETTINGS.get(key))

    def set(self, key, value):
        self.settings[key] = value
        self.conn.execute(
            "INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)",
            (key, json.dumps(value)),
        )
        self._done()

    def _seed_tags(self):
        if self.get("tags_seeded"):
            return
        with self.batch():
            for key, name, letter, color, order in DEFAULT_TAGS:
                self.conn.execute(
                    "INSERT OR IGNORE INTO tag_defs(key, name, letter, color, sort_order, created_at) VALUES(?,?,?,?,?,?)",
                    (key, name, letter, color, order, now_str()),
                )
            self.set("tags_seeded", True)

    def log(self, type_, track=None, details="", position_ms=None):
        track_id = None
        name = ""
        if track is not None:
            row = track if isinstance(track, sqlite3.Row) else self.track(track)
            if row is not None:
                track_id = row["id"]
                name = row["name"]
        cur = self.conn.execute(
            "INSERT INTO history(ts, type, track_id, track_name, details, position_ms) VALUES(?,?,?,?,?,?)",
            (now_str(), type_, track_id, name, details or "", position_ms),
        )
        self._done()
        return cur.lastrowid

    def update_history(self, history_id, details, position_ms=None):
        if not history_id:
            return
        if position_ms is None:
            self.conn.execute(
                "UPDATE history SET details = ? WHERE id = ?",
                (details or "", history_id),
            )
        else:
            self.conn.execute(
                "UPDATE history SET details = ?, position_ms = ? WHERE id = ?",
                (details or "", int(position_ms), history_id),
            )
        self._done()

    def history(self, hidden_types=(), query="", date_from=None, date_to=None, limit=2000):
        sql = (
            "SELECT h.*, COALESCE(t.name, h.track_name) AS display_name FROM history h "
            "LEFT JOIN tracks t ON t.id = h.track_id WHERE 1=1"
        )
        params = []
        if hidden_types:
            sql += " AND h.type NOT IN (%s)" % ",".join(["?"] * len(hidden_types))
            params += list(hidden_types)
        if query:
            pat = like_pattern(query)
            sql += " AND (h.details LIKE ? ESCAPE '\\' OR h.track_name LIKE ? ESCAPE '\\' OR h.type LIKE ? ESCAPE '\\')"
            params += [pat, pat, pat]
        if date_from:
            sql += " AND h.ts >= ?"
            params.append(date_from)
        if date_to:
            sql += " AND h.ts <= ?"
            params.append(date_to)
        sql += " ORDER BY h.ts DESC, h.id DESC LIMIT ?"
        params.append(limit)
        return self.conn.execute(sql, params).fetchall()

    def folders(self):
        return self.conn.execute("SELECT * FROM folders ORDER BY added_at, id").fetchall()

    def add_folder(self, path):
        path = os.path.normpath(path)
        row = self.conn.execute(
            "SELECT * FROM folders WHERE path = ? COLLATE NOCASE", (path,)
        ).fetchone()
        if row:
            return row["id"], False
        cur = self.conn.execute(
            "INSERT INTO folders(path, added_at) VALUES(?, ?)", (path, now_str())
        )
        self.log("folder_added", details=path)
        self._done()
        return cur.lastrowid, True

    def subfolder_ids(self, folder_id):
        row = self.conn.execute("SELECT * FROM folders WHERE id = ?", (folder_id,)).fetchone()
        if not row:
            return []
        root = row["path"]
        return [
            f["id"]
            for f in self.folders()
            if f["id"] != folder_id and path_under(f["path"], root)
        ]

    def remove_folder(self, folder_id, include_subfolders=False):
        row = self.conn.execute("SELECT * FROM folders WHERE id = ?", (folder_id,)).fetchone()
        if not row:
            return
        ids = [folder_id]
        if include_subfolders:
            ids.extend(self.subfolder_ids(folder_id))
        with self.batch():
            for fid in ids:
                frow = self.conn.execute("SELECT * FROM folders WHERE id = ?", (fid,)).fetchone()
                if frow:
                    self.conn.execute("DELETE FROM folders WHERE id = ?", (fid,))
                    self.log("folder_removed", details=frow["path"])

    def track(self, track_id):
        if not track_id:
            return None
        return self.conn.execute("SELECT * FROM tracks WHERE id = ?", (track_id,)).fetchone()

    def track_by_path(self, path):
        return self.conn.execute(
            "SELECT * FROM tracks WHERE path = ? COLLATE NOCASE", (os.path.normpath(path),)
        ).fetchone()

    def all_tracks(self):
        return self.conn.execute("SELECT * FROM tracks").fetchall()

    def known_files(self):
        known = {}
        for row in self.conn.execute("SELECT path, size, mtime FROM tracks"):
            known[os.path.normcase(row["path"])] = (row["path"], row["size"], row["mtime"])
        return known

    def add_track(self, info):
        cur = self.conn.execute(
            "INSERT INTO tracks(path, name, title, artist, duration_ms, size, mtime, fingerprint, added_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (
                info["path"],
                info["name"],
                info.get("title", ""),
                info.get("artist", ""),
                info.get("duration_ms", 0),
                info.get("size", 0),
                info.get("mtime", 0),
                info.get("fingerprint", ""),
                now_str(),
            ),
        )
        self.log("file_added", cur.lastrowid, details=info["path"])
        self._done()
        return cur.lastrowid

    def update_track_file(self, track_id, info):
        self.conn.execute(
            "UPDATE tracks SET size=?, mtime=?, fingerprint=?, duration_ms=?, title=?, artist=?, missing=0 WHERE id=?",
            (
                info.get("size", 0),
                info.get("mtime", 0),
                info.get("fingerprint", ""),
                info.get("duration_ms", 0),
                info.get("title", ""),
                info.get("artist", ""),
                track_id,
            ),
        )
        self._done()

    def find_relink_candidate(self, fingerprint, new_path):
        if not fingerprint:
            return None
        rows = self.conn.execute(
            "SELECT * FROM tracks WHERE fingerprint = ?", (fingerprint,)
        ).fetchall()
        for row in rows:
            if os.path.normcase(row["path"]) == os.path.normcase(new_path):
                continue
            if not os.path.exists(row["path"]):
                return row
        return None

    def relink_track(self, track_id, info):
        old = self.track(track_id)
        old_dir = os.path.normcase(os.path.dirname(old["path"]))
        new_dir = os.path.normcase(os.path.dirname(info["path"]))
        self.conn.execute(
            "UPDATE tracks SET path=?, name=?, size=?, mtime=?, fingerprint=?, duration_ms=?, missing=0, path_changed_at=? WHERE id=?",
            (
                info["path"],
                info["name"],
                info.get("size", 0),
                info.get("mtime", 0),
                info.get("fingerprint", ""),
                info.get("duration_ms", 0) or old["duration_ms"],
                now_str(),
                track_id,
            ),
        )
        kind = "file_renamed" if old_dir == new_dir else "file_moved"
        self.log(kind, track_id, details="%s  ->  %s" % (old["path"], info["path"]))
        self._done()

    def sync_missing(self, seen_keys, gone_keys):
        for row in self.all_tracks():
            key = os.path.normcase(row["path"])
            if key in seen_keys:
                if row["missing"]:
                    self.conn.execute("UPDATE tracks SET missing=0 WHERE id=?", (row["id"],))
            elif key in gone_keys and not row["missing"]:
                self.conn.execute("UPDATE tracks SET missing=1 WHERE id=?", (row["id"],))
                self.log("file_missing", row, details=row["path"])
        self._done()

    def library_tracks(self):
        folders = [f["path"] for f in self.folders()]
        rows = self.conn.execute("SELECT * FROM tracks WHERE missing = 0").fetchall()
        return [r for r in rows if any(path_under(r["path"], f) for f in folders)]

    def recent_tracks(self, mode, limit=300):
        base = "SELECT * FROM tracks WHERE missing = 0"
        if mode == "most":
            sql = base + " AND play_count > 0 ORDER BY play_count DESC, last_played_at DESC"
        elif mode == "newest":
            sql = base + " ORDER BY added_at DESC, id DESC"
        elif mode == "unfinished":
            sql = base + " AND last_position_ms > 5000 AND completed = 0 ORDER BY last_played_at DESC"
        elif mode == "unplayed":
            sql = base + " AND play_count = 0 ORDER BY added_at DESC, id DESC"
        else:
            sql = base + " AND last_played_at IS NOT NULL ORDER BY last_played_at DESC"
        return self.conn.execute(sql + " LIMIT ?", (limit,)).fetchall()

    def unfinished_latest(self):
        return self.conn.execute(
            "SELECT * FROM tracks WHERE missing = 0 AND last_position_ms > 5000 AND completed = 0 "
            "ORDER BY last_played_at DESC LIMIT 1"
        ).fetchone()

    def mark_played(self, track_id):
        self.conn.execute(
            "UPDATE tracks SET play_count = play_count + 1, last_played_at = ?, completed = 0 WHERE id = ?",
            (now_str(), track_id),
        )
        self._done()

    def set_position(self, track_id, position_ms):
        self.conn.execute(
            "UPDATE tracks SET last_position_ms = ?, last_played_at = ? WHERE id = ?",
            (int(position_ms), now_str(), track_id),
        )
        self._done()

    def set_duration(self, track_id, duration_ms):
        self.conn.execute("UPDATE tracks SET duration_ms = ? WHERE id = ?", (int(duration_ms), track_id))
        self._done()

    def mark_completed(self, track_id):
        self.conn.execute(
            "UPDATE tracks SET completed = 1, completed_at = ?, last_position_ms = 0 WHERE id = ?",
            (now_str(), track_id),
        )
        self._done()

    def reset_progress(self, track_id):
        self.conn.execute(
            "UPDATE tracks SET last_position_ms = 0, completed = 0 WHERE id = ?", (track_id,)
        )
        self._done()

    def bookmarks(self, track_id):
        return self.conn.execute(
            "SELECT * FROM bookmarks WHERE track_id = ? ORDER BY position_ms, id", (track_id,)
        ).fetchall()

    def add_bookmark(self, track_id, position_ms, comment=""):
        stamp = now_str()
        cur = self.conn.execute(
            "INSERT INTO bookmarks(track_id, position_ms, comment, created_at, updated_at) VALUES(?,?,?,?,?)",
            (track_id, int(position_ms), comment, stamp, stamp),
        )
        self.log("bookmark_added", track_id, details=comment, position_ms=int(position_ms))
        self._done()
        return cur.lastrowid

    def update_bookmark(self, bookmark_id, comment):
        row = self.conn.execute("SELECT * FROM bookmarks WHERE id = ?", (bookmark_id,)).fetchone()
        if not row:
            return
        self.conn.execute(
            "UPDATE bookmarks SET comment = ?, updated_at = ? WHERE id = ?",
            (comment, now_str(), bookmark_id),
        )
        self.log("bookmark_edited", row["track_id"], details=comment, position_ms=row["position_ms"])
        self._done()

    def delete_bookmark(self, bookmark_id):
        row = self.conn.execute("SELECT * FROM bookmarks WHERE id = ?", (bookmark_id,)).fetchone()
        if not row:
            return
        self.conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
        self.log("bookmark_deleted", row["track_id"], details=row["comment"], position_ms=row["position_ms"])
        self._done()

    def notes(self, track_id):
        return self.conn.execute(
            "SELECT * FROM notes WHERE track_id = ? ORDER BY created_at DESC, id DESC", (track_id,)
        ).fetchall()

    def add_note(self, track_id, text):
        stamp = now_str()
        cur = self.conn.execute(
            "INSERT INTO notes(track_id, text, created_at, updated_at) VALUES(?,?,?,?)",
            (track_id, text, stamp, stamp),
        )
        self.log("note_added", track_id, details=text[:120])
        self._done()
        return cur.lastrowid

    def update_note(self, note_id, text):
        row = self.conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if not row:
            return
        self.conn.execute(
            "UPDATE notes SET text = ?, updated_at = ? WHERE id = ?", (text, now_str(), note_id)
        )
        self.log("note_edited", row["track_id"], details=text[:120])
        self._done()

    def delete_note(self, note_id):
        row = self.conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if not row:
            return
        self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self.log("note_deleted", row["track_id"], details=row["text"][:120])
        self._done()

    def tag_defs(self):
        return self.conn.execute(
            "SELECT * FROM tag_defs ORDER BY sort_order, created_at, key"
        ).fetchall()

    def save_tag(self, key, name, letter, color, old_key=None):
        key = key.lower()
        with self.batch():
            if old_key and old_key != key:
                self.conn.execute(
                    "UPDATE tag_defs SET key=?, name=?, letter=?, color=? WHERE key=?",
                    (key, name, letter, color, old_key),
                )
                self.conn.execute("UPDATE track_tags SET tag_key=? WHERE tag_key=?", (key, old_key))
            elif old_key:
                self.conn.execute(
                    "UPDATE tag_defs SET name=?, letter=?, color=? WHERE key=?",
                    (name, letter, color, key),
                )
            else:
                order = self.conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM tag_defs").fetchone()[0]
                self.conn.execute(
                    "INSERT INTO tag_defs(key, name, letter, color, sort_order, created_at) VALUES(?,?,?,?,?,?)",
                    (key, name, letter, color, order, now_str()),
                )

    def delete_tag(self, key):
        with self.batch():
            self.conn.execute("DELETE FROM tag_defs WHERE key = ?", (key,))
            self.conn.execute("DELETE FROM track_tags WHERE tag_key = ?", (key,))

    def tag_map(self):
        result = {}
        for row in self.conn.execute(
            "SELECT tt.track_id, tt.tag_key FROM track_tags tt "
            "JOIN tag_defs d ON d.key = tt.tag_key ORDER BY d.sort_order, d.created_at"
        ):
            result.setdefault(row["track_id"], []).append(row["tag_key"])
        return result

    def track_tag_dates(self, track_id):
        return {
            r["tag_key"]: r["created_at"]
            for r in self.conn.execute(
                "SELECT tag_key, created_at FROM track_tags WHERE track_id = ?", (track_id,)
            )
        }

    def toggle_tag(self, track_id, key):
        existing = self.conn.execute(
            "SELECT 1 FROM track_tags WHERE track_id = ? AND tag_key = ?", (track_id, key)
        ).fetchone()
        definition = self.conn.execute("SELECT * FROM tag_defs WHERE key = ?", (key,)).fetchone()
        name = definition["name"] if definition else key
        if existing:
            self.conn.execute(
                "DELETE FROM track_tags WHERE track_id = ? AND tag_key = ?", (track_id, key)
            )
            self.log("tag_removed", track_id, details=name)
            self._done()
            return False
        self.conn.execute(
            "INSERT INTO track_tags(track_id, tag_key, created_at) VALUES(?,?,?)",
            (track_id, key, now_str()),
        )
        self.log("tag_added", track_id, details=name)
        self._done()
        return True

    def search(self, query="", scopes=("names", "notes", "bookmarks", "history"),
               date_from=None, date_to=None, tag_key=None, limit=500):
        pat = like_pattern(query.strip())
        results = []
        tag_sql = ""
        tag_params = []
        if tag_key:
            tag_sql = " AND t.id IN (SELECT track_id FROM track_tags WHERE tag_key = ?)"
            tag_params = [tag_key]

        def date_part(col):
            sql, params = "", []
            if date_from:
                sql += " AND %s >= ?" % col
                params.append(date_from)
            if date_to:
                sql += " AND %s <= ?" % col
                params.append(date_to)
            return sql, params

        if "names" in scopes:
            ds, dp = date_part("t.added_at")
            rows = self.conn.execute(
                "SELECT t.id AS track_id, t.name AS track_name, t.path AS text, t.added_at AS ts "
                "FROM tracks t WHERE t.missing = 0 AND (t.name LIKE ? ESCAPE '\\' OR t.title LIKE ? ESCAPE '\\' "
                "OR t.artist LIKE ? ESCAPE '\\' OR t.path LIKE ? ESCAPE '\\')" + tag_sql + ds + " LIMIT ?",
                [pat, pat, pat, pat] + tag_params + dp + [limit],
            ).fetchall()
            for r in rows:
                results.append(
                    {"kind": "audio", "track_id": r["track_id"], "track_name": r["track_name"],
                     "text": r["text"], "ts": r["ts"], "position_ms": None, "extra": ""}
                )
        if "notes" in scopes:
            ds, dp = date_part("n.updated_at")
            rows = self.conn.execute(
                "SELECT t.id AS track_id, t.name AS track_name, n.text AS text, n.updated_at AS ts "
                "FROM notes n JOIN tracks t ON t.id = n.track_id WHERE n.text LIKE ? ESCAPE '\\'"
                + tag_sql + ds + " LIMIT ?",
                [pat] + tag_params + dp + [limit],
            ).fetchall()
            for r in rows:
                results.append(
                    {"kind": "note", "track_id": r["track_id"], "track_name": r["track_name"],
                     "text": r["text"], "ts": r["ts"], "position_ms": None, "extra": ""}
                )
        if "bookmarks" in scopes:
            ds, dp = date_part("b.created_at")
            rows = self.conn.execute(
                "SELECT t.id AS track_id, t.name AS track_name, b.comment AS text, b.created_at AS ts, "
                "b.position_ms AS position_ms FROM bookmarks b JOIN tracks t ON t.id = b.track_id "
                "WHERE b.comment LIKE ? ESCAPE '\\'" + tag_sql + ds + " LIMIT ?",
                [pat] + tag_params + dp + [limit],
            ).fetchall()
            for r in rows:
                results.append(
                    {"kind": "bookmark", "track_id": r["track_id"], "track_name": r["track_name"],
                     "text": r["text"], "ts": r["ts"], "position_ms": r["position_ms"], "extra": ""}
                )
        if "history" in scopes:
            ds, dp = date_part("h.ts")
            rows = self.conn.execute(
                "SELECT h.track_id AS track_id, COALESCE(t.name, h.track_name) AS track_name, h.details AS text, "
                "h.ts AS ts, h.position_ms AS position_ms, h.type AS type FROM history h "
                "LEFT JOIN tracks t ON t.id = h.track_id "
                "WHERE (h.details LIKE ? ESCAPE '\\' OR h.track_name LIKE ? ESCAPE '\\')"
                + (tag_sql.replace("t.id", "h.track_id") if tag_sql else "") + ds + " LIMIT ?",
                [pat, pat] + tag_params + dp + [limit],
            ).fetchall()
            for r in rows:
                results.append(
                    {"kind": "history", "track_id": r["track_id"], "track_name": r["track_name"],
                     "text": r["text"], "ts": r["ts"], "position_ms": r["position_ms"], "extra": r["type"]}
                )
        results.sort(key=lambda x: x["ts"] or "", reverse=True)
        return results[:limit]

    def _columns(self, table):
        return [r["name"] for r in self.conn.execute("PRAGMA table_info(%s)" % table)]

    def export_all(self):
        data = {}
        for table in TABLES:
            data[table] = [dict(r) for r in self.conn.execute("SELECT * FROM %s" % table)]
        return {"app": APP_ID, "format": 1, "exported_at": now_str(), "tables": data}

    def import_all(self, payload, mode="merge"):
        if not isinstance(payload, dict) or payload.get("app") != APP_ID or "tables" not in payload:
            raise ValueError("invalid backup file")
        tables = payload["tables"]
        with self.batch():
            if mode == "replace":
                counts = self._import_replace(tables)
            else:
                counts = self._import_merge(tables)
        if mode == "replace":
            self._load_settings()
        return counts

    def _import_replace(self, tables):
        for table in TABLES:
            self.conn.execute("DELETE FROM %s" % table)
        counts = {}
        for table in TABLES:
            cols = self._columns(table)
            n = 0
            for row in tables.get(table, []):
                keys = [c for c in cols if c in row]
                if not keys:
                    continue
                self.conn.execute(
                    "INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (table, ",".join(keys), ",".join(["?"] * len(keys))),
                    [row[k] for k in keys],
                )
                n += 1
            counts[table] = n
        return counts

    def _import_merge(self, tables):
        conn = self.conn
        counts = {t: 0 for t in TABLES}
        for f in tables.get("folders", []):
            cur = conn.execute(
                "INSERT OR IGNORE INTO folders(path, added_at) VALUES(?, ?)",
                (f["path"], f.get("added_at") or now_str()),
            )
            counts["folders"] += cur.rowcount if cur.rowcount > 0 else 0
        by_fp = {}
        by_path = {}
        for r in conn.execute("SELECT id, path, fingerprint FROM tracks"):
            if r["fingerprint"]:
                by_fp[r["fingerprint"]] = r["id"]
            by_path[os.path.normcase(r["path"])] = r["id"]
        id_map = {}
        track_cols = [c for c in self._columns("tracks") if c != "id"]
        claimed = set()
        for t in tables.get("tracks", []):
            target = by_path.get(os.path.normcase(t["path"]))
            if target is None or target in claimed:
                candidate = by_fp.get(t.get("fingerprint") or "")
                target = candidate if candidate is not None and candidate not in claimed else None
            if target:
                claimed.add(target)
                id_map[t["id"]] = target
                current = self.track(target)
                if (t.get("last_played_at") or "") > (current["last_played_at"] or ""):
                    conn.execute(
                        "UPDATE tracks SET last_position_ms=?, last_played_at=?, completed=?, completed_at=? WHERE id=?",
                        (t.get("last_position_ms", 0), t.get("last_played_at"), t.get("completed", 0), t.get("completed_at"), target),
                    )
                conn.execute(
                    "UPDATE tracks SET play_count = MAX(play_count, ?) WHERE id = ?",
                    (t.get("play_count", 0), target),
                )
            else:
                keys = [c for c in track_cols if c in t]
                values = [t[k] for k in keys]
                if "missing" in keys:
                    values[keys.index("missing")] = 0 if os.path.exists(t["path"]) else 1
                cur = conn.execute(
                    "INSERT INTO tracks(%s) VALUES(%s)" % (",".join(keys), ",".join(["?"] * len(keys))), values
                )
                id_map[t["id"]] = cur.lastrowid
                by_path[os.path.normcase(t["path"])] = cur.lastrowid
                if t.get("fingerprint"):
                    by_fp[t["fingerprint"]] = cur.lastrowid
                counts["tracks"] += 1
        seen = {(r["track_id"], r["position_ms"], r["created_at"]) for r in conn.execute("SELECT * FROM bookmarks")}
        for b in tables.get("bookmarks", []):
            tid = id_map.get(b["track_id"])
            if tid is None or (tid, b["position_ms"], b["created_at"]) in seen:
                continue
            conn.execute(
                "INSERT INTO bookmarks(track_id, position_ms, comment, created_at, updated_at) VALUES(?,?,?,?,?)",
                (tid, b["position_ms"], b.get("comment", ""), b["created_at"], b.get("updated_at") or b["created_at"]),
            )
            counts["bookmarks"] += 1
        seen = {(r["track_id"], r["created_at"], r["text"]) for r in conn.execute("SELECT * FROM notes")}
        for n in tables.get("notes", []):
            tid = id_map.get(n["track_id"])
            if tid is None or (tid, n["created_at"], n["text"]) in seen:
                continue
            conn.execute(
                "INSERT INTO notes(track_id, text, created_at, updated_at) VALUES(?,?,?,?)",
                (tid, n["text"], n["created_at"], n.get("updated_at") or n["created_at"]),
            )
            counts["notes"] += 1
        for d in tables.get("tag_defs", []):
            cur = conn.execute(
                "INSERT OR IGNORE INTO tag_defs(key, name, letter, color, sort_order, created_at) VALUES(?,?,?,?,?,?)",
                (d["key"], d["name"], d["letter"], d["color"], d.get("sort_order", 0), d.get("created_at") or now_str()),
            )
            counts["tag_defs"] += cur.rowcount if cur.rowcount > 0 else 0
        for tt in tables.get("track_tags", []):
            tid = id_map.get(tt["track_id"])
            if tid is None:
                continue
            cur = conn.execute(
                "INSERT OR IGNORE INTO track_tags(track_id, tag_key, created_at) VALUES(?,?,?)",
                (tid, tt["tag_key"], tt.get("created_at") or now_str()),
            )
            counts["track_tags"] += cur.rowcount if cur.rowcount > 0 else 0
        seen = {(r["ts"], r["type"], r["track_id"], r["details"]) for r in conn.execute("SELECT * FROM history")}
        for h in tables.get("history", []):
            tid = id_map.get(h.get("track_id")) if h.get("track_id") is not None else None
            key = (h["ts"], h["type"], tid, h.get("details", ""))
            if key in seen:
                continue
            conn.execute(
                "INSERT INTO history(ts, type, track_id, track_name, details, position_ms) VALUES(?,?,?,?,?,?)",
                (h["ts"], h["type"], tid, h.get("track_name", ""), h.get("details", ""), h.get("position_ms")),
            )
            counts["history"] += 1
        return counts

    def rename_track_record(self, track_id, new_path):
        old = self.track(track_id)
        if not old:
            return
        new_path = os.path.normpath(new_path)
        new_name = os.path.splitext(os.path.basename(new_path))[0]
        self.conn.execute(
            "UPDATE tracks SET path=?, name=?, path_changed_at=? WHERE id=?",
            (new_path, new_name, now_str(), track_id),
        )
        self.log("file_renamed", track_id, details="%s  ->  %s" % (old["path"], new_path))
        self._done()

    def move_track_record(self, track_id, new_path):
        old = self.track(track_id)
        if not old:
            return
        new_path = os.path.normpath(new_path)
        new_name = os.path.splitext(os.path.basename(new_path))[0]
        self.conn.execute(
            "UPDATE tracks SET path=?, name=?, path_changed_at=? WHERE id=?",
            (new_path, new_name, now_str(), track_id),
        )
        self.log("file_moved", track_id, details="%s  ->  %s" % (old["path"], new_path))
        self._done()

    def remove_track_record(self, track_id, deleted=False):
        row = self.track(track_id)
        if not row:
            return
        if deleted:
            self.conn.execute(
                "INSERT INTO history(ts, type, track_id, track_name, details, position_ms) VALUES(?,?,?,?,?,?)",
                (now_str(), "file_deleted", None, row["name"], row["path"], None),
            )
        with self.batch():
            self.conn.execute("DELETE FROM bookmarks WHERE track_id = ?", (track_id,))
            self.conn.execute("DELETE FROM notes WHERE track_id = ?", (track_id,))
            self.conn.execute("DELETE FROM track_tags WHERE track_id = ?", (track_id,))
            self.conn.execute("DELETE FROM tracks WHERE id = ?", (track_id,))

    def auto_backup(self, keep=10):
        folder = app_dir() / "backups"
        folder.mkdir(exist_ok=True)
        target = folder / ("backup-%s.json" % datetime.now().strftime("%Y%m%d-%H%M%S"))
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(self.export_all(), fh, ensure_ascii=False, indent=1)
        files = sorted(folder.glob("backup-*.json"))
        for old in files[:-keep]:
            try:
                old.unlink()
            except OSError:
                pass
        return target
