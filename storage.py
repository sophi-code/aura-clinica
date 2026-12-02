import csv
from pathlib import Path
from typing import Type, TypeVar
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class CsvRepo:
    def __init__(self, filename: str, model: Type[T]):
        self.path = Path(filename)
        self.model = model
        self.fields = list(model.model_fields.keys())
        self._ensure_file()

    def _ensure_file(self):
        if not self.path.exists():
            with self.path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.fields)
                writer.writeheader()
            return

        # Si el CSV ya existe pero le faltan columnas nuevas, migrarlo sin perder datos
        with self.path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            existing_fields = reader.fieldnames or []
            rows = list(reader)

        if existing_fields != self.fields:
            with self.path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.fields)
                writer.writeheader()
                for row in rows:
                    clean_row = {}
                    for field in self.fields:
                        val = row.get(field)
                        if val is None or val == "":
                            if field == "metodo_pago":
                                val = "Efectivo en consultorio"
                            elif field == "referencia_pago":
                                val = "Saldo pendiente"
                            else:
                                default_val = self.model.model_fields[field].default
                                val = "" if default_val is None else str(default_val)
                        clean_row[field] = val
                    writer.writerow(clean_row)

    def all(self) -> list[T]:
        with self.path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            items = []
            for row in reader:
                if not row.get("id"):
                    continue
                if "metodo_pago" in self.fields and not row.get("metodo_pago"):
                    row["metodo_pago"] = "Efectivo en consultorio"
                if "referencia_pago" in self.fields and not row.get("referencia_pago"):
                    row["referencia_pago"] = "Saldo pendiente"
                items.append(self.model.model_validate(row))
            return items

    def get(self, item_id: int) -> T | None:
        return next((item for item in self.all() if item.id == item_id), None)

    def add(self, data: dict) -> T:
        items = self.all()
        next_id = max((item.id for item in items), default=0) + 1
        item = self.model.model_validate({"id": next_id, **data})
        items.append(item)
        self._save_all(items)
        return item

    def update(self, item_id: int, data: dict) -> T | None:
        items = self.all()
        updated = None
        for idx, item in enumerate(items):
            if item.id == item_id:
                merged = {**item.model_dump(), **data, "id": item_id}
                updated = self.model.model_validate(merged)
                items[idx] = updated
                break
        if updated:
            self._save_all(items)
        return updated

    def delete(self, item_id: int) -> bool:
        items = self.all()
        new_items = [item for item in items if item.id != item_id]
        if len(new_items) == len(items):
            return False
        self._save_all(new_items)
        return True

    def _save_all(self, items: list[T]):
        with self.path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.fields)
            writer.writeheader()
            for item in items:
                dumped = item.model_dump()
                row = {}
                for k in self.fields:
                    v = dumped.get(k)
                    row[k] = v.value if hasattr(v, "value") else v
                writer.writerow(row)
