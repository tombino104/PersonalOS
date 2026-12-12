import sqlite3
from datetime import datetime, timezone

SOFT_LIMIT_PER_AREA = 5

_SELECT = (
    "SELECT act.id, act.name, act.description, act.weight, act.cadence, act.days, act.times_per_week, "
    "act.created_at, act.archived_at, "
    "a.slug AS area FROM activities act JOIN areas a ON a.id = act.area_id"
)


class ActivityNotFound(KeyError):
    pass


class UnknownArea(ValueError):
    pass


class InvalidAreas(ValueError):
    pass


class InvalidDays(ValueError):
    pass


class NotArchived(ValueError):
    pass


ALL_DAYS = 127


def days_to_mask(days: list[int]) -> int:
    if not days or len(set(days)) != len(days) or any(day not in range(7) for day in days):
        raise InvalidDays("days must be a non-empty list of different weekdays, 0 (Monday) to 6 (Sunday)")
    return sum(1 << day for day in days)


def mask_to_days(mask: int) -> list[int]:
    return [day for day in range(7) if mask & (1 << day)]


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _area_id(conn: sqlite3.Connection, slug: str) -> int:
    row = conn.execute("SELECT id FROM areas WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise UnknownArea(f"unknown area: {slug}")
    return row["id"]


def _area_ids(conn: sqlite3.Connection, slugs: list[str]) -> list[int]:
    if not slugs or len(set(slugs)) != len(slugs) or len(slugs) > 6:
        raise InvalidAreas("areas must be a non-empty list of different areas")
    return [_area_id(conn, slug) for slug in slugs]


def _extras(conn: sqlite3.Connection) -> dict[int, list[str]]:
    result: dict[int, list[str]] = {}
    for row in conn.execute(
        "SELECT aa.activity_id, a.slug FROM activity_areas aa "
        "JOIN areas a ON a.id = aa.area_id ORDER BY a.position"
    ):
        result.setdefault(row["activity_id"], []).append(row["slug"])
    return result


def _store_areas(conn: sqlite3.Connection, activity_id: int, slugs: list[str]) -> int:
    ids = _area_ids(conn, slugs)
    conn.execute("DELETE FROM activity_areas WHERE activity_id = ?", (activity_id,))
    conn.executemany(
        "INSERT INTO activity_areas (activity_id, area_id) VALUES (?, ?)",
        [(activity_id, area_id) for area_id in ids[1:]],
    )
    return ids[0]


def _as_dict(row, extras: dict[int, list[str]]) -> dict:
    return {
        "id": row["id"],
        "area": row["area"],
        "areas": [row["area"], *extras.get(row["id"], [])],
        "name": row["name"],
        "description": row["description"],
        "weight": row["weight"],
        "cadence": row["cadence"],
        "days": mask_to_days(row["days"]),
        "times_per_week": row["times_per_week"],
        "created_at": row["created_at"],
        "archived_at": row["archived_at"],
    }


def get(conn: sqlite3.Connection, activity_id: int) -> dict:
    row = conn.execute(
        f"{_SELECT} WHERE act.id = ? AND act.deleted_at IS NULL", (activity_id,)
    ).fetchone()
    if row is None:
        raise ActivityNotFound(f"activity {activity_id} not found")
    return _as_dict(row, _extras(conn))


def list_activities(conn: sqlite3.Connection, include_archived: bool = False) -> list[dict]:
    where = " WHERE act.deleted_at IS NULL"
    if not include_archived:
        where += " AND act.archived_at IS NULL"
    rows = conn.execute(f"{_SELECT}{where} ORDER BY a.position, act.id").fetchall()
    extras = _extras(conn)
    return [_as_dict(r, extras) for r in rows]


def create(
    conn: sqlite3.Connection,
    area_slugs: str | list[str],
    name: str,
    weight: int,
    now: datetime,
    days: list[int] | None = None,
    description: str | None = None,
    times_per_week: int | None = None,
) -> dict:
    if isinstance(area_slugs, str):
        area_slugs = [area_slugs]
    area_ids = _area_ids(conn, area_slugs)
    mask = ALL_DAYS if days is None else days_to_mask(days)
    with conn:
        cursor = conn.execute(
            "INSERT INTO activities (area_id, name, description, weight, days, times_per_week, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (area_ids[0], name, description or None, weight, mask, times_per_week or None, _iso(now)),
        )
        _store_areas(conn, cursor.lastrowid, area_slugs)
    return get(conn, cursor.lastrowid)


def update(conn: sqlite3.Connection, activity_id: int, changes: dict, now: datetime) -> dict:
    current = get(conn, activity_id)
    assignments: list[str] = []
    params: list = []
    if "name" in changes:
        assignments.append("name = ?")
        params.append(changes["name"])
    new_areas = changes.get("areas") or ([changes["area"]] if "area" in changes else None)
    if new_areas is not None:
        _area_ids(conn, new_areas)
    if "weight" in changes:
        assignments.append("weight = ?")
        params.append(changes["weight"])
    if "description" in changes:
        assignments.append("description = ?")
        params.append(changes["description"] or None)
    if "times_per_week" in changes:
        assignments.append("times_per_week = ?")
        params.append(changes["times_per_week"] or None)
    if "days" in changes:
        assignments.append("days = ?")
        params.append(days_to_mask(changes["days"]))
    if "archived" in changes:
        assignments.append("archived_at = ?")
        if changes["archived"]:
            params.append(current["archived_at"] or _iso(now))
        else:
            params.append(None)
    if assignments or new_areas is not None:
        with conn:
            if new_areas is not None:
                assignments.append("area_id = ?")
                params.append(_store_areas(conn, activity_id, new_areas))
            conn.execute(
                f"UPDATE activities SET {', '.join(assignments)} WHERE id = ?",
                (*params, activity_id),
            )
    return get(conn, activity_id)


def delete(conn: sqlite3.Connection, activity_id: int, now: datetime) -> dict:
    current = get(conn, activity_id)
    if current["archived_at"] is None:
        raise NotArchived("archive the activity before deleting it")
    used = conn.execute(
        "SELECT 1 FROM completions WHERE activity_id = ? LIMIT 1", (activity_id,)
    ).fetchone()
    with conn:
        if used is None:
            conn.execute("DELETE FROM activity_areas WHERE activity_id = ?", (activity_id,))
            conn.execute("DELETE FROM activities WHERE id = ?", (activity_id,))
        else:
            conn.execute("UPDATE activities SET deleted_at = ? WHERE id = ?", (_iso(now), activity_id))
    return {"id": activity_id, "kept_in_history": used is not None}


def warnings(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT a.slug, COUNT(*) AS n FROM ("
        "SELECT id AS activity_id, area_id FROM activities WHERE archived_at IS NULL AND deleted_at IS NULL "
        "UNION ALL SELECT aa.activity_id, aa.area_id FROM activity_areas aa "
        "JOIN activities act ON act.id = aa.activity_id WHERE act.archived_at IS NULL AND act.deleted_at IS NULL"
        ") items JOIN areas a ON a.id = items.area_id "
        "GROUP BY a.id HAVING n > ? ORDER BY a.position",
        (SOFT_LIMIT_PER_AREA,),
    ).fetchall()
    return [
        {
            "code": "too_many_activities",
            "area": r["slug"],
            "count": r["n"],
            "suggested_max": SOFT_LIMIT_PER_AREA,
        }
        for r in rows
    ]
