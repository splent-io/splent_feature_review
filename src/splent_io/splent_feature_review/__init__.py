"""review: somebody above looks at what is handed in, and says yes or no.

It knows nothing of what it reviews. A thing that offers ``review``
(``register_target``) gets here with ``hand_in``, and its owner hears the
answer. Who is above whom is REVIEW_LEVELS, and who is what comes from the
features that keep roles.
"""

from flask_babel import lazy_gettext as _l
from flask_login import current_user
from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.decisions import register_reviewer
from splent_framework.decorators.decorators import register_access_policy
from splent_framework.desk import register_desk_item
from splent_framework.nav.menu_registry import register_menu_item
from splent_framework.periods import register_deadline, register_period_content
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_review import kept, told
from splent_io.splent_feature_review.levels import reviews_somewhere, wrong_levels
from splent_io.splent_feature_review.services import ReviewService

review_bp = create_blueprint(__name__)


def init_feature(app):
    with app.app_context():
        wrong = wrong_levels()
    if wrong:
        raise ValueError(wrong)
    register_service(app, "ReviewService", ReviewService)
    service = ReviewService()
    register_reviewer(service.take, app, may=service.may, moved=service.moved)
    register_access_policy(
        "review.index", lambda user, endpoint, args: reviews_somewhere(user)
    )
    told.register()
    register_period_content("review", _l("Review"), kept.entries, order=60)
    register_deadline("review.answer", _l("Reviewing"), order=20)
    register_desk_item(
        "review",
        _l("To review"),
        lambda: len(ReviewService().waiting_for(current_user)[0]),
        "review.index",
        pending=True,
        order=20,
    )
    register_menu_item(
        "review",
        _l("Review"),
        endpoint="review.index",
        icon="check-square",
        section="main",
        order=50,
        match=("review.",),
    )


def inject_context_vars(app):
    return {}
