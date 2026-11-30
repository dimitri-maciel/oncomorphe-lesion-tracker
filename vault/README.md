# Maestría en Ciencias Computacionales · OncoMorphe

OncoMorphe es el prototipo de investigación de la tesis de Dimitri Maciel en la Universidad Autónoma de Guadalajara. La línea vigente localiza masas en mastografía digital 2D y busca su posible correspondencia en un estudio previo. El trabajo anterior de tomografía hepática comparte infraestructura y tiene sus propios datos, código y criterios de evaluación.

**Para empezar en Obsidian**, elige **Abrir carpeta como bóveda** y selecciona `vault/`. Abre esta nota. Los enlaces entre notas también se pueden abrir directamente en GitHub. El repositorio oficial es [dimitri-maciel/oncomorphe-lesion-tracker](https://github.com/dimitri-maciel/oncomorphe-lesion-tracker).

| Si vienes a… | Empieza aquí |
|---|---|
| Entender qué problema resuelve la tesis y ubicar sus entregables | [Tesis y proyectos](tesis-y-proyectos.md) |
| Comparar lo que hace el visor con lo que se probó en investigación | [Algoritmos de mastografía](algoritmos-mastografia.md) |
| Revisar las cifras y qué permiten concluir | [Resultados y validación](resultados.md) |
| Trabajar en el seguimiento o proponer una cohorte | [Identidad de lesión y seguimiento](seguimiento.md) · [Datos y acceso](datos.md) |
| Instalar, ejecutar y contribuir | [Guía del colaborador](colaborar.md) · [Cómo reproducir](reproduccion.md) · [Mapa de código e informes](mapa-de-fuentes.md) |
| Encontrar todos los artículos por tema o según su lugar en una revisión | [Bibliografía y búsquedas](bibliografia/README.md) |
| Retomar la línea de TC hepática, el póster o la validación PRE/POST | [Antecedente HCC-TACE](hcc-tace.md) |

El repositorio incluye los dos visores. Mastografía se ejecuta con `mammography` en el puerto **8771** y HCC-TACE con `app` en el **8770**. Los catálogos bibliográficos enlazan a las publicaciones. Las imágenes, los pesos experimentales y los manifiestos por paciente se preparan localmente según su procedencia y condiciones de acceso. Los experimentos de entrenamiento y sus insumos de investigación se mantienen en el espacio de desarrollo. [Arranque y uso de mastografía](colaborar.md#abrir-mastografía).
