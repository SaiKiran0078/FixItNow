from __future__ import annotations

from ..db import Conn

CATEGORIES = [
    ("plumber", "Plumber", "🔧"), ("electrician", "Electrician", "💡"), ("cleaner", "Home Cleaning", "🧹"),
    ("ac-technician", "AC Repair", "❄️"), ("carpenter", "Carpenter", "🪚"), ("painter", "Painter", "🎨"),
    ("tutor", "Home Tutor", "📚"), ("pest-control", "Pest Control", "🐜"),
    ("handyman", "Handyman & Odd Jobs", "🧰"), ("appliance-repair", "Appliance Repair", "🛠️"),
    ("washing-machine-repair", "Washing Machine Repair", "🧺"), ("refrigerator-repair", "Refrigerator Repair", "🧊"),
    ("water-purifier", "RO & Water Purifier", "💧"), ("locksmith", "Locksmith", "🔐"),
    ("gardening", "Gardening & Landscaping", "🌿"), ("movers-packers", "Movers & Packers", "📦"),
    ("cctv-smart-home", "CCTV & Smart Home", "📹"), ("solar-inverter", "Solar & Inverter", "🔋"),
]


def ensure_categories(conn: Conn) -> None:
    """Inserts the built-in categories that are missing. Safe on every start."""
    have = {r["slug"] for r in conn.query("SELECT slug FROM categories")}
    for slug, name, icon in CATEGORIES:
        if slug not in have:
            conn.execute("INSERT INTO categories (slug, name, icon) VALUES (?, ?, ?)", (slug, name, icon))


def list_categories(conn: Conn) -> dict:
    return {"categories": conn.query("SELECT id, slug, name, icon FROM categories ORDER BY name")}
