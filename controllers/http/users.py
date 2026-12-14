from fastapi import APIRouter

from api import schemas
from controllers.dependencies import CurrentUser, ServiceScope

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=schemas.MyProfile)
async def self_profile(
    services: ServiceScope, current_user: CurrentUser
) -> dict:
    return await services.profiles.profile(current_user.id, current_user.id)


@router.get("/{user_id}", response_model=schemas.Profile)
async def public(
    user_id: schemas.Id, services: ServiceScope, current_user: CurrentUser
) -> dict:
    return await services.profiles.profile(user_id, current_user.id)


@router.put("/{user_id}/follow", status_code=204)
async def follow(
    user_id: schemas.Id, services: ServiceScope, current_user: CurrentUser
) -> None:
    await services.profiles.subscribe(current_user, user_id, enabled=True)


@router.delete("/{user_id}/follow", status_code=204)
async def unfollow(
    user_id: schemas.Id, services: ServiceScope, current_user: CurrentUser
) -> None:
    await services.profiles.subscribe(current_user, user_id, enabled=False)
