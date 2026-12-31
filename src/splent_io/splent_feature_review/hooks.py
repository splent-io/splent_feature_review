"""The answer in the page of what was handed in, for whoever sees it."""

from flask import render_template
from flask_login import current_user
from splent_framework.decisions import REVIEW
from splent_framework.hooks.template_hooks import register_template_hook
from splent_framework.people import person_names
from splent_framework.targets import target_of

from splent_io.splent_feature_review.forms import ActionForm
from splent_io.splent_feature_review.repositories import AccountRepository
from splent_io.splent_feature_review.services import ReviewService


def review_panel(item):
    target = target_of(item)
    if not target.offers(REVIEW) or not target.allows("view", current_user):
        return ""
    service = ReviewService()
    history = service.of(item)
    if not history:
        return ""
    last = history[-1]
    ids = {review.decided_by_id for review in history}
    return render_template(
        "review/_panel.html",
        last=last,
        history=history,
        people=person_names(AccountRepository().with_ids(ids)),
        turn=service.turn_of(last, item) if last.waits else None,
        can_decide=service.can_decide(last, item, current_user),
        form=ActionForm(),
    )


register_template_hook("target.page", review_panel, order=80)
