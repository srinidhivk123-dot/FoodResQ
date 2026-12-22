from datetime import UTC, datetime, timedelta

from app.models import Donation
from tests.test_donations import donation_payload
from tests.test_match_confirmation import case
from tests.test_volunteers import accept


def test_dashboard_access(client, user_headers):
    page = client.get("/admin/dashboard")
    assert page.status_code == 200
    assert "/admin/analytics" in page.text
    assert client.get("/admin/analytics").status_code == 401
    for role in ("donor", "ngo", "volunteer"):
        assert client.get("/admin/analytics", headers=user_headers(role)).status_code == 403
    admin = user_headers("admin")
    assert client.get("/admin/analytics?period=bad", headers=admin).status_code == 422
    response = client.get("/admin/analytics", headers=admin)
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["total"] == data["statuses"]["delivered"] == 0
    assert data["ngos"] == data["volunteers"] == []
    assert data["rescued"] == {}


def test_report_counts_deliveries_once(client, case, volunteer_profile, db_session):
    admin, _, donor, rid, did = case
    volunteer, payload = volunteer_profile
    match = client.post(f"/admin/donations/{did}/matches", headers=admin,
                        json={"requirement_id": rid}).json()
    assert client.post(f"/admin/matches/{match['id']}/release", headers=admin).status_code == 200
    accept(client, case, did)
    assert client.post(f"/admin/donations/{did}/assign", headers=admin, json=payload).status_code == 201
    assert client.get("/admin/analytics", headers=admin).json()["rescued"] == {}
    for step in ("pickup", "deliver"):
        assert client.post(f"/volunteer/assignments/{did}/{step}", headers=volunteer).status_code == 200
    db_session.get(Donation, did).created_at = datetime.now(UTC) - timedelta(days=12)
    db_session.commit()
    for status, qty in [("delivered", 2.5), ("expired", 10), ("delivered", 1.5)]:
        other = client.post("/donations/", headers=donor,
                            json=dict(donation_payload(), quantity=qty, unit="kg")).json()
        db_session.get(Donation, other["id"]).status = status
        db_session.commit()

    recent = client.get("/admin/analytics?period=7d", headers=admin).json()
    assert recent["total"] == 3
    assert recent["statuses"]["expired"] == 1
    assert recent["rescued"] == {"kg": 4}
    assert recent["ngos"] == recent["volunteers"] == []
    for period in ("30d", "90d", "all"):
        data = client.get("/admin/analytics?period=" + period, headers=admin).json()
        assert data["total"] == 4
        assert data["statuses"]["delivered"] == 3
        assert data["rescued"] == {"meals": 20, "kg": 4}
        assert data["ngos"] == [dict(id=match["ngo_id"], name="Test", total=2, completed=1)]
        assert data["volunteers"] == [
            dict(id=payload["volunteer_id"], name="Test", total=1, completed=1)
        ]
