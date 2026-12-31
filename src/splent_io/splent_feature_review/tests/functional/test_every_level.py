"""REVIEW_ACCEPT = "every": each level above accepts, one after another."""

import pytest
from splent_framework.decisions import hand_in, hand_over
from splent_io.splent_feature_review.services import ReviewRefused, ReviewService
from splent_io.splent_feature_review.tests.functional.test_review import (  # noqa: F401
    _decide,
    _hand_in,
    _turn,
    _user,
    app,
)


@pytest.fixture(autouse=True)
def every(product, test_app):
    product.setitem(test_app.config, "REVIEW_ACCEPT", "every")


def _steps(task):
    return [(r.level, r.status, r.decided_as) for r in ReviewService.of(task)]


def test_it_is_accepted_when_the_last_one_does(app, ids):  # noqa: F811
    task = _hand_in(ids)
    _decide(ids, task, "carl")
    assert task.answer is None and _turn(task) == "president"
    _decide(ids, task, "pia")
    assert task.answer.startswith(f"True {ids['pia']}")
    assert _steps(task) == [
        ("member", "approved", "coordinator"),
        ("coordinator", "approved", "president"),
    ]


def test_nobody_answers_before_or_after_their_turn(app, ids):  # noqa: F811
    task = _hand_in(ids)
    with pytest.raises(ReviewRefused, match="do not review"):
        _decide(ids, task, "pia")
    _decide(ids, task, "carl")
    with pytest.raises(ReviewRefused, match="do not review"):
        _decide(ids, task, "cleo", False)


def test_one_that_returns_it_ends_it(app, ids):  # noqa: F811
    task = _hand_in(ids)
    _decide(ids, task, "carl", False, "More")
    assert task.answer == f"False {ids['carl']} More"
    with pytest.raises(ReviewRefused, match="do not review"):
        _decide(ids, task, "cleo", True)
    hand_in(task, _user(ids, "ana"))
    assert _turn(task) == "coordinator"


def test_the_last_one_may_change_its_answer(app, ids):  # noqa: F811
    task = _hand_in(ids)
    _decide(ids, task, "carl")
    _decide(ids, task, "pia", False, "Not yet")
    assert task.answer.startswith("False")
    _decide(ids, task, "pia")
    assert task.answer.startswith("True")


def test_a_level_nobody_has_is_passed_over(app, ids, people):  # noqa: F811
    del people["pia"]
    task = _hand_in(ids)
    _decide(ids, task, "carl")
    assert task.answer.startswith("True")


def test_the_next_ones_are_told_and_see_it(app, ids):  # noqa: F811
    task = _hand_in(ids)
    _decide(ids, task, "carl")
    theirs, others = ReviewService().waiting_for(_user(ids, "pia"))
    assert [target.item.id for _review, target in theirs] == [task.id] and not others
    assert ReviewService().waiting_for(_user(ids, "carl")) == ([], [])


def test_somewhere_else_it_starts_over(app, ids, people):  # noqa: F811
    task = _hand_in(ids)
    _decide(ids, task, "carl")
    hand_over(task, _user(ids, "ana"))
    assert _turn(task) == "coordinator" and task.answer is None
    # And where nobody is above, it is accepted and that is noted.
    task.group = 2
    hand_over(task, _user(ids, "ana"))
    assert ReviewService.last_of(task).unattended and task.answer.startswith("True")
    hand_over(task, _user(ids, "ana"))
    assert len(_steps(task)) == 2
