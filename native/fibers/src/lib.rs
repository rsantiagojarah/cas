//! Optional numerical extension. All Python/COM/files/reporting stay outside the kernel.
mod root;
mod section;
mod capacity;
mod interaction;
mod interpolation;
use pyo3::{prelude::*, exceptions::PyValueError};
use rayon::prelude::*;
use section::{Kernel, Point, StateTuple};
use capacity::Capacity;
fn value_error(e: String) -> PyErr { PyValueError::new_err(e) }

#[pyfunction]
fn chord_errors(py: Python<'_>, actual: Vec<Point>, segments: Vec<[Point;2]>, center: Point, scales: Point) -> PyResult<Vec<f64>> {
    py.detach(|| interpolation::errors(actual, segments, center, scales)).map_err(value_error)
}

#[pyclass(frozen)]
struct NativeSection { kernel: Kernel }
#[pymethods]
impl NativeSection {
    #[new]
    fn new(triangles: Vec<[Point;3]>, vertices: Vec<Point>, bars: Vec<[f64;4]>,
           fc: f64, fy: f64, es: f64, beta: f64, area: f64) -> PyResult<Self> {
        Ok(Self { kernel: Kernel::new(triangles, vertices, bars, fc, fy, es, beta, area).map_err(value_error)? })
    }
    fn nominal(&self, py: Python<'_>, c: f64, angle: f64) -> PyResult<([f64;3], f64)> {
        if !c.is_finite() || c <= 0.0 || !angle.is_finite() { return Err(PyValueError::new_err("c debe ser positivo y el ángulo finito.")); }
        Ok(py.detach(|| self.kernel.direction(angle).nominal(c)))
    }
    fn state(&self, py: Python<'_>, c: f64, angle: f64, ultimate: bool) -> PyResult<StateTuple> {
        if !c.is_finite() || c <= 0.0 || !angle.is_finite() { return Err(PyValueError::new_err("c debe ser positivo y el ángulo finito.")); }
        Ok(py.detach(|| self.kernel.direction(angle).state(c,ultimate)))
    }
    fn axial(&self, py: Python<'_>, p: f64, angle: f64, ultimate: bool, guess: Option<f64>) -> PyResult<StateTuple> {
        py.detach(|| self.kernel.axial(p,angle,ultimate,guess)).map_err(value_error)
    }
    fn axials(&self, py: Python<'_>, requests: Vec<(f64,f64,bool,Option<f64>)>) -> PyResult<Vec<StateTuple>> {
        py.detach(|| {
            let mut groups = std::collections::BTreeMap::<(u64,bool), Vec<(usize,f64,Option<f64>)>>::new();
            for (i,&(p,a,u,g)) in requests.iter().enumerate() {
                if !a.is_finite() { return Err("Ángulo no finito.".to_string()); }
                groups.entry((a.to_bits(),u)).or_default().push((i,p,g));
            }
            let batches = groups.into_iter().collect::<Vec<_>>().into_par_iter().map(|((a,u),mut points)| {
                points.sort_by(|a,b| a.1.total_cmp(&b.1));
                let direction = self.kernel.direction(f64::from_bits(a));
                let mut seed = None;
                let mut values = Vec::with_capacity(points.len());
                for (index,p,guess) in points {
                    let value = direction.axial(p,u,guess.or(seed))?;
                    seed = value.3.or(seed);
                    values.push((index,value));
                }
                Ok(values)
            }).collect::<Result<Vec<_>,String>>()?;
            let mut result = vec![None;requests.len()];
            for batch in batches { for (index,value) in batch { result[index] = Some(value); } }
            result.into_iter().map(|v| v.ok_or_else(|| "Lote axial incompleto.".to_string())).collect()
        }).map_err(value_error)
    }
    fn capacity(&self, py: Python<'_>, p: f64, m2: f64, m3: f64, ultimate: bool, samples: usize) -> PyResult<Capacity> {
        py.detach(|| self.kernel.capacity(p,m2,m3,ultimate,samples)).map_err(value_error)
    }
    fn capacities(&self, py: Python<'_>, demands: Vec<(f64,f64,f64,bool)>, samples: usize) -> PyResult<Vec<Capacity>> {
        py.detach(|| demands.par_iter().map(|&(p,m2,m3,u)| self.kernel.capacity(p,m2,m3,u,samples))
            .collect::<Result<Vec<_>,_>>()).map_err(value_error)
    }
    fn capacity_results(&self, py: Python<'_>, demands: Vec<(f64,f64,f64,bool)>, samples: usize)
        -> Vec<(Option<Capacity>, Option<String>)> {
        py.detach(|| demands.par_iter().map(|&(p,m2,m3,u)| match self.kernel.capacity(p,m2,m3,u,samples) {
            Ok(value) => (Some(value),None), Err(error) => (None,Some(error))
        }).collect())
    }
}
#[pyclass(frozen)]
struct NativeSurface { surface: interaction::Surface, scales: [f64;3] }
#[pymethods]
impl NativeSurface {
    #[new]
    fn new(triangles: Vec<[[f64;3];3]>, scales: [f64;3]) -> PyResult<Self> {
        if scales.iter().any(|v| !v.is_finite() || *v <= 0.0) { return Err(PyValueError::new_err("Escalas PMM inválidas.")); }
        Ok(Self { surface: interaction::Surface::new(triangles).map_err(value_error)?, scales })
    }
    fn capacity(&self, py: Python<'_>, p: f64, angle: f64) -> PyResult<f64> {
        py.detach(|| self.surface.capacity(p,angle)).map_err(value_error)
    }
    fn ratio(&self, py: Python<'_>, p: f64, m2: f64, m3: f64) -> PyResult<f64> {
        py.detach(|| self.surface.ratio([p,m2,m3],self.scales)).map_err(value_error)
    }
}
#[pymodule]
fn cas_fibers_native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("API_VERSION", 1)?;
    module.add("ALGORITHM_VERSION", "whitney-e060-v1")?;
    module.add_class::<NativeSection>()?;
    module.add_class::<NativeSurface>()?;
    module.add_function(wrap_pyfunction!(chord_errors, module)?)?;
    Ok(())
}
