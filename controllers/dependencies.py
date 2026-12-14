from collections.abc import AsyncIterator
from typing import Annotated, Protocol

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api import schemas
from domain.entity.post import Filters, Paging
from domain.entity.viewer import Viewer
from domain.service.accounts import AuthService, ProfileService
from domain.service.comments import CommentService
from domain.service.posts import PostService


class RequestServices(Protocol):
    auth: AuthService
    profiles: ProfileService

    def posts(self, viewer: Viewer) -> PostService: ...
    def comments(self, viewer: Viewer) -> CommentService: ...


async def get_services(request: Request) -> AsyncIterator[RequestServices]:
    async with request.app.state.services() as services:
        yield services


ServiceScope = Annotated[
    RequestServices, Depends(get_services, scope="function")
]


async def get_current_user(
    services: ServiceScope,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(HTTPBearer(auto_error=False)),
    ],
) -> Viewer:
    token = credentials.credentials if credentials else None
    return await services.auth.current(token)


CurrentUser = Annotated[Viewer, Depends(get_current_user)]


async def get_post_service(
    services: ServiceScope, current_user: CurrentUser
) -> PostService:
    return services.posts(current_user)


async def get_comment_service(
    services: ServiceScope, current_user: CurrentUser
) -> CommentService:
    return services.comments(current_user)


PostServiceDep = Annotated[PostService, Depends(get_post_service)]
CommentServiceDep = Annotated[CommentService, Depends(get_comment_service)]


def paging(params: schemas.Paging) -> Paging:
    filters = None
    if isinstance(params, schemas.Filters):
        filters = Filters(
            author_id=params.author_id,
            category_id=tuple(params.category_id),
            created_from=params.created_from,
            created_before=params.created_before,
        )

    return Paging(
        limit=params.limit,
        cursor=params.cursor,
        context=params.model_dump_json(exclude={"limit", "cursor"}),
        filters=filters,
    )
