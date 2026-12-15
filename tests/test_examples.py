import pytest

from app.schemas.cultivar import CultivarCreate, CultivarUpdate
from app.schemas.planting import PlantingCreate, PlantingUpdate
from app.schemas.user import UserCreate

INPUT_MODELS = [
    CultivarCreate,
    CultivarUpdate,
    PlantingCreate,
    PlantingUpdate,
    UserCreate,
]


@pytest.mark.parametrize("model", INPUT_MODELS)
def test_schema_examples_are_valid(model) -> None:
    schema = model.model_json_schema()
    examples = schema.get("examples", [])
    assert examples, f"{model.__name__} не має прикладів у json_schema_extra"
    for sample in examples:
        model.model_validate(sample)