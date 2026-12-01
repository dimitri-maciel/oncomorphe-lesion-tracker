"""Ajuste experimental 3D de una máscara PRE mediante corte mínimo.

Solo cambian centros de vóxel a distancia física <= b de la clase opuesta.
El núcleo interior y el exterior restante conservan sus etiquetas originales.
No hay registro, remuestreo, uso de POST ni eliminación de componentes pequeñas.

E(L) = sum_i V[-log P_clase(I_i) + (d_i/b)^2 [L_i != M_i]]
       + sum_{i,j} .5 A_ij exp(-.5((I_i-I_j)/20)^2) [L_i != L_j].

V es volumen de vóxel en mm³ y A_ij = V/espaciado_del_eje la cara en mm².
Los histogramas suavizados estiman P(HU|clase). Los pares son los seis vecinos
por cara. Un vecino fijo aporta su costo al unary de la etiqueta opuesta;
no se necesitan capacidades infinitas para mantener las anclas.

Los parámetros son elecciones de ingeniería, no umbrales clínicos validados.
Minimizar esta energía no demuestra mayor exactitud anatómica. Todo resultado
debe conservar la procedencia y quedar pendiente de revisión independiente.

Base: Boykov y Jolly, 2001, doi:10.1109/ICCV.2001.937505.
Motor: scipy.sparse.csgraph.maximum_flow. SciPy 1.18.1 convierte capacidades
a int32 incluso si recibe int64; aquí se cuantizan y verifican explícitamente.
"""
import numpy as np
from scipy import ndimage

from .graph_cut import (
    BASE_CAPACITY_SCALE, MAX_BAND_NODES, MAX_ROI_VOXELS, MAX_TOTAL_CAPACITY,
    MAX_VOLUME_VOXELS, energy, finish_refinement, grid_terms, solve_cut,
    validate_boundary_inputs,
)


HISTOGRAM_MIN_HU = -1024.0
HISTOGRAM_BIN_HU = 8.0
HISTOGRAM_BINS = 512
HISTOGRAM_SIGMA_BINS = 1.0
HISTOGRAM_PSEUDO_PROBABILITY = 1e-6
BACKGROUND_RING_MM = 3.0
MIN_CLASS_SAMPLES = 32
MIN_HISTOGRAM_TV = .05
PRIOR_WEIGHT = 1.0
SMOOTHNESS_MM = .5
EDGE_SIGMA_HU = 20.0


def _crop(original, spacing, band):
    """Acota EDT y modelos a la caja de la máscara más banda y anillo externo."""
    start, stop = [], []
    for axis in range(3):
        occupied = np.flatnonzero(np.any(original, axis=tuple(a for a in range(3) if a != axis)))
        # El límite previo a int evita overflow con espaciados extremadamente pequeños.
        pad = int(min(original.shape[axis], np.ceil((band+BACKGROUND_RING_MM)/spacing[axis])))+1
        start.append(max(0, int(occupied[0])-pad))
        stop.append(min(original.shape[axis], int(occupied[-1])+1+pad))
    shape = tuple(b-a for a, b in zip(start, stop))
    if int(np.prod(shape)) > MAX_ROI_VOXELS:
        raise ValueError('Refinement ROI exceeds four million voxels; use a smaller region or band.')
    return tuple(slice(a, b) for a, b in zip(start, stop)), [start, stop]


def _bins(values):
    # Saturar antes de convertir a entero evita overflow de HU extremos finitos.
    scaled = (np.asarray(values, dtype=np.float64)-HISTOGRAM_MIN_HU)/HISTOGRAM_BIN_HU
    return np.clip(scaled, 0, HISTOGRAM_BINS-1).astype(np.int32)


def _histogram(values):
    histogram = np.bincount(_bins(values), minlength=HISTOGRAM_BINS).astype(np.float64)
    histogram /= histogram.sum()
    histogram = ndimage.gaussian_filter1d(histogram, HISTOGRAM_SIGMA_BINS, mode='nearest')
    histogram += HISTOGRAM_PSEUDO_PROBABILITY
    return histogram/histogram.sum()


def _energy_terms(hu, original, active, valid, distance, spacing, band, foreground, background):
    """Construye costos no negativos y pliega los vecinos fijos en los unaries."""
    original_labels = original[active]
    bin_ids = _bins(hu[active])
    voxel_volume = float(np.prod(spacing))
    background_cost = -np.log(background[bin_ids])*voxel_volume
    foreground_cost = -np.log(foreground[bin_ids])*voxel_volume
    prior = PRIOR_WEIGHT*(distance[active]/band)**2*voxel_volume
    background_cost += prior*original_labels
    foreground_cost += prior*~original_labels
    return grid_terms(hu, original, active, valid, spacing, background_cost, foreground_cost,
                      smoothness_mm=SMOOTHNESS_MM, edge_sigma_hu=EDGE_SIGMA_HU)


def refine_boundary(volume_hu, original_bool, spacing_zyx, band_mm=3, *, valid_mask=None):
    """Propone una copia refinada en la misma grilla [z,y,x], sin tocar fuente.

    Distancias EDT usan centros de vóxel y sampling=[dz,dy,dx], en mm; no
    prometen precisión subvoxel. El radio admitido es 1–5 mm. Se rechazan
    ROI>4M o banda>300000 nodos, sin reducir resolución automáticamente.

    El núcleo EDT>b aporta muestras F; el anillo exterior b<EDT<=b+3 aporta
    B. Histogramas de 512 bins de 8 HU, suavizado sigma=1 bin y pseudoprob
    1e-6. Menos de 32 muestras por clase o TV<.05 devuelve el original como
    copia con outcome='insufficient_contrast'. TV es distancia entre modelos,
    no probabilidad de exactitud. El grafo minimiza una energía cuantizada;
    si aumenta la energía flotante, se conserva el original.

    Los diagnósticos incluyen parámetros, muestras, costos, cambios finales
    contra original y outcome refined/unchanged/insufficient_contrast. El
    llamador debe guardar adquisición, SEG, archivos fuente y versión de código.
    """
    spacing, band, _ = validate_boundary_inputs(volume_hu, original_bool, spacing_zyx, band_mm, valid_mask,
                                                  max_volume_voxels=MAX_VOLUME_VOXELS)
    box, bounds = _crop(original_bool, spacing, band)
    original = original_bool[box]
    hu = volume_hu[box]
    valid = np.ones(original.shape, dtype=bool) if valid_mask is None else valid_mask[box]
    inside = ndimage.distance_transform_edt(original, sampling=spacing)
    outside = ndimage.distance_transform_edt(~original, sampling=spacing)
    distance = np.where(original, inside, outside)
    active = (distance <= band) & valid
    node_count = int(active.sum())
    if node_count > MAX_BAND_NODES:
        raise ValueError('Boundary band exceeds 300000 graph nodes; use a narrower band.')
    foreground_samples = original & (inside > band) & valid
    background_samples = ~original & (outside > band) & (outside <= band+BACKGROUND_RING_MM) & valid
    counts = (int(foreground_samples.sum()), int(background_samples.sum()))
    parameters = {'band_mm': band, 'spacing_zyx_mm': list(spacing), 'connectivity': 6,
                  'background_ring_mm': BACKGROUND_RING_MM, 'histogram_min_hu': HISTOGRAM_MIN_HU,
                  'histogram_bins': HISTOGRAM_BINS, 'histogram_bin_hu': HISTOGRAM_BIN_HU,
                  'histogram_sigma_bins': HISTOGRAM_SIGMA_BINS, 'histogram_pseudoprobability': HISTOGRAM_PSEUDO_PROBABILITY,
                  'min_class_samples': MIN_CLASS_SAMPLES, 'min_histogram_tv': MIN_HISTOGRAM_TV,
                  'prior_weight': PRIOR_WEIGHT, 'smoothness_mm': SMOOTHNESS_MM, 'edge_sigma_hu': EDGE_SIGMA_HU,
                  'base_capacity_scale': BASE_CAPACITY_SCALE, 'max_total_capacity': MAX_TOTAL_CAPACITY,
                  'max_band_nodes': MAX_BAND_NODES, 'max_roi_voxels': MAX_ROI_VOXELS,
                  'max_volume_voxels': MAX_VOLUME_VOXELS, 'solver': 'scipy_maximum_flow_dinic',
                  'capacity_dtype': 'int32', 'distance_convention': 'voxel_center_to_opposite_class'}
    diagnostics = {'method': 'native_band_graph_cut', 'parameters': parameters,
                   'roi_bounds_zyx': bounds, 'band_voxels': node_count,
                   'foreground_samples': counts[0], 'background_samples': counts[1],
                   'histogram_total_variation': None, 'warnings': ['Experimental boundary proposal; expert review is required.']}
    candidate = original_bool.copy()
    if min(counts) < MIN_CLASS_SAMPLES:
        diagnostics['warnings'].append('The band leaves insufficient stable foreground or background samples. Original preserved.')
        return finish_refinement(original_bool, candidate, diagnostics, 'insufficient_contrast', 'insufficient_samples')
    foreground = _histogram(hu[foreground_samples])
    background = _histogram(hu[background_samples])
    tv = .5*float(np.abs(foreground-background).sum())
    diagnostics['histogram_total_variation'] = tv
    if tv < MIN_HISTOGRAM_TV:
        diagnostics['warnings'].append('Foreground and surrounding HU distributions overlap too strongly. Original preserved.')
        return finish_refinement(original_bool, candidate, diagnostics, 'insufficient_contrast', 'similar_hu_distributions')
    if not node_count:
        return finish_refinement(original_bool, candidate, diagnostics, 'unchanged', 'empty_band')
    terms = _energy_terms(hu, original, active, valid, distance, spacing, band, foreground, background)
    labels, graph_info = solve_cut(*terms)
    before, after = energy(original[active], terms), energy(labels, terms)
    diagnostics.update(graph_info, energy_before=before, energy_after=after)
    if after > before+1e-8*max(1.0, abs(before)):
        diagnostics['warnings'].append('Quantized optimization increased the unquantized energy. Original preserved.')
        return finish_refinement(original_bool, candidate, diagnostics, 'unchanged', 'quantization_guard')
    candidate[box][active] = labels
    changed = bool(np.any(labels != original[active]))
    return finish_refinement(original_bool, candidate, diagnostics, 'refined' if changed else 'unchanged',
                   'minimum_cut' if changed else 'original_is_optimal')
