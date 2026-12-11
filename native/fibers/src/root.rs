//! Brent-Dekker: interpolation with a bracket-preserving bisection safeguard.
pub fn solve<F>(mut f: F, mut a: f64, mut b: f64, tolerance: f64) -> Result<f64, String>
where F: FnMut(f64) -> Result<f64, String> {
    let mut fa = f(a)?; let mut fb = f(b)?;
    if !fa.is_finite() || !fb.is_finite() || fa * fb > 0.0 {
        return Err("No existe un intervalo finito que encierre la raíz.".into());
    }
    if fa == 0.0 { return Ok(a); }
    if fb == 0.0 { return Ok(b); }
    if fa.abs() < fb.abs() { std::mem::swap(&mut a,&mut b); std::mem::swap(&mut fa,&mut fb); }
    let mut c = a; let mut fc = fa; let mut d = c; let mut bisected = true;
    for _ in 0..100 {
        let epsilon = tolerance + 4.0*f64::EPSILON*b.abs();
        if fb == 0.0 || (b-a).abs() <= epsilon { return Ok(b); }
        let mut s = if fa != fc && fb != fc {
            a*fb*fc/((fa-fb)*(fa-fc)) + b*fa*fc/((fb-fa)*(fb-fc)) + c*fa*fb/((fc-fa)*(fc-fb))
        } else { b-fb*(b-a)/(fb-fa) };
        let boundary = (3.0*a+b)/4.0;
        if !s.is_finite() || s <= boundary.min(b) || s >= boundary.max(b) ||
            (bisected && (s-b).abs() >= (b-c).abs()/2.0) ||
            (!bisected && (s-b).abs() >= (c-d).abs()/2.0) ||
            (bisected && (b-c).abs() < epsilon) || (!bisected && (c-d).abs() < epsilon) {
            s = (a+b)/2.0; bisected = true;
        } else { bisected = false; }
        let fs = f(s)?;
        if !fs.is_finite() { return Err("Residual no finito.".into()); }
        d = c; c = b; fc = fb;
        if fa*fs < 0.0 { b = s; fb = fs; } else { a = s; fa = fs; }
        if fa.abs() < fb.abs() { std::mem::swap(&mut a,&mut b); std::mem::swap(&mut fa,&mut fb); }
    }
    Err("No convergió el equilibrio dentro del límite de iteraciones.".into())
}

#[cfg(test)]
mod tests {
    use super::solve;
    #[test]
    fn roots_preserve_brackets_and_handle_flat_slopes() {
        for target in [0.001_f64, 0.1, 1.0, 10000.0] {
            let root = solve(|x| Ok(x.exp()-target), -30.0, 30.0, 1e-11).unwrap();
            assert!((root-target.ln()).abs() < 1e-9);
        }
        let root = solve(|x| Ok((x-0.5).powi(3)), -1.0, 1.0, 1e-11).unwrap();
        assert!((root-0.5).abs() < 1e-8);
        assert!(solve(|x| Ok(x*x+1.0), -1.0, 1.0, 1e-11).is_err());
    }
}
