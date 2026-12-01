# Algoritmos de mastografía

[Inicio](README.md) · [Resultados](resultados.md) · [Métodos afines en la literatura](bibliografia/lecturas-por-metodo.md)

## Flujo de trabajo

El catálogo identifica modalidad, paciente local, lado, proyección y ronda. El servidor lee DICOM en escala de grises y conserva la relación entre la imagen nativa y las copias de inferencia y visualización. Cada detector genera cajas en la vista analizada. La supresión de duplicados, los umbrales y el límite de marcas determinan qué cajas llegan al visor. El emparejador consume las marcas de ambas fechas y aplica los controles de [seguimiento](seguimiento.md).

| Método | Qué hace | Estado |
|---|---|---|
| Contraste clásico | Busca respuestas locales mediante diferencias de gaussianas en varias escalas dentro del tejido y suprime máximos vecinos | Línea base del visor |
| CNN local `mass-center-cnn-v1` | Predice centros y tamaños de cajas. La inferencia usa ONNX | Comparador local del visor |
| Digital Eye | Usa YOLO11s de un modelo publicado, exportado a ONNX para la aplicación | Detector experimental del visor cuando está el artefacto verificado. [Artículo](https://doi.org/10.1007/s11760-024-03737-6) · [Pesos publicados](https://github.com/cbddobvyz/digitaleye-mammography/releases/tag/shared-models.v2) |
| Digital Eye + verificador CC | Reordena propuestas de varias escalas en CC y conserva la capacidad original por imagen. MLO mantiene la política original | Opción experimental del visor con archivos verificados |
| Híbrido de especialistas CC/MLO | Usa un clasificador de árboles para volver a puntuar el banco ampliado y aplica reglas distintas de priorización y capacidad fija para cada proyección | Candidato de investigación elegido tras revisar la regresión histórica |
| Rescate anclado y filtros externos | Conservan detecciones protegidas y admiten propuestas adicionales mediante puntuación, geometría o contexto | Experimentos en CBIS-DDSM, MIAS y CDD-CESM. Registrar método, umbral, cohorte y vistas al citar resultados |
| Emparejador longitudinal | Usa distancia del centro en el tejido, correlación de parches normalizados, mejor candidato mutuo y margen frente al segundo | Búsqueda de una correspondencia candidata con opción de abstenerse |

La [comparación local del modelo original de Digital Eye](../hcc-tace-lab/docs/research/digital-eye-comparison.md)
lo adoptó como predeterminado de investigación para Chipre cuando sus
artefactos están verificados. Localizó 92/228 regiones compatibles frente
a 39/228 del contraste clásico a IoU ≥ 0,50, con 237 frente a 1 425 marcas
sin coincidencia. Son cifras de la colección completa de desarrollo y un
protocolo distinto de la partición histórica de 20 pacientes. La ganancia
no acredita identidad entre fechas ni validación clínica independiente.

La [evaluación externa congelada en INbreast](../hcc-tace-lab/docs/research/independent-validation-inbreast.md)
localizó 93/113 regiones Mass con Digital Eye y 12/113 con contraste, a
IoU ≥ 0,50, en 339 imágenes elegibles de 99 pacientes. Hubo 135 frente
a 1 619 propuestas sin coincidencia. Digital Eye ganó 86 referencias y
perdió cinco; la diferencia de fracción localizada fue de 71,68 puntos
porcentuales (IC del 95 % por paciente: 60,26 a 82,72). No se ajustaron
parámetros con esta cohorte. Las exclusiones de referencia y el alcance
de independencia están documentados; no es una validación diagnóstica.

ONNX es el formato de ejecución tanto de la CNN local como del YOLO de Digital Eye. Para comparar métodos usar sus nombres completos y el mismo conjunto de imágenes.

## Qué se probó para recuperar omisiones

- **Proponer más cajas.** Imagen completa, reflejo, región mamaria, recortes solapados, CLAHE y contraste local. Las cajas regresan a la geometría de origen antes de combinarse. El banco ampliado cubrió 22 de 24 omisiones del verificador CC en el análisis histórico, antes de aplicar selección.
- **Seleccionar mejor.** Calibración de puntuaciones, afinamiento con casos difíciles, combinación de modelos, verificación por textura y características de parche, árboles potenciados y Extra Trees, priorización por vista y presupuesto de marcas. El híbrido histórico añadió dos coincidencias y conservó las 14 previas.
- **Refinar geometría.** Se probaron regresión de desplazamiento y tamaño y consenso entre recortes. La prueba de desarrollo no encontró una regla que mejorara ambos conjuntos sin perder referencias ya detectadas.
- **Compartir capacidad entre vistas.** La compuerta MLO → CC encontró un único intercambio ideal en validación de Chipre con anotaciones conocidas. Se cerró esta hipótesis para Chipre. [Resumen de la auditoría](resultados.md).

Al evaluar una variante, separar referencias **sin propuesta elegible**, propuestas **no seleccionadas** y cajas emitidas **cuyo IoU no alcanza el umbral**. La primera requiere cambiar cómo se generan cajas. Las otras orientan a puntuación, supresión o geometría. Revisar referencias retenidas, nuevas y perdidas junto con marcas por imagen.
