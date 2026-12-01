# Mapa de código, informes y entregables

[Inicio](README.md) · [Guía del colaborador](colaborar.md)

Las rutas de esta nota se interpretan desde la raíz del repositorio o del espacio de trabajo. Las rutas de la tabla de implementación enlazan el código publicado cuando está disponible e indican los componentes que siguen en desarrollo. Abrir `vault/` en Obsidian conserva la navegación entre notas.

## Implementación

| Parte | Ruta en el código | Responsabilidad |
|---|---|---|
| Puesta en marcha | [compose.yaml](../hcc-tace-lab/compose.yaml) | Servicios, puerto y montaje de datos |
| Catálogo y acceso | [datasets.py](../hcc-tace-lab/hcclab/mammography/datasets.py), [catalog.py](../hcc-tace-lab/hcclab/mammography/catalog.py), [references.py](../hcc-tace-lab/hcclab/mammography/references.py) | Ingesta local, procedencia y referencia de detección |
| Imagen | `hcc-tace-lab/hcclab/mammography/{pixels,neural_input}.py` | Lectura DICOM, escala de grises y coordenadas de inferencia |
| Detección | `hcc-tace-lab/hcclab/mammography/{analysis,neural_model,neural_inference,digital_eye,cc_refinement,quality_tree}.py` | Contraste, CNN, inferencia ONNX y ordenamiento de propuestas |
| Seguimiento | `hcc-tace-lab/hcclab/mammography/analysis.py` y `hcc-tace-lab/experiments/mammography/longitudinal_*.py` | Evaluación de referencia, inferencia, abstención y cambio proyectado |
| API y navegador | [Servidor](../hcc-tace-lab/hcclab/mammography/server.py), [interfaz](../hcc-tace-lab/web/mammography/), [cargador compartido](../hcc-tace-lab/web/frame-loader.js) | Endpoints, paneles, controles y exportación |
| Evaluación | [benchmark.py](../hcc-tace-lab/hcclab/mammography/benchmark.py), `hcc-tace-lab/experiments/mammography/scoring.py` en desarrollo | IoU, coincidencias uno a uno, FROC e incertidumbre |
| Evaluación externa INbreast | [Adaptador de fuente](../hcc-tace-lab/hcclab/mammography/inbreast.py), [auditoría y ejecución](../hcc-tace-lab/hcclab/mammography/external_validation.py), [informe](../hcc-tace-lab/docs/research/independent-validation-inbreast.md) | Geometría nativa, exclusiones anteriores a predicciones, control de solapamiento y comparación congelada por paciente |
| Investigación | `hcc-tace-lab/experiments/mammography/` en la copia de desarrollo | Scripts de cohortes, entrenamiento, transferencia, filtros, omisiones y evaluación externa |
| Entornos | [Dependencias del visor](../hcc-tace-lab/requirements-mammography.txt) y requisitos de entrenamiento y transferencia en desarrollo | Entornos separados |
| HCC-TACE | `hcc-tace-lab/hcclab/`, `hcc-tace-lab/web/`, `hcc-tace-lab/experiments/` | CT, registro, segmentación, máscara y evaluación. [README público](https://github.com/dimitri-maciel/oncomorphe-lesion-tracker/blob/main/hcc-tace-lab/README.md) |
| Primeros prototipos de TC | `tesis_prototipo/`, `tesis_ui/` | Volumetría NIfTI y demostración con geometría sintética |

Los nombres entre llaves representan archivos separados. Las rutas con asterisco indican una familia de archivos.

## Entregables y recursos

| Material | Ruta o ubicación |
|---|---|
| Manuscrito vigente de mastografía | `output/thesis/Tesis_Dimitri_Maciel_OncoMorphe_Mastografia.pdf` y `.docx` |
| Suplemento de mastografía | `output/thesis/Suplemento_OncoMorphe_Mastografia/` y archivo ZIP de entrega |
| Fuentes de capítulos y ensamblado | `tmp/tesis-entrega-cap3/tesis/`. El respaldo de cierre formal está en `tmp/cierre-formal-mastografia/respaldo/` |
| Revisión hepática y datos de cribado | `output/thesis/Revision_sistematica_OncoMorphe_Suplemento/` |
| Póster y video | Documentación en `output/maestria/agentes/poster-y-video.md` y entregables en `output/video/` |
| Prácticas | `practica-4-interrupciones/` y `practica-5-adquisicion/` |
| Seguimiento de proyectos y pendientes | `output/maestria/README.md` y `output/maestria/cola-validacion-oncomorphe.md` |
| Investigación hepática por método | [Índice público de investigación](https://github.com/dimitri-maciel/oncomorphe-lesion-tracker/blob/main/hcc-tace-lab/docs/research/README.md) |
| Última auditoría de intercambio CC/MLO | `tmp/mammo-exam-exchange-gate/auditoria-politica-emparejamiento.md` |
| Auditoría de identidad MammoTracker y BCDR-D01 | `tmp/mammo-identity-metadata-audit/informe.md` |

Las rutas bajo `tmp/` y `output/` dependen del espacio de trabajo de la Maestría. Los informes experimentales detallados pueden remitir a manifiestos congelados, pesos o predicciones que se administran aparte. Los [resultados](resultados.md) y [criterios de identidad](seguimiento.md) del vault recogen los agregados y los supuestos para que la lectura pueda empezar sin esas carpetas.

## Catálogo de informes de mastografía en desarrollo

| Informe | Ruta en desarrollo |
|---|---|
| Rescate de candidatos de Digital Eye con protección por puntuación | `hcc-tace-lab/docs/mammography-anchored-rescue.md` |
| Reincorporación de recuadros del rescate | `hcc-tace-lab/docs/mammography-anchored-restoration.md` |
| Refinamiento neuronal de recuadros en mastografía | `hcc-tace-lab/docs/mammography-box-refinement.md` |
| Adaptación de Digital Eye y fuentes para seguimiento | `hcc-tace-lab/docs/mammography-cyprus-adaptation.md` |
| Verificación de propuestas de Digital Eye en Chipre | `hcc-tace-lab/docs/mammography-cyprus-verifier.md` |
| Auditoría de omisiones y comparación externa de los entrenamientos | `hcc-tace-lab/docs/mammography-external-hard-examples.md` |
| Reincorporación de recuadros en una colección MLO externa | `hcc-tace-lab/docs/mammography-external-restoration.md` |
| Afinamiento de Digital Eye en mastografía 2D | `hcc-tace-lab/docs/mammography-finetune.md` |
| Combinación del rescate anclado y el reordenamiento de imagen completa | `hcc-tace-lab/docs/mammography-fusion-ranking.md` |
| Entrenamiento de Digital Eye con casos difíciles | `hcc-tace-lab/docs/mammography-hard-examples.md` |
| Evaluación del seguimiento entre dos rondas de mastografía | `hcc-tace-lab/docs/mammography-longitudinal-validation.md` |
| Filtro de marcas tras el ajuste de la regresión | `hcc-tace-lab/docs/mammography-mark-filter.md` |
| Detector neuronal de masas en mastografía | `hcc-tace-lab/docs/mammography-neural.md` |
| Recuperación de omisiones en Digital Eye | `hcc-tace-lab/docs/mammography-omission-recovery.md` |
| Priorización neuronal de candidatos en mastografía | `hcc-tace-lab/docs/mammography-proposal-ranking.md` |
| Auditoría de omisiones y refinamiento de Digital Eye | `hcc-tace-lab/docs/mammography-refinement.md` |
| Admisión selectiva de recuadros con regresión | `hcc-tace-lab/docs/mammography-selective-regression.md` |
| Mejora de Digital Eye con verificación CC y conservación de detecciones | `hcc-tace-lab/docs/mammography-sustained-search.md` |
| Reincorporación de masas y seguimiento en mastografía | `hcc-tace-lab/docs/mammography-three-steps.md` |
| Rescate de masas mediante búsqueda ampliada y recortes | `hcc-tace-lab/docs/mammography-tile-assisted-rescue.md` |
| Prueba externa de detección de masas | `hcc-tace-lab/docs/mammography-transfer.md` |
| Digital Eye en el visor y comparación con la CNN local | `hcc-tace-lab/docs/mammography-viewer-digital-eye.md` |
| Mastografía digital y comparación temporal | `hcc-tace-lab/docs/mammography.md` |

## Protocolos del suplemento de mastografía

Rutas relativas a la carpeta del suplemento.

- `admision_selectiva/protocolo_y_resultados.md`.
- `ajuste_digital_eye_TOMPEI_CMMD/fuentes_de_adquisicion.md`, `ajuste_digital_eye_TOMPEI_CMMD/protocolo_y_resultados.md`.
- `casos_dificiles_Digital_Eye/metodo_y_hallazgos.md`, `casos_dificiles_Digital_Eye/protocolo_y_resultados.md`.
- `combinacion_de_puntuaciones/protocolo_y_resultados.md`.
- `comparacion_externa_CBIS_DDSM/metodo_y_hallazgos.md`, `comparacion_externa_CBIS_DDSM/protocolo_y_resultados.md`.
- `filtro_de_marcas/protocolo_y_resultados.md`.
- `omisiones_y_refinamiento_Digital_Eye/metodo_y_hallazgos.md`, `omisiones_y_refinamiento_Digital_Eye/protocolo_y_resultados.md`.
- `prueba_externa_MLO_MIAS/protocolo_y_resultados.md`.
- `prueba_externa_TOMPEI_CMMD/protocolo_y_resultados.md`.
- `reincorporacion_anclada/protocolo_y_resultados.md`.
- `rescate_multiescala/protocolo_y_resultados.md`.
- `validacion_de_rescate_y_seguimiento/Informe.md`.
