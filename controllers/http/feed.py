from typing import Annotated

from fastapi import APIRouter, Query

from api import schemas
from controllers.dependencies import PostServiceDep, paging

router = APIRouter()


@router.get("/feed", tags=["Feed"], response_model=schemas.Page[schemas.Post])
async def get_feed(
    service: PostServiceDep, params: Annotated[schemas.Feed, Query()]
) -> dict:
    return await service.get_feed(
        paging(params), following=params.type == "following"
    )
