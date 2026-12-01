# Datos, referencias y acceso

[Inicio](README.md) · [Seguimiento](seguimiento.md)

| Colección | Papel en OncoMorphe | Referencia y disponibilidad |
|---|---|---|
| Chipre v2 | Desarrollo seriado, comparación histórica, prueba técnica de seguimiento | 100 pacientes, dos rondas y CC/MLO ipsilaterales. Anotaciones de color cotejadas con DICOM. [Zenodo](https://doi.org/10.5281/zenodo.11446259) |
| INbreast | Evaluación externa de localización con detectores congelados | Distribución pública v1: 410 DICOM; 339 imágenes de 99 pacientes con referencia elegible, 113 regiones Mass. No se ajustan parámetros con esta cohorte. [Artículo](https://doi.org/10.1016/j.acra.2011.09.014) · [Distribución](https://www.kaggle.com/datasets/ramanathansp20/inbreast-dataset) · [Auditoría y protocolo](../hcc-tace-lab/docs/research/independent-validation-inbreast.md) |
| Mammo-MX | Piloto de lectura DICOM externa y presentación | Metadatos y subconjunto BI-RADS 0. El piloto carece de referencia espacial verificada para masas. [Zenodo](https://doi.org/10.5281/zenodo.17740027) |
| MEXBreast | Extensión posible a microcalcificaciones | Otro tipo de hallazgo, con protocolo propio. [Artículo](https://doi.org/10.1016/j.dib.2025.111587) |
| CBIS-DDSM | Transferencia, búsqueda de casos difíciles, calibración y comparaciones por vista | Máscaras convertidas en recuadros solo con geometría compatible. [TCIA](https://www.cancerimagingarchive.net/collection/cbis-ddsm/) |
| TOMPEI-CMMD y CMMD | Evaluación externa y ajuste documentado en particiones separadas | Registrar versión que aporta la localización y los casos usados en cada etapa. [TOMPEI](https://doi.org/10.7937/WEZW-BH22) · [TCIA CMMD](https://www.cancerimagingarchive.net/collection/cmmd/) |
| MIAS | Prueba externa MLO | Referencias derivadas de círculos publicados y lectura en su matriz. [Apollo](https://doi.org/10.17863/CAM.105113) |
| CDD-CESM | Prueba externa de localización en MLO de baja energía | Cajas ajustadas a polígonos publicados. Adquisición de mamografía con contraste. [TCIA](https://www.cancerimagingarchive.net/collection/cdd-cesm/) |
| DMID | Inventario candidato para una prueba futura | La auditoría local no encontró identificador de paciente en los DICOM y no pudo certificar una partición por paciente. [Figshare](https://doi.org/10.6084/m9.figshare.24522883.v2) |
| MammoTracker / EMBED | Recurso candidato de identidad entre fechas | CSV anotados disponibles localmente. Sigue pendiente el acceso a imágenes y a los metadatos vinculados necesarios en el proyecto. [Duke](https://gitlab.oit.duke.edu/railabs/LoGroup/mammotracker) · [Emory](https://docs.hitilab.com/docs/datasets/embed) |
| CSAW-CC | Recurso candidato de identidad y de cambio proyectado | Acceso a imágenes y anotaciones aún pendiente en el proyecto. [Catálogo](https://doi.org/10.5878/45vm-t798) |
| BCDR-D01 | Recurso candidato para correspondencia CC/MLO | Contornos y metadatos de imágenes de la misma edición pendientes. [CETA-CIEMAT](https://ceta-ciemat.es/comunicaci%C3%B3n/sala-de-prensa/noticias/214-m%C3%A1s-datos-en-el-repositorio-digital-de-c%C3%A1ncer-de-mama.html) |
| HCC-TACE-Seg | Piloto hepático PRE/POST | DICOM CT y SEG con metadatos por adquisición. [TCIA](https://www.cancerimagingarchive.net/collection/hcc-tace-seg/) |

Mantener los datos fuera de Git y de la imagen Docker. Registrar edición, procedencia, permisos, huella y transformación. Distinguir una referencia válida, un negativo con ausencia de anotación verificada y una referencia ausente o incompatible. La última categoría no cuenta como negativa.

El [catálogo bibliográfico](bibliografia/README.md) también registra VinDr-Mammo, OPTIMAM y trabajos candidatos. Su inclusión como lectura no supone que sus datos hayan sido usados en OncoMorphe.
