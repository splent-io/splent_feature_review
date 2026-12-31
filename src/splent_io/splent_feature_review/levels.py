"""Who is above whom.

REVIEW_LEVELS names the roles from the bottom up. What somebody hands in is
reviewed by the next level that has somebody, and anybody above may step in.
With REVIEW_ACCEPT at ``every``, each level above answers in its turn.
Nobody reviews what is theirs, whatever their level.

A level is a role over the thing (somebody coordinates its group), or one of
the accounts of the site (``admin``, ``staff``).
"""

from dataclasses import dataclass

from flask import current_app
from splent_framework.decisions import authors_of
from splent_framework.roles import role_pairs, roles_anywhere

from splent_io.splent_feature_review.repositories import AccountRepository


def level_names() -> list[str]:
    value = current_app.config.get("REVIEW_LEVELS") or []
    names = value.split(",") if isinstance(value, str) else value
    return [str(name).strip() for name in names if str(name).strip()]


def wrong_levels() -> str | None:
    names = level_names()
    if len(names) < 2:
        return "REVIEW_LEVELS needs two levels at least, from the bottom up"
    if len(set(names)) != len(names):
        return "REVIEW_LEVELS has a level twice"
    return None


def every_level_accepts() -> bool:
    return current_app.config["REVIEW_ACCEPT"] == "every"


def height(name: str | None) -> int:
    """How high a level is. One the product no longer has is at the bottom."""
    names = level_names()
    return names.index(name) if name in names else 0


@dataclass(frozen=True)
class Standing:
    """Everybody's level over one thing, and whose it is."""

    heights: dict
    authors: set

    def level_of(self, user_id: int) -> str:
        """Without a role it is the bottom one."""
        return level_names()[self.heights.get(user_id, 0)]

    def above(self, level: str) -> dict:
        """Who may review what somebody of ``level`` handed in."""
        floor = height(level)
        return {
            id: at
            for id, at in self.heights.items()
            if at > floor and id not in self.authors
        }

    def turn(self, level: str) -> str | None:
        """The level it waits for. None when nobody is above."""
        above = self.above(level)
        return level_names()[min(above.values())] if above else None


def standings(items) -> list[Standing]:
    names = level_names()
    accounts = AccountRepository().active_with_role(names)
    of_the_site = [(user.id, user.role) for user in accounts]
    found = []
    for item, pairs in zip(items, role_pairs(items), strict=True):
        heights = {}
        for id, role in [*pairs, *of_the_site]:
            if role in names:
                heights[id] = max(heights.get(id, 0), names.index(role))
        found.append(Standing(heights, authors_of(item)))
    return found


def standing(item) -> Standing:
    return standings([item])[0]


def reviews_somewhere(user) -> bool:
    """Whether the menu has it: somebody with a level that reviews."""
    reviewers = level_names()[1:]
    if user.has_role("admin", *reviewers):
        return True
    theirs = roles_anywhere(user)
    return theirs is None or bool(theirs.intersection(reviewers))
