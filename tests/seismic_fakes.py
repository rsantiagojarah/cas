"""Sesión CSI en memoria; no importa COM ni accede a modelos externos."""

from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd

from axis.data.plate_forces import CSI_UNITS, FORCE_TF, LENGTH_M
from axis.data.seismic_tables import PATTERNS, USER_LOADS

LABELS = {"IsAuto": "Is Auto Load", "SelfWtMult": "Self Weight Multiplier", "AutoLoad": "Auto Load",
          "NumberSets": "Number Load Sets", "SetNumber": "Load Set Number", "LoadAtCM": "Load at CM?", "EccRatio": "Eccentricity Ratio"}


def catalog(items):
    return [len(items), list(items), 0]


def array_rows(rows, width):
    return [len(rows), *([row[index] for row in rows] for index in range(width)), 0]


class FakeTables:
    def __init__(self, sap):
        self.sap, self.pending = sap, {}
        self.fields = {PATTERNS: ["Name", "IsAuto", "Type", "SelfWtMult", "AutoLoad", "GUID"],
                       USER_LOADS: ["Name", "LoadAtCM", "EccRatio", "NumberSets", "SetNumber", "Story", "Diaphragm", "Fx", "Fy", "Mz", "X", "Y"]}
        self.rows = {PATTERNS: [dict(Name=name, Type="Quake", SelfWtMult="0", AutoLoad="User Coefficient", IsAuto="No", GUID=name)
                                for name in ("SISMOX", "SISMOY")], USER_LOADS: []}
        self.warning = 0

    def GetAllFieldsInTable(self, table):
        fields = self.fields[table]
        return [1, len(fields), fields, [LABELS.get(field, field) for field in fields], [""] * len(fields),
                [""] * len(fields), [field != "AutoLoad" for field in fields], 0]

    def GetTableForEditingArray(self, table, group):
        fields, rows = [field for field in self.fields[table] if field != "AutoLoad"], self.rows[table]
        if table == PATTERNS:
            rows = [row for row in rows if row.get("IsAuto") != "Yes"]
        if table == USER_LOADS and not any(row.get("LoadAtCM") == "No" for row in rows):
            fields = [None if field in ("X", "Y") else field for field in fields]
        return [1, fields, len(rows), [row.get(field, "") for row in rows for field in fields], 0]

    def GetTableForDisplayArray(self, table, GroupName="All"):
        fields, rows = self.fields[table], self.rows[table]
        return [[], 1, fields, len(rows), [row.get(field, "") for row in rows for field in fields], 0]

    def SetTableForEditingArray(self, table, version, fields, count, flat):
        assert version == 1 and len(flat) == count * len(fields)
        by_label = {LABELS.get(field, field): field for field in self.fields[table]}
        assert all(field in by_label for field in fields), "ETABS 19 requiere las etiquetas de importación"
        canonical = [by_label[field] for field in fields]
        self.pending[table] = [dict(zip(canonical, flat[index:index + len(fields)])) for index in range(0, len(flat), len(fields))]
        self.sap.events.append("stage:" + table)
        return 0

    def ApplyEditedTables(self, fill):
        codes = {row["Name"]: row.get("AutoLoad", "") for row in self.rows[PATTERNS]}
        automatic = [row for row in self.rows[PATTERNS] if row.get("IsAuto") == "Yes"]
        self.rows.update(self.pending)
        self.pending.clear()
        retained = []
        for row in self.rows[USER_LOADS]:
            if row.get("NumberSets"):
                retained = [prior for prior in retained if prior["Name"] != row["Name"]]
            retained.append(row)
        self.rows[USER_LOADS] = retained
        self.rows[PATTERNS].extend(row for row in automatic if row not in self.rows[PATTERNS])
        user_names = {row["Name"] for row in self.rows[USER_LOADS]}
        for row in self.rows[PATTERNS]:
            row["AutoLoad"] = "User Loads" if row["Name"] in user_names else codes.get(row["Name"], "")
        self.sap.events.append("apply")
        return [0, 0, self.warning, 0, "Simulador CSI", 0]


class FakeSap:
    def __init__(self, folder, unit=12):
        self.path = Path(folder) / "modelo.EDB"
        self.path.write_bytes(b"modelo simulado sin COM")
        self.unit, self.locked, self.events = unit, True, []
        self.stories = ["Piso bajo", "Nivel B", "Nivel C", "Techo"]
        self.component_override = {}
        self.eccentricity = 0.0
        self.points = {story: [f"{index}_{i}" for i in range(4)] for index, story in enumerate(self.stories)}
        self.coords = {name: (x, y, (index + 1) * 3) for index, story in enumerate(self.stories)
                       for name, (x, y) in zip(self.points[story], ((0, 0), (10, 0), (10, 8), (0, 8)))}
        self.cases = {name: dict(type=4 if name.startswith("SP") else 1, loads=[("Load", name, 1.0)], initial="")
                      for name in ("SPX", "SPY", "SISMOX", "SISMOY", "Dead", "Live")}
        self.combinations = {"U_X": [(0, "Dead", 1.25), (0, "Live", 1.25), (0, "SPX", 1.0)],
                             "U_Y": [(0, "Dead", .9), (0, "SPY", 1.0)]}
        self.flags = {name: name in ("SPX", "SPY") for name in self.cases}
        self.statuses = {name: 4 for name in self.cases}
        self.DatabaseTables = FakeTables(self)
        self.PointObj = NS(GetNameList=lambda: catalog(self.coords), GetNameListOnStory=lambda story: catalog(self.points[story]),
                           GetCoordCartesian=lambda point: [*(value / self.length_m for value in self.coords[point]), 0])
        self.Story = NS(GetStories=lambda: [4, ["Base", *self.stories], [i * 3 / self.length_m for i in range(5)],
                                           [0, *([3 / self.length_m] * 4)], [], [], [], [], 0])
        self.Diaphragm = NS(GetDiaphragm=lambda name: [False, 0])
        spectrum = NS(GetLoads=self.spectrum_loads, GetEccentricity=lambda name: [self.eccentricity, 0],
                      GetDiaphragmEccentricityOverride=lambda name: [0, [], [], 0])
        static = NS(GetInitialCase=lambda name: [self.cases[name]["initial"], 0],
                    GetLoads=lambda name: array_rows(self.cases[name]["loads"], 3), SetCase=self.set_case, SetLoads=self.set_loads)
        self.LoadCases = NS(GetNameList=lambda: catalog(self.cases), GetTypeOAPI=lambda name: [self.cases[name]["type"], 0, 0],
                            ResponseSpectrum=spectrum, StaticLinear=static)
        self.LoadPatterns = NS(GetNameList=lambda: catalog(self.pattern_names()),
                               Add=self.add_pattern,
                               GetLoadType=lambda name: [5, 0],
                               GetAutoSeismicCode=lambda name: [self.pattern_row(name)["AutoLoad"], 0],
                               GetSelfWTMultiplier=lambda name: [float(self.pattern_row(name)["SelfWtMult"]), 0])
        self.RespCombo = NS(GetNameList=lambda: catalog(self.combinations), GetTypeCombo=lambda name: [0, 0],
                            GetCaseList=lambda name: array_rows(self.combinations[name], 3),
                            Add=self.add_combo, SetCaseList=self.set_member, DeleteCase=self.delete_member)
        self.Analyze = NS(GetCaseStatus=lambda: array_rows(list(self.statuses.items()), 2),
                          GetRunCaseFlag=lambda: array_rows(list(self.flags.items()), 2),
                          SetRunCaseFlag=self.set_flag, RunAnalysis=self.run)
        self.File = NS(Save=self.save)

    @property
    def force_tf(self):
        return FORCE_TF[CSI_UNITS[self.unit][0]]

    @property
    def length_m(self):
        return LENGTH_M[CSI_UNITS[self.unit][1]]

    def GetModelFilename(self, full=False):
        return str(self.path.with_suffix(".$et")) if full else self.path.name

    def GetPresentUnits(self):
        return self.unit

    def GetModelIsLocked(self):
        return self.locked

    def SetModelIsLocked(self, locked):
        self.locked = locked
        self.events.append("lock:" + str(locked))
        return 0

    def pattern_names(self):
        return [row["Name"] for row in self.DatabaseTables.rows[PATTERNS]]

    def pattern_row(self, name):
        return next(row for row in self.DatabaseTables.rows[PATTERNS] if row["Name"] == name)

    def add_pattern(self, name, kind, weight, add_case):
        self.DatabaseTables.rows[PATTERNS].append(dict(Name=name, Type=self.pattern_row("SISMOX")["Type"],
                                                      IsAuto="No", SelfWtMult=str(weight), AutoLoad="", GUID="generated-" + name))
        self.events.append("pattern:" + name)
        return 0

    def spectrum_loads(self, name):
        default = ("U1" if name == "SPX" else "U2", "ME", 9.80665 / self.length_m, "Global", 0.0)
        return array_rows(self.component_override.get(name, [default]), 5)

    def set_case(self, name):
        self.cases[name] = dict(type=1, initial="", loads=[])
        self.flags.setdefault(name, True)
        self.statuses.setdefault(name, 1)
        self.events.append("case:" + name)
        return 0

    def set_loads(self, name, count, kinds, patterns, factors):
        self.cases[name]["loads"] = list(zip(kinds, patterns, factors))
        return 0

    def add_combo(self, name, kind):
        self.combinations[name] = []
        return 0

    def set_member(self, name, kind, case, factor):
        self.combinations[name].append((kind, case, factor))
        return 0

    def delete_member(self, name, kind, case):
        self.combinations[name] = [row for row in self.combinations[name] if row[:2] != (kind, case)]
        return 0

    def set_flag(self, name, selected):
        self.flags[name] = selected
        return 0

    def run(self):
        self.events.append("run")
        self.statuses.update({name: 4 for name, selected in self.flags.items() if selected})
        self.locked = True
        return 0

    def save(self, path):
        self.events.append("save")
        return 0

    def reader(self, sap, table, combinations, *, cases):
        if table == "Centers Of Mass And Rigidity":
            return pd.DataFrame([dict(Story=story, Diaphragm="D1", XCM=5 / self.length_m, YCM=4 / self.length_m)
                                 for story in self.stories]), {"restored": True}
        rows = []
        for name in cases:
            if name in ("SPX", "SPY", "SISMOX", "SISMOY"):
                factor = {"SPX": 1, "SPY": .8, "SISMOX": 1.5, "SISMOY": 1.0}[name]
                for story, shear in zip(self.stories, (100, 80, 50, 20)):
                    rows.append(dict(Story=story, OutputCase=name, Location="Bottom", StepType="Max" if name.startswith("SP") else "",
                                     VX=shear * factor / self.force_tf if name.endswith("X") else 0,
                                     VY=shear * factor / self.force_tf if name.endswith("Y") else 0))
            elif name.startswith("CAS_ES_"):
                loads = [row for row in self.DatabaseTables.rows[USER_LOADS] if row["Name"] == name]
                for index, story in enumerate(self.stories):
                    above = [row for row in loads if self.stories.index(row["Story"]) >= index]
                    rows.append(dict(Story=story, OutputCase=name, Location="Bottom", StepType="",
                                     VX=sum(float(row["Fx"]) for row in above), VY=sum(float(row["Fy"]) for row in above)))
        return pd.DataFrame(rows), {"restored": True}


def records_for(snapshot):
    return [dict(id=axis, timestamp="2026-12-25T10:00:00", parametros=dict(sentido=axis, ia=1, ip=1, zona=4,
                 categoria="C", perfil="S2", modelo_etabs=snapshot["model"],
                 cortante_minimo=dict(estado="verificado", cortante_minima_requerida=120 if axis == "X" else 80)))
            for axis in ("X", "Y")]
