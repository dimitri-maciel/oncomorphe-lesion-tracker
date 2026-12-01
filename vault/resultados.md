# Resultados y validación

[Inicio](README.md) · [Métodos](algoritmos-mastografia.md) · [Código e informes](mapa-de-fuentes.md)

## Chipre, comparación histórica

En la partición histórica de 20 pacientes se procesaron 80 imágenes. El punto de evaluación contiene 43 imágenes evaluables de 17 pacientes, con 38 referencias. La tabla conserva el umbral IoU ≥ 0,50 y el emparejamiento uno a uno. Una marca sin coincidencia es una caja emitida sin pareja bajo ese protocolo.

| Detector | Referencias localizadas | Marcas sin coincidencia | Marcas / imagen evaluable |
|---|---:|---:|---:|
| CNN local ejecutada en ONNX | 4/38 | 28 | 0,651 |
| Digital Eye original | 13/38 | 33 | 0,767 |
| Digital Eye + verificador CC | 14/38 | 32 | 0,744 |
| Especialistas CC/MLO, combinación experimental | 16/38 | 30 | 0,698 |

El verificador CC conservó 13 referencias del Digital Eye original. El híbrido conservó las 14 del verificador. El híbrido detectó 6/15 en CC y 10/23 en MLO. Una ganancia quedó cerca del umbral, con IoU 0,501, y la otra alcanzó 0,780. A IoU 0,65 y 0,75 la ganancia neta fue de una referencia. El IC pareado de la diferencia de sensibilidad entre el verificador CC y el híbrido fue de 0 a +16,67 puntos porcentuales. Las pacientes ya se revisaron durante el desarrollo. Estas cifras sirven como comparación histórica y el desempeño en una cohorte independiente sigue pendiente.

El comparador híbrido mantuvo 1/2 pares longitudinales compatibles con la regla exploratoria y 9/10 abstenciones en controles normales registrados. La identidad de las lesiones entre fechas sigue sin acreditarse.

## Comparaciones externas de localización

- **INbreast, 30 de noviembre de 2026.** Comparación del contraste clásico
  y Digital Eye original, congelados sin ajuste con esta cohorte: 339 de
  410 imágenes, 99 pacientes y 113 regiones Mass elegibles. A IoU ≥ 0,50,
  Digital Eye localizó 93/113 (82,3 %) y el contraste 12/113 (10,6 %),
  con 135 frente a 1 619 marcas sin coincidencia. Retuvo siete referencias,
  ganó 86 y perdió cinco. Diferencia de 71,68 puntos porcentuales,
  IC del 95 % por paciente de 60,26 a 82,72. Ambos completaron sin errores.
  Esta prueba del modelo original no evalúa el híbrido de la comparación
  histórica. Se excluyeron antes de inferir 67 imágenes sin XML, tres
  contornos incompatibles y una proyección FB. [Fuente, protocolo y límites](../hcc-tace-lab/docs/research/independent-validation-inbreast.md).

- **CDD-CESM.** El comparador congelado localizó **24/54** masas y dejó **52** marcas sin coincidencia en **193 vistas MLO** de baja energía (169 pacientes). Las dos reglas evaluadas después conservaron esas 24. Una dejó 53 marcas y la otra 52. Es una adquisición de baja energía en un protocolo con contraste. [Colección y procedencia](https://www.cancerimagingarchive.net/collection/cdd-cesm/).
- **CBIS-DDSM.** Comparación de transferencia, filtros, rescate y retorno a los casos difíciles. Las vistas de repetición ya habían orientado la auditoría. Una regla contextual pasó de 60/127 a 61/127 masas y de 103 a 96 marcas en 168 vistas de repetición. [Colección y referencia](https://www.cancerimagingarchive.net/collection/cbis-ddsm/).
- **TOMPEI-CMMD y MIAS.** Pruebas de generalización bajo otra adquisición y fuentes de referencia. El suplemento conserva sus protocolos y los informes distinguen ajuste, comparación externa y auditoría posterior. [TOMPEI-CMMD](https://doi.org/10.7937/WEZW-BH22) · [MIAS v1.21](https://doi.org/10.17863/CAM.105113).

## Intercambio MLO → CC en desarrollo de Chipre

La compuerta exige dos vistas evaluables de la misma mama y ronda. Una vista emite cero marcas. Con las referencias conocidas, se retira una marca sin pareja de la donante y se añade una caja válida de la receptora, conservando aciertos y presupuesto. Se encontraron tres intercambios aparentes en 52 rondas de entrenamiento y uno en 21 rondas de validación. Todos fueron MLO → CC. En validación, el techo pasó de 19/48 a 20/48 aciertos y de 34 a 33 marcas sin coincidencia. La cardinalidad máxima confirmaba el mismo techo y la preservación de las referencias donantes. Se cerró la hipótesis para Chipre y la partición histórica de prueba no se abrió para esta compuerta.

## Cómo evaluar una contribución

1. Definir si la prueba mide detección, identidad entre vistas, identidad entre fechas o cambio dimensional. Registrar el ámbito de la anotación y la unidad de evaluación.
2. Separar por paciente antes de ajustar el modelo, umbral, filtro o recorte. Mantener todas las proyecciones y fechas juntas. Declarar los conjuntos que ya guiaron cambios.
3. Congelar comparador, modelo, configuración, manifiesto y métrica primaria. Evaluar sensibilidad y marcas sin coincidencia por imagen con la misma regla de emparejamiento. Reportar FROC y sensibilidad a IoU 0,65 y 0,75 si el protocolo las contempla.
4. Reportar por vista y, cuando proceda, incertidumbre pareada mediante remuestreo por paciente. Informar incidencias de referencias excluidas y si las mejores cifras dependen de una sola paciente.
5. Evaluar identidad con enlaces verificables y medir abstención en controles sin contrapartida. Para cambio dimensional, revisar la comparabilidad anatómica y geométrica entre rondas.
