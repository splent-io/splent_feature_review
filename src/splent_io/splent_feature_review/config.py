"""How the product reviews. [tool.splent.config] has the same defaults, and
says what each one means."""

import os


def inject_config(app):
    app.config.update(
        {
            "REVIEW_LEVELS": os.getenv("REVIEW_LEVELS", "member,lead"),
            "REVIEW_RETURN_NOTE": os.getenv("REVIEW_RETURN_NOTE", "true").lower()
            in ("true", "1", "yes", "on"),
        }
    )
