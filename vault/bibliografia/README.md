# Bibliografía y búsquedas

[Inicio del vault](../README.md)

Empieza por [lecturas por método](lecturas-por-metodo.md) para comparar OncoMorphe con detectores y métodos de seguimiento. Las tablas siguientes conservan por separado la bibliografía citada, los registros de búsqueda y los informes de cada decisión. Los recuentos pertenecen a corpus que se superponen.

## Mastografía

| Catálogo | Contenido |
|---|---|
| [Referencias de la tesis](referencias-mastografia.md) | Las 65 referencias en el orden del Word final, incluidas publicaciones, colecciones, normas y software |
| [Artículos recientes citados](articulos-recientes-mastografia.md) | 25 fichas del suplemento con tema, número de cita y DOI |
| [Búsqueda de mastografía](busqueda-mastografia.md) | 145 registros con su clasificación documentada. 9 en el núcleo, 16 de contexto y 120 fuera del núcleo |
| [Lecturas por método](lecturas-por-metodo.md) | Lecturas para detectar masas, comparar vistas, seguir una lesión y validar el método |

La búsqueda estructurada se realizó el 22 de noviembre de 2026. La actualización dirigida del día 23 añadió literatura para interpretar transferencia, registro, riesgo y lectura asistida. El cierre del 26 sincronizó el número de referencia de los artículos recientes con la entrega. Las búsquedas y decisiones originales están en el suplemento de mastografía. [Ubicación de los archivos fuente](../mapa-de-fuentes.md).

## Revisión hepática

La revisión del antecedente hepático recuperó 1 733 apariciones. Tras eliminar 384 duplicados quedaron **1 349 registros** cribados. Se buscaron 299 textos completos. De estos, 66 quedaron sin recuperar, 97 se excluyeron tras recuperación y 136 fueron incluidos. Los informes pueden compartir cohortes. La revisión documenta informes, y el número de cohortes independientes quedó sin estimación.

| Decisión | Registros |
|---|---:|
| [Informes incluidos](hcc-include.md) | 136 |
| [Exclusiones a texto completo](hcc-exclude.md) | 97 |
| [Textos completos sin recuperar](hcc-not-retrieved.md) | 66 |
| [Exclusiones por título y resumen](hcc-title-exclude.md) | 1 050 |

Las tablas facilitan localizar las publicaciones. El protocolo, las consultas, las justificaciones de cribado, la extracción y las evaluaciones metodológicas completas forman parte del suplemento hepático. Está en la [ruta de entregables](../mapa-de-fuentes.md). Los enlaces de artículo apuntan a sus fuentes y el acceso depende de cada editor.

## Actualizar a partir de las fuentes originales

El [script de catálogos](../herramientas/actualizar-catalogos.py) lee el Word vigente y los CSV de los dos suplementos. Usa la biblioteca estándar de Python. Desde la raíz del espacio de trabajo:

```sh
python3 vault/herramientas/actualizar-catalogos.py
python3 vault/herramientas/actualizar-catalogos.py --check
```

Se necesitan los entregables locales para regenerar. Las notas generadas ya incluyen las fichas para leer o buscar sin esos archivos.
