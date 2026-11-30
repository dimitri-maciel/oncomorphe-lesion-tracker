# Antecedente de tomografía hepática HCC-TACE

[Inicio](README.md) · [Tesis y proyectos](tesis-y-proyectos.md) · [Revisión bibliográfica hepática](bibliografia/README.md#revisión-hepática)

El trabajo inicial de la Maestría exploró la comparación de tomografías de carcinoma hepatocelular antes y después de TACE. Comparte con OncoMorphe el visor paralelo, la lectura DICOM, la procedencia de imágenes y el control de compatibilidad. El servicio local `app` corre en el puerto 8770. [Ejecución en GitHub](https://github.com/dimitri-maciel/oncomorphe-lesion-tracker/blob/main/README.md) · [Colección TCIA](https://www.cancerimagingarchive.net/collection/hcc-tace-seg/).

| Componente | Método y alcance |
|---|---|
| Ingesta y catálogo | Descarga de casos TCIA, separación de paciente, adquisición, fase, serie y etiqueta SEG. Conserva geometría y procedencia de referencia |
| Volumetría inicial | El prototipo NIfTI cuenta vóxeles de las etiquetas seleccionadas y los multiplica por el volumen físico de vóxel usando el determinante de la transformación. Requiere fase compatible y correspondencia confirmada para comparar |
| Máscara PRE | Superposición de segmentación publicada, refinamiento local del borde y edición manual de una copia. El visor conserva el original |
| Candidata POST | Registro rígido, ajuste local centrado en hígado y masa PRE y segmentación de los píxeles POST. También se investigan Efficient MedSAM2, MedSAM axial, bordes y consenso |
| Control de resultados | Revisión de los controles de registro y de la referencia POST independiente. El volumen de una candidata describe el contorno calculado y requiere revisión |
| Visualización | Visor web de cortes, montajes PRE/POST y flujo de anotación y revisión en 3D Slicer |
| Póster y video | Comunicaron el antecedente y el prototipo visual. Los archivos originales están en los entregables locales, fuera de Git |

Las máscaras PRE, las candidatas POST y las referencias expertas se registran por separado. La viabilidad y respuesta al tratamiento requieren referencias propias. Comparar fases o adquirir una máscara de una fecha distinta cambia la interpretación.

El [índice de investigación PRE/POST](https://github.com/dimitri-maciel/oncomorphe-lesion-tracker/blob/main/hcc-tace-lab/docs/research/README.md) enlaza protocolos, modelos, resultados técnicos y decisiones por método. El [mapa de código e informes](mapa-de-fuentes.md) ubica además las pruebas de volumetría, geometría, la demo y la documentación local.
