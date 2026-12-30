from splent_framework.db import db


class RevTask(db.Model):
    """What another feature hands in, in a group with people."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(50))
    owner_id = db.Column(db.Integer)
    with_id = db.Column(db.Integer)
    group = db.Column(db.Integer, default=1)
    answer = db.Column(db.String(100))
    closed = db.Column(db.Boolean, default=False)
