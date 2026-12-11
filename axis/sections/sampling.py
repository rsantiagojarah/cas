"""Muestreo reutilizable de estados exactos, con caché durante el refinamiento."""

import math
from bisect import bisect_left
import numpy as np
from axis.sections.axial import axial_state
from axis.sections.backend import state_result


class SurfaceSampler:
    def __init__(self, engine, ultimate):
        self.engine, self.ultimate = engine, ultimate
        self.cache = {}
        self.curves, self.axial_seed = {}, {}
        self.bounds = (-engine.axial_cap, 0.90 * engine.pt) if ultimate else (-engine.p0, engine.pt)

    def point(self, angle, axial):
        angle = angle % (2 * math.pi)
        key = (round(angle, 12), round(axial, 11))
        if key not in self.cache:
            state = axial_state(self.engine, axial, angle, self.ultimate, c_guess=self._guess(key, axial))
            self._save(key, angle, axial, state)
        return self.cache[key]

    def _guess(self, key, axial):
        curve = self.curves.get(key[0], [])
        position = bisect_left([p for p, _ in curve], axial)
        guess = self.axial_seed.get(key[1])
        if 0 < position < len(curve):
            first, second = curve[position - 1], curve[position]
            fraction = (axial - first[0]) / (second[0] - first[0])
            guess = math.exp((1 - fraction) * math.log(first[1]) + fraction * math.log(second[1]))
        elif guess is None and curve:
            guess = curve[min(position, len(curve) - 1)][1]
        return guess

    def _save(self, key, angle, axial, state):
        p, m2, m3 = state["vector"]
        if abs(p - axial) > 1e-8 * max(1, self.engine.p0, self.engine.pt):
            raise ValueError("El solver axial no conserva el equilibrio requerido.")
        self.cache[key] = dict(angle=math.degrees(angle), p=float(axial), m2=float(m2), m3=float(m3),
                               c_cm=state["c_cm"], phi=state["phi"])
        if state["c_cm"] is not None:
            curve = self.curves.setdefault(key[0], [])
            position = bisect_left([p for p, _ in curve], axial)
            curve.insert(position, (float(axial), state["c_cm"]))
            self.axial_seed[key[1]] = state["c_cm"]

    def preload(self, points):
        if getattr(self.engine, "native", None) is None:
            return
        missing = {}
        for angle, axial in points:
            angle = angle % (2 * math.pi)
            key = (round(angle, 12), round(axial, 11))
            if key not in self.cache:
                missing.setdefault(key, (angle, axial))
        if not missing:
            return
        requests = [(p, a, self.ultimate, self._guess(key, p)) for key, (a, p) in missing.items()]
        values = self.engine.native.axials(requests)
        for (key, (angle, axial)), value in zip(missing.items(), values):
            self._save(key, angle, axial, state_result(value))

    def moment(self, angle, axial):
        point = self.point(angle, axial)
        return np.array([point["m2"], point["m3"]])

    def grid(self, angles, axials):
        points = [self.point(angle, axial) for angle in angles for axial in axials]
        vectors = np.array([[p["p"], p["m2"], p["m3"]] for p in points]).reshape(len(angles), len(axials), 3)
        return points, vectors
