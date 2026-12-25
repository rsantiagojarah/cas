"""Adaptador del contrato WallSources; COM permanece en la capa de datos."""

from axis.data.etabs_table_reader import get_table, clear_table_cache
from axis.data.wall_forces import normalize_pier_forces
from axis.data.wall_stories import contact_forces, story_definitions


class EtabsWallSource:
    def reset(self):
        clear_table_cache()

    def forces(self, pier):
        table = normalize_pier_forces(get_table("Pier Forces", log=True), pier)
        return table.to_dict("records"), str(pier).strip()

    def stories(self):
        return story_definitions()

    def contacts(self, pier, stories):
        return contact_forces(pier, stories)
