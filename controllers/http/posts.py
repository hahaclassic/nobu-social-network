from typing import Annotated

from fastapi import APIRouter, Body, Query

from api import examples, schemas
from controllers.dependencies import PostServiceDep, paging
from domain.entity.post import NewPost, PostPatch

router = APIRouter()
PageParams = Annotated[schemas.Paging, Query()]


@router.get(
    "/users/me/posts",
    tags=["Users"],
    response_model=schemas.Page[schemas.Post],
)
async def mine(service: PostServiceDep, params: PageParams) -> dict:
    return await service.list_posts(paging(params), "mine")


@router.get(
    "/users/{user_id}/posts",
    tags=["Users"],
    response_model=schemas.Page[schemas.Post],
)
async def user_posts(
    user_id: schemas.Id, service: PostServiceDep, params: PageParams
) -> dict:
    return await service.list_posts(
        paging(params), f"user:{user_id}", author_id=user_id
    )


@router.get(
    "/categories", tags=["Posts"], response_model=list[schemas.Category]
)
async def list_categories(service: PostServiceDep) -> list[dict]:
    return await service.categories()


@router.get(
    "/posts", tags=["Posts"], response_model=schemas.Page[schemas.Post]
)
async def search(
    service: PostServiceDep, params: Annotated[schemas.Filters, Query()]
) -> dict:
    return await service.list_posts(paging(params), "search")


@router.post(
    "/posts", tags=["Posts"], response_model=schemas.Post, status_code=201
)
async def publish(
    data: Annotated[
        schemas.PostCreate, Body(openapi_examples=examples.PUBLISH)
    ],
    service: PostServiceDep,
) -> dict:
    return await service.publish(NewPost(**data.model_dump()))


@router.get("/posts/{post_id}", tags=["Posts"], response_model=schemas.Post)
async def read(post_id: schemas.Id, service: PostServiceDep) -> dict:
    return await service.read(post_id)


@router.patch("/posts/{post_id}", tags=["Posts"], response_model=schemas.Post)
async def edit(
    post_id: schemas.Id,
    data: Annotated[schemas.PostPatch, Body(openapi_examples=examples.EDIT)],
    service: PostServiceDep,
) -> dict:
    changes = PostPatch(**data.model_dump(exclude_unset=True))
    return await service.edit(post_id, changes)


@router.delete("/posts/{post_id}", tags=["Posts"], status_code=204)
async def remove(post_id: schemas.Id, service: PostServiceDep) -> None:
    await service.remove(post_id)


@router.put("/posts/{post_id}/like", tags=["Posts"], status_code=204)
async def like(post_id: schemas.Id, service: PostServiceDep) -> None:
    await service.set_like(post_id, enabled=True)


@router.delete("/posts/{post_id}/like", tags=["Posts"], status_code=204)
async def unlike(post_id: schemas.Id, service: PostServiceDep) -> None:
    await service.set_like(post_id, enabled=False)
