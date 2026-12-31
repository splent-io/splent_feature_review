from splent_framework.repositories.BaseRepository import BaseRepository
from splent_io.splent_feature_auth.models import User

from splent_io.splent_feature_review.models import Review


class ReviewRepository(BaseRepository):
    def __init__(self):
        super().__init__(Review)

    def of(self, item) -> list[Review]:
        return Review.query.filter(Review.about(item)).order_by(Review.id).all()

    def last_of(self, item) -> Review | None:
        about = Review.query.filter(Review.about(item))
        return about.order_by(Review.id.desc()).first()

    def in_period(self, period_id: int | None) -> list[Review]:
        return Review.query.filter_by(period_id=period_id).order_by(Review.id).all()

    def waiting(self, period_id: int | None) -> list[Review]:
        """What waits in a period, the oldest first."""
        return Review.waiting().filter(Review.period_id == period_id).all()

    def waiting_since_before(self, period_id: int | None, moment) -> list[Review]:
        late = Review.waiting().filter(
            Review.period_id == period_id, Review.requested_at < moment
        )
        return late.all()

    def decided_by(self, user_id: int, period_id: int | None):
        """The query of what somebody answered in a period, the latest first."""
        return Review.decided().filter(
            Review.decided_by_id == user_id, Review.period_id == period_id
        )


class AccountRepository(BaseRepository):
    def __init__(self):
        super().__init__(User)

    def with_ids(self, ids) -> list[User]:
        return User.query.filter(User.id.in_(ids)).all()

    def active_with_role(self, roles) -> list[User]:
        return User.query.filter(User.role.in_(roles), User.active.is_(True)).all()
