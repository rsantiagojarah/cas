"""Error de capacidad en cortes de la malla; separa error angular y axial."""

import numpy as np
from axis.sections.backend import native_module


def chord_error(actual, segments, center, scales):
    direction = (actual - center) / scales
    length = float(np.linalg.norm(direction))
    values = (np.asarray(segments) - center) / scales
    a, edge = values[:, 0], values[:, 1] - values[:, 0]
    if length < 1e-12:
        return 0.0 if np.max(np.linalg.norm(values, axis=2)) < 1e-10 else float("inf")
    cross = lambda first, second: first[..., 0] * second[..., 1] - first[..., 1] * second[..., 0]
    determinant = cross(direction, edge)
    valid = np.abs(determinant) > 1e-14
    radial = np.divide(cross(a, edge), determinant, out=np.zeros(len(a)), where=valid)
    fraction = np.divide(cross(a, direction), determinant, out=np.zeros(len(a)), where=valid)
    hits = valid & (radial >= 0) & (fraction >= -1e-8) & (fraction <= 1 + 1e-8)
    if np.any(hits):
        return abs(float(radial[hits].min()) - 1)
    fraction = np.clip(np.einsum("ij,ij->i", direction - a, edge) / np.maximum((edge**2).sum(axis=1), 1e-30), 0, 1)
    return float(np.linalg.norm(direction - a - fraction[:, None] * edge, axis=1).min() / length)


def ring_segments(points):
    return np.stack((points, np.roll(points, -1, axis=0)), axis=1)


def chord_errors(actuals, segments, center, scales):
    module = native_module()
    if module is not None:
        return module.chord_errors(np.asarray(actuals).tolist(), np.asarray(segments).tolist(), center.tolist(), scales.tolist())
    return [chord_error(actual, segments, center, scales) for actual in actuals]


def probe_grid(sampler, angles, axials, vectors, tolerance):
    moments = vectors[:, :, 1:]
    scales = np.maximum(np.ptp(moments, axis=(0, 1)), 1e-10)
    bad_angles, bad_axials = set(), set()
    maximum = 0.0
    middles = [(angle + (angles[i + 1] if i + 1 < len(angles) else angles[0] + 2 * np.pi)) / 2 for i, angle in enumerate(angles)]
    for j, axial in enumerate(axials):
        ring = moments[:, j]
        center, segments = ring.mean(axis=0), ring_segments(ring)
        if np.max(np.ptp(ring, axis=0) / scales) < 1e-10:
            continue
        actuals = [sampler.moment(middle, axial) for middle in middles]
        for i, error in enumerate(chord_errors(actuals, segments, center, scales)):
            maximum = max(maximum, error)
            if error > tolerance:
                bad_angles.add(i)
    for j, (lower, upper) in enumerate(zip(axials, axials[1:])):
        axial = (lower + upper) / 2
        actual_ring = np.array([sampler.moment(angle, axial) for angle in angles])
        center = actual_ring.mean(axis=0)
        interpolated = (moments[:, j] + moments[:, j + 1]) / 2
        diagonal = (moments[:, j] + np.roll(moments[:, j + 1], -1, axis=0)) / 2
        facet_ring = np.stack((interpolated, diagonal), axis=1).reshape(-1, 2)
        segments = ring_segments(facet_ring)
        for error in chord_errors(actual_ring, segments, center, scales):
            maximum = max(maximum, error)
            if error > tolerance:
                bad_axials.add(j)
        angular_segments = ring_segments(actual_ring)
        actuals = [sampler.moment(middle, axial) for middle in middles]
        angular_errors = chord_errors(actuals, angular_segments, center, scales)
        facet_errors = chord_errors(actuals, segments, center, scales)
        for i, (angular_error, error) in enumerate(zip(angular_errors, facet_errors)):
            maximum = max(maximum, error, angular_error)
            if angular_error > tolerance:
                bad_angles.add(i)
            if error > tolerance and angular_error <= tolerance:
                bad_axials.add(j)
    return maximum, bad_angles, bad_axials
