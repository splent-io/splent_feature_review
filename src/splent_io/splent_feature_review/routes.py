from flask import abort, flash, redirect, render_template, request, url_for
from flask_babel import gettext as _
from flask_login import current_user, login_required
from splent_framework.db import db
from splent_framework.pages import page_of
from splent_framework.periods import period_shown
from splent_framework.services.service_locator import service_proxy
from splent_framework.targets import target_of

from splent_io.splent_feature_review import review_bp
from splent_io.splent_feature_review.forms import ActionForm
from splent_io.splent_feature_review.levels import reviews_somewhere
from splent_io.splent_feature_review.models import Review
from splent_io.splent_feature_review.services import ReviewRefused, with_targets

reviews = service_proxy("ReviewService")


@review_bp.app_template_global()
def review_states():
    """What each answer is called, and the colour of its badge."""
    return {
        "pending": (_("Waiting"), "primary"),
        "approved": (_("Accepted"), "success"),
        "rejected": (_("Returned"), "warning"),
    }


@review_bp.app_template_global()
def target_title(item) -> str:
    return target_of(item).title


@review_bp.route("/review", methods=["GET"])
@login_required
def index():
    if not reviews_somewhere(current_user):
        abort(403)
    theirs, others = reviews.waiting_for(current_user)
    page = page_of(reviews.decided_by(current_user, period_shown()))
    return render_template(
        "review/index.html",
        theirs=theirs,
        others=others,
        page=page,
        decided=with_targets(page.items),
    )


@review_bp.route("/review/<int:id>", methods=["POST"])
@login_required
def decide(id):
    if not ActionForm().validate_on_submit():
        abort(400)
    verdict = request.form.get("answer")
    review = db.session.get(Review, id)
    target = review and review.target
    if verdict not in ("accept", "return"):
        abort(400)
    if target is None or not reviews.may(target.item, current_user):
        abort(404)
    back = target.url or url_for("review.index")
    try:
        me = current_user._get_current_object()
        reviews.decide(review, me, verdict == "accept", request.form.get("note"))
        flash(_("Accepted.") if verdict == "accept" else _("Returned."), "success")
    except ReviewRefused as refused:
        flash(str(refused), "danger")
    return redirect(back)
