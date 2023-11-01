# Publish immutable case directories

Writing a dossier in place can expose a partial case after interruption. Stage the raw sources and signed review, sync them and rename under a lock.

A new review consumes additional storage. Content IDs make exact retries idempotent.

Restart the store and import the same inputs twice. See the [implementation](../../junction/store.py) and [diagram](../diagrams/10-storage.svg).
