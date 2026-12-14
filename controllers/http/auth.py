from typing import Annotated

from fastapi import APIRouter, Body

from api import examples, schemas
from controllers.dependencies import CurrentUser, ServiceScope
from domain.entity.account import Registration, TokenPair

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", status_code=201, response_model=schemas.MyProfile)
async def register(
    data: Annotated[
        schemas.Register, Body(openapi_examples=examples.REGISTER)
    ],
    services: ServiceScope,
) -> dict:
    return await services.auth.register(Registration(**data.model_dump()))


@router.post("/login", response_model=schemas.Pair)
async def login(
    data: Annotated[schemas.Login, Body(openapi_examples=examples.LOGIN)],
    services: ServiceScope,
) -> TokenPair:
    return await services.auth.login(data.username, data.password)


@router.post("/refresh", response_model=schemas.Pair)
async def refresh(
    data: Annotated[schemas.Refresh, Body(openapi_examples=examples.REFRESH)],
    services: ServiceScope,
) -> TokenPair:
    return await services.auth.refresh(data.refresh_token)


@router.post("/logout", status_code=204)
async def logout(services: ServiceScope, current_user: CurrentUser) -> None:
    await services.auth.logout(current_user)


@router.patch("/password", status_code=204)
async def change_password(
    data: Annotated[schemas.Change, Body(openapi_examples=examples.CHANGE)],
    services: ServiceScope,
    current_user: CurrentUser,
) -> None:
    await services.auth.change_password(
        current_user, data.current_password, data.new_password
    )
