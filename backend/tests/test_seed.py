from datetime import timedelta

from app.seed import CUSTOMERS, PROVIDERS, seed_demo
from .conftest import NOW


def _demo_ids(conn):
    return [row["id"] for row in conn.query(
        "SELECT id FROM users WHERE email IN (?, ?, ?, ?)",
        tuple(item[1] for item in CUSTOMERS))]


def test_demo_seed_is_idempotent(db):
    with db.session() as conn:
        seed_demo(conn, NOW, log=lambda _message: None)
        demo_ids = _demo_ids(conn)
        slots = ",".join("?" for _ in demo_ids)
        first = (
            conn.scalar("SELECT COUNT(*) FROM provider_profiles"),
            conn.scalar(f"SELECT COUNT(*) FROM bookings WHERE customer_id IN ({slots})", tuple(demo_ids)),
            conn.scalar("SELECT COUNT(*) FROM reviews"),
            conn.scalar("SELECT COUNT(*) FROM favourites"),
        )
    with db.session() as conn:
        seed_demo(conn, NOW, log=lambda _message: None)
        demo_ids = _demo_ids(conn)
        slots = ",".join("?" for _ in demo_ids)
        second = (
            conn.scalar("SELECT COUNT(*) FROM provider_profiles"),
            conn.scalar(f"SELECT COUNT(*) FROM bookings WHERE customer_id IN ({slots})", tuple(demo_ids)),
            conn.scalar("SELECT COUNT(*) FROM reviews"),
            conn.scalar("SELECT COUNT(*) FROM favourites"),
        )
    assert first == second
    assert first[0] == len(PROVIDERS)
    assert first[1] > 0 and first[2] > 0 and first[3] == 3


def test_real_booking_does_not_suppress_demo_seed_or_get_deleted(db):
    provider_email = PROVIDERS[0][1]
    with db.session() as conn:
        seed_demo(conn, NOW, log=lambda _message: None)
        provider_id = conn.scalar(
            "SELECT p.id FROM provider_profiles p JOIN users u ON u.id=p.user_id WHERE u.email=?",
            (provider_email,))
        demo_ids = _demo_ids(conn)
        slots = ",".join("?" for _ in demo_ids)
        conn.execute(
            f"DELETE FROM bookings WHERE provider_id=? AND customer_id IN ({slots})",
            (provider_id, *demo_ids))
        real_customer = conn.insert(
            "INSERT INTO users (name,email,password_hash,role,phone) VALUES (?,?,?,?,?) RETURNING id",
            ("Real Customer", "real-customer@example.com", "test-hash", "customer", "9000000099"))
        real_day = NOW.date + timedelta(days=2)
        real_booking = conn.insert(
            "INSERT INTO bookings (customer_id,provider_id,date,start_hour,duration_hours,address,rate_minor,status) VALUES (?,?,?,?,?,?,?,?) RETURNING id",
            (real_customer, provider_id, real_day, 11, 2, "Customer address", 45000, "confirmed"))
        for hour in (11, 12):
            conn.execute(
                "INSERT INTO booking_slots (provider_id,date,hour,booking_id) VALUES (?,?,?,?)",
                (provider_id, real_day, hour, real_booking))

    with db.session() as conn:
        seed_demo(conn, NOW, log=lambda _message: None)
        demo_ids = _demo_ids(conn)
        slots = ",".join("?" for _ in demo_ids)
        demo_count = conn.scalar(
            f"SELECT COUNT(*) FROM bookings WHERE provider_id=? AND customer_id IN ({slots})",
            (provider_id, *demo_ids))
        assert demo_count > 0
        assert conn.scalar("SELECT COUNT(*) FROM bookings WHERE id=?", (real_booking,)) == 1
        before = conn.scalar("SELECT COUNT(*) FROM bookings")
        seed_demo(conn, NOW, log=lambda _message: None)
        assert conn.scalar("SELECT COUNT(*) FROM bookings") == before
