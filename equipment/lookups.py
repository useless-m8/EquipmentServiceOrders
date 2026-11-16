"""Unicode-aware case-insensitive search on SQLite, including Cyrillic."""

from django.db.models import CharField
from django.db.models.lookups import IContains
from django.db.backends.signals import connection_created


def configure_sqlite(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "LOWER",
            1,
            lambda value: value.casefold() if value else value,
            deterministic=True,
        )


class UnicodeIContains(IContains):
    def as_sqlite(self, compiler, connection):
        lhs, lhs_params = self.process_lhs(compiler, connection)
        rhs, rhs_params = self.process_rhs(compiler, connection)
        return (
            f"LOWER({lhs}) LIKE LOWER({rhs}) ESCAPE '\\'",
            lhs_params + rhs_params,
        )


def register():
    CharField.register_lookup(UnicodeIContains)
    connection_created.connect(
        configure_sqlite, weak=False, dispatch_uid="equipment.sqlite_lower"
    )
