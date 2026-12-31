def test_items_crud_lifecycle(client, auth_headers):
    # Create
    created = client.post(
        "/api/items/",
        headers=auth_headers,
        json={"title": "First item", "description": "Details"},
    )
    assert created.status_code == 201
    item_id = created.json()["id"]

    # List with pagination bounds
    listed = client.get("/api/items/?skip=0&limit=10", headers=auth_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert client.get("/api/items/?limit=500", headers=auth_headers).status_code == 422
    assert client.post("/api/items/", headers=auth_headers, json={"title": "Bad", "owner_id": 999}).status_code == 422

    # Read single
    single = client.get(f"/api/items/{item_id}", headers=auth_headers)
    assert single.status_code == 200
    assert single.json()["title"] == "First item"

    # Update
    updated = client.patch(
        f"/api/items/{item_id}",
        headers=auth_headers,
        json={"title": "Updated item", "is_completed": True},
    )
    assert updated.status_code == 200
    assert updated.json()["is_completed"] is True

    # Delete
    deleted = client.delete(f"/api/items/{item_id}", headers=auth_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/items/{item_id}", headers=auth_headers).status_code == 404


def test_items_cross_user_isolation(client, auth_headers):
    """User B must never be able to read, update, or delete User A's items (IDOR prevention)."""
    created = client.post("/api/items/", headers=auth_headers, json={"title": "Private Item"})
    item_id = created.json()["id"]

    other = client.post(
        "/api/auth/register",
        json={
            "email": "other@example.com",
            "username": "otheruser",
            "name": "Other User",
            "password": "password123",
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}

    assert client.get("/api/items/", headers=other_headers).json() == []
    assert client.get(f"/api/items/{item_id}", headers=other_headers).status_code == 404
    assert client.patch(f"/api/items/{item_id}", headers=other_headers, json={"title": "Hacked"}).status_code == 404
    assert client.delete(f"/api/items/{item_id}", headers=other_headers).status_code == 404
