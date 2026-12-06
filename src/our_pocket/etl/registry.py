"""Which parser reads which file: matched by header fingerprint.

Supporting a changed export schema means registering a new Parser subclass with
a higher schema_version, never editing an existing one: old batches keep pointing at
the schema version they were read with.
"""

from collections.abc import Iterable, Iterator

from our_pocket.etl.extract import FileSignature
from our_pocket.etl.parse import N26V1, Parser, TradeRepublicV1


class SchemaRegistry:
    def __init__(self, parsers: Iterable[Parser]) -> None:
        self._by_fingerprint: dict[str, Parser] = {}
        for parser in parsers:
            self.register(parser)

    def register(self, parser: Parser) -> None:
        if parser.fingerprint in self._by_fingerprint:
            existing = self._by_fingerprint[parser.fingerprint]
            raise ValueError(
                f"{type(parser).__name__} has the same header as {type(existing).__name__}"
            )
        self._by_fingerprint[parser.fingerprint] = parser

    def __iter__(self) -> Iterator[Parser]:
        return iter(self._by_fingerprint.values())

    def match(self, signature: FileSignature) -> Parser | None:
        return self._by_fingerprint.get(signature.header_fingerprint)

    def explain_mismatch(self, signature: FileSignature) -> str:
        """Describe how an unknown header differs from the closest registered schema."""
        columns = set(signature.columns)
        closest = max(self, key=lambda t: len(columns & set(t.columns)))
        missing = [c for c in closest.columns if c not in columns]
        extra = [c for c in signature.columns if c not in closest.columns]
        parts = [f"closest known schema: {closest.schema_id} v{closest.schema_version}"]
        if missing:
            parts.append(f"missing columns: {', '.join(missing)}")
        if extra:
            parts.append(f"extra columns: {', '.join(extra)}")
        if signature.delimiter != closest.delimiter:
            parts.append(f"delimiter {signature.delimiter!r} instead of {closest.delimiter!r}")
        if not missing and not extra and signature.delimiter == closest.delimiter:
            parts.append("same columns in a different order")
        return "; ".join(parts)


def default_registry() -> SchemaRegistry:
    return SchemaRegistry([TradeRepublicV1(), N26V1()])
