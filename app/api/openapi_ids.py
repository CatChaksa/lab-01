from fastapi.routing import APIRoute


def make_operation_id(route: APIRoute) -> str:
    tag = route.tags[0] if route.tags else "api"
    slug = (
        tag.lower()
        .replace(" ", "_")
        .replace("-", "_")
    )
    return f"{slug}_{route.name}"