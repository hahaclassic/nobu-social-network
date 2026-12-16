async def test_registration_and_profile_privacy(api, register, password):
    user_id, pair = await register("Mandragora")

    token = pair["access_token"]
    await api("GET", "feed", 401)
    await api("GET", "users/me", 401, "bad")

    private_profile = await api("GET", "users/me", token=token)
    public_profile = await api("GET", f"users/{user_id}", token=token)
    assert private_profile["birth_date"] == "2015-01-01"
    assert "birth_date" not in public_profile

    await api(
        "POST",
        "auth/register",
        409,
        json={
            "username": "mandragora",
            "password": password,
            "first_name": "Евлампий",
            "last_name": "Пастушков",
            "birth_date": "2000-01-01",
        },
    )
