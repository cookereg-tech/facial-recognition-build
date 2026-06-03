def test_staff_cannot_list_users(client, staff_token):
    headers = {"Authorization": f"Bearer {staff_token}"}
    assert client.get("/api/v1/admin/users", headers=headers).status_code == 403


def test_staff_cannot_delete_customer(client, staff_token, auth):
    # admin sets up a consenting customer
    consent = client.post(
        "/api/v1/consent", headers=auth, json={"signature": "data:image/png;base64,AAAA"}
    ).json()
    cust = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Del Test", "consent_id": consent["id"]},
    ).json()
    headers = {"Authorization": f"Bearer {staff_token}"}
    assert client.delete(f"/api/v1/customers/{cust['id']}", headers=headers).status_code == 403


def test_admin_can_list_users(client, auth):
    assert client.get("/api/v1/admin/users", headers=auth).status_code == 200


def test_staff_can_view_customers(client, staff_token):
    headers = {"Authorization": f"Bearer {staff_token}"}
    assert client.get("/api/v1/customers", headers=headers).status_code == 200
