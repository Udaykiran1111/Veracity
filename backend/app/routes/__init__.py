"""Route registration."""


def register_all(app, deps):
    from .api import register
    register(app, deps)
