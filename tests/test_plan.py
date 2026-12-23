from app.main import est_chunks, plan


def ex(fid, aid, h, ok=True):
    return {"file_id": fid, "article_id": aid, "hash": h, "ok": ok}


def test_plan_classifies_added_updated_skipped_removed():
    docs = {"1": "a", "2": "b2", "3": "c"}
    existing = [ex("f1", "1", "a"), ex("f2", "2", "b1"), ex("f9", "9", "z")]
    p = plan(docs, existing)
    assert p["added"] == ["3"]
    assert p["updated"] == ["2"]
    assert p["skipped"] == ["1"]
    assert p["removed"] == ["f9"]
    assert p["replaced"] == ["f2"]


def test_plan_second_run_is_all_skipped():
    docs = {"1": "a", "2": "b"}
    p = plan(docs, [ex("f1", "1", "a"), ex("f2", "2", "b")])
    assert p["skipped"] == ["1", "2"] and not (p["added"] or p["updated"] or p["removed"] or p["replaced"])


def test_failed_file_is_reuploaded_and_deleted():
    p = plan({"1": "a"}, [ex("f1", "1", "a", ok=False)])
    assert p["added"] == ["1"] and p["replaced"] == ["f1"]


def test_est_chunks_minimum_one():
    assert est_chunks("hi") == 1 and est_chunks("x" * 40000) > 10
