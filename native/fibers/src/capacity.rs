//! Axial equilibrium and full angular search; no symmetry or absolute moments assumed.
use crate::{root, section::{Kernel, Direction, StateTuple}};
use std::f64::consts::PI;
pub type Capacity = (Option<f64>, Option<f64>, Option<f64>, Option<f64>);

impl Kernel {
    pub fn axial(&self, p: f64, angle: f64, ultimate: bool, guess: Option<f64>) -> Result<StateTuple, String> {
        if !angle.is_finite() { return Err("Axial fuera del dominio de capacidad; no se recorta al diagrama.".into()); }
        self.direction(angle).axial(p, ultimate, guess)
    }
}

impl Direction<'_> {
    pub fn axial(&self, p: f64, ultimate: bool, guess: Option<f64>) -> Result<StateTuple, String> {
        let k = self.kernel;
        let (lower, upper) = if ultimate { (-k.cap, 0.90*k.pt) } else { (-k.p0, k.pt) };
        let tolerance = 1e-9*k.p0.max(k.pt);
        let angle = self.angle;
        if !p.is_finite() || !angle.is_finite() || p < lower-tolerance || p > upper+tolerance {
            return Err("Axial fuera del dominio de capacidad; no se recorta al diagrama.".into());
        }
        if (p-upper).abs() <= tolerance || (!ultimate && (p-lower).abs() <= tolerance) {
            return Ok((k.uniform(p < 0.0, ultimate), k.uniform(p < 0.0, false),
                if p < 0.0 { 0.70 } else { 0.90 }, None, (angle*180.0/PI).rem_euclid(360.0), 0.0));
        }
        let direction = self;
        let depth = direction.depth.max(1.0);
        let minimum = (depth*1e-8).ln(); let maximum = (depth*1e5).ln();
        let mut a = minimum; let mut b = maximum;
        let residual = |v: f64| Ok(direction.state(v.exp(), ultimate).0[0]-p);
        if let Some(c) = guess.filter(|c| c.is_finite() && *c > 0.0) {
            let center = c.ln(); let mut width = 0.02;
            loop {
                a = (center-width).max(minimum).min(maximum);
                b = (center+width).min(maximum).max(minimum);
                if residual(a)?*residual(b)? <= 0.0 || (a == minimum && b == maximum) { break; }
                width *= 2.0;
            }
        }
        let c = root::solve(residual, a, b, 1e-11)?.exp();
        let result = direction.state(c, ultimate);
        if (result.0[0]-p).abs() > 1e-8*k.p0.max(k.pt).max(1.0) {
            return Err("El solver axial no conserva el equilibrio requerido.".into());
        }
        Ok(result)
    }
}
impl Kernel {
    pub fn capacity(&self, p: f64, m2: f64, m3: f64, ultimate: bool, samples: usize) -> Result<Capacity, String> {
        if !p.is_finite() || !m2.is_finite() || !m3.is_finite() || samples < 3 {
            return Err("Demanda o muestreo angular inválidos.".into());
        }
        let magnitude = m2.hypot(m3);
        if magnitude <= 1e-10 { return Ok((None, None, None, None)); }
        let d = [m2/magnitude, m3/magnitude];
        let cross = |angle| {
            let v = self.axial(p, angle, ultimate, None)?.0;
            Ok(v[1]*d[1]-v[2]*d[0])
        };
        let values = (0..=samples).map(|i| cross(i as f64*2.0*PI/samples as f64)).collect::<Result<Vec<_>, String>>()?;
        let mut best: Option<(f64, StateTuple)> = None;
        for i in 0..samples {
            let a = i as f64*2.0*PI/samples as f64;
            let b = (i+1) as f64*2.0*PI/samples as f64;
            let angle = if values[i].abs() < 1e-9 { a }
                else if values[i]*values[i+1] < 0.0 { root::solve(cross, a, b, 1e-9)? }
                else { continue; };
            let state = self.axial(p, angle, ultimate, None)?;
            let value = state.0[1]*d[0]+state.0[2]*d[1];
            if value > 0.0 && best.as_ref().map_or(true, |v| value < v.0) { best = Some((value, state)); }
        }
        best.map(|(moment, state)| (state.3, Some(state.4), Some(moment), Some(state.2)))
            .ok_or_else(|| "Sin solución compatible para el axial y la dirección de ambos momentos.".into())
    }
}
