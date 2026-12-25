//! Whitney integration on the same validated triangular fibers as the Python reference.
use std::f64::consts::PI;
pub type Point = [f64; 2];
pub type StateTuple = ([f64; 3], [f64; 3], f64, Option<f64>, f64, f64);

#[derive(Clone)]
pub struct Triangle { pub points: [Point; 3], pub area: f64, pub center: Point }
pub struct Kernel {
    pub triangles: Vec<Triangle>, pub vertices: Vec<Point>, pub bars: Vec<[f64; 4]>,
    pub fc: f64, pub fy: f64, pub es: f64, pub beta: f64, pub area: f64,
    pub p0: f64, pub pt: f64, pub cap: f64,
}
pub struct Direction<'a> {
    pub(crate) kernel: &'a Kernel, normal: Point, projections: Vec<[f64; 3]>,
    bars: Vec<f64>, pub edge: f64, pub depth: f64, balanced: f64, pub angle: f64,
}
fn dot(a: Point, b: Point) -> f64 { a[0] * b[0] + a[1] * b[1] }

impl Kernel {
    pub fn new(triangles: Vec<[Point; 3]>, vertices: Vec<Point>, bars: Vec<[f64; 4]>,
               fc: f64, fy: f64, es: f64, beta: f64, area: f64) -> Result<Self, String> {
        if triangles.is_empty() || vertices.is_empty() || bars.is_empty() ||
            [fc, fy, es, beta, area].iter().any(|v| !v.is_finite() || *v <= 0.0) ||
            vertices.iter().flatten().chain(triangles.iter().flatten().flatten()).any(|v| !v.is_finite()) ||
            bars.iter().any(|b| b.iter().any(|v| !v.is_finite()) || b[2] <= 0.0 || b[3] <= 0.0) {
            return Err("Datos no finitos o geometría vacía en el motor de fibras.".into());
        }
        let triangles = triangles.into_iter().map(|points| {
            let [a, b, c] = points;
            Triangle { points, area: ((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])).abs()/2.0,
                center: [(a[0]+b[0]+c[0])/3.0, (a[1]+b[1]+c[1])/3.0] }
        }).collect::<Vec<_>>();
        if triangles.iter().any(|t| t.area <= 0.0) { return Err("Fibra triangular degenerada.".into()); }
        let steel: f64 = bars.iter().map(|b| b[2]).sum();
        let p0 = (0.85*fc*(area-steel)+fy*steel)/1000.0;
        let pt = fy*steel/1000.0;
        Ok(Self { triangles, vertices, bars, fc, fy, es, beta, area, p0, pt, cap: 0.8*0.70*p0 })
    }
    pub fn uniform(&self, compression: bool, ultimate: bool) -> [f64; 3] {
        let stress = if compression { self.fy - 0.85*self.fc } else { -self.fy };
        let first = self.bars.iter().fold([0.0; 2], |mut v, b| {
            v[0] += stress*b[2]*b[0]; v[1] += stress*b[2]*b[1]; v
        });
        let phi = if !ultimate { 1.0 } else if compression { 0.70 } else { 0.90 };
        [(if compression { -self.p0 } else { self.pt })*phi, -first[1]/100000.0*phi, first[0]/100000.0*phi]
    }
    pub fn direction(&self, angle: f64) -> Direction<'_> {
        let normal = [angle.cos(), angle.sin()];
        let projected = self.vertices.iter().map(|&p| dot(p, normal)).collect::<Vec<_>>();
        let edge = projected.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let depth = edge - projected.iter().copied().fold(f64::INFINITY, f64::min);
        let bars = self.bars.iter().map(|b| dot([b[0], b[1]], normal)).collect::<Vec<_>>();
        let c = 0.003*(edge-bars.iter().copied().fold(f64::INFINITY, f64::min))/(0.003+self.fy/self.es);
        let mut value = Direction { kernel: self, normal, edge, depth, bars, angle, balanced: 0.0,
            projections: self.triangles.iter().map(|t| t.points.map(|p| dot(p, normal))).collect() };
        value.balanced = -value.nominal(c).0[0]*1000.0;
        value
    }
}
impl Direction<'_> {
    pub fn nominal(&self, c: f64) -> ([f64; 3], f64) {
        let k = self.kernel;
        let level = self.edge-k.beta*c;
        let mut concrete = [0.0; 3];
        for (t, p) in k.triangles.iter().zip(&self.projections) {
            let d = p.map(|v| v-level);
            let count = d.iter().filter(|&&v| v >= 0.0).count();
            let full = [t.area, t.area*t.center[0], t.area*t.center[1]];
            if count == 3 { for i in 0..3 { concrete[i] += full[i]; } }
            else if count > 0 {
                let corner = d.iter().position(|&v| (v >= 0.0) == (count == 1)).unwrap();
                let j = (corner+1)%3; let l = (corner+2)%3;
                let first = d[corner]/(d[corner]-d[j]);
                let second = d[corner]/(d[corner]-d[l]);
                let area = t.area*first*second;
                let a = t.points[corner]; let b = t.points[j]; let c = t.points[l];
                let cut = [area, area*(3.0*a[0]+(b[0]-a[0])*first+(c[0]-a[0])*second)/3.0,
                    area*(3.0*a[1]+(b[1]-a[1])*first+(c[1]-a[1])*second)/3.0];
                for i in 0..3 { concrete[i] += if count == 1 { cut[i] } else { full[i]-cut[i] }; }
            }
        }
        let mut steel = [0.0; 3]; let mut tension: f64 = 0.0;
        for (bar, projected) in k.bars.iter().zip(&self.bars) {
            let strain = 0.003*(1.0-(self.edge-projected)/c);
            let force = (k.es*strain).clamp(-k.fy, k.fy)*bar[2];
            tension = tension.max(-strain);
            steel[0] += force; steel[1] += force*bar[0]; steel[2] += force*bar[1];
            let distance = projected-level; let r = bar[3]; let ratio = (distance/r).clamp(-1.0, 1.0);
            let area = r*r*((-ratio).acos()+ratio*(1.0-ratio*ratio).max(0.0).sqrt());
            let first = 2.0/3.0*(r*r-distance*distance).max(0.0).powf(1.5);
            concrete[0] -= area;
            concrete[1] -= area*bar[0]+first*self.normal[0];
            concrete[2] -= area*bar[1]+first*self.normal[1];
        }
        let result = std::array::from_fn::<_, 3, _>(|i| 0.85*k.fc*concrete[i]+steel[i]);
        ([-result[0]/1000.0, -result[2]/100000.0, result[1]/100000.0], tension)
    }
    pub fn state(&self, c: f64, ultimate: bool) -> StateTuple {
        let (nominal, tension) = self.nominal(c);
        let compression = -nominal[0]*1000.0;
        let limit = (0.1*self.kernel.fc*self.kernel.area).min(0.70*self.balanced.max(0.0));
        let phi = if compression <= 0.0 { 0.90 } else if limit <= 0.0 { 0.70 }
            else { (0.90/(1.0+0.20*compression/limit)).max(0.70) };
        (nominal.map(|v| v*if ultimate { phi } else { 1.0 }), nominal, phi, Some(c),
            (self.angle*180.0/PI).rem_euclid(360.0), tension)
    }
}
