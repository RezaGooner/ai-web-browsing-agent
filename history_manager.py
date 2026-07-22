import json
from datetime import datetime
from pathlib import Path
from typing import Any


class HistoryManager:
    def __init__(self, file_path: Path):
        self.file_path = Path(file_path)
        self.items: list[dict[str, Any]] = []

        self.load()

    def load(self) -> None:
        if not self.file_path.exists():
            self.items = []
            return

        try:
            with self.file_path.open(
                "r",
                encoding="utf-8",
            ) as file:
                data = json.load(file)

            if isinstance(data, list):
                self.items = data
            else:
                self.items = []

        except (json.JSONDecodeError, OSError):
            self.items = []

    def save(self) -> None:
        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temporary_file = self.file_path.with_suffix(".tmp")

        try:
            with temporary_file.open(
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    self.items,
                    file,
                    ensure_ascii=False,
                    indent=2,
                )

            temporary_file.replace(self.file_path)

        except Exception:
            if temporary_file.exists():
                try:
                    temporary_file.unlink()
                except OSError:
                    pass

            raise

    def add(
        self,
        instruction: str,
        result: str,
        engine: str,
        browser_visible: bool,
        elapsed_seconds: float,
        success: bool,
    ) -> dict[str, Any]:
        now = datetime.now()

        item = {
            "id": now.strftime("%Y%m%d%H%M%S%f"),
            "date": now.strftime("%Y-%m-%d %H:%M:%S"),
            "instruction": instruction,
            "result": result,
            "engine": engine,
            "browser_visible": browser_visible,
            "elapsed_seconds": round(elapsed_seconds, 3),
            "success": success,
        }

        self.items.insert(0, item)
        self.save()

        return item

    def get_by_id(
        self,
        item_id: str,
    ) -> dict[str, Any] | None:
        for item in self.items:
            if str(item.get("id")) == str(item_id):
                return item

        return None

    def delete_by_id(self, item_id: str) -> bool:
        old_length = len(self.items)

        self.items = [
            item
            for item in self.items
            if str(item.get("id")) != str(item_id)
        ]

        deleted = len(self.items) < old_length

        if deleted:
            self.save()

        return deleted

    def clear(self) -> None:
        self.items = []
        self.save()
