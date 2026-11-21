"""File Processing: CRUD on a JSON file. Swap this class for SQLite later without touching the rest."""
import json, os
from exceptions import StorageError, NotFoundError
from .storage import Storage

class JsonStorage(Storage):
    def __init__(self, path):
        self._path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if not os.path.exists(path):
            self._write([])

    def _read(self):
        try:
            with open(self._path, encoding="utf-8") as f:
                text = f.read().strip()
            return json.loads(text) if text else []
        except json.JSONDecodeError as e:
            raise StorageError(f"{self._path} is corrupted: {e}")
        except OSError as e:
            raise StorageError(f"Cannot read {self._path}: {e}")

    def _write(self, rows):
        tmp = self._path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(rows, f, indent=2)
            os.replace(tmp, self._path)      # atomic: no half-written files
        except OSError as e:
            raise StorageError(f"Cannot write {self._path}: {e}")

    def all(self):
        return self._read()

    def get(self, record_id):
        for r in self._read():
            if r["id"] == record_id:
                return r
        raise NotFoundError(f"Record {record_id} not found.")

    def add(self, record):
        rows = self._read()
        record["id"] = max((r["id"] for r in rows), default=0) + 1
        rows.append(record)
        self._write(rows)
        return record

    def update(self, record_id, record):
        rows = self._read()
        for i, r in enumerate(rows):
            if r["id"] == record_id:
                record["id"] = record_id
                rows[i] = record
                self._write(rows)
                return record
        raise NotFoundError(f"Record {record_id} not found.")

    def delete(self, record_id):
        rows = self._read()
        kept = [r for r in rows if r["id"] != record_id]
        if len(kept) == len(rows):
            raise NotFoundError(f"Record {record_id} not found.")
        self._write(kept)
