"""Class-based router: one class per resource, a module-level instance, routes registered in
_register_routes with add_route. See endpoints/items_router.py for the pattern."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, status


class BaseRouter:
    def __init__(self, prefix: str, tags: list[str]):
        self.router = APIRouter(prefix=prefix, tags=tags)
        self._register_routes()

    def _register_routes(self) -> None:
        raise NotImplementedError

    def add_route(
        self,
        method: str,
        path: str,
        endpoint: Callable,
        response_model: Any = None,
        status_code: int = status.HTTP_200_OK,
        dependencies: list | None = None,
        summary: str | None = None,
    ) -> None:
        self.router.add_api_route(
            path=path,
            endpoint=endpoint,
            methods=[method],
            response_model=response_model,
            status_code=status_code,
            dependencies=dependencies or [],
            summary=summary,
        )
