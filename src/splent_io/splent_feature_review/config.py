"""How the product reviews. [tool.splent.config] has the same defaults, and
says what each one means."""

import os


def inject_config(app):
    app.config.update(
        {
            "REVIEW_LEVELS": os.getenv("REVIEW_LEVELS", "member,lead"),
            "REVIEW_ACCEPT": os.getenv("REVIEW_ACCEPT", "next"),
            "REVIEW_RETURN_NOTE": os.getenv("REVIEW_RETURN_NOTE", "true").lower()
            in ("true", "1", "yes", "on"),
            "REVIEW_REMIND_DAYS": int(os.getenv("REVIEW_REMIND_DAYS", "3")),
        }
    )
