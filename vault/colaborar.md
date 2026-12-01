# Guía del colaborador

[Inicio](README.md) · [Mapa de código e informes](mapa-de-fuentes.md)

## Obtener el repositorio y ubicar la versión

```sh
git clone https://github.com/dimitri-maciel/oncomorphe-lesion-tracker.git
cd oncomorphe-lesion-tracker
```

El [README del repositorio](../README.md) enlaza los dos servicios. La aplicación se ejecuta en tu equipo con Docker Compose.

## Abrir mastografía

Desde `hcc-tace-lab/`, con Docker Compose y Python 3:

```sh
mkdir -p data/mammography
python3 -m hcclab.mammography.datasets --source cyprus
docker compose up -d --build --wait mammography
```

El importador obtiene el piloto público de Chipre desde Zenodo. Si ya tienes el archivo oficial, usa `--source cyprus --archive /ruta/al/archivo.zip`. Para Mammo-MX, usa `--source mexico`. El catálogo se lee al iniciar el servicio. Si agregas datos después, aplica `docker compose restart mammography`. El directorio se monta en modo de solo lectura. Puedes indicar otro directorio con `MAMMO_DATA_DIR` antes de iniciar Compose. Si el catálogo está vacío, el visor abre y espera datos.

En [localhost:8771](http://127.0.0.1:8771/), selecciona **Cohort**, **Case** y **View** para ver el examen actual y el previo cuando exista. **Analyze view** ejecuta el detector elegido. **Published annotations** muestra las anotaciones compatibles. También puedes activar las cajas candidatas, ampliar las imágenes, volver al encuadre inicial y guardar un informe local con **Export findings**. El servicio de tomografía `app` se abre en el puerto 8770. [Colecciones y procedencia](datos.md).

### Detectores

El contraste clásico viene listo para usar. Las siguientes opciones aparecen cuando el servidor encuentra los archivos compatibles en `data/mammography/models/` o en la subcarpeta `models/` del directorio definido por `MAMMO_DATA_DIR`.

En Chipre, Digital Eye es el predeterminado de investigación cuando está
instalado y verificado. Se eligió tras la [comparación local documentada](../hcc-tace-lab/docs/research/digital-eye-comparison.md#resultado-local-del-30-de-noviembre-de-2026).
El contraste sigue seleccionable y es el predeterminado para otras
colecciones o cuando falta el modelo verificado. El resultado es de
desarrollo; no reemplaza la evaluación clínica independiente.

| Opción | Archivos requeridos |
|---|---|
| CNN local | `mass-center-cnn-v1.onnx` y `mass-center-cnn-v1.json` |
| Digital Eye | `digital-eye-yolo11s-v2.onnx` y `digital-eye-yolo11s-v2.json` |
| Digital Eye + verificador CC | Los archivos de Digital Eye más `digital-eye-cc-refinement-v1.forest.json` y `digital-eye-cc-refinement-v1.json` |

Los pesos, los manifiestos de los modelos y el entrenamiento son parte de los insumos de investigación. Usa copias autorizadas que correspondan a la configuración y huellas documentadas. [Métodos](algoritmos-mastografia.md) · [Artefactos y huellas](reproduccion.md).

El repositorio incluye un [preparador local de Digital Eye](../hcc-tace-lab/docs/research/digital-eye-comparison.md#modelo-y-conversión).
Verifica el checkpoint publicado antes de cargarlo y comprueba la equivalencia
PyTorch/ONNX antes de publicar el modelo. Esta exportación local conserva su
propio manifiesto y no sustituye el ONNX histórico requerido por el verificador CC.

### Verificar

```sh
docker compose exec -T mammography python -m unittest discover -s tests -v
docker compose exec -T mammography python -m hcclab.mammography.benchmark
```

El comando `benchmark` evalúa los datos de Chipre disponibles. Para reproducir las tablas de investigación se necesitan también los manifiestos de partición, las propuestas, los artefactos congelados y la configuración de cada informe.

Con Digital Eye instalado, compara ambos detectores en una sola ejecución:

```sh
docker compose exec -T mammography python -m hcclab.mammography.benchmark --detector classical --detector digital_eye
```

Se usan las mismas imágenes y referencias, sin ajustar el umbral durante la
evaluación. El informe registra CC/MLO por separado, referencias ganadas y
perdidas, marcas sin coincidencia y tiempos. Consulta el
[protocolo y sus límites](../hcc-tace-lab/docs/research/digital-eye-comparison.md).

La [evaluación externa en INbreast](../hcc-tace-lab/docs/research/independent-validation-inbreast.md)
usa una fuente pública distinta y los mismos detectores congelados. Incluye
un preparador con huella de archivo fija y dos fases separadas de auditoría
y evaluación. El informe detalla los comandos, las referencias ausentes,
la geometría incompatible y la agrupación por paciente. INbreast se usa
en el evaluador aislado; no se incorpora al catálogo del visor.

## Qué incluir en una propuesta

1. **Resultado buscado.** Explica qué cambia en detección, identidad, medición, visor o datos y en qué módulo. Adjunta configuración y comando.
2. **Comparación.** Nombra comparador y cohorte, referencia, partición por paciente, política de coincidencia, métricas y presupuesto de marcas. Si comparas con una cifra de desarrollo histórico, decláralo.
3. **Evidencia.** Indica versión y huellas de datos y pesos, pruebas ejecutadas y limitaciones que pueden alterar la lectura. Para un cambio de interfaz comprueba ambas vistas y los controles pertinentes.
4. **Revisión.** Abre una rama corta con los archivos pertinentes. Los datos clínicos, archivos DICOM/NIfTI, pesos, archivos de caché, dependencias y secretos quedan en almacenamiento autorizado. Los ejemplos públicos usan datos sintéticos o resultados agregados.

Al actualizar el vault, conserva los nombres y las rutas de las fuentes en el [mapa](mapa-de-fuentes.md). Añade cada artículo con un DOI, PMID o URL de origen. Ubica el método en el [mapa de lecturas](bibliografia/lecturas-por-metodo.md) si aporta una comparación nueva.
