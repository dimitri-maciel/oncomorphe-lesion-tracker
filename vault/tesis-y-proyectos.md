# Tesis y proyectos de la maestría

[Inicio](README.md)

La tesis vigente propone un flujo de tres pasos. Primero se localiza una posible masa en la mastografía actual. Después se busca una región candidata en una imagen anterior de la misma paciente, mama y proyección. Finalmente, si hay una correspondencia candidata y espaciado válido en las dos imágenes, el visor calcula el cambio aparente de ancho y alto en la proyección. Cada paso tiene su propia pregunta y su propia referencia.

| Línea | Qué aporta | Estado |
|---|---|---|
| Localización de masas 2D | Detector de contraste, CNN local y Digital Eye. Los experimentos examinan qué se propone, selecciona y muestra | Línea vigente. Comparadores y resultados en [algoritmos](algoritmos-mastografia.md) y [validación](resultados.md) |
| Seguimiento de masas | Control de adquisición, emparejamiento por proyección y abstención cuando falta evidencia | Comparación técnica exploratoria. [Requisitos para validar identidad](seguimiento.md) |
| Aplicación OncoMorphe | Catálogo y lectura DICOM, comparación en paralelo, anotaciones publicadas y exportación local | Servicio de mastografía `mammography`, puerto 8771. [Preparación](colaborar.md) |
| TC hepática HCC-TACE | Segmentación PRE/POST, control de geometría, registro, volumetría y revisión en 3D Slicer | Antecedente de ingeniería, con métricas propias. [Recorrido](hcc-tace.md) |
| Póster y video | Exponen el antecedente hepático y la evolución del prototipo | Entregables de presentación. No se usan como evidencia nueva de mastografía |
| Prácticas de la materia | Interrupciones y adquisición | Material docente separado del código de investigación |

## Cómo leer el manuscrito

El capítulo 1 ubica el problema, objetivos y alcance. El capítulo 2 separa el marco teórico del estado del arte. El capítulo 3 describe los métodos, las cohortes, la evaluación y sus límites. Los apéndices documentan materiales y declaraciones del cierre formal. El [catálogo de referencias numeradas](bibliografia/referencias-mastografia.md) sigue el orden bibliográfico del manuscrito.

La entrega vigente se identifica como `Tesis_Dimitri_Maciel_OncoMorphe_Mastografia` en PDF y Word, con `Suplemento_OncoMorphe_Mastografia` para los archivos de reproducción. El suplemento incluye manifiestos, filtros, evaluación externa, refinamiento y seguimiento. La entrega formal del 26 de noviembre de 2026 es una versión fechada. Los resultados experimentales posteriores se registran en [Resultados y validación](resultados.md).

En el equipo de trabajo los entregables están en `output/thesis/`. Las fichas de proyectos y entregas están en `output/maestria/`. Esas carpetas son locales y quedan fuera de Git. Los archivos de portada y las entregas con el nombre `Entrega_Final` o `Capitulo_3` en esa carpeta corresponden a la línea hepática anterior. El [mapa de fuentes](mapa-de-fuentes.md) indica dónde ubicar capítulos, suplemento, código y documentación según el tipo de copia.
