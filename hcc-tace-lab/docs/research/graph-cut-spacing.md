# Motor compartido y banda física POST

## Cambio y alcance

El 30 de noviembre de 2026 se separó `hcclab.graph_cut` de los modelos de
intensidad PRE y de logits POST. Ambos refinadores comparten validación,
vecinos por cara con área física, plegado de etiquetas fijas, cuantización,
Dinic, evaluación de energía y resumen de cambios. PRE conserva histogramas
HU y prior del original; POST conserva softplus de sus logits. La app mantiene
su banda POST de 2 mm y sus controles espaciales. Las nuevas exportaciones
incluyen el hash del motor compartido.

Se verificó igualdad exacta de máscara (SHA-256 del array) y de **todos los
diagnósticos** en siete comparaciones antes/después: seis pruebas sintéticas
PRE/POST con bandas de 1/2/3 mm y HCC_002 PRE adquisición 1, SEG `Mass`
segmento 2 con banda de 3 mm. Esto verifica la extracción del motor en esas
entradas, no toda posible entrada ni exactitud anatómica.

## Hipótesis experimental

El flag `--include-spacing-band` del runner `experiments.post_boundary` añade
un radio escalar `max(2 mm, dz, dy, dx)`. Con dz=2.5 mm, una banda de 2 mm
deja fijos ciertos centros de extremos axiales; 2.5 mm permite considerarlos.
La distancia sigue siendo euclidiana en la retícula nativa. La regla depende
solo de geometría, se declara antes de observar resultados y no usa volumen
PRE, logits ni una referencia para elegir el radio. No garantiza desplazamiento
de extremos ni preservación topológica. Los radios superiores a 5 mm fallan
explícitamente, sin recortarlos ni remuestrear.

Una prueba sintética de sobreextensión terminal con logits positivos débiles
comprueba la diferencia: la banda de 2.5 mm recupera el contorno conocido,
mientras el centro del extremo permanece fijo con 2 mm. También se comprueban
permutación de ejes, independencia de variantes, persistencia y fallos de
límites. La prueba no representa un paciente.

## Dos ejecuciones locales de desarrollo

Se realizó una inferencia nueva por caso en Windows x86_64, Python 3.12.16,
NumPy 2.5.4, SciPy 1.18.1, SimpleITK 2.5.7 y Torch 2.5.1 en CPU. Los logits y
la máscara cruda de cada ejecución se reutilizaron por separado en las cuatro
bandas. No se reprodujeron los resultados históricos de noviembre ni se usaron
sus máscaras como referencia. El registro se recalculó; las cifras históricas
de otros equipos no son el denominador de esta comparación.

Procedencia de la localización:

| Caso | Adquisición PRE | SEG PRE | Contexto de registro | Adquisición POST |
| --- | --- | --- | --- | --- |
| HCC_006 | 3 | Mass, segmento 2 | Liver, segmento 1 ∪ Mass | 1 |
| HCC_002 | 1 | Mass, segmento 2 | Liver, segmento 1 ∪ Mass | 1 |

Ambas retículas POST tienen espaciado ZYX `[2.5, 0.78125, 0.78125]` mm.
Todas las salidas son candidatas POST **sin revisar**, no DICOM SEG expertas.

| Caso | Vóxeles crudos | Vóxeles con 2 mm | Vóxeles con 2.5 mm | Etiquetas distintas entre 2 y 2.5 mm |
| --- | ---: | ---: | ---: | ---: |
| HCC_006 | 11 455 | 11 332 | 11 332 | 0 |
| HCC_002 | 339 755 | 339 781 | 340 068 | 971 |

Las cuatro bandas de ambos casos completaron los controles de padding, campo
de inferencia y coherencia con la ROI; se verificaron hashes de fuentes CT/SEG
y pesos. El exterior del campo XY permanece sin evaluar. Pasar estos controles
no demuestra correspondencia de lesión ni corrección anatómica. Los 971 cambios
son diferencias entre métodos sobre la misma TC POST, no errores conocidos ni
respuesta al tratamiento. No se comparan energías de grafos de bandas distintas.

**Decisión:** conservar 2 mm como método principal. HCC_006 no cambia y HCC_002
requiere una referencia POST independiente para interpretar sus diferencias.
Ninguna variante se guarda automáticamente en el almacén de candidatas de la app.
El registro deformable y otros modelos neuronales no forman parte de este cambio.

Artefactos locales, fuera de Git:

- `output/graph-cut-refactor/before.json` y `after.json`: igualdad del refinador.
- `output/graph-cut-refactor/HCC006/run-20261130T181206-b266f426/`.
- `output/graph-cut-refactor/HCC002/run-20261130T181405-bf8b63cf/`.

Cada corrida incluye fuentes, selección, hashes ordenados, código, pesos,
versiones, logits, máscaras y controles. `post_boundary-source-at-comparison.py`
conserva junto a estas carpetas los bytes del runner que coinciden con el hash
de ambas corridas. Después solo se completó el inventario
`sensitivity_bands_mm` para incluir también el radio adicional; `band_variants`
ya conservaba la regla y todos los radios de las corridas originales.

## Repetir

Desde `hcc-tace-lab`, seguir el comando de [comparación de bandas](../../experiments/README.md#banda-según-el-espaciado-post)
añadiendo `--include-spacing-band`. Repetir con HCC_006 y HCC_002. El runner
conserva 2 mm como principal, no selecciona ganador y no escribe en anotaciones.
Los resultados permanecen separados de cualquier referencia independiente.

## Verificación final

Con la imagen reconstruida desde el código final se ejecutó:

```sh
docker compose -f hcc-tace-lab/compose.yaml exec -T -e HCC_PILOT_TEST=1 app \
  python -m unittest discover -s tests -v
```

Resultado en Docker/Linux: **331 pruebas en 406.419 s, 326 aprobadas y cinco
omitidas** por dependencias opcionales de figuras. El registro completo está
en `output/graph-cut-refactor/tests-docker.log`. La primera ejecución Docker
se interrumpió al detenerse el motor; se conservó su registro por separado y
se repitió la suite completa. El contenedor final respondió `/health` con
`status=ok` y `catalog_loaded=true`; el SHA-256 de `graph_cut.py` dentro de
la imagen coincidió con el archivo de la rama.

El intento nativo en Windows no pasó: 319 pruebas, tres fallos, 22 errores y
cinco omitidas. Incluyó restricciones de sockets y enlaces, ausencia de módulos
POSIX y aserciones de rutas/permisos. Se conserva en
`output/graph-cut-refactor/tests.log`. La comprobación final corresponde al
entorno Docker/Linux requerido por el proyecto. Las pruebas verifican software,
geometría y procedencia; no establecen exactitud anatómica de las candidatas.
