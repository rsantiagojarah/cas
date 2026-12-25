//! Independent refinement probes against the same segment rings used by Python.
use crate::section::Point;
fn cross(a: Point, b: Point) -> f64 { a[0]*b[1]-a[1]*b[0] }
pub fn errors(actual: Vec<Point>, segments: Vec<[Point;2]>, center: Point, scales: Point) -> Result<Vec<f64>, String> {
    if segments.is_empty() || scales.iter().any(|v| !v.is_finite() || *v <= 0.0) ||
        actual.iter().flatten().chain(segments.iter().flatten().flatten()).chain(center.iter()).any(|v| !v.is_finite()) {
        return Err("Sondas de interpolación inválidas.".into());
    }
    let normalized = segments.iter().map(|s| s.map(|v| [(v[0]-center[0])/scales[0], (v[1]-center[1])/scales[1]]))
        .collect::<Vec<_>>();
    Ok(actual.iter().map(|point| {
        let direction = [(point[0]-center[0])/scales[0], (point[1]-center[1])/scales[1]];
        let length = direction[0].hypot(direction[1]);
        if length < 1e-12 {
            return if normalized.iter().flatten().map(|v| v[0].hypot(v[1])).fold(0.0, f64::max) < 1e-10 { 0.0 }
                else { f64::INFINITY };
        }
        let mut hit = f64::INFINITY; let mut distance = f64::INFINITY;
        for &[a,b] in &normalized {
            let edge = [b[0]-a[0], b[1]-a[1]];
            let determinant = cross(direction,edge);
            if determinant.abs() > 1e-14 {
                let radial = cross(a,edge)/determinant;
                let fraction = cross(a,direction)/determinant;
                if radial >= 0.0 && (-1e-8..=1.0+1e-8).contains(&fraction) { hit = hit.min(radial); }
            }
            let fraction = (((direction[0]-a[0])*edge[0]+(direction[1]-a[1])*edge[1]) /
                (edge[0]*edge[0]+edge[1]*edge[1]).max(1e-30)).clamp(0.0,1.0);
            distance = distance.min((direction[0]-a[0]-fraction*edge[0]).hypot(direction[1]-a[1]-fraction*edge[1]));
        }
        if hit.is_finite() { (hit-1.0).abs() } else { distance/length }
    }).collect())
}
