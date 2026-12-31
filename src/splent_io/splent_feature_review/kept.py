"""Every answer given in a period."""

from flask_babel import gettext as _
from splent_framework.people import person_names
from splent_framework.sheets import as_sheet
from splent_framework.targets import resolve_targets
from splent_io.splent_feature_auth.models import User

from splent_io.splent_feature_review.models import Review


def answers() -> dict:
    return {
        "pending": _("Waiting"),
        "approved": _("Accepted"),
        "rejected": _("Returned"),
    }


def entries(period_id):
    found = Review.query.filter_by(period_id=period_id).order_by(Review.id).all()
    if not found:
        return
    targets = resolve_targets((r.target_type, r.target_id) for r in found)
    ids = {r.requested_by_id for r in found} | {r.decided_by_id for r in found}
    names = person_names(User.query.filter(User.id.in_(ids)))
    header = [
        *("Id", _("Title"), _("Handed in by"), _("Handed in")),
        *(_("Answer"), _("Answered by"), _("Answered"), _("Note")),
    ]
    rows = [
        [
            review.target_id,
            getattr(targets.get((review.target_type, review.target_id)), "title", ""),
            names.get(review.requested_by_id),
            review.requested_at,
            answers()[review.status],
            names.get(review.decided_by_id),
            review.decided_at,
            review.decision_note,
        ]
        for review in found
    ]
    yield f"{_('Answers')}.csv", as_sheet(header, rows)
