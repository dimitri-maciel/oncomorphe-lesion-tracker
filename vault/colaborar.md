# Guía del colaborador

[Inicio](README.md) · [Mapa de código e informes](mapa-de-fuentes.md)

## Obtener el repositorio y ubicar la versión

```sh
git clone https://github.com/dimitri-maciel/oncomorphe-lesion-tracker.git
cd oncomorphe-lesion-tracker
```

La rama pública `main` abre con el antecedente hepático. Sigue el [README público](https://github.com/dimitri-maciel/oncomorphe-lesion-tracker/blob/main/README.md) para correr esa versión. El servicio `mammography`, los detectores y los experimentos de mastografía requieren el código y los artefactos documentados en la copia local de investigación. Confirma que la rama que recibas contiene el servicio antes de seguir estos pasos.

## Abrir mastografía en una rama que incluya el servicio

Desde `hcc-tace-lab/`, con Docker Compose y Python 3:

```sh
mkdir -p data/mammography
python3 -m hcclab.mammography.datasets --source cyprus
docker compose up -d --build --wait mammography
```

En [localhost:8771](http://127.0.0.1:8771/), selecciona **Cohort**, **Case** y **View**. **Analyze view** ejecuta el método elegido. **Published annotations** muestra la referencia espacial compatible. **Export findings** guarda un JSON local. Para Mammo-MX usa `--source mexico` con el mismo módulo y reinicia el servicio si el catálogo ya estaba cargado. El servicio de tomografía `app` se abre en el puerto 8770.

Para activar detectores neuronales se preparan artefactos compatibles verificados y montados como datos en la rama correspondiente. Los informes de integración de Digital Eye, CNN local y búsqueda sostenida que aparecen en el [mapa de fuentes](mapa-de-fuentes.md) especifican su manifiesto, transformación de imagen y configuración. Para pruebas de aplicación no se necesitan datos restringidos.

```sh
docker compose exec -T mammography python -m unittest discover -s tests -v
docker compose exec -T mammography python -m hcclab.mammography.benchmark
```

El comando `benchmark` evalúa el catálogo disponible. Repetir las tablas de investigación requiere los manifiestos, bancos de propuestas, artefactos congelados y configuración de cada informe. Si falta un insumo, anota su nombre y versión en el reporte de reproducción.

## Qué incluir en una propuesta

1. **Resultado buscado.** Explica qué cambia en detección, identidad, medición, visor o datos y en qué módulo. Adjunta configuración y comando.
2. **Comparación.** Nombra comparador y cohorte, referencia, partición por paciente, política de coincidencia, métricas y presupuesto de marcas. Si comparas con una cifra de desarrollo histórico, decláralo.
3. **Evidencia.** Indica versión y huellas de datos y pesos, pruebas ejecutadas y limitaciones que pueden alterar la lectura. Para un cambio de interfaz comprueba ambas vistas y los controles pertinentes.
4. **Revisión.** Abre una rama corta con los archivos pertinentes. Los datos clínicos, archivos DICOM/NIfTI, pesos, archivos de caché, dependencias y secretos quedan en almacenamiento autorizado. Los ejemplos públicos usan datos sintéticos o resultados agregados.

Al actualizar el vault, conserva los nombres y las rutas de las fuentes en el [mapa](mapa-de-fuentes.md). Añade cada artículo con un DOI, PMID o URL de origen. Ubica el método en el [mapa de lecturas](bibliografia/lecturas-por-metodo.md) si aporta una comparación nueva.
