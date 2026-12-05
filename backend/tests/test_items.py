async def test_item_crud(client):
    created = await client.post("/api/v1/items", json={"title": "Write README"})
    assert created.status_code == 201
    item_id = created.json()["id"]

    patched = await client.patch(f"/api/v1/items/{item_id}", json={"done": True})
    assert patched.json()["done"] is True and patched.json()["title"] == "Write README"

    page = (await client.get("/api/v1/items", params={"done": True})).json()
    assert page["total"] == 1 and page["total_pages"] == 1 and page["data"][0]["id"] == item_id
    assert (await client.get("/api/v1/items", params={"done": False})).json()["total"] == 0

    assert (await client.delete(f"/api/v1/items/{item_id}")).status_code == 204
    assert (await client.get(f"/api/v1/items/{item_id}")).status_code == 404


async def test_pagination(client):
    for n in range(5):
        await client.post("/api/v1/items", json={"title": f"item {n}"})
    page = (await client.get("/api/v1/items", params={"page": 2, "per_page": 2})).json()
    assert page["total"] == 5 and page["total_pages"] == 3 and [i["title"] for i in page["data"]] == ["item 2", "item 1"]


async def test_users_only_see_their_own_items(client, other):
    item_id = (await client.post("/api/v1/items", json={"title": "Alice's"})).json()["id"]
    assert (await other.get(f"/api/v1/items/{item_id}")).status_code == 404
    assert (await other.patch(f"/api/v1/items/{item_id}", json={"title": "hacked"})).status_code == 404
    assert (await other.delete(f"/api/v1/items/{item_id}")).status_code == 404
    assert (await other.get("/api/v1/items")).json()["total"] == 0
    assert (await client.get(f"/api/v1/items/{item_id}")).json()["title"] == "Alice's"


async def test_items_need_sign_in(anon):
    assert (await anon.get("/api/v1/items")).status_code == 401
