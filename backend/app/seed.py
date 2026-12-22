"""Demo data so the app looks alive:   python -m app.seed   (or SEED_DEMO=true to seed on start-up).

 - 21 providers across 7 cities and 8 services, each with working hours
 - 4 demo customers
 - past completed jobs with reviews (so ratings, review counts and "jobs done" are real), a few provider replies,
   upcoming pending / confirmed bookings, favourites, a day off and notifications

Password for every demo account: "password123". Safe to run repeatedly: existing users are skipped and bookings are only created once per provider."""
from __future__ import annotations

from datetime import timedelta

from .config import load_settings
from .db import Conn, Database
from .domain.clock import Now, default_clock
from .domain.pricing import to_minor
from .domain.slots import weekday_of
from .security import hash_password
from .services.catalog import ensure_categories

CITY = {
    "delhi": ("New Delhi", 28.6139, 77.209), "mumbai": ("Mumbai", 19.076, 72.8777), "bengaluru": ("Bengaluru", 12.9716, 77.5946),
    "hyderabad": ("Hyderabad", 17.385, 78.4867), "chennai": ("Chennai", 13.0827, 80.2707), "kolkata": ("Kolkata", 22.5726, 88.3639),
    "pune": ("Pune", 18.5204, 73.8567),
}

# name, email, category, rate (rupees), city, headline, bio, experience years
PROVIDERS = [
    ("Ravi Kumar", "ravi@demo.test", "plumber", 450, "delhi", "Leaks, taps, geysers fixed same day", "Licensed plumber. I bring my own tools and spare fittings, so most repairs finish in one visit.", 9),
    ("Sonia Shah", "sonia@demo.test", "electrician", 550, "delhi", "Certified electrician - wiring and appliances", "Safe, tidy electrical work: wiring, MCB boxes, fans, inverters and appliance installs.", 7),
    ("Meena Devi", "meena@demo.test", "cleaner", 300, "delhi", "Deep home cleaning with eco-friendly products", "Kitchen, bathroom and full-home deep cleans using skin-safe products.", 5),
    ("Imran Ali", "imran@demo.test", "ac-technician", 700, "mumbai", "AC service, gas refill and repair", "All brands. Jet-wash servicing, gas top-up and compressor repair with a service warranty.", 11),
    ("Kavita Joshi", "kavita@demo.test", "cleaner", 350, "mumbai", "Spotless flats, on time", "Move-in / move-out cleaning and weekly home care.", 6),
    ("Dinesh Patil", "dinesh@demo.test", "plumber", 500, "mumbai", "Bathroom fittings and leak detection", "Concealed leak detection, bathroom refits and water-tank cleaning.", 12),
    ("Suresh Gowda", "suresh@demo.test", "carpenter", 600, "bengaluru", "Modular furniture and quick repairs", "Wardrobes, shelves, door repairs and custom furniture made to measure.", 14),
    ("Anita Rao", "anita@demo.test", "painter", 400, "bengaluru", "Neat walls, clean edges", "Interior painting, waterproofing and texture finishes with careful masking.", 8),
    ("Faisal Khan", "faisal@demo.test", "electrician", 520, "bengaluru", "Fast fault finding, no mess", "Short-circuit and fault diagnosis, lighting design and smart-switch installs.", 6),
    ("Venkat Reddy", "venkat@demo.test", "plumber", 420, "hyderabad", "Pipes, taps and motor pumps", "Water pump repair, pipe fitting and drain unblocking across the city.", 10),
    ("Lakshmi Narayan", "lakshmi@demo.test", "tutor", 500, "hyderabad", "Maths and science for classes 6-10", "Patient tutor focused on concepts, with weekly progress notes for parents.", 8),
    ("Rahul Verma", "rahul@demo.test", "pest-control", 650, "hyderabad", "Termite, cockroach and bed-bug treatment", "Odourless gel and spray treatments with a 3-month service guarantee.", 7),
    ("Karthik Subramanian", "karthik@demo.test", "ac-technician", 650, "chennai", "Split and window AC specialist", "Installation, servicing and gas filling for split and window ACs.", 9),
    ("Revathi Iyer", "revathi@demo.test", "tutor", 450, "chennai", "English and Tamil home tutor", "Spoken English, grammar and board exam preparation.", 10),
    ("Murugan S", "murugan@demo.test", "electrician", 480, "chennai", "Home wiring and appliance repair", "Fans, geysers, washing machines and complete rewiring.", 13),
    ("Sourav Ghosh", "sourav@demo.test", "plumber", 380, "kolkata", "Reliable plumbing, fair prices", "Bathroom, kitchen and rooftop tank plumbing with upfront quotes.", 8),
    ("Mitali Das", "mitali@demo.test", "cleaner", 280, "kolkata", "Daily and deep home cleaning", "Trusted by families in the neighbourhood for over six years.", 6),
    ("Tapan Roy", "tapan@demo.test", "carpenter", 520, "kolkata", "Doors, windows and furniture repair", "Termite-proof woodwork, polishing and furniture assembly.", 15),
    ("Pooja Kulkarni", "pooja@demo.test", "painter", 420, "pune", "Colour consultation and clean finish", "Apartment painting with colour advice and dust-free sanding.", 7),
    ("Amit Deshmukh", "amit@demo.test", "pest-control", 600, "pune", "Safe pest control for homes and offices", "Child- and pet-safe treatments with free follow-up visit.", 9),
    ("Nisha Pawar", "nisha@demo.test", "electrician", 500, "pune", "Lighting, wiring and inverter fitting", "Certified, insured and punctual. Free safety check with every job.", 8),
]
CUSTOMERS = [("Demo Customer", "customer@demo.test", "9000000000"), ("Asha Menon", "asha@demo.test", "9000000001"),
             ("Rohan Gupta", "rohan@demo.test", "9000000002"), ("Priya Nair", "priya@demo.test", "9000000003")]
COMMENTS = {
    5: ["Arrived on time and fixed it in under an hour. Highly recommended!", "Very professional and tidy. Explained the problem clearly.", "Excellent work, fair price. Will book again.", "Fast, polite and the work looks great."],
    4: ["Good work overall, slightly late but called ahead.", "Solved the issue well. Would use again.", "Knows the job. Clean finish."],
    3: ["Job done, though it took longer than expected."],
}
REPLIES = ["Thank you! Happy to help anytime.", "Thanks for the kind words, see you next time.", "Appreciate the feedback, glad it worked out."]


def _lcg(seed: int):
    """Tiny deterministic generator so re-seeding gives the same demo reviews."""
    state = [seed]

    def rand() -> float:
        state[0] = (state[0] * 1664525 + 1013904223) % 4294967296
        return state[0] / 4294967296
    return rand


def _user(conn: Conn, pw_hash: str, name: str, email: str, role: str, phone: str) -> int:
    row = conn.one("SELECT id FROM users WHERE email = ?", (email,))
    return row["id"] if row else conn.insert("INSERT INTO users (name, email, password_hash, role, phone) VALUES (?, ?, ?, ?, ?) RETURNING id", (name, email, pw_hash, role, phone))


def _booking(conn: Conn, customer: int, provider: int, day, hour: int, duration: int, rate: int, status: str, address: str, notes: str | None, hours_worked=None) -> int:
    bid = conn.insert(
        "INSERT INTO bookings (customer_id, provider_id, date, start_hour, duration_hours, address, notes, rate_minor, status, hours_worked, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
        (customer, provider, day, hour, duration, address, notes, rate, status, hours_worked, day.isoformat() + " 12:00:00" if status == "completed" else None))
    for h in range(hour, hour + duration):
        conn.execute("INSERT INTO booking_slots (provider_id, date, hour, booking_id) VALUES (?, ?, ?, ?)", (provider, day, h, bid))
    return bid


def seed_demo(conn: Conn, now: Now, log=print) -> int:
    """Seed demo-only content without clearing or overwriting customer records.

    Demo-owned bookings make a provider seeded; real bookings do not. Missing
    default availability is repaired, and occupied slots are never reused.
    """
    ensure_categories(conn)
    pw = hash_password("password123")
    today = now.date
    customers = [_user(conn, pw, n, e, "customer", p) for n, e, p in CUSTOMERS]
    customer_slots = ",".join("?" for _ in customers)
    created = 0
    demo_provider_ids: list[int] = []

    for i, (name, email, cat, rate, city_key, headline, bio, years) in enumerate(PROVIDERS):
        city, lat, lng = CITY[city_key]
        user_id = _user(conn, pw, name, email, "provider", f"98765{10000 + i * 137}"[-10:])
        profile = conn.one("SELECT id FROM provider_profiles WHERE user_id = ?", (user_id,))
        if not profile:
            category = conn.one("SELECT id FROM categories WHERE slug = ?", (cat,))["id"]
            nth = sum(1 for p in PROVIDERS[:i] if p[4] == city_key)
            pid = conn.insert(
                "INSERT INTO provider_profiles (user_id, category_id, headline, bio, hourly_rate_minor, city, lat, lng, service_radius_km, experience_years) VALUES (?,?,?,?,?,?,?,?,?,?) RETURNING id",
                (user_id, category, headline, bio, to_minor(rate), city, lat + (nth - 1) * 0.021 + 0.004, lng + (0.026 if nth % 2 else -0.019), 25, years))
            created += 1
        else:
            pid = profile["id"]
        demo_provider_ids.append(pid)

        days = [1, 2, 3, 4, 5, 6] if cat == "tutor" else [1, 2, 3, 4, 5, 6, 0][: 6 + (i % 2)]
        existing_days = {row["weekday"] for row in conn.query(
            "SELECT weekday FROM availability WHERE provider_id = ?", (pid,))}
        for wd in days:
            if wd not in existing_days:
                conn.execute(
                    "INSERT INTO availability (provider_id, weekday, start_hour, end_hour) VALUES (?,?,?,?)",
                    (pid, wd, 15 if cat == "tutor" else 9, 20 if cat == "tutor" else (14 if wd == 0 else 18)))

        already_seeded = conn.one(
            f"SELECT 1 AS x FROM bookings WHERE provider_id = ? AND customer_id IN ({customer_slots}) LIMIT 1",
            (pid, *customers))
        if already_seeded:
            continue

        rand = _lcg(1000 + i * 7919)
        windows = {w["weekday"]: w for w in conn.query(
            "SELECT weekday, start_hour, end_hour FROM availability WHERE provider_id = ?", (pid,))}
        for j in range(3 + int(rand() * 4)):
            day = today - timedelta(days=4 + j * 5 + int(rand() * 3))
            w = windows.get(weekday_of(day)) or next(iter(windows.values()))
            candidates = list(range(w["start_hour"], w["end_hour"]))
            if not candidates:
                continue
            offset = int(rand() * len(candidates))
            candidates = candidates[offset:] + candidates[:offset]
            hour = next((candidate for candidate in candidates if not conn.one(
                "SELECT 1 AS x FROM booking_slots WHERE provider_id = ? AND date = ? AND hour = ?",
                (pid, day, candidate))), None)
            if hour is None:
                continue
            customer = customers[(i + j) % len(customers)]
            worked = 1 + int(rand() * 3)
            bid = _booking(conn, customer, pid, day, hour, 1, to_minor(rate), "completed",
                           f"{12 + j}, Residency Road, {city}",
                           "Please call before arriving" if j % 2 else None, worked)
            roll = rand()
            rating = 5 if roll < 0.65 else 4 if roll < 0.92 else 3
            pool = COMMENTS[rating]
            comment = pool[int(rand() * len(pool))]
            reply = REPLIES[(i + j) % len(REPLIES)] if j % 3 == 0 else None
            conn.execute(
                "INSERT INTO reviews (booking_id, customer_id, provider_id, rating, comment, reply, replied_at) VALUES (?,?,?,?,?,?,?)",
                (bid, customer, pid, rating, comment, reply, (day.isoformat() + " 18:00:00") if reply else None))

        if i % 4 == 0:
            day = today + timedelta(days=2 + (i % 3))
            while weekday_of(day) not in windows:
                day += timedelta(days=1)
            w = windows[weekday_of(day)]
            duration = 2 if i % 8 == 0 else 1
            hour = next((candidate for candidate in range(w["start_hour"], w["end_hour"] - duration + 1)
                         if all(not conn.one(
                             "SELECT 1 AS x FROM booking_slots WHERE provider_id = ? AND date = ? AND hour = ?",
                             (pid, day, slot))
                                for slot in range(candidate, candidate + duration))), None)
            if hour is not None:
                status = "confirmed" if i % 8 == 0 else "pending"
                bid = _booking(conn, customers[0], pid, day, hour, duration, to_minor(rate), status,
                               "Flat 4B, MG Road", "Demo booking")
                conn.execute(
                    "INSERT INTO notifications (user_id, kind, title, body, booking_id) VALUES (?, 'booking_requested', 'New booking request', ?, ?)",
                    (user_id, f"Demo Customer requested {day.isoformat()}.", bid))

    for pid in demo_provider_ids[:3]:
        if not conn.one("SELECT 1 AS x FROM favourites WHERE user_id = ? AND provider_id = ?", (customers[0], pid)):
            conn.execute("INSERT INTO favourites (user_id, provider_id) VALUES (?, ?)", (customers[0], pid))

    first_id = demo_provider_ids[0] if demo_provider_ids else None
    off_day = today + timedelta(days=9)
    if first_id and not conn.one("SELECT 1 AS x FROM time_off WHERE provider_id = ? AND date = ?", (first_id, off_day)) \
            and not conn.one("SELECT 1 AS x FROM booking_slots WHERE provider_id = ? AND date = ?", (first_id, off_day)):
        conn.execute("INSERT INTO time_off (provider_id, date, reason) VALUES (?, ?, ?)", (first_id, off_day, "Family function"))

    log(f"Demo data ready ({created} new providers). Log in with customer@demo.test, ravi@demo.test (plumber) or sonia@demo.test (electrician), password: password123")
    return created


if __name__ == "__main__":
    settings = load_settings()
    database = Database(settings.database_url)
    database.create_schema()
    with database.session() as connection:
        seed_demo(connection, default_clock(settings.timezone)())
