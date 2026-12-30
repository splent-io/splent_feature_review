"""What review tells people."""

from datetime import timedelta

from flask import current_app, url_for
from flask_babel import gettext as _
from flask_babel import lazy_gettext as _l
from flask_babel import ngettext
from splent_framework.dates import utcnow
from splent_framework.notices import notify, register_notice, register_reminder
from splent_framework.periods import current_period
from splent_framework.site import local_today
from splent_framework.targets import target_of

from splent_io.splent_feature_review.levels import reviews_somewhere, standings
from splent_io.splent_feature_review.models import Review


def register() -> None:
    register_notice(
        "review.waiting",
        _l("Something waits for my review"),
        text=lambda data: _("%(title)s waits for your review", title=data["title"]),
        url=lambda data: url_for("review.index"),
        order=20,
        concerns=reviews_somewhere,
    )
    register_notice(
        "review.pending",
        _l("A reminder of what I have not reviewed"),
        text=lambda data: ngettext(
            "%(num)d thing still waits for your review",
            "%(num)d things still wait for your review",
            data["count"],
        ),
        url=lambda data: url_for("review.index"),
        order=21,
        concerns=reviews_somewhere,
    )
    register_reminder("review.pending", remind)


def reviewers(now, level: str) -> list[int]:
    """Those of the level it waits for."""
    above = now.above(level)
    turn = min(above.values(), default=None)
    return [id for id, at in above.items() if at == turn]


def tell_it_waits(item, now, level: str, by) -> None:
    notify(
        "review.waiting", reviewers(now, level), by=by, title=str(target_of(item).title)
    )


def remind() -> None:
    """Once a week, to each one with something waiting for too long."""
    from splent_io.splent_feature_review.services import with_targets

    days = current_app.config["REVIEW_REMIND_DAYS"]
    if not days:
        return
    late = Review.waiting().filter(
        Review.period_id == current_period(),
        Review.requested_at < utcnow() - timedelta(days=days),
    )
    pairs = with_targets(late.all())
    waiting: dict[int, int] = {}
    for (review, _target), now in zip(
        pairs, standings([target.item for _review, target in pairs]), strict=True
    ):
        for id in reviewers(now, review.level):
            waiting[id] = waiting.get(id, 0) + 1
    year, week, _day = local_today().isocalendar()
    for id, count in waiting.items():
        notify("review.pending", [id], once=f"{year}-{week}", count=count)
