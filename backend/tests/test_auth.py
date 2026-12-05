from tests.conftest import PASSWORD, new_browser, sign_up


async def test_sign_up_sets_cookie_and_me(client):
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["email"] == "alice@example.com" and me["role"] == "user"
    assert "password_hash" not in me


async def test_duplicate_email_and_weak_password(client, anon):
    dup = await anon.post("/api/v1/auth/sign-up", json={"email": "ALICE@example.com", "password": PASSWORD, "display_name": "A"})
    assert dup.status_code == 409 and dup.json()["detail"]["code"] == "email_taken"
    weak = await anon.post("/api/v1/auth/sign-up", json={"email": "x@example.com", "password": "Zq8tiny", "display_name": "X"})
    assert weak.status_code == 422 and "Zq8tiny" not in weak.text  # input is never echoed


async def test_sign_in_wrong_password_and_rate_limit(client, anon):
    for _ in range(10):
        bad = await anon.post("/api/v1/auth/sign-in", json={"email": "alice@example.com", "password": "nope"})
        assert bad.status_code == 401
    assert (await anon.post("/api/v1/auth/sign-in", json={"email": "alice@example.com", "password": PASSWORD})).status_code == 429


async def test_signed_out_is_401(anon):
    assert (await anon.get("/api/v1/auth/me")).status_code == 401


async def test_bearer_token_and_sign_out(client, anon):
    token = (await anon.post("/api/v1/auth/token", json={"email": "alice@example.com", "password": PASSWORD})).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert (await anon.get("/api/v1/auth/me", headers=headers)).status_code == 200
    assert (await anon.post("/api/v1/auth/sign-out", headers=headers)).status_code == 204
    assert (await anon.get("/api/v1/auth/me", headers=headers)).status_code == 401


async def test_change_password_signs_out_other_devices(client):
    async with new_browser() as phone:
        assert (await phone.post("/api/v1/auth/sign-in", json={"email": "alice@example.com", "password": PASSWORD})).status_code == 200
        sessions = (await client.get("/api/v1/auth/sessions")).json()
        assert len(sessions) == 2 and sum(s["current"] for s in sessions) == 1
        changed = await client.post("/api/v1/auth/me/password", json={"current_password": PASSWORD, "new_password": "another long password"})
        assert changed.status_code == 204
        assert (await phone.get("/api/v1/auth/me")).status_code == 401
        assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_admin_emails_become_admin(anon):
    assert (await sign_up(anon, "admin@example.com"))["role"] == "admin"


async def test_foreign_origin_write_is_rejected(anon):
    response = await anon.post("/api/v1/auth/sign-in", json={"email": "a@example.com", "password": "x"}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403 and response.json()["detail"]["code"] == "untrusted_origin"
