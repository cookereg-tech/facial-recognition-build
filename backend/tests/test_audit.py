def test_login_is_audited(client, auth):
    logs = client.get("/api/v1/admin/audit-logs?action=user.login", headers=auth).json()
    assert any(log["action"] == "user.login" for log in logs)


def test_customer_creation_is_audited(client, auth):
    consent = client.post(
        "/api/v1/consent", headers=auth, json={"signature": "data:,sig"}
    ).json()
    cust = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Audited Person", "consent_id": consent["id"]},
    ).json()
    logs = client.get(
        f"/api/v1/admin/audit-logs?target_id={cust['id']}", headers=auth
    ).json()
    actions = {log["action"] for log in logs}
    assert "customer.created" in actions
    assert "consent.collected" in {
        log["action"]
        for log in client.get("/api/v1/admin/audit-logs?action=consent.collected", headers=auth).json()
    }


def test_match_confirmation_is_audited(client, auth):
    import io

    consent = client.post("/api/v1/consent", headers=auth, json={"signature": "x"}).json()
    cust = client.post(
        "/api/v1/customers", headers=auth,
        json={"full_name": "Confirm Me", "consent_id": consent["id"]},
    ).json()
    img = b"\xff\xd8\xff" + b"confirm-face" * 40
    client.post(
        f"/api/v1/customers/{cust['id']}/photos", headers=auth,
        files={"files": ("c.jpg", io.BytesIO(img), "image/jpeg")},
    )
    detection = client.post(
        "/api/v1/recognition/identify", headers=auth,
        files={"file": ("c.jpg", io.BytesIO(img), "image/jpeg")},
    ).json()
    confirm = client.post(
        f"/api/v1/recognition/detections/{detection['detection_id']}/confirm",
        headers=auth, json={"customer_id": cust["id"]},
    )
    assert confirm.status_code == 200
    assert confirm.json()["confirmed"] is True
    logs = client.get("/api/v1/admin/audit-logs?action=detection.confirmed", headers=auth).json()
    assert len(logs) >= 1
