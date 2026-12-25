//! Queries on the original PMM triangles; preserves nonconvexity and ETABS signs.
pub struct Surface { triangles: Vec<[[f64; 3]; 3]>, scaled: Vec<[[f64; 3]; 3]>, bounds: (f64, f64) }
fn cross2(a: [f64; 2], b: [f64; 2]) -> f64 { a[0]*b[1]-a[1]*b[0] }
fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
}
fn sub(a: [f64; 3], b: [f64; 3]) -> [f64; 3] { std::array::from_fn(|i| a[i]-b[i]) }
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 { a.iter().zip(b).map(|(x,y)| x*y).sum() }
impl Surface {
    pub fn new(triangles: Vec<[[f64; 3]; 3]>) -> Result<Self, String> {
        if triangles.is_empty() || triangles.iter().flatten().flatten().any(|v| !v.is_finite()) {
            return Err("Malla PMM vacía o no finita.".into());
        }
        let scales = std::array::from_fn::<_, 3, _>(|i|
            triangles.iter().flatten().map(|v| v[i].abs()).fold(0.0, f64::max));
        if scales.iter().any(|v| *v < 1e-12) { return Err("La superficie debe cubrir P y ambas direcciones de momento.".into()); }
        let bounds = (triangles.iter().flatten().map(|v| v[0]).fold(f64::INFINITY, f64::min),
            triangles.iter().flatten().map(|v| v[0]).fold(f64::NEG_INFINITY, f64::max));
        let scaled = triangles.iter().map(|t| t.map(|v| std::array::from_fn(|i| v[i]/scales[i]))).collect();
        Ok(Self { triangles, scaled, bounds })
    }
    pub fn capacity(&self, p: f64, angle: f64) -> Result<f64, String> {
        if !p.is_finite() || !angle.is_finite() { return Err("P y dirección deben ser finitos.".into()); }
        if p < self.bounds.0 || p > self.bounds.1 { return Err("Carga axial fuera del dominio de la superficie; no se recorta.".into()); }
        let direction = [angle.to_radians().sin(), angle.to_radians().cos()];
        let mut best: Option<f64> = None;
        let mut segment = |a: [f64; 2], b: [f64; 2]| {
            let edge = [b[0]-a[0], b[1]-a[1]];
            let det = cross2(direction, edge);
            if det.abs() < 1e-12 {
                for v in [a,b] { if cross2(direction,v).abs() < 1e-9 {
                    let value = v[0]*direction[0]+v[1]*direction[1];
                    best = Some(best.map_or(value, |old| old.max(value)));
                }}
            } else {
                let distance = cross2(a,edge)/det;
                let fraction = cross2(a,direction)/det;
                if distance >= -1e-9 && (-1e-9..=1.0+1e-9).contains(&fraction) {
                    best = Some(best.map_or(distance.max(0.0), |old| old.max(distance.max(0.0))));
                }
            }
        };
        for tri in &self.triangles {
            if tri.iter().all(|v| v[0] < p-1e-9) || tri.iter().all(|v| v[0] > p+1e-9) { continue; }
            let mut vertices: Vec<[f64;2]> = Vec::with_capacity(3);
            for i in 0..3 {
                let a = tri[i]; let b = tri[(i+1)%3]; let da = a[0]-p; let db = b[0]-p;
                let mut add = |v: [f64;2]| { if !vertices.iter().any(|x| (x[0]-v[0]).hypot(x[1]-v[1]) < 1e-9) { vertices.push(v); } };
                if da.abs() < 1e-9 { add([a[1],a[2]]); }
                if da*db < 0.0 { add([a[1]+(b[1]-a[1])*(-da/(db-da)), a[2]+(b[2]-a[2])*(-da/(db-da))]); }
            }
            if vertices.len() == 2 { segment(vertices[0],vertices[1]); }
            else if vertices.len() == 3 { for i in 0..3 { segment(vertices[i],vertices[(i+1)%3]); } }
        }
        best.or_else(|| self.triangles.iter().flatten().any(|v|
            (v[0]-p).abs() < 1e-9 && v[1].hypot(v[2]) < 1e-9).then_some(0.0))
            .ok_or_else(|| "Dirección no cubierta por el corte de la superficie.".into())
    }
    pub fn ratio(&self, demand: [f64;3], scales: [f64;3]) -> Result<f64, String> {
        if demand.iter().any(|v| !v.is_finite()) { return Err("Demanda PMM no finita.".into()); }
        if demand[0] < self.bounds.0-1e-4 || demand[0] > self.bounds.1+1e-4 { return Ok(f64::INFINITY); }
        if demand.iter().all(|v| *v == 0.0) { return Ok(0.0); }
        let d = std::array::from_fn(|i| demand[i]/scales[i]);
        let mut closest = f64::INFINITY;
        for tri in &self.scaled {
            let a = tri[0]; let e1 = sub(tri[1],a); let e2 = sub(tri[2],a);
            let h = cross(d,e2); let det = dot(e1,h);
            if det.abs() <= 1e-12 { continue; }
            let s = a.map(|v| -v); let q = cross(s,e1);
            let u = dot(s,h)/det; let v = dot(d,q)/det; let t = dot(e2,q)/det;
            if u >= -1e-9 && v >= -1e-9 && u+v <= 1.0+1e-9 && t > 1e-10 { closest = closest.min(t); }
        }
        if closest.is_finite() { Ok(1.0/closest) } else { Err("No se encontró intersección: comprobación indeterminada.".into()) }
    }
}
