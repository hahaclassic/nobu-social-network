from typing import Annotated

from fastapi import APIRouter, Body, Query

from api import examples, schemas
from controllers.dependencies import CommentServiceDep, paging

router = APIRouter()
PageParams = Annotated[schemas.Paging, Query()]


@router.get(
    "/posts/{post_id}/comments",
    tags=["Comments"],
    response_model=schemas.Page[schemas.Comment],
)
async def thread(
    post_id: schemas.Id, service: CommentServiceDep, params: PageParams
) -> dict:
    return await service.thread(post_id, paging(params))


@router.post(
    "/posts/{post_id}/comments",
    tags=["Comments"],
    response_model=schemas.Comment,
    status_code=201,
)
async def comment(
    post_id: schemas.Id,
    data: Annotated[
        schemas.CommentText, Body(openapi_examples=examples.COMMENT)
    ],
    service: CommentServiceDep,
) -> dict:
    return await service.add(post_id, data.content)


@router.patch(
    "/comments/{comment_id}", tags=["Comments"], response_model=schemas.Comment
)
async def change_comment(
    comment_id: schemas.Id,
    data: Annotated[
        schemas.CommentText, Body(openapi_examples=examples.CHANGE_COMMENT)
    ],
    service: CommentServiceDep,
) -> dict:
    return await service.change(comment_id, data.content)


@router.delete("/comments/{comment_id}", tags=["Comments"], status_code=204)
async def remove_comment(
    comment_id: schemas.Id, service: CommentServiceDep
) -> None:
    await service.remove(comment_id)
