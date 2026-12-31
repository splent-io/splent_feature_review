"""Who reviews what, and that every answer is kept."""

import threading
from datetime import timedelta
from types import SimpleNamespace

import pytest
from splent_framework.notices import get_notice
from splent_framework.dates import utcnow
from splent_framework.db import db
from splent_framework.decisions import hand_in, may_review
from splent_framework.helpers.test_helpers_auth import login
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_review import kept
from splent_io.splent_feature_review.models import Review
from splent_io.splent_feature_review.services import ReviewRefused, ReviewService
from splent_io.splent_feature_review.told import remind
from splent_io.splent_feature_review.tests.things import RevTask


@pytest.fixture
def app(test_client, people):
    with test_client.application.app_context():
        yield test_client.application


def _user(ids, name):
    return db.session.get(User, ids[name])


def _hand_in(ids, by="ana", **more):
    task = RevTask(title=f"Of {by}", owner_id=ids[by], **more)
    db.session.add(task)
    db.session.flush()
    hand_in(task, _user(ids, by))
    db.session.commit()
    return task


def _may(ids, task):
    return [name for name in ids if may_review(task, _user(ids, name))]


def _turn(task):
    return ReviewService.turn_of(ReviewService.last_of(task), task)


def _decide(ids, task, by, approved=True, note="because"):
    service = ReviewService()
    service.decide(service.last_of(task), _user(ids, by), approved, note)


def test_the_next_level_reviews_and_those_above_may(app, ids):
    task = _hand_in(ids)
    assert _turn(task) == "coordinator"
    assert _may(ids, task) == ["carl", "cleo", "pia"]
    task = _hand_in(ids, by="carl")
    assert _turn(task) == "president" and _may(ids, task) == ["pia"]


def test_somebody_from_outside_is_at_the_bottom(app, ids):
    task = _hand_in(ids, by="eve")
    assert _turn(task) == "coordinator" and "ana" not in _may(ids, task)


def test_a_level_with_nobody_is_passed_over(app, ids, people):
    del people["carl"], people["cleo"]
    task = _hand_in(ids)
    assert _turn(task) == "president" and task.answer is None


def test_with_nobody_above_it_is_accepted_and_noted(app, ids, people):
    task = _hand_in(ids, by="pia")
    assert task.answer == "True None None"
    review = ReviewService.last_of(task)
    assert review.unattended and review.level == "president"
    task = _hand_in(ids, group=2)
    assert ReviewService.last_of(task).unattended


def test_a_coauthor_does_not_review_it(app, ids, people):
    task = _hand_in(ids, with_id=ids["carl"])
    assert _may(ids, task) == ["cleo", "pia"]
    with pytest.raises(ReviewRefused, match="do not review"):
        _decide(ids, task, "carl")
    del people["cleo"]
    assert _turn(task) == "president"


@pytest.mark.parametrize("name", ["ana", "bea", "eve", "root"])
def test_the_rest_do_not_answer(app, ids, name):
    task = _hand_in(ids)
    with pytest.raises(ReviewRefused, match="do not review"):
        _decide(ids, task, name)
    assert task.answer is None


def test_an_answer_and_who_gave_it(app, ids):
    task = _hand_in(ids)
    with pytest.raises(ReviewRefused, match="Say what"):
        _decide(ids, task, "carl", False, " ")
    _decide(ids, task, "carl", False, "More")
    assert task.answer == f"False {ids['carl']} More"
    review = ReviewService.last_of(task)
    assert (review.decided_as, review.decision_note) == ("coordinator", "More")


def test_an_answer_is_changed_by_an_equal_or_somebody_above(app, ids):
    task = _hand_in(ids)
    _decide(ids, task, "carl", True)
    with pytest.raises(ReviewRefused, match="the answer it has"):
        _decide(ids, task, "cleo", True)
    _decide(ids, task, "cleo", False)
    _decide(ids, task, "pia", True)
    with pytest.raises(ReviewRefused, match="do not review"):
        _decide(ids, task, "carl", False)
    assert [(r.status, r.decided_as) for r in ReviewService.of(task)] == [
        ("approved", "coordinator"),
        ("rejected", "coordinator"),
        ("approved", "president"),
    ]
    assert task.answer.startswith(f"True {ids['pia']}")


def test_an_answer_its_owner_no_longer_takes(app, ids):
    task = _hand_in(ids)
    _decide(ids, task, "carl", False)
    task.closed = True
    db.session.commit()
    with pytest.raises(ReviewRefused, match="no longer be answered"):
        _decide(ids, task, "carl", True)
    assert len(ReviewService.of(task)) == 1


def test_when_those_above_leave_the_administration_answers(app, ids, people):
    task = _hand_in(ids)
    for name in ("carl", "cleo", "pia"):
        del people[name]
    assert _turn(task) is None and _may(ids, task) == ["root"]
    theirs, _ = ReviewService().waiting_for(_user(ids, "root"))
    assert [target.id for _, target in theirs] == [task.id]
    _decide(ids, task, "root")
    assert ReviewService.last_of(task).decided_as == "admin"


def test_the_accounts_of_the_site_may_be_a_level(app, ids, people, product):
    product.setitem(app.config, "REVIEW_LEVELS", ["member", "admin"])
    task = _hand_in(ids, group=2)
    assert _turn(task) == "admin" and _may(ids, task) == ["root"]


def test_handed_in_again_after_being_returned(app, ids):
    task = _hand_in(ids)
    _decide(ids, task, "carl", False)
    hand_in(task, _user(ids, "ana"))
    db.session.commit()
    assert [r.status for r in ReviewService.of(task)] == ["rejected", "pending"]


def test_it_goes_with_what_it_reviews(app, ids):
    task = _hand_in(ids)
    db.session.delete(task)
    db.session.commit()
    assert Review.query.count() == 0


def test_answered_once_whoever_answers_at_once(app, ids):
    task_id, refused = _hand_in(ids).id, []
    db.session.remove()

    def answer(name):
        with app.app_context():
            try:
                _decide(ids, db.session.get(RevTask, task_id), name)
            except ReviewRefused as why:
                refused.append(str(why))

    names = ["carl", "cleo", "pia", "carl", "cleo"]
    threads = [threading.Thread(target=answer, args=(n,)) for n in names]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(refused) == 4
    assert Review.query.count() == 1


def test_many_waiting_do_not_ask_for_each(app, ids):
    from sqlalchemy import event

    for _ in range(12):
        _hand_in(ids)
    user, seen = _user(ids, "pia"), []

    def count(*args):
        seen.append(args[2])

    event.listen(db.engine, "before_cursor_execute", count)
    theirs, others = ReviewService().waiting_for(user)
    event.remove(db.engine, "before_cursor_execute", count)
    assert theirs == [] and len(others) == 12 and len(seen) < 8


# -- the pages ----------------------------------------------------------------


def _as(client, name):
    client.get("/logout")
    login(client, f"{name}@us.es", "test1234")


def test_the_page_of_each_one(test_client, ids, people):
    with test_client.application.app_context():
        _hand_in(ids)
        _hand_in(ids, by="carl")
    seen = {}
    for name in ids:
        _as(test_client, name)
        answer = test_client.get("/review")
        page = answer.get_data(as_text=True)
        seen[name] = [t for t in ("Of ana", "Of carl") if t in page]
        assert answer.status_code == (403 if name in ("ana", "bea", "eve") else 200)
    assert seen["carl"] == seen["cleo"] == ["Of ana"]
    assert seen["pia"] == ["Of ana", "Of carl"] and seen["root"] == []


def test_answering_from_the_page(test_client, ids, people):
    with test_client.application.app_context():
        _hand_in(ids)

    def post(**data):
        return test_client.post("/review/1", data=data, follow_redirects=True)

    _as(test_client, "eve")
    assert post(answer="accept").status_code == 404
    _as(test_client, "carl")
    assert post(answer="maybe").status_code == 400
    assert "Say what has to change" in post(answer="return").get_data(as_text=True)
    page = post(answer="return", note="More").get_data(as_text=True)
    assert "Returned." in page and "Answered by you" in page
    assert test_client.post("/review/99", data={"answer": "accept"}).status_code == 404


def test_after_its_deadline_nobody_answers(app, ids, monkeypatch):
    task = _hand_in(ids)
    over = SimpleNamespace(
        current_id=lambda: 1, closes_at=lambda key: utcnow() - timedelta(hours=1)
    )
    monkeypatch.setitem(app.extensions, "splent_periods", over)
    with pytest.raises(ReviewRefused, match="is over"):
        _decide(ids, task, "carl")
    # They still see it.
    assert "carl" in _may(ids, task)


def test_its_reviewers_are_told_and_reminded(app, ids, monkeypatch):
    told = []
    monkeypatch.setitem(
        app.extensions, "splent_notices", lambda *said: told.append(said)
    )
    monkeypatch.setitem(app.config, "REVIEW_REMIND_DAYS", 3)
    _hand_in(ids)
    turn = {ids["carl"], ids["cleo"]}
    assert told.pop() == ("review.waiting", turn, {"title": "Of ana"}, None)
    remind()
    assert told == []
    Review.query.one().requested_at = utcnow() - timedelta(days=4)
    db.session.commit()
    remind()
    assert {tuple(said[1])[0] for said in told} == turn
    key, _ids, data, once = told[0]
    assert once and get_notice(key).text(data) == "1 thing still waits for your review"
    monkeypatch.setitem(app.config, "REVIEW_REMIND_DAYS", 0)
    remind()
    assert len(told) == 2


def test_what_a_period_keeps(app, ids):
    task = _hand_in(ids)
    _decide(ids, task, "carl", False, "Say more")
    _decide(ids, task, "carl", True, "Fine now")
    with app.test_request_context():
        ((_name, sheet),) = kept.entries(None)
        assert list(kept.entries(3)) == []
    rows = sheet.splitlines()
    assert len(rows) == 3
    assert "Of ana;ana@us.es" in rows[1] and "Returned;carl@us.es" in rows[1]
    assert "Accepted" in rows[2] and rows[2].endswith("Fine now")


def test_an_answer_that_another_application_brought():
    """It is not known who gave it, and that is not the same as nobody."""
    known = Review(status="approved", decided_as="")
    alone = Review(status="approved", decided_as=None)
    assert alone.unattended and not known.unattended
