import pytest

from app import scoring
from tests.conftest import utc

ACTIVITIES = "/api/v1/activities"
DAY = "2026-10-20"


def clear_samples(client):
    for item in client.get(ACTIVITIES).json()["activities"]:
        client.patch(f"{ACTIVITIES}/{item['id']}", json={"archived": True})


def make(client, areas, weight=2, name="Run with friends"):
    created = client.post(ACTIVITIES, json={"areas": areas, "name": name, "weight": weight})
    assert created.status_code == 201
    return created.json()["activity"]


def finish(client, activity_id, done=True):
    client.post("/api/v1/reports", json={"day": DAY})
    client.put(f"/api/v1/reports/{DAY}/completions/{activity_id}", json={"done": done})
    return {s["area"]: s for s in client.post(f"/api/v1/reports/{DAY}/complete").json()["scores"]}


def test_an_activity_keeps_one_area_by_default(client):
    created = client.post(ACTIVITIES, json={"area": "physical", "name": "Walk", "weight": 1}).json()["activity"]
    assert (created["area"], created["areas"]) == ("physical", ["physical"])


def test_an_activity_can_belong_to_several_areas(client):
    activity = make(client, ["social", "physical"])
    assert activity["area"] == "social"
    assert activity["areas"] == ["social", "physical"]
    listed = next(a for a in client.get(ACTIVITIES).json()["activities"] if a["id"] == activity["id"])
    assert listed["areas"] == ["social", "physical"]


def test_areas_can_be_changed_and_cut_back_to_one(client):
    activity = make(client, ["social", "physical"])
    url = f"{ACTIVITIES}/{activity['id']}"
    changed = client.patch(url, json={"areas": ["career", "mindset", "social"]}).json()["activity"]
    assert (changed["area"], changed["areas"]) == ("career", ["career", "social", "mindset"])
    single = client.patch(url, json={"area": "intellect"}).json()["activity"]
    assert single["areas"] == ["intellect"]


@pytest.mark.parametrize(
    "areas", [[], ["social", "social"], ["nowhere"], ["physical", "nowhere"], ["a"] * 7]
)
def test_invalid_areas_are_refused(client, areas):
    response = client.post(ACTIVITIES, json={"areas": areas, "name": "X", "weight": 1})
    assert response.status_code == 422


def test_an_area_is_required(client):
    assert client.post(ACTIVITIES, json={"name": "X", "weight": 1}).status_code == 422


def test_the_points_are_split_equally_between_the_areas(client):
    clear_samples(client)
    activity = make(client, ["social", "physical"], weight=3)
    scores = finish(client, activity["id"])
    assert scores["social"] == {"area": "social", "maximum": 1.5, "obtained": 1.5, "score": 100.0}
    assert scores["physical"]["maximum"] == 1.5 and scores["physical"]["obtained"] == 1.5
    assert scores["career"]["score"] is None


def test_an_undone_activity_costs_every_area(client):
    clear_samples(client)
    activity = make(client, ["social", "physical", "career"], weight=1)
    scores = finish(client, activity["id"], done=False)
    for area in ("social", "physical", "career"):
        assert scores[area]["score"] == 0.0
        assert scores[area]["obtained"] == 0


def test_shares_that_do_not_divide_never_beat_the_maximum(client):
    clear_samples(client)
    activity = make(client, ["social", "physical", "career"], weight=1)
    other = make(client, ["social"], weight=2, name="Call a friend")
    client.post("/api/v1/reports", json={"day": DAY})
    client.put(f"/api/v1/reports/{DAY}/completions/{activity['id']}", json={"done": True})
    client.put(f"/api/v1/reports/{DAY}/completions/{other['id']}", json={"done": True})
    scores = {s["area"]: s for s in client.post(f"/api/v1/reports/{DAY}/complete").json()["scores"]}
    assert scores["social"]["score"] == 100.0
    assert scores["physical"]["score"] == 100.0


def test_a_report_shows_every_area_of_an_activity(client):
    clear_samples(client)
    activity = make(client, ["social", "physical"])
    report = client.post("/api/v1/reports", json={"day": DAY}).json()
    item = next(c for c in report["completions"] if c["activity_id"] == activity["id"])
    assert (item["area"], item["areas"]) == ("social", ["social", "physical"])


def test_a_finished_report_keeps_the_areas_it_had(client):
    clear_samples(client)
    activity = make(client, ["social", "physical"], weight=2)
    finish(client, activity["id"])
    client.patch(f"{ACTIVITIES}/{activity['id']}", json={"areas": ["career"]})
    scores = {s["area"]: s for s in client.get(f"/api/v1/reports/{DAY}").json()["scores"]}
    assert scores["social"]["obtained"] == 1 and scores["physical"]["obtained"] == 1
    assert scores["career"]["maximum"] == 0


def test_syncing_a_draft_picks_up_new_areas(client):
    clear_samples(client)
    activity = make(client, ["social"], weight=2)
    client.post("/api/v1/reports", json={"day": DAY})
    client.patch(f"{ACTIVITIES}/{activity['id']}", json={"areas": ["social", "mindset"]})
    synced = client.post(f"/api/v1/reports/{DAY}/sync").json()
    item = next(c for c in synced["completions"] if c["activity_id"] == activity["id"])
    assert item["areas"] == ["social", "mindset"]
    client.patch(f"{ACTIVITIES}/{activity['id']}", json={"archived": True})
    assert client.post(f"/api/v1/reports/{DAY}/sync").status_code == 200


def test_the_warning_counts_every_area_an_activity_is_in(client):
    clear_samples(client)
    for index in range(6):
        make(client, ["career", "social"], name=f"Item {index}")
    warned = {w["area"]: w["count"] for w in client.get(ACTIVITIES).json()["warnings"]}
    assert warned == {"social": 6, "career": 6}


def test_an_unused_activity_with_extra_areas_can_be_deleted(client):
    activity = make(client, ["social", "physical"])
    url = f"{ACTIVITIES}/{activity['id']}"
    client.patch(url, json={"archived": True})
    assert client.delete(url).json()["kept_in_history"] is False


def test_the_export_lists_the_other_areas(client):
    clear_samples(client)
    make(client, ["social", "physical", "career"])
    data = client.get("/api/v1/export").content
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        rows = archive.read("activities.csv").decode()
    assert "also_areas" in rows.splitlines()[0]
    assert "physical;career" in rows


def test_equal_shares_are_exact():
    assert scoring.share(3, 1) == 3 and isinstance(scoring.share(3, 1), int)
    assert scoring.share(3, 2) == scoring.Fraction(3, 2)
    items = [scoring.Item(scoring.share(1, 3), True)] * 3
    assert scoring.tally(items) == (1, 1)
    assert scoring.tally([scoring.Item(scoring.share(3, 2), True)]) == (1.5, 1.5)
