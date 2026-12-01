# Comparación local de Digital Eye y contraste clásico

## Pregunta y alcance

Se compara `digital-eye-yolo11s-v2` con `multiscale-contrast-v1` sobre los
100 casos de Chipre v2 importados desde el archivo oficial: 400 DICOM,
CC/MLO y ambas rondas. Esta colección ya pertenece al desarrollo del proyecto.
La comparación no constituye validación independiente ni acredita identidad
de lesión entre fechas. Las marcas sin coincidencia son propuestas sin pareja
bajo este protocolo, no falsos positivos clínicos certificados.

El comparador, el umbral y el protocolo se congelaron antes de leer los
resultados completos. No se entrenó ni ajustó un umbral con esta evaluación.
La política anterior del benchmark se conserva: coincidencia voraz uno a uno
en orden de puntuación, anotaciones de color compatibles y eliminación de
cajas verdes que duplican una referencia roja. Una referencia incompatible
se excluye; no se convierte en un negativo.

## Modelo y conversión

Fuente: [Digital Eye, shared-models.v2](https://github.com/cbddobvyz/digitaleye-mammography/releases/tag/shared-models.v2),
archivo `yolo11_s.pt`, 19 145 128 bytes. SHA-256:

```text
4d4ff958accc0c165a51cd6a5fd39962cefb05dca15c7302e81d790d60cfe758
```

La preparación verifica esa huella antes de cargar el checkpoint, exporta
FP32 a ONNX con opset 17 y entrada `mammogram` de forma `[1,3,640,640]`, y
comprueba la salida `[1,6,8400]`. Usa Ultralytics 8.3.161 y PyTorch 2.5.1 en
CPU. Las dependencias se fijan en
`experiments/requirements-mammography-export.txt`; no se agregan a la imagen
del visor. El manifiesto conserva las versiones efectivamente utilizadas.

La comprobación numérica usa cuatro imágenes del caso 1 en cada grupo
publicado (normal, benigno y maligno), más dos entradas sintéticas. No usa
anotaciones. Comprueba salida cruda, cajas, puntuaciones, umbral y NMS frente
al checkpoint PyTorch. Solo publica el ONNX y su manifiesto si pasan las
14 entradas. Esta comprobación valida conversión, no detección de masas.

La exportación local tiene SHA-256
`0edd033ea3053a5510367c83a1729a43bfe4e7649bdec23efae29e5763c11d0a`.
Es una nueva exportación del checkpoint publicado; no reproduce el archivo
ONNX histórico `3f83428…` del vault. El verificador CC exige ese artefacto
histórico y su bosque original. Ninguno se sustituye ni se relajan sus
controles de procedencia para habilitarlo.

Se conserva el preprocesamiento del visor: gris replicado en tres canales,
letterbox bilineal 640×640 con relleno 114, puntuación máxima de clase,
umbral `0.23208586871623993`, NMS agnóstica a IoU 0,50 y máximo de cinco
marcas. Las clases del modelo no se presentan como diagnóstico BI-RADS.

## Preparar y comparar

Desde `hcc-tace-lab/`, usando un entorno Python 3.12 separado para preparar
el modelo, instalar `experiments/requirements-mammography-export.txt`.
Descargar el checkpoint del enlace anterior en
`data/mammography/models/source/yolo11_s.pt` y ejecutar:

```sh
python -m experiments.mammography.export_digital_eye --checkpoint data/mammography/models/source/yolo11_s.pt --data data/mammography --output data/mammography/models
docker compose up -d --build --wait mammography
docker compose exec -T mammography python -m unittest discover -s tests -v
docker compose exec -T mammography python -m hcclab.mammography.benchmark --detector classical --detector digital_eye --archive /mammography/cyprus-v2/downloads/Dataset.zip
```

Los modelos y los datos permanecen fuera de Git y del contexto de Docker.
La ruta del archivo fuente es opcional: permite registrar su SHA-256 sin
extraerlo ni modificarlo. Sin `--detector`, el benchmark sigue evaluando el
contraste clásico y mantiene `summary` en el nivel superior del JSON.

La comparación decodifica cada imagen una vez y entrega los mismos arrays
de solo lectura a ambos métodos. Las referencias se recuperan una vez y
se comparten solo con el evaluador. El tiempo de análisis incluye preparación,
detector y emparejamiento, pero excluye lectura DICOM y extracción de
anotaciones. La lectura compartida se registra por separado. No es una
medición de latencia HTTP ni de una caché caliente del visor.

El JSON registra configuración, huellas del código, inventario de fuentes,
cajas emitidas, referencias coincidentes, aciertos conservados/ganados/perdidos,
CC y MLO por separado, y resultados a IoU 0,25/0,50/0,65/0,75. El intervalo
de la diferencia de fracción de referencias localizadas usa 2 000 remuestreos
pareados por paciente con semilla 721407, manteniendo juntas ambas fechas y
proyecciones. Los fallos de análisis invalidan la comparación pareada.

Antes de evaluar se exigió, para cambiar el predeterminado: más aciertos
a IoU 0,50, sin más marcas sin pareja; ninguna regresión de esos dos
conteos en CC ni MLO; ninguna reducción total de aciertos a IoU 0,65 y
0,75; y fuentes y denominadores consistentes, sin errores de análisis.

Los artefactos completos de esta ejecución se guardan localmente en
`output/digital-eye-compare/`: `protocol.json`, `comparison.json`,
`progress.log`, `export.log`, versiones del entorno y comprobación del visor.

## Resultado local del 30 de noviembre de 2026

Se procesaron 100 casos y 200 pares de proyección entre rondas, sin errores
de catálogo ni de análisis. Se recuperaron 228 regiones en 293 imágenes;
107 JPEG se excluyeron por incompatibilidad. Las 400 imágenes DICOM se
procesaron, incluyendo las que no tienen referencia compatible. El hash
del archivo oficial fue
`078c80b1292d76767234eaecff1eb70cb89fd8de8a0629a8a7c890540e437cc4`.
Todos los conteos del comparador clásico reprodujeron la ejecución previa.

| Métrica en imágenes con referencia compatible | Contraste clásico | Digital Eye |
| --- | ---: | ---: |
| Referencias localizadas, IoU ≥ 0,50 | 39/228 (17,1 %) | 92/228 (40,4 %) |
| Marcas sin coincidencia, IoU ≥ 0,50 | 1 425 | 237 |
| Referencias CC localizadas, IoU ≥ 0,50 | 22/103 | 41/103 |
| Referencias MLO localizadas, IoU ≥ 0,50 | 17/125 | 51/125 |
| Referencias localizadas, IoU ≥ 0,65 | 9 | 75 |
| Referencias localizadas, IoU ≥ 0,75 | 5 | 52 |

Digital Eye retuvo 21 aciertos del clásico, añadió 71 y perdió 18 a IoU
0,50: la ganancia neta fue de 53 referencias, no una preservación de todos
los aciertos anteriores. La diferencia de fracción localizada fue de
23,25 puntos porcentuales, con intervalo pareado por paciente de 11,83 a
36,11 puntos bajo este protocolo exploratorio.

El tiempo acumulado de preparación, detección y emparejamiento fue de
194,67 s para el clásico y 45,64 s para Digital Eye en la misma ejecución
CPU. Estos tiempos excluyen lectura DICOM y recuperación de anotaciones;
no describen el tiempo de carga de imágenes en el navegador.

**Decisión:** se cumplieron todos los criterios congelados y Digital Eye
es el predeterminado de investigación para Chipre cuando el modelo y su
manifiesto pasan la verificación. El contraste clásico sigue disponible
como selección explícita y como predeterminado sin modelo verificado o
para otras colecciones. La descripción de caso informa el predeterminado
al navegador y la API utiliza la misma política. Pedir expresamente un
modelo ausente devuelve un error, sin cambiar de método silenciosamente.

La ganancia se refiere a localización de regiones de los JPEG publicados
bajo los filtros actuales. No mide diagnóstico de cáncer, identidad
longitudinal, exactitud de medidas clínicas ni generalización a una cohorte
independiente. El verificador CC y la inferencia adicional por recortes no
se activaron en esta comparación del modelo original.

La [evaluación externa en INbreast](independent-validation-inbreast.md)
documenta por separado la comprobación posterior con fuente institucional
distinta, contornos nativos y ambos detectores congelados. Sus denominadores
y tipo de referencia difieren de los de Chipre.

## Verificación del cambio

- Conversión: 14 entradas con decisiones de umbral/NMS iguales frente a
  PyTorch; la verificación de checkpoint ajeno se probó antes de deserializar.
- Docker de mastografía: 30 pruebas aprobadas, incluyendo comparación con
  píxeles compartidos de solo lectura, fallos de modelos y política de
  selección explícita/predeterminada.
- Docker HCC con `HCC_PILOT_TEST=1`: 331 pruebas, 326 aprobadas y cinco
  omitidas; los 11 archivos del trabajo previo de Graph Cut se conservaron
  byte a byte.
- Navegador: ambas imágenes reales de `8c9f3bc08210bfa6`, CC y MLO,
  selección de detector, análisis, anotaciones, zoom y exportación; tras
  recargar se comprobó Digital Eye como predeterminado y se conservó la
  elección manual del clásico al cambiar de proyección. Sin errores de consola.
