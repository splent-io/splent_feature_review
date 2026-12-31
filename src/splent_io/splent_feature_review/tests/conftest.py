from splent_framework.fixtures.fixtures import *  # noqa: F401,F403

import pytest
from splent_framework.db import db
from splent_framework.decisions import may_review
from splent_framework.roles import register_role_holders
from splent_framework.roles.scoped import _holders, _theirs
from splent_framework.targets import register_target
from splent_framework.targets.registry import _kinds
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_review.tests.things import RevTask

NAMES = ("ana", "bea", "carl", "cleo", "pia", "eve", "root")


def _decided(task, approved, by, note):
    if task.closed:
        raise ValueError("closed")
    task.answer = f"{approved} {getattr(by, 'id', by)} {note}"


@pytest.fixture(autouse=True)
def product(test_app, monkeypatch):
    settings = {
        "BABEL_SUPPORTED_LOCALES": ["en"],
        "BABEL_DEFAULT_LOCALE": "en",
        "REVIEW_LEVELS": ["member", "coordinator", "president"],
        "REVIEW_ACCEPT": "next",
        "REVIEW_RETURN_NOTE": True,
    }
    for name, value in settings.items():
        monkeypatch.setitem(test_app.config, name, value)
    saved = [(kept, dict(kept)) for kept in (_kinds, _holders, _theirs)]
    register_target(
        "test_task",
        RevTask,
        label="Task",
        title=lambda t: t.title,
        allows={"view": lambda t, user: t.owner_id == user.id or may_review(t, user)},
        offers={
            "review": {
                "decided": _decided,
                "authors": lambda t: [i for i in (t.owner_id, t.with_id) if i],
            }
        },
    )
    yield monkeypatch
    for kept, before in saved:
        kept.clear()
        kept.update(before)


@pytest.fixture
def ids(test_client):
    """In group 1 ana and bea are members, carl and cleo coordinate and pia
    presides. eve is in none, and root administers the site."""
    with test_client.application.app_context():
        found = {}
        for name in NAMES:
            role = "admin" if name == "root" else "user"
            user = User(email=f"{name}@us.es", active=True, role=role)
            user.set_password("test1234")
            db.session.add(user)
            db.session.flush()
            found[name] = user.id
        db.session.commit()
    return found


@pytest.fixture
def people(ids):
    """Who is what in group 1, to change it in a test."""
    roles = {
        "ana": "member",
        "bea": "member",
        "carl": "coordinator",
        "cleo": "coordinator",
        "pia": "president",
    }

    def holders(task):
        return [(ids[n], r) for n, r in roles.items()] if task.group == 1 else []

    register_role_holders(
        "test_task",
        holders,
        of=lambda id: [r for n, r in roles.items() if ids[n] == id],
    )
    return roles
