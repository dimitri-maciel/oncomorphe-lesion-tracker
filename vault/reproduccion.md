# Reproducción y configuración

[Inicio](README.md) · [Guía del colaborador](colaborar.md) · [Mapa de informes](mapa-de-fuentes.md)

Los resultados requieren saber qué parte se replica. Levantar el visor y ejecutar sus pruebas verifica la aplicación. Para reproducir una cifra de investigación hace falta recuperar los mismos insumos del informe y mantener su configuración.

## Artefactos de la comparación en Chipre

| Elemento | Valor de referencia |
|---|---|
| Partición | 60 pacientes de entrenamiento, 20 de validación y 20 de comparación histórica. Semilla 721406 |
| SHA-256 de la asignación | `1ad6f3f27086d65d317063d88c090230797c54e9698c83d7f8a73f2e6fc8303e` |
| CNN local | Recorte mamario 512 × 512, umbral congelado 0,3746134341. Checkpoint SHA-256 `14628385a14fbdc57f4f55d3cd5d0ad12817a334ecb32e13e24def0bd9477822` |
| Digital Eye original | YOLO11s de `shared-models.v2`. Imagen completa con letterbox 640 × 640, interpolación bilineal y relleno 114. Gris replicado en tres canales. Máximo de puntuaciones de clase, NMS agnóstica a IoU 0,50, hasta cinco propuestas. Umbral 0,2320858687 |
| Exportación de Digital Eye | Checkpoint publicado SHA-256 `4d4ff958accc0c165a51cd6a5fd39962cefb05dca15c7302e81d790d60cfe758`. ONNX SHA-256 `3f83428f347f84e224aef26b64a1e1fc54e28a414635a3728f3932dc337bbdc3` |
| Verificador CC | Exportación numérica SHA-256 `eaeb7576541d616fe8596384a3e302f5922f65c980e6b648654bad26067d47cd` |
| Selección híbrida | Bloqueo de selección SHA-256 `d44243f212e5d1298cf40a4bba58864b1c31584bf567106ce32af1ecd8e5102a` |
| Métrica | Coincidencia uno a uno a IoU ≥ 0,50 según la política histórica. Remuestreo pareado por paciente con 2 000 réplicas y semilla 721407 |

El servidor comprueba los manifiestos y huellas antes de ofrecer los detectores experimentales. El exportador de Digital Eye compara cajas, puntuaciones y decisiones de umbral con la inferencia PyTorch. Los archivos de pesos se montan en `hcc-tace-lab/data/mammography/models/`. Consulta los nombres de archivo en la [guía del colaborador](colaborar.md#detectores).

Los exportadores de investigación están en la copia de desarrollo. El módulo `experiments.mammography.export_digital_eye` exporta el modelo inicial con sus parámetros y el módulo `experiments.mammography.export_cc_verifier` prepara el verificador CC. Consulta el informe `mammography-viewer-digital-eye.md` para el comando y la estructura de sus manifiestos. La repetición del híbrido usa `experiments.mammography.cyprus_rescue_hybrid` con propuestas y reglas congeladas, descritas en `mammography-omission-recovery.md`. El [mapa de informes](mapa-de-fuentes.md) ubica ambos.

## Herramientas del proyecto

| Herramienta | Uso |
|---|---|
| Docker Compose | Aísla servicios de mastografía y TC. Mantiene datos y modelos fuera de la imagen de aplicación |
| Python con pydicom y pylibjpeg | Metadatos DICOM, lectura de píxeles y formatos de transferencia comprimidos |
| NumPy, SciPy, Pillow y OpenCV | Preparación de imágenes, geometría, operaciones locales y evaluación |
| ONNX y ONNX Runtime | Exportación y ejecución de detectores |
| PyTorch, Torchvision y Ultralytics | Entrenamiento, transferencia y comparación con modelos publicados |
| scikit-learn | Calibración, verificadores por características y prototipos de ordenamiento |
| TCIA, Zenodo, Figshare y Apollo | Fuentes de adquisición de cohortes y metadatos de investigación |
| 3D Slicer | Revisión y anotación de TC del antecedente hepático |
| Git, GitHub y Obsidian | Historial, revisión de cambios y navegación del conocimiento del proyecto |

Las dependencias publicadas del visor están en [requirements-mammography.txt](../hcc-tace-lab/requirements-mammography.txt). Los requisitos de entrenamiento y transferencia se fijan por separado en la copia de desarrollo.

## Trabajo siguiente por pregunta

La primera evaluación externa con ambos detectores congelados ya se
ejecutó en [INbreast](../hcc-tace-lab/docs/research/independent-validation-inbreast.md):
339 imágenes de 99 pacientes, 113 regiones Mass, 93 aciertos de Digital
Eye frente a 12 del contraste a IoU ≥ 0,50. Se congelaron las exclusiones
antes de inferir y no se reajustó el umbral. La mejora se limita al
protocolo y las referencias elegibles de esta fuente.

| Prioridad | Punto de partida | Criterio de cierre |
|---|---|---|
| Ampliar validación externa de detección | INbreast evaluada con ambos métodos congelados. Revisar omisiones y otra fuente reservada | Confirmar generalización y presupuesto de marcas sin reutilizar como prueba virgen datos ya revisados |
| Identidad entre fechas | MammoTracker con el catálogo de imágenes EMBED | Unión por imagen acreditada, fecha y lateralidad, pares elegibles por paciente; prueba del emparejador y del flujo automático |
| Identidad dentro de una ronda | BCDR-D01 si se dispone de los contornos y catálogo de una misma edición | Par de contornos CC/MLO de la misma lesión y estudio acreditado |
| Dimensiones proyectadas | Subconjunto con contornos fechados de CSAW-CC o equivalente | Identidad, coordenadas y espaciado verificados en ambas fechas, error de medida y abstención documentados |

Los requisitos de cada cohorte y el motivo por el que sigue pendiente están en [Datos y acceso](datos.md) y [Seguimiento](seguimiento.md).
