"""Extract → Parse → Load for institution exports.

    extract/    bytes → RawFile (raw string rows + file signature). Knows file *formats* (CSV).
    parse/      RawRow → ParsedRow + flags. Knows *institutions* and their schema versions.
    registry    picks the parser whose schema matches a file's header fingerprint.
    load/       writes batches to the database (stage, then commit or reject).
    pipeline    ImportPipeline wires the three together.

extract/ and parse/ are pure (no database); only load/ touches it.
See docs/architecture.md.
"""
