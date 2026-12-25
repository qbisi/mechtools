"""Read skill rows of the build's `MechSkillGroupData` with FPoint converted to units.

Used by `mct decomp query skills` and `mct.pack.extract_constructions`.
"""

from .. import build_data
from ..build_data import ONE


def units(value):
    if isinstance(value, dict) and set(value) == {"m_rawValue"}:
        return value["m_rawValue"] / ONE
    if isinstance(value, dict):
        return {key: units(item) for key, item in value.items()}
    if isinstance(value, list):
        return [units(item) for item in value]
    return value


def rows():
    every = []
    for kind, table in build_data.level0("MechSkillGroupData").items():
        if isinstance(table, list):
            every += [dict(units(row), kind=kind) for row in table]
    return every
