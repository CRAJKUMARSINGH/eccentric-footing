import pytest
import app_server
from beam_grouping import CONTEXT


@pytest.fixture
def client():
    return app_server.app.test_client()


URL = "/project/beam-groups"


def payload(client):
    direct = client.get(URL).get_json()
    members = {}
    for mid, action in [(1, 100), (13, 104), (31, 108), (55, 100)]:
        record = {k: "same" for k in CONTEXT}
        record.update(regular=True, actions={"ULS": [
            [0, action, 0, 0, 0, -action], [0, 0, 0, 0, 0, action],
            [0, -action, 0, 0, 0, -action]]})
        members[str(mid)] = record
    return dict(model_sha256=direct["model_sha256"], members=members,
                combinations=["ULS"], stations=[0, .5, 1])


def test_rajat_direct_screen_counts_every_member_once(client):
    data = client.get(URL).get_json()
    assert not data["approved"] and data["beam_count"] == 68
    ids = [m["member"] for g in data["groups"] for m in g["members"]]
    assert len(ids) == len(set(ids)) == 68 and len(data["groups"]) == 17
    assert [m["member"] for m in data["groups"][0]["members"]] == [1, 13, 31, 55]


def test_pairwise_screen_keeps_concurrent_actions(client):
    result = client.post(URL, json=payload(client)).get_json()
    group, = result["groups"]
    assert [m["member"] for m in group["members"]] == [1, 13, 55]
    assert len(result["excluded"]) == 65 and not result["approved"]
    control = group["controls"]["Mz"]["minimum"]
    assert control["value"] == -104 and control["member"] == 13
    assert control["concurrent"] == [0, 104, 0, 0, 0, -104]


def test_exclusions_and_revision(client):
    data = payload(client)
    data["members"]["13"]["support"] = "released"
    data["members"]["55"]["actions"]["ULS"][0][1] = -100
    data["members"]["31"]["regular"] = False
    assert not client.post(URL, json=data).get_json()["groups"]
    data["model_sha256"] = "old"
    assert client.post(URL, json=data).status_code == 422
    assert client.post(URL, json=[]).status_code == 422


def test_incomplete_load_case_blocks_member(client):
    data = payload(client)
    data["members"]["13"]["actions"] = {}
    response = client.post(URL, json=data).get_json()
    assert any(x["member"] == 13 and "combination" in x["reason"] for x in response["excluded"])


def test_default_grouping_instruction_is_echoed(client):
    data = client.get(URL).get_json()
    assert data["criteria"] == {"match": ["orientation", "span", "section", "shape", "context"],
                                "storey": "distinct"}


def test_default_groups_parallel_beams_across_storeys(client):
    data = client.get(URL).get_json()
    assert data["criteria"]["match"][:2] == ["orientation", "span"]
    group, = [g for g in data["groups"] if [m["member"] for m in g["members"]] == [1, 13, 31, 55]]
    elevations = [m["elevation_mm"] for m in group["members"]]
    assert elevations == [3300, 6600, 9900, 13200] and len(set(elevations)) == 4


def test_grouping_instruction_is_validated(client):
    data = payload(client)
    for bad in ({"match": []}, {"match": ["plan", "plan"]}, {"match": ["nope"]},
                {"storey": "sometimes"}, {"nope": 1}, []):
        data["criteria"] = bad
        assert client.post(URL, json=data).status_code == 422


def test_parallel_instruction_partitions_every_member(client):
    data = payload(client)
    data["criteria"] = {"match": ["orientation", "span", "section", "shape", "context"],
                        "storey": "distinct"}
    result = client.post(URL, json=data).get_json()
    assert result["criteria"]["match"][0] == "orientation"
    ids = [m["member"] for g in result["groups"] for m in g["members"]]
    ids += [x["member"] for x in result["excluded"]]
    assert len(ids) == len(set(ids)) == 68
    assert [m["member"] for g in result["groups"] for m in g["members"]] == [1, 13, 55]
