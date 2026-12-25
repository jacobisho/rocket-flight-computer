"""Fixed UUIDs so the board footprints stay linked to the schematic symbols between rebuilds."""
import uuid
NS = uuid.UUID("0c2f8a52-7f0b-4f3e-8f43-3b6b9f1c7d21")


def uid(*parts):
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def symbol_uuid(ref):
    return uid("sym", ref)
