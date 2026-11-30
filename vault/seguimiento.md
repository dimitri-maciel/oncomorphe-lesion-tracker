# Identidad de lesión y seguimiento

[Inicio](README.md) · [Datos y acceso](datos.md)

El emparejador de OncoMorphe puntúa la proximidad en coordenadas de tejido y la similitud de parches. Usa correspondencia mutua y un margen respecto a la alternativa. Puede abstenerse. Las referencias de Chipre permiten auditar la localización por vista y la plausibilidad del emparejamiento. Las cajas o contornos de una imagen no acreditan por sí solos que la lesión observada en otra fecha sea la misma.

| Pregunta | Unidad y evidencia requerida |
|---|---|
| ¿Se localizó la lesión? | Una anotación por referencia en una imagen, sistema de coordenadas verificado y una coincidencia con IoU preespecificado |
| ¿CC y MLO muestran la misma lesión? | Dos anotaciones enlazadas dentro de un examen, misma paciente y lateralidad. Se deben poder distinguir repeticiones de una proyección |
| ¿Dos rondas muestran la misma lesión? | Dos anotaciones enlazadas de la misma paciente y lateralidad en exámenes con distinta fecha de adquisición. Comparar la misma proyección para evaluar las dos fechas |
| ¿Cambió el tamaño aparente? | Identidad acreditada, geometría y espaciado calibrados en ambas imágenes y referencia dimensional. Registrar compresión y posicionamiento |

El ancho proyectado se calcula a partir de la extensión horizontal en píxeles y el espaciado de columna. El alto usa la extensión vertical y el espaciado de fila. La salida es actual menos previo. Cambios de compresión, ángulo y posicionamiento afectan ambas dimensiones. Las medidas pertenecen al plano y a la proyección documentados. [Estándar de espaciado DICOM](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_10.7.html).

## Estado de los recursos de identidad

- **Chipre.** Se inventariaron 200 pares de misma vista y lado. Solo tres tenían fechas DICOM en ambas imágenes y se usó el orden publicado para las rondas. El conjunto histórico aportó dos pares compatibles con una referencia utilizable según la regla exploratoria. Su identidad longitudinal quedó abierta.
- **MammoTracker.** Los dos CSV locales vinculan cajas con etiqueta de lesión dentro del caso. El agregado de 839 grupos produjo 23 440 combinaciones no dirigidas de imágenes con etiqueta compartida. El estudio reportó 20 426 pares con su propia selección. En la auditoría local quedaron **0 pares de misma ronda y 0 entre fechas acreditados**. Para clasificarlos hace falta la tabla de imágenes EMBED, enlazada mediante `anon_dicom_path` con `anon_dicom_path_ID` y contrastada por `empi_anon`. Debe aportar `acc_anon`, `study_date_anon` de adquisición, `ImageLateralityFinal` y `ViewPosition`. Para medir en DICOM se valida la transformación de las cajas orientadas a la derecha. [Artículo](https://papers.miccai.org/miccai-2025/paper/4723_paper.pdf#page=6) · [Metadatos EMBED](https://docs.hitilab.com/docs/datasets/embed/structure).
- **BCDR-D01.** El custodio anunció disponibilidad CC y MLO para las lesiones de la edición actualizada. La publicación original describe 79 lesiones. Para contar pares de la misma ronda se necesita el catálogo autorizado de imágenes y contornos de la misma edición, con una clave común de lesión dentro del estudio. Para fechas distintas hace falta una clave persistente entre estudios o una tabla de correspondencia curada. La auditoría local acreditó **0 pares** porque esos CSV no se localizaron. [Lanzamiento](https://ceta-ciemat.es/comunicaci%C3%B3n/sala-de-prensa/noticias/193-liberado-un-nuevo-conjunto-de-casos-de-pacientes-en-el-breast-cancer-digital-repository.html) · [Actualización](https://ceta-ciemat.es/comunicaci%C3%B3n/sala-de-prensa/noticias/214-m%C3%A1s-datos-en-el-repositorio-digital-de-c%C3%A1ncer-de-mama.html).
- **CSAW-CC.** Incluye anotaciones de tumor a nivel de píxel. Algunos estudios previos solo tienen un punto con la ubicación estimada. Para una prueba dimensional se requiere verificar el subconjunto con contornos enlazados en ambas fechas. [Catálogo y condiciones](https://doi.org/10.5878/45vm-t798).

Los ceros describen evidencia acreditada con los insumos disponibles. El número de pares elegibles sigue indeterminado.

## Campos de un futuro manifiesto

| Campos propuestos | Qué se comprueba |
|---|---|
| `source_dataset`, `source_release` | Procedencia y límite de cada identificador |
| `patient_key`, `exam_key`, `acquisition_date`, `round_key` | Paciente, examen, fecha de adquisición y agrupación por ronda si la fuente la define |
| `image_key`, `laterality`, `view`, `image_type`, `special_view` | Imagen única, lado y proyección elegible |
| `annotation_key`, `finding_type`, `geometry`, `coordinate_frame` | Una anotación por ROI, forma y espacio de coordenadas |
| `lesion_key`, `lesion_key_scope` | El ámbito de la lesión abarca estudio, caso o exámenes múltiples según el diccionario |
| `linked_annotation_keys`, `identity_evidence`, `identity_status` | Enlace entre anotaciones, procedencia y estado confirmado, ambiguo o sin evidencia suficiente |

Primero confirmar las uniones por imagen y conservar ambigüedades. Después contar pares por tipo, verificar separación por paciente y fijar el protocolo. Medir por separado la asociación partiendo de la referencia anotada y la asociación partiendo del detector, con controles sin contrapartida para estimar abstención.
