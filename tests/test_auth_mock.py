from fastapi.testclient import TestClient
from app.main import app
from app.api.deps_db import get_session


class FakeStore:
    def __init__(self):
        self.users = []
        self.cultivars = []
        self.plantings = []
        self.refresh_tokens = []
        self._next_user_id = 1
        self._next_cultivar_id = 1
        self._next_planting_id = 1


class FakeScalarsResult:
    def __init__(self, items):
        self._items = list(items)

    def __iter__(self):
        return iter(self._items)

    def first(self):
        return self._items[0] if self._items else None

    def one_or_none(self):
        if len(self._items) > 1:
            raise ValueError("Expected at most one item")
        return self._items[0] if self._items else None

    def all(self):
        return list(self._items)

    def unique(self):
        return self


class FakeSession:
    def __init__(self, store: FakeStore):
        self.store = store
        self._pending = []

    async def scalar(self, stmt, *args, **kwargs):
        sql = str(stmt)
        params = list(stmt.compile().params.values())

        if "users" in sql:
            if "users.email" in sql and params:
                email = params[0]
                for u in self.store.users:
                    if getattr(u, "email", None) == email:
                        return u
                return None
            return self.store.users[0] if self.store.users else None

        if "plantings" in sql:
            planting_id = None
            owner_id = None
            for val in params:
                if isinstance(val, int):
                    if planting_id is None:
                        planting_id = val
                    elif owner_id is None:
                        owner_id = val
            for p in self.store.plantings:
                if planting_id is not None and getattr(p, "id", None) != planting_id:
                    continue
                if owner_id is not None and getattr(p, "owner_id", None) != owner_id:
                    continue
                return p
            return None

        if "cultivars" in sql:
            return self.store.cultivars[0] if self.store.cultivars else None

        return None

    async def scalars(self, stmt, *args, **kwargs):
        sql = str(stmt)
        params = list(stmt.compile().params.values())
        if "plantings" in sql:
            owner_id = next((v for v in params if isinstance(v, int)), None)
            if "plantings.owner_id" in sql and owner_id is not None:
                items = [p for p in self.store.plantings if getattr(p, "owner_id", None) == owner_id]
                return FakeScalarsResult(items)
            return FakeScalarsResult(self.store.plantings)
        if "cultivars" in sql:
            return FakeScalarsResult(self.store.cultivars)
        return FakeScalarsResult(self.store.users)

    async def get(self, model, ident, *args, **kwargs):
        model_name = getattr(model, "__name__", "")
        if model_name == "User":
            for u in self.store.users:
                if getattr(u, "id", None) == ident:
                    return u
        elif model_name == "Cultivar":
            for c in self.store.cultivars:
                if getattr(c, "id", None) == ident:
                    return c
        elif model_name == "Planting":
            for p in self.store.plantings:
                if getattr(p, "id", None) == ident:
                    return p
        return None

    async def execute(self, *args, **kwargs):
        return None

    async def flush(self):
        for obj in self._pending:
            cls_name = type(obj).__name__
            if cls_name == "User":
                if getattr(obj, "id", None) is None:
                    obj.id = self.store._next_user_id
                    self.store._next_user_id += 1
                if getattr(obj, "is_active", None) is None:
                    obj.is_active = True
                if obj not in self.store.users:
                    self.store.users.append(obj)
            elif cls_name == "Cultivar":
                if getattr(obj, "id", None) is None:
                    obj.id = self.store._next_cultivar_id
                    self.store._next_cultivar_id += 1
                if obj not in self.store.cultivars:
                    self.store.cultivars.append(obj)
            elif cls_name == "Planting":
                if getattr(obj, "id", None) is None:
                    obj.id = self.store._next_planting_id
                    self.store._next_planting_id += 1
                if obj not in self.store.plantings:
                    self.store.plantings.append(obj)
            elif cls_name == "RefreshToken":
                if obj not in self.store.refresh_tokens:
                    self.store.refresh_tokens.append(obj)
        self._pending.clear()

    async def commit(self):
        await self.flush()

    async def rollback(self):
        self._pending.clear()

    def add(self, obj):
        self._pending.append(obj)

    async def delete(self, obj):
        for collection in (self.store.users, self.store.cultivars, self.store.plantings):
            if obj in collection:
                collection.remove(obj)


def create_test_client():
    store = FakeStore()

    async def override_get_session():
        yield FakeSession(store)

    app.dependency_overrides[get_session] = override_get_session
    return TestClient(app), store


def get_token(client: TestClient, email: str, password: str) -> dict:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert reg_res.status_code in (200, 201), f"Register error: {reg_res.status_code} {reg_res.text}"

    res = client.post(
        "/api/v1/auth/token",
        data={"username": email, "password": password},
    )
    assert res.status_code == 200, f"Login error: {res.status_code} {res.text}"
    data = res.json()
    assert "access_token" in data, f"No access_token in response: {data}"
    return {"Authorization": f"Bearer {data['access_token']}"}


def test_unauthorized_access():
    client, _ = create_test_client()
    res = client.get("/api/v1/plantings")
    assert res.status_code == 401


def test_create_and_get_own_planting():
    client, _ = create_test_client()
    headers = get_token(client, "user1@test.com", "password123")

    cultivar_res = client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "111111",
        },
        headers=headers,
    )
    assert cultivar_res.status_code in (200, 201)
    cultivar_id = cultivar_res.json().get("id", 1)

    res = client.post(
        "/api/v1/plantings",
        json={
            "cultivar_id": cultivar_id,
            "agronomist_name": "Іван",
            "planting_date": "2024-01-01",
            "area_hectares": 10,
            "seed_amount_kg": 100,
            "status": "active",
        },
        headers=headers,
    )
    assert res.status_code == 201

    planting_id = res.json()["id"]
    get_res = client.get(f"/api/v1/plantings/{planting_id}", headers=headers)
    assert get_res.status_code == 200


def test_foreign_planting_not_found():
    client, _ = create_test_client()
    headers1 = get_token(client, "user1@test.com", "password123")
    headers2 = get_token(client, "user2@test.com", "password123")

    cultivar_res = client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "111111",
        },
        headers=headers1,
    )
    cultivar_id = cultivar_res.json().get("id", 1)

    res = client.post(
        "/api/v1/plantings",
        json={
            "cultivar_id": cultivar_id,
            "agronomist_name": "Іван",
            "planting_date": "2024-01-01",
            "area_hectares": 10,
            "seed_amount_kg": 100,
            "status": "active",
        },
        headers=headers1,
    )
    assert res.status_code == 201
    planting_id = res.json()["id"]

    foreign_res = client.get(f"/api/v1/plantings/{planting_id}", headers=headers2)
    assert foreign_res.status_code == 404

def test_cross_user_collection_isolation():
    client, _ = create_test_client()
    headers1 = get_token(client, "user1@test.com", "password123")
    headers2 = get_token(client, "user2@test.com", "password123")

    cultivar_res = client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "111111",
        },
        headers=headers1,
    )
    cultivar_id = cultivar_res.json().get("id", 1)

    res1 = client.post(
        "/api/v1/plantings",
        json={
            "cultivar_id": cultivar_id,
            "agronomist_name": "Іван",
            "planting_date": "2024-01-01",
            "area_hectares": 10,
            "seed_amount_kg": 100,
            "status": "active",
        },
        headers=headers1,
    )
    assert res1.status_code == 201

    list1 = client.get("/api/v1/plantings", headers=headers1)
    list2 = client.get("/api/v1/plantings", headers=headers2)
    assert list1.status_code == 200
    assert list2.status_code == 200
    assert len(list1.json()) == 1
    assert len(list2.json()) == 0


def test_cross_user_patch_returns_404():
    client, _ = create_test_client()
    headers1 = get_token(client, "user1@test.com", "password123")
    headers2 = get_token(client, "user2@test.com", "password123")

    cultivar_res = client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "111111",
        },
        headers=headers1,
    )
    cultivar_id = cultivar_res.json().get("id", 1)

    res = client.post(
        "/api/v1/plantings",
        json={
            "cultivar_id": cultivar_id,
            "agronomist_name": "Іван",
            "planting_date": "2024-01-01",
            "area_hectares": 10,
            "seed_amount_kg": 100,
            "status": "active",
        },
        headers=headers1,
    )
    planting_id = res.json()["id"]

    patch_res = client.patch(
        f"/api/v1/plantings/{planting_id}",
        json={"area_hectares": 25.0},
        headers=headers2,
    )
    assert patch_res.status_code == 404


def test_cross_user_delete_keeps_object():
    client, store = create_test_client()
    headers1 = get_token(client, "user1@test.com", "password123")
    headers2 = get_token(client, "user2@test.com", "password123")

    cultivar_res = client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "111111",
        },
        headers=headers1,
    )
    cultivar_id = cultivar_res.json().get("id", 1)

    res = client.post(
        "/api/v1/plantings",
        json={
            "cultivar_id": cultivar_id,
            "agronomist_name": "Іван",
            "planting_date": "2024-01-01",
            "area_hectares": 10,
            "seed_amount_kg": 100,
            "status": "active",
        },
        headers=headers1,
    )
    planting_id = res.json()["id"]

    client.delete(f"/api/v1/plantings/{planting_id}", headers=headers2)
    assert any(p.id == planting_id for p in store.plantings)

def test_delete_cultivar_forbidden_for_regular_user():
    client, _ = create_test_client()
    headers = get_token(client, "user1@test.com", "password123")

    cultivar_res = client.post(
        "/api/v1/cultivars",
        json={
            "name": "Тест",
            "crop_type": "Пшениця",
            "vegetation_days": 200,
            "registration_number": "111111",
        },
        headers=headers,
    )
    assert cultivar_res.status_code in (200, 201)
    cultivar_id = cultivar_res.json().get("id", 1)

    del_res = client.delete(f"/api/v1/cultivars/{cultivar_id}", headers=headers)
    assert del_res.status_code == 403