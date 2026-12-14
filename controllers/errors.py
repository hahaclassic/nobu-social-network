from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from domain import errors

STATUS_CODES = {
    errors.UnauthorizedError: 401,
    errors.MissingError: 404,
    errors.ForbiddenError: 403,
    errors.InvalidError: 422,
    errors.ConflictError: 409,
}


def register_exception_handlers(app: FastAPI) -> None:
    for kind in (RequestValidationError, HTTPException, errors.DomainError):
        app.add_exception_handler(kind, handle_error)


async def handle_error(request: Request, exc: Exception) -> JSONResponse:
    status = STATUS_CODES.get(type(exc), getattr(exc, "status_code", 422))
    code, message = {
        401: ("unauthorized", "Проверьте учётные данные или сеанс"),
        403: ("forbidden", "Изменять запись может только автор"),
        404: ("not_found", "Запись не найдена"),
        409: ("conflict", "Логин занят или выбрана подписка на себя"),
        422: ("validation_error", "Проверьте поля запроса"),
    }.get(status, ("http_error", "Ошибка запроса"))
    data = {"code": code, "message": message}

    if isinstance(exc, RequestValidationError):
        data["fields"] = {
            ".".join(map(str, e["loc"])): e["type"] for e in exc.errors()
        }
    return JSONResponse(data, status_code=status)
