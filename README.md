# splent_feature_review

Somebody above looks at what is handed in, and accepts it or returns it. It works for anything that offers `review`, and knows nothing of what it is.

## Who reviews

`REVIEW_LEVELS` names the roles from the bottom up.

```toml
[tool.splent.config]
REVIEW_LEVELS = ["member", "coordinator", "president"]
```

- What somebody hands in waits for the next level that has somebody.
- Anybody above may answer it too, or change the answer of somebody who is not above them. Every answer is kept.
- With nobody above, it is accepted as it is, and that is noted.
- With `REVIEW_ACCEPT = "every"`, what a level accepts goes on to the next one, and it is accepted when the last one does. Each level answers in its turn. If one returns it, its author hands it in again and it starts over.
- What is moved to another place while it waits starts over there.
- Nobody reviews what is theirs, nor what they are a coauthor of.
- If those above leave while it waits, the administrators answer it.

The roles come from the features that keep them, as `workgroups`. `admin` and `staff` are the accounts of the site.

| Setting | Default | Means |
|---------|---------|-------|
| `REVIEW_LEVELS` | `["member", "lead"]` | The levels, from the bottom up |
| `REVIEW_ACCEPT` | `"next"` | Whether one level above is enough, or `"every"` one has to accept |
| `REVIEW_RETURN_NOTE` | `true` | Whether returning something needs a reason |

## For the feature that hands in

```python
register_target("essay", Essay, ..., offers={"review": {"decided": essay_decided, "authors": lambda e: [e.author_id]}})
hand_in(essay, current_user)
```

Its `view` rule lets the reviewers in with `may_review(essay, user)`, and its page calls the `target.page` hook.
