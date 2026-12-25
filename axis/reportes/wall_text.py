"""El formato original: separadores de 70 signos y tablas ASCII centradas."""

import re
from axis.presentation.tables import format_table
from axis.reportes.wall_layout import COLUMNS, HEADERS, TITLES


class WallText:
    def __init__(self, lines=()):
        self.lines = list(lines)

    def paragraph(self, value):
        self.lines.extend([str(value), ""])

    def section(self, title):
        self.lines.extend(["", "=" * 70, "  " + title, "=" * 70, ""])

    def original_section(self, number, replacements=None):
        title = TITLES[number]
        for before, after in (replacements or {}).items():
            title = title.replace(before, after)
        self.section(title)

    def original_table(self, number, rows, header_map=None):
        columns = COLUMNS[number]
        records = [dict(zip(columns, row)) for row in rows]
        self.render_table(records, columns, {**HEADERS, **(header_map or {})})

    def table(self, headers, rows):
        keys = [f"column_{i}" for i in range(len(headers))]
        records = [dict(zip(keys, row)) for row in rows]
        self.render_table(records, keys, dict(zip(keys, headers)))

    def render_table(self, rows, columns, header_map):
        if not rows:
            self.paragraph("  Sin datos para verificar.")
            return
        result = format_table(rows, columns=columns, header_map=header_map)
        self.paragraph(re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", result))

    def text(self):
        return "\n".join(self.lines).rstrip()


def locations(records):
    names = list(dict.fromkeys(case["raw_force"].get("Location", "") for _, _, case in records))
    return sorted(names, key=lambda name: (name != "Bottom", name))


def force_groups(records):
    return [(location, step) for location in locations(records)
            for step in dict.fromkeys(c["raw_force"].get("Step Type") for s, i, c in records
                                      if c["raw_force"].get("Location") == location)]


def in_group(case, location, step):
    raw = case["raw_force"]
    return raw.get("Location") == location and raw.get("Step Type") == step


def group_label(report, groups, location, step):
    if len(groups) > 1 or step:
        report.paragraph(f"  Location={location}" + (f"; Step Type={step}" if step else ""))
