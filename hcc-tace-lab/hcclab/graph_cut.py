"""Motor compartido de corte binario para bordes en una retícula física.

No aprende histogramas PRE ni interpreta logits POST. Recibe los costos de
cada método y pliega vecinos fijos sin capacidades infinitas. Los seis vecinos
por cara conservan el peso físico V/spacing. El solver cuantiza explícitamente
y limita las capacidades antes de invocar Dinic; el llamador comprueba también
la energía flotante. Ninguna energía representa exactitud anatómica.
"""
from numbers import Real

import numpy as np
from scipy.sparse import coo_array
from scipy.sparse.csgraph import breadth_first_order, maximum_flow


MAX_VOLUME_VOXELS = 64_000_000
MAX_ROI_VOXELS = 4_000_000
MAX_BAND_NODES = 300_000
BASE_CAPACITY_SCALE = 256.0
MAX_TOTAL_CAPACITY = 1_000_000_000


def _number(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError(f'{name} must be finite and numeric.')
    try:
        value = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f'{name} must be finite and numeric.') from error
    if not np.isfinite(value):
        raise ValueError(f'{name} must be finite and numeric.')
    return value


def validate_boundary_inputs(volume, original, spacing, band, valid, *, max_volume_voxels=MAX_VOLUME_VOXELS):
    if (not isinstance(volume, np.ndarray) or volume.ndim != 3 or not all(volume.shape)
            or volume.size > max_volume_voxels or volume.dtype.kind not in 'iuf'
            or volume.dtype.itemsize > 8):
        raise ValueError('HU volume must be a non-empty real 3D array of at most 64 million voxels.')
    if any(not np.isfinite(plane).all() for plane in volume):
        raise ValueError('HU volume contains NaN or infinite values.')
    if (not isinstance(original, np.ndarray) or original.dtype != np.bool_
            or original.shape != volume.shape or not original.any()):
        raise ValueError('Original mask must be a non-empty boolean foreground mask matching the HU volume.')
    if (not isinstance(spacing, (list, tuple, np.ndarray))
            or getattr(spacing, 'ndim', 1) != 1 or len(spacing) != 3):
        raise ValueError('Provide spacing in z, y, x order.')
    spacing = tuple(_number(value, 'Spacing') for value in spacing)
    if min(spacing) <= 0:
        raise ValueError('Spacing must be positive.')
    voxel_volume = float(np.prod(np.asarray(spacing, dtype=np.float64)))
    if not np.isfinite(voxel_volume) or not 0 < voxel_volume < 1e12:
        raise ValueError('Voxel spacing exceeds the supported numeric range.')
    band = _number(band, 'Band width')
    if not 1 <= band <= 5:
        raise ValueError('Boundary band must be between 1 and 5 mm.')
    if valid is not None:
        if not isinstance(valid, np.ndarray) or valid.dtype != np.bool_ or valid.shape != volume.shape:
            raise ValueError('Validity mask must be boolean and match the HU volume.')
        if any(np.any(foreground & ~usable) for foreground, usable in zip(original, valid)):
            raise ValueError('Original foreground includes DICOM padding; verify the source mask before refinement.')
    return spacing, band, voxel_volume


def grid_terms(hu, initial, active, valid, spacing, background, foreground, *,
               smoothness_mm, edge_sigma_hu):
    """Añade pares/fijos a los unaries nuevos del llamador y resta su mínimo.

    background/foreground son arrays de trabajo que esta función modifica;
    las intensidades, máscaras y geometría de entrada permanecen intactas.
    """
    count = int(active.sum())
    ids = np.full(hu.shape, -1, dtype=np.int32)
    ids[active] = np.arange(count, dtype=np.int32)
    voxel_volume = float(np.prod(spacing))
    first, second, weights = [], [], []
    for axis in range(3):
        low = tuple(slice(None, -1) if a == axis else slice(None) for a in range(3))
        high = tuple(slice(1, None) if a == axis else slice(None) for a in range(3))
        used = ((ids[low] >= 0) | (ids[high] >= 0)) & valid[low] & valid[high]
        a, b = ids[low][used], ids[high][used]
        # HU finitos extremadamente alejados pueden saturar delta²; su
        # afinidad límite es cero, sin NaN ni dependencia del dtype de entrada.
        with np.errstate(over='ignore'):
            delta = hu[low][used].astype(np.float64)-hu[high][used].astype(np.float64)
            weight = (smoothness_mm*voxel_volume/spacing[axis]
                      * np.exp(-.5*(delta/edge_sigma_hu)**2))
        both = (a >= 0) & (b >= 0)
        first.append(a[both]); second.append(b[both]); weights.append(weight[both])
        for variable, fixed, fixed_labels in ((a, b, initial[high][used]),
                                              (b, a, initial[low][used])):
            one = (variable >= 0) & (fixed < 0)
            np.add.at(background, variable[one & fixed_labels], weight[one & fixed_labels])
            np.add.at(foreground, variable[one & ~fixed_labels], weight[one & ~fixed_labels])
    # Restar un costo común por nodo no cambia el óptimo y reduce el rango
    # entero. energy_before/after excluyen esa misma constante, documentada.
    common = np.minimum(background, foreground)
    background -= common
    foreground -= common
    return background, foreground, np.concatenate(first), np.concatenate(second), np.concatenate(weights)


def solve_cut(background_cost, foreground_cost, first, second, weights):
    """Fuente=foreground. Capacidades y suma global verificadas antes de int32."""
    size = len(background_cost)
    source, sink = size, size+1
    vertices = np.arange(size, dtype=np.int32)
    rows = np.concatenate((np.full(size, source, dtype=np.int32), vertices, first, second))
    columns = np.concatenate((vertices, np.full(size, sink, dtype=np.int32), second, first))
    costs = np.concatenate((background_cost, foreground_cost, weights, weights))
    if not np.isfinite(costs).all() or np.any(costs < 0):
        raise ValueError('Refinement produced invalid graph costs.')
    total = float(costs.sum())
    if total <= 0:
        raise ValueError('Refinement graph has no positive evidence.')
    # Reservar un entero por arco cubre el error máximo del redondeo.
    scale = min(BASE_CAPACITY_SCALE, (MAX_TOTAL_CAPACITY-len(costs))/total)
    if scale <= 0 or not np.isfinite(scale):
        raise ValueError('Refinement graph exceeds the integer capacity budget.')
    capacities = np.rint(costs*scale).astype(np.int64)
    if capacities.sum(dtype=np.int64) > MAX_TOTAL_CAPACITY or np.any(capacities < 0):
        raise ValueError('Refinement capacities exceed the safe int32 budget.')
    graph = coo_array((capacities.astype(np.int32), (rows, columns)), shape=(size+2, size+2)).tocsr()
    graph.eliminate_zeros()
    graph.sort_indices()
    result = maximum_flow(graph, source, sink, method='dinic')
    # Restar en int64 también protege arcos recíprocos en el grafo residual.
    residual = graph.astype(np.int64)-result.flow.astype(np.int64)
    residual.data = (residual.data > 0).astype(np.int8)
    residual.eliminate_zeros()
    reachable = breadth_first_order(residual, source, directed=True, return_predecessors=False)
    labels = np.zeros(size, dtype=bool)
    labels[reachable[reachable < size]] = True
    return labels, {'capacity_scale': float(scale), 'total_capacity': int(capacities.sum(dtype=np.int64)),
                    'flow_integer': int(result.flow_value), 'graph_nodes': size+2, 'graph_arcs': int(graph.nnz)}


def energy(labels, terms):
    background, foreground, first, second, weights = terms
    return float(np.where(labels, foreground, background).sum()+weights[labels[first] != labels[second]].sum())


def finish_refinement(original, candidate, diagnostics, outcome, reason):
    added, removed, changed = 0, 0, []
    for z, (before, after) in enumerate(zip(original, candidate)):
        plus = int(np.count_nonzero(after & ~before))
        minus = int(np.count_nonzero(before & ~after))
        added += plus; removed += minus
        if plus or minus:
            changed.append(z)
    diagnostics.update(outcome=outcome, reason=reason, added_voxels=added, removed_voxels=removed,
                       changed_slices=changed, voxels=int(np.count_nonzero(candidate)))
    return candidate, diagnostics
