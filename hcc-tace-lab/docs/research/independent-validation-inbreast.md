# Evaluación externa congelada en INbreast

## Fuente y pregunta

La ejecución del 30 de noviembre de 2026 localizó 93/113 regiones con
Digital Eye frente a 12/113 con contraste clásico a IoU ≥ 0,50, con
135 frente a 1 619 propuestas sin coincidencia. La mejora se mantuvo
en CC y MLO, con ambos detectores congelados y sin fallos de análisis.

Se compara el contraste clásico con la exportación local verificada de
Digital Eye YOLO11s en una cohorte institucional distinta de Chipre. No se
entrena, calibra ni selecciona un umbral con INbreast. El resultado evalúa
localización de masas en imágenes individuales; no evalúa diagnóstico,
identidad entre fechas ni medidas físicas.

INbreast procede del Centro Hospitalar de São João, Porto, y publica
mamografías digitales y contornos XML de especialistas. Fuente primaria:
[Moreira et al., Academic Radiology, 2012](https://pubmed.ncbi.nlm.nih.gov/22078258/),
DOI `10.1016/j.acra.2011.09.014`. Se obtuvo la
[distribución pública de Kaggle, versión 1](https://www.kaggle.com/datasets/ramanathansp20/inbreast-dataset),
también referenciada por la
[revisión de bases de datos de Scientific Data](https://doi.org/10.1038/s41597-023-02430-6).
Su campo de licencia figura como `Unknown`: no se infiere una licencia de
redistribución. Los archivos médicos y las figuras con imágenes permanecen
en almacenamiento local excluido de Git y de Docker.

El ZIP tiene 2 074 630 259 bytes y SHA-256:

```text
ed1afe8810ebb397794649c770b651d9292918ba2bff85aadb9890f5a35566de
```

Se verificaron inventario ZIP64, CRC al extraer y SHA-256 de los miembros
utilizados: 410 DICOM, 343 XML de lesiones, CSV, README y ejemplo de lectura
del autor. Los informes médicos, ROI binarios duplicados y contornos de
músculo pectoral no se usan como referencia de masa. El preparador fija
versión, tamaño y huella, comprueba rutas y rechaza enlaces simbólicos y
colisiones de nombres. El ejemplo MATLAB se lee como documentación; no
se ejecuta.

## Auditoría anterior a las predicciones

La distribución contiene 108 identificadores de paciente y 117 grupos de
paciente y semestre. El artículo describe 115 casos: los denominadores de
esta ejecución proceden del inventario real y no se fuerzan a esa cifra.
El README identifica el segundo token del nombre DICOM como paciente y la
fecha del CSV como año y semestre, no día de adquisición. Se agrupan todas
las imágenes de cada paciente al estimar incertidumbre. Se conservan
imagen, paciente local, lado, proyección, semestre y etiqueta `Mass` en
los resultados por imagen.

El exportado público usa modalidad `OT` y carece de los identificadores y
etiquetas habituales de proyección y de espaciado físico. El adaptador
específico coteja nombres con CSV, preserva los originales y mantiene
`spacing=None`. No modifica los controles `MG` del catálogo de la
aplicación. La vista `ML` se interpreta como MLO según el ejemplo del
autor y se coteja con el CSV; `FB` permanece explícitamente no admitida.

Se leen únicamente polígonos cerrados OsiriX de tipo 15 con nombre `Mass`,
coordenadas `Point_px` finitas y completamente dentro de la matriz nativa.
Sus envolventes rectangulares se normalizan por columnas y filas. No se
recortan contornos fuera de campo, se deforman referencias ni se
sustituye un XML ausente por ausencia de lesión.

| Estado de la fuente | Imágenes |
| --- | ---: |
| Total DICOM | 410 |
| Sin XML de lesiones | 67 |
| XML con contorno Mass fuera de la matriz nativa | 3 |
| Proyección FB no admitida | 1 |
| CC/MLO con referencia válida, evaluadas | 339 |

Los tres contornos incompatibles corresponden a `22670620`, `22678694` y
`53587663`; FB corresponde a `50994300`. Los 339 elegibles pertenecen a
99 pacientes y contienen 113 regiones `Mass` en 104 imágenes. Las otras
235 imágenes tienen XML válido sin masa anotada; pueden contener otros
hallazgos y no se etiquetan como normales ni libres de cáncer.
Las regiones se cuentan por imagen y proyección; 113 no representa un
recuento de lesiones biológicas únicas entre vistas.

Se cotejaron las 410 imágenes externas con los 400 DICOM de Chipre:
ninguna coincidencia de SOP o de píxeles visualizados y ningún candidato
en el cribado de correlación de imagen completa 64×64, incluida inversión
horizontal, con umbral 0,995. También se buscaron duplicados exactos de
píxeles dentro de INbreast. Este control no demuestra ausencia de toda
semejanza posible ni permite inspeccionar la membresía del conjunto
privado KETEM con el que el
[autor declara entrenados sus modelos](https://github.com/cbddobvyz/digitaleye-mammography/blob/main/readme.md).
La independencia acreditada es la fuente institucional externa y la
ausencia de solapamiento detectado con Chipre.

## Protocolo congelado

Se fijaron el protocolo antes de inferir y el inventario, las exclusiones,
las referencias y las huellas de código en una auditoría separada. La
fase de ejecución rechaza cambios en auditoría, código, modelo, DICOM,
XML, CSV o caché de píxeles. Una ejecución inicial se detuvo antes de
inferir al detectar un cambio técnico en la lectura de caché de Windows;
se repitió la auditoría completa con el código definitivo.

Ambos detectores reciben el mismo array de grises de solo lectura y
ninguna etiqueta ni BI-RADS. La extracción del transformador de píxeles
en una función compartida conservó bytes idénticos en ocho imágenes
reales de Chipre frente a la versión anterior. Se verificó visualmente
la geometría de los contornos nativos en seis imágenes de pacientes
distintos, tres CC y tres MLO, elegidas por orden de archivo sin consultar
predicciones.

Digital Eye conserva la exportación ONNX SHA-256
`0edd033ea3053a5510367c83a1729a43bfe4e7649bdec23efae29e5763c11d0a`,
umbral `0.23208586871623993`, letterbox 640, gris en tres canales,
relleno 114, NMS agnóstica a IoU 0,50 y hasta cinco propuestas por imagen.
El contraste conserva sus parámetros anteriores y el mismo máximo de
cinco propuestas. No se activan verificador CC, recortes adicionales ni
emparejamiento entre fechas. Las dos configuraciones se registran en el
JSON de resultados.

Métrica primaria: coincidencia uno a uno en orden de puntuación con
IoU ≥ 0,50. Secundarias: IoU 0,25, 0,65 y 0,75; CC y MLO separados;
referencias retenidas, ganadas y perdidas; propuestas sin coincidencia y
tiempo acumulado de análisis. El intervalo de la diferencia de fracción
localizada usa 2 000 remuestreos pareados por paciente y semilla 721407.
Una imagen con fallo de análisis conserva su denominador y sus referencias
se cuentan como omitidas; cualquier fallo invalida la comparación.

Las marcas sin coincidencia se definen respecto de las referencias de
masa disponibles, no como falsos positivos oncológicos confirmados. Los
tiempos excluyen lectura DICOM, verificación de hashes y disco, y no
representan latencia del navegador. No se compara con una cifra clínica
publicada bajo otro protocolo.

## Resultado externo del 30 de noviembre de 2026

| Métrica en 339 imágenes elegibles | Contraste clásico | Digital Eye |
| --- | ---: | ---: |
| Regiones Mass localizadas, IoU ≥ 0,50 | 12/113 (10,6 %) | 93/113 (82,3 %) |
| Propuestas sin coincidencia, IoU ≥ 0,50 | 1 619 | 135 |
| Propuestas sin coincidencia por imagen | 4,776 | 0,398 |
| Regiones CC localizadas, IoU ≥ 0,50 | 9/59 | 45/59 |
| Regiones MLO localizadas, IoU ≥ 0,50 | 3/54 | 48/54 |
| Propuestas CC sin coincidencia, IoU ≥ 0,50 | 773 | 57 |
| Propuestas MLO sin coincidencia, IoU ≥ 0,50 | 846 | 78 |
| Regiones localizadas, IoU ≥ 0,25 | 40 | 96 |
| Regiones localizadas, IoU ≥ 0,65 | 8 | 80 |
| Regiones localizadas, IoU ≥ 0,75 | 5 | 62 |
| Tiempo acumulado de análisis en CPU | 161,41 s | 36,11 s |
| Errores de análisis | 0 | 0 |

Se evaluaron 168 imágenes CC y 171 MLO con idénticos denominadores entre
métodos. Digital Eye retuvo siete aciertos del clásico, ganó 86 y perdió
cinco a IoU 0,50: ganancia neta de 81 regiones. La diferencia fue de
71,68 puntos porcentuales, con intervalo del 95 % pareado por paciente
de 60,26 a 82,72 puntos. Digital Eye todavía omitió 20 de las 113
referencias bajo este criterio. El resultado no significa que cada
detección clásica se haya conservado.

Estos resultados respaldan que la mejora de localización frente al
contraste se extiende a esta fuente externa y a este protocolo, además
de la comparación de desarrollo en Chipre. No acreditan diagnóstico de
cáncer ni generalización clínica universal. La cobertura es condicional
a las referencias elegibles (339/410 imágenes), y los contornos del XML
aportan una referencia distinta de los JPEG de Chipre. Por ello no se
interpreta la diferencia entre porcentajes de ambas cohortes como una
mejora adicional del modelo. La membresía individual de KETEM permanece
sin auditar y los resultados de INbreast ya observados no deben usarse
después como una prueba virgen de cambios entrenados con ellos.

No se cambió el modelo, sus umbrales, el predeterminado del visor ni
el catálogo de otras colecciones tras observar estos resultados.
La revisión de las cinco referencias perdidas puede orientar trabajo
posterior, que requerirá otra prueba reservada para confirmar mejoras.

## Verificación de software y conservación

- Mastografía en Docker: 42 pruebas aprobadas, incluidos contratos de
  fuente, geometría, independencia de etiquetas, cambios del bloqueo y
  fallos que conservan denominadores.
- Preparación local: tres pruebas aprobadas, incluidas ruta de ZIP,
  huella ajena antes de extracción y checkpoint ajeno antes de carga.
- HCC en Docker con `HCC_PILOT_TEST=1`: 331 pruebas, 326 aprobadas y cinco
  omitidas. Los 11 archivos del trabajo previo de Graph Cut se conservaron
  byte a byte.
- Ambos servicios de Compose saludables y HTTP 200. Esta evaluación no
  modifica interfaz; la revisión CC/MLO del cambio anterior queda en el
  informe de la comparación de desarrollo.
- Un recuento separado, sin importar las funciones de métricas del
  proyecto, reprodujo aciertos, propuestas sin coincidencia, desglose
  CC/MLO e índices de referencias para los cuatro umbrales. También
  reprodujo los conjuntos de aciertos ganados y perdidos; sus cinco
  referencias perdidas quedan identificadas en `lost-references.json`.

La ejecución nativa usó Python 3.12.16, NumPy 2.5.4, SciPy 1.18.1,
pydicom 3.0.2, Pillow 13.0.0 y ONNX Runtime 1.23.2 en CPU. Los resultados
completos conservan versiones, plataforma y huellas de código. La auditoría
anterior a la inferencia tiene SHA-256
`73e0abc6f623002564a7e3646404f7ecf71c2f8924fc31951138f521feac3743`.
La publicación incluye código, protocolos y resultados agregados. Los datos,
las imágenes y los pesos se conservan fuera de Git y del contexto Docker.

Al preparar la publicación se añadió compatibilidad entre los finales de
línea LF y CRLF para comprobar el código congelado de los dos detectores.
Se aceptan únicamente esas dos representaciones del mismo texto; una
modificación del contenido sigue fallando. Los pesos, los datos y el bloqueo
de cada auditoría conservan sus comprobaciones de bytes exactos. No cambian
inferencia, parámetros, referencias ni resultados de la ejecución anterior.
La suite final de mastografía añade una prueba de esta compatibilidad
(43 en total); el registro original de 42 corresponde a la evaluación inicial.

## Reproducir

Con el entorno de mastografía instalado y el modelo verificado preparado
según [la comparación de desarrollo](digital-eye-comparison.md), desde
`hcc-tace-lab/`:

```sh
python -m experiments.mammography.prepare_inbreast --destination data/mammography/inbreast
python -m hcclab.mammography.external_validation audit --cohort "data/mammography/inbreast/INbreast Release 1.0" --development data/mammography --models data/mammography --protocol experiments/mammography/inbreast-protocol-v1.json --output ../output/independent-validation
python -m hcclab.mammography.external_validation run --cohort "data/mammography/inbreast/INbreast Release 1.0" --models data/mammography --output ../output/independent-validation
```

La auditoría requiere la colección completa de Chipre y el protocolo
congelado `experiments/mammography/inbreast-protocol-v1.json`. Los datos y `output/` quedan excluidos de
Git. `output/independent-validation/` conserva protocolo, manifiesto de
extracción, auditoría y su huella, bloqueo anterior a la inferencia,
copias del código, regresión del transformador, comprobación de contornos,
resultados por imagen y registros de pruebas. Los archivos de evidencia
local deben conservarse para repetir exactamente esta ejecución.
