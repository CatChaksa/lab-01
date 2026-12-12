from app.repos.cultivar import CultivarRepo


class CultivarService:
    def __init__(self, repo: CultivarRepo):
        self.repo = repo

    def list_all(self, limit: int, offset: int) -> list[dict]:
        return self.repo.get_all(limit, offset)

    def get(self, cultivar_id: int) -> dict | None:
        return self.repo.get_by_id(cultivar_id)

    def create(self, data: dict) -> dict:
        return self.repo.create(data)

    def update(self, cultivar_id: int, data: dict) -> dict | None:
        return self.repo.update(cultivar_id, data)

    def delete(self, cultivar_id: int) -> bool:
        return self.repo.delete(cultivar_id)