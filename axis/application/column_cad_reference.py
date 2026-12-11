"""Vincula la confirmación de ejes a la geometría de concreto, conservando el acero editable."""
import hashlib
import json
from axis.data.json_values import serializable


def confirmed_axes(source, bundle, previous):
    axes = source.get("axes", {})
    confirmation = hashlib.sha256(json.dumps([source["section"], axes], sort_keys=True).encode()).hexdigest()
    if axes.get("confirmed") is not True or bundle.get("error"):
        return False, previous
    geometry = hashlib.sha256(json.dumps(serializable(bundle["definition"]["regions"]), sort_keys=True).encode()).hexdigest()
    if previous and previous.get("confirmation") == confirmation and previous.get("geometry") != geometry:
        return False, previous
    return True, {"confirmation": confirmation, "geometry": geometry}
