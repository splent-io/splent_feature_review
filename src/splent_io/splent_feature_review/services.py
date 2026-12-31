from flask import current_app
from flask_babel import gettext as _
from splent_framework.db import db
from splent_framework.decisions import (
    PENDING,
    REJECTED,
    AlreadyDecided,
    OwnRequest,
    answer,
)
from splent_framework.periods import current_period, is_open
from splent_framework.roles import ADMIN_ROLES
from splent_framework.services.BaseService import BaseService
from splent_framework.targets import changing, resolve_targets

from splent_io.splent_feature_review.levels import (
    every_level_accepts,
    height,
    standing,
    standings,
)
from splent_io.splent_feature_review.models import Review
from splent_io.splent_feature_review.repositories import ReviewRepository
from splent_io.splent_feature_review.told import tell_it_waits

_reviews = ReviewRepository()


class ReviewRefused(ValueError):
    """Why it cannot be decided, in words for whoever tried."""


class ReviewService(BaseService):
    ReviewRefused = ReviewRefused

    def __init__(self):
        super().__init__(_reviews)

    # -- what is handed in --------------------------------------------------------

    def take(self, item, by) -> None:
        """Leave it waiting for the next level that has somebody. With nobody
        above, it is accepted as it is and that is noted."""
        now = standing(item)
        review = Review(level=now.level_of(by.id), period_id=current_period())
        self._leave_waiting(review.point_at(item).ask(by), item, now, by)

    def moved(self, item, by) -> None:
        """It waits in another place, for those above its author there. What
        others accepted where it was does not count."""
        last = self.last_of(item)
        if last is None or last.status != PENDING:
            return
        now = standing(item)
        last.level = now.level_of(last.requested_by_id)
        self._leave_waiting(last, item, now, by)

    @staticmethod
    def _leave_waiting(review, item, now, by) -> None:
        if now.above(review.level):
            tell_it_waits(item, now, review.level, by)
        else:
            review.approve_unattended()
            answer(item, True)

    # -- deciding -----------------------------------------------------------------

    def decide(self, review, user, approved: bool, note: str | None = None) -> None:
        """Answer it, or change the answer it had. ``user`` is above whoever
        handed it in, and not below whoever answered."""
        note = (note or "").strip()
        if not approved and not note and current_app.config["REVIEW_RETURN_NOTE"]:
            raise ReviewRefused(_("Say what has to change."))
        if not is_open("review.answer", review):
            raise ReviewRefused(_("The time to review is over."))
        review_id = review.id
        with changing(review.target_type, review.target_id) as target:
            try:
                last = target and self.last_of(target.item)
                if last is None or last.id != review_id:
                    raise ReviewRefused(_("It is no longer waiting."))
                now = standing(target.item)
                if not self._may_decide(last, now, user):
                    raise ReviewRefused(_("You do not review this."))
                if last.status != PENDING:
                    last = self._again(last, approved)
                last.decided_as = self._decides_as(now, user)
                (last.approve if approved else last.reject)(user, note)
                if approved and self._goes_on(last, now):
                    self._pass_on(last, target.item, now, user)
                else:
                    answer(target.item, approved, user, note)
                db.session.commit()
            except (AlreadyDecided, OwnRequest) as late:
                db.session.rollback()
                raise ReviewRefused(_("It is no longer waiting.")) from late
            except ReviewRefused:
                db.session.rollback()
                raise
            except ValueError as closed:
                # Its owner no longer takes an answer.
                db.session.rollback()
                raise ReviewRefused(_("It can no longer be answered.")) from closed

    @staticmethod
    def _goes_on(review, now) -> bool:
        """Whether somebody above still has to accept what this one did."""
        return every_level_accepts() and bool(now.above(review.decided_as))

    @staticmethod
    def _pass_on(last, item, now, user) -> None:
        """Leave it waiting for the level above the one that accepted it."""
        following = Review(level=last.decided_as, period_id=last.period_id)
        following.point_at(item).ask(last.requested_by_id)
        tell_it_waits(item, now, following.level, user)

    @staticmethod
    def _again(last, approved: bool) -> Review:
        """Another row about the same, for another answer."""
        if (last.status == "approved") == approved:
            raise ReviewRefused(_("That is the answer it has."))
        again = Review(
            level=last.level,
            period_id=last.period_id,
            target_type=last.target_type,
            target_id=last.target_id,
        )
        return again.ask(last.requested_by_id)

    @staticmethod
    def _decides_as(now, user) -> str:
        if user.id in now.heights:
            return now.level_of(user.id)
        return ADMIN_ROLES[0]

    @staticmethod
    def _may_decide(review, now, user) -> bool:
        if not is_open("review.answer", review):
            return False
        if not getattr(user, "active", True) or review.requested_by_id == user.id:
            return False
        above = now.above(review.level)
        if not above:
            # Whoever was above is not there any more. Nothing waits for ever.
            return (
                review.status == PENDING
                and user.has_role(*ADMIN_ROLES)
                and user.id not in now.authors
            )
        if user.id not in above:
            return False
        if every_level_accepts():
            if review.status == PENDING:
                # Each one in its turn, so nobody is passed over.
                return above[user.id] == min(above.values())
            if review.status == REJECTED and ReviewService._goes_on(review, now):
                # Returned before it got to the top. It comes back when its
                # author hands it in again.
                return False
        return review.decided_by_id is None or above[user.id] >= height(
            review.decided_as
        )

    def can_decide(self, review, item, user) -> bool:
        return self._may_decide(review, standing(item), user)

    # -- reading ------------------------------------------------------------------

    def may(self, item, user) -> bool:
        """Whether they review it or did, and so have to see it."""
        last = self.last_of(item)
        if last is None:
            return False
        return (
            user.id in standing(item).above(last.level)
            or self._may_decide(last, standing(item), user)
            or any(r.decided_by_id == user.id for r in self.of(item))
        )

    @staticmethod
    def of(item) -> list[Review]:
        """Every answer it had, the first one first."""
        return _reviews.of(item)

    @staticmethod
    def last_of(item) -> Review | None:
        return _reviews.last_of(item)

    @staticmethod
    def turn_of(review, item) -> str | None:
        """The level it waits for."""
        return standing(item).turn(review.level)

    def waiting_for(self, user) -> tuple[list, list]:
        """What waits, the oldest first, as ``(review, target)``: what waits
        for them, and what waits for somebody below but they may answer."""
        pairs = with_targets(self.repository.waiting(current_period()))
        theirs, others = [], []
        for (review, target), now in zip(
            pairs, standings([target.item for review, target in pairs]), strict=True
        ):
            if not self._may_decide(review, now, user):
                continue
            turn = now.turn(review.level)
            mine = turn is None or now.level_of(user.id) == turn
            (theirs if mine else others).append((review, target))
        return theirs, others

    @staticmethod
    def decided_by(user, period_id: int | None):
        """The query of what they answered in a period, the latest first."""
        return _reviews.decided_by(user.id, period_id)


def with_targets(reviews) -> list[tuple]:
    """Each review with what it is about, without those whose thing is gone."""
    targets = resolve_targets((r.target_type, r.target_id) for r in reviews)
    return [
        (r, targets[r.target_type, r.target_id])
        for r in reviews
        if (r.target_type, r.target_id) in targets
    ]
