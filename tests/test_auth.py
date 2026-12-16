import pytest


async def test_refresh_and_logout(api, register):
    _, pair = await register("Mandragora")
    data = {"refresh_token": pair["refresh_token"]}
    refreshed = await api("POST", "auth/refresh", json=data)
    await api("POST", "auth/refresh", 401, json=data)
    token = refreshed["access_token"]
    await api("POST", "auth/logout", 204, token)
    await api("GET", "users/me", 401, token)


async def test_password_change_revokes_sessions(api, register, password):
    _, pair = await register("Mandragora")
    data = {"username": "mandragora", "password": password}
    second_session = await api("POST", "auth/login", json=data)

    await api(
        "PATCH",
        "auth/password",
        204,
        second_session["access_token"],
        json={"current_password": password, "new_password": password + "a"},
    )
    await api("GET", "users/me", 401, pair["access_token"])
    await api(
        "POST",
        "auth/refresh",
        401,
        json={"refresh_token": second_session["refresh_token"]},
    )
    await api("POST", "auth/login", 401, json=data)
    await api("POST", "auth/login", json=dict(data, password=password + "a"))


@pytest.mark.parametrize(
    ("length", "birth_date", "status"),
    [
        (11, "2001-02-03", 422),
        (12, "2001-02-03", 201),
        (12, "9999-12-31", 422),
    ],
)
async def test_registration_limits(api, password, length, birth_date, status):
    await api(
        "POST",
        "auth/register",
        status,
        json={
            "username": "sunduk",
            "password": password[:length],
            "first_name": "Евлампий",
            "last_name": "Пастушков",
            "birth_date": birth_date,
        },
    )
