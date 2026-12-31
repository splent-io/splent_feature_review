from splent_framework.db import db
from splent_framework.decisions import DecisionMixin
from splent_framework.targets import TargetMixin


class Review(DecisionMixin, TargetMixin, db.Model):
    """One time something was handed in, and its answer.

    An answer that somebody changes later is another row, so what was said
    before is never lost. The last row of a thing is the one that counts.
    """

    __tablename__ = "review"
    __table_args__ = (db.Index("ix_review_target", "target_type", "target_id"),)

    decision_area = "review"
    target_offer = "review"

    id = db.Column(db.Integer, primary_key=True)
    #: The level it comes from, by its name, and it is reviewed above: the one
    #: of whoever handed it in, or the last one that accepted it.
    level = db.Column(db.String(64), nullable=False)
    #: The level whoever decided had then. None when nobody did, and empty when
    #: it is not known who, as in what another application brought.
    decided_as = db.Column(db.String(64))
    period_id = db.Column(db.Integer, index=True)

    @property
    def unattended(self) -> bool:
        return super().unattended and self.decided_as is None
