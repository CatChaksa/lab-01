from typing import Any
from app.repos.memory import cultivars_db, cultivar_id_counter


class CultivarRepo:
    def __init__(self, store: Any):
        self.store = store

    def get_all(self, limit: int, offset: int) -> list[dict]:
        items = list(cultivars_db.values())
        return items[offset:offset + limit]

    def get_by_id(self, cultivar_id: int) -> dict | None:
        return cultivars_db.get(cultivar_id)

    def create(self, data: dict) -> dict:
        global cultivar_id_counter
        cultivar_id_counter += 1
        new_item = {"id": cultivar_id_counter, **data}
        cultivars_db[cultivar_id_counter] = new_item
        return new_item

    def update(self, cultivar_id: int, data: dict) -> dict | None:
        if cultivar_id not in cultivars_db:
            return None
        cultivars_db[cultivar_id].update(data)
        return cultivars_db[cultivar_id]

    def delete(self, cultivar_id: int) -> bool:
        if cultivar_id in cultivars_db:
            del cultivars_db[cultivar_id]
            return True
        return False