from app.services.catalog import CATEGORIES, ensure_categories, list_categories


def test_catalog_includes_expanded_local_home_service_categories(conn):
    ensure_categories(conn)
    rows = list_categories(conn)["categories"]
    slugs = {row["slug"] for row in rows}
    expected = {
        "handyman", "appliance-repair", "washing-machine-repair", "refrigerator-repair",
        "water-purifier", "locksmith", "gardening", "movers-packers", "cctv-smart-home", "solar-inverter",
    }
    assert expected <= slugs
    assert len(slugs) == len(rows) == len(CATEGORIES)


def test_category_bootstrap_is_idempotent(conn):
    ensure_categories(conn)
    first_count = len(list_categories(conn)["categories"])
    ensure_categories(conn)
    assert len(list_categories(conn)["categories"]) == first_count
