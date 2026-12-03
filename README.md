Proyecto del IIEP, área Macro
#SalierisDeHeymann

## Ejecutar en Windows

Desde la carpeta del proyecto, instala las dependencias una vez y ejecuta la aplicación:

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.cmd
```

`run.cmd` usa el Python del entorno virtual mediante `-m streamlit`, así que no depende de la ruta absoluta guardada en el ejecutable `streamlit.exe`. Si mueves la carpeta a otra unidad, vuelve a crear el entorno virtual e instala las dependencias desde la nueva ubicación.

## Contrato de datos

La aplicación usa `bds/BD.xlsx` para los datos y `bds/IndiceSeries.xlsx` para el inventario. Los lee con `python-calamine` (abrir BD.xlsx, de 42 MB, tarda ~0,1 s contra ~14 s con openpyxl, que queda de respaldo si calamine no está instalado). Lo leído queda en la caché de Streamlit, una vez por proceso y versión de la base y compartida por todas las sesiones; al arrancar, `utils.precargar` lee en segundo plano las hojas de los indicadores IIEP (todas en una sola entrada de caché) y la serie de Heymann, así que al entrar a esas vistas ya están cargadas. El esquema actual de SeriesScraper define:

- `Codificacion`, dentro de `IndiceSeries.xlsx`: inventario maestro multi-fuente. La clave es (`Código fuente`, `ID`); `ID` conserva el identificador nativo o uno estable asignado cuando la fuente no publica identificadores.
- Las demás hojas contienen datos y deben tener una columna `fecha`; cada serie se localiza mediante `Pestaña BD` y `Columna BD`.

El índice `Codificacion` conserva los metadatos de origen y la clasificación de cada serie: `Institución`, `Área`, `Subárea 1`, `Subárea 2`, `Subárea 3` y `Tema`. La clasificación jerárquica se registra en el índice y los filtros muestran sólo las opciones que corresponden a la institución y a los niveles anteriores. Los selectores permiten buscar escribiendo.

El encabezado muestra siempre las tres vistas en el mismo orden (Series Macro, Indicadores IIEP y Mapa de Datos) y marca con contorno la vista actual; hasta 1320 px de ancho la navegación pasa a una fila propia. Cada vista tiene enlace directo con `?vista=iiep` o `?vista=map`, y un grupo de Indicadores IIEP con `?vista=iiep&grupo=reservas`; la URL se actualiza al navegar y descarta parámetros inválidos. «Daniel Heymann» (la densidad kernel del ITCRB con Estados Unidos) es una tarjeta de Indicadores IIEP (`?vista=iiep&grupo=heymann`); el enlace viejo `?vista=other` lleva ahí.

La vista **Mapa de Datos** resume las series disponibles en la aplicación. El interruptor **Ver por Tema/Institución** alterna entre burbujas por tema y un árbol por institución. En PC se muestran cuatro instituciones por fila, ordenadas por cantidad de series y con sus áreas visibles desde el inicio; cada área se puede abrir para recorrer sus subáreas. Las áreas y subáreas de cada nivel se ordenan de mayor a menor cantidad de series. El signo «+» identifica los nodos desplegables; el último nivel real de cada rama no ofrece más opciones ni muestra «Sin mayor detalle». Cada nodo indica cuántas series contiene. «Sin clasificar» aparece al final de las listas. Los ocho temas admitidos son Actividad, Economía internacional, Finanzas públicas, Mercados financieros, Moneda y sistema financiero, Precios, Sector externo y Trabajo e ingresos; «Tipo de cambio» se incluye en «Sector externo». La vista se calcula a partir de `Codificacion` y se actualiza al cambiar el inventario publicado.

El interruptor **Ver Grilla/Agrupado** está debajo de los filtros de **Buscador General**, justo encima de la lista de series. Grilla conserva la tabla actual. Agrupado muestra un árbol que despliega las ramas en el mismo lugar, desde institución, área y subáreas hacia grupo de hojas, hoja, grupos de series y serie. Los niveles sin datos se omiten, las ramas indican su cantidad de series y cada serie tiene una casilla de selección a la izquierda. Abrir o cerrar ramas reutiliza el árbol construido para los filtros vigentes. Los campos `Grupo de hojas`, `Grupo de series 1` y `Grupo de series 2` vienen de `Codificacion` y representan conceptos o dimensiones presentes en los títulos de origen. La navegación muestra etiquetas descriptivas para las hojas con nombres técnicos como `Cuadro 14`, `4.11` o `Estra_dia_bcos.priv`; `Archivo origen` y el nombre original de la hoja siguen disponibles como metadatos de procedencia.

El buscador muestra `Título`, `Detalle`, `Unidad`, `Valoración`, frecuencia, `Desde`, `Hasta`, tema, institución, área y subáreas. Distintas series pueden tener el mismo título; su identidad se conserva mediante (`Código fuente`, `ID`) y se distinguen por el detalle, la institución, la frecuencia y el período. Las descripciones breves se amplían en `Detalle` con el conjunto, la unidad y la cobertura disponibles. Las fechas se expresan con la precisión de la serie: año para frecuencia anual, año y mes para mensual, y año, mes y día para diaria o irregular. `Valoración` distingue precios corrientes y constantes cuando los metadatos o el concepto contable permiten inferirlo; los índices y variaciones se marcan `No aplica`, y los importes sin evidencia suficiente siguen como `No informado`.

Los campos descriptivos y de procedencia que también conserva cada registro son `ID`, `Código fuente`, `Variable`, `Descripción`, `Pestaña BD`, `Columna BD`, `Archivo origen`, `Hoja origen`, `Origen`, `Fuente`, `Catálogo ID`, `Dataset ID`, `Distribución ID`, `Título dataset`, `Tema dataset`, `Responsable dataset`, `Fuente de valores` y `Estado`.

La vista **Indicadores IIEP** presenta en mosaico los grupos de series elaborados por investigadores del IIEP; cada tarjeta muestra el título, los autores, un resumen y la cantidad de series con su período. El mosaico es una grilla (tres tarjetas por fila en escritorio, dos en tableta, una en el celular) en la que todas las tarjetas miden lo mismo, el alto de la más alta, con el botón «Abrir» abajo; un grupo puede declarar `autores_tarjeta` si su tarjeta lleva otra autoría que el encabezado de su página. Al abrir un grupo se ven su descripción, tarjetas con el último dato de cada serie (con la variación en 12 meses y la fecha común una sola vez), un selector de series en píldoras con las destacadas por defecto, un gráfico con período de 5 años, 10 años o todo, la descarga de datos y anexos, y la definición de cada serie. Cada serie conserva su color en el gráfico y en su tarjeta, y la selección se recuerda al cambiar de vista. Los grupos se definen en `GRUPOS` de `view_iiep.py` por código fuente o por (`Código fuente`, `ID`), con etiquetas cortas, colores y series destacadas; hoy son «Reservas Internacionales de la Argentina» (código `iiep-rin`, con la metodología en `anexos/IIEP/`), «Índice de Incertidumbre Multidimensional» (`iiep-incertidumbre`, de Hermes Fernández, con un gráfico de barras apiladas de la contribución de cada variable), «Índice de Restricción a la Compra de Dólares para Atesoramiento» (`iiep-restriccion`, en escalón, con la tabla de eventos de la hoja `IIEP Restriccion eventos` y sus marcas en el gráfico) e «ITCRB Estados Unidos (1958 - Actualidad)». Los dos indicadores de «Dollars Left Untouched» muestran la cita del documento presentado en la AAEP. Esas series también aparecen en el buscador general con institución IIEP.

El grupo **Actividad Provincial** (código `iiep-actividad-provincial`, entrada de `GRUPOS` antes de la de ITCRB, que queda última) tiene página propia (campo opcional `pagina="provincial"` al final de `GrupoIIEP`; `_detalle` deriva a `_detalle_provincial`): selector de jurisdicciones, base junio 2022 = 100 o niveles, KPIs (último mes, agregado nacional, mayor y menor variación), ranking en barras de la variación desde junio de 2022 o interanual, nota metodológica y descargas Excel/CSV de lo seleccionado; su autor es Joaquín Waldman (IIEP, UBA-CONICET).

«Inflaciones Crónicas» y «Programas de Estabilización» no son series de tiempo y tienen página propia: cada grupo declara `pagina=` (`_detalle` le pasa el control a `view_inflacion_cronica.mostrar` o a `view_programas_estabilizacion.mostrar`) y `meta=`, el texto de su tarjeta en el mosaico (campo opcional de `GrupoIIEP`). «Inflaciones Crónicas» (Waldman, 2026, documento de trabajo del IIEP-Baires) lee la hoja de eventos `IIEP Inflacion brotes` y muestra cuatro cifras, dos resultados del documento, los brotes por década, la grilla de los 105 países por década (la fecha de cada brote al tocar su cuadrito), una tabla de los 286 brotes filtrable por región, país y clasificación, un Excel (Brotes, Brotes por año, Definiciones), el CSV de brotes y las definiciones. «Programas de Estabilización» (Palazzo, Rapetti y Waldman, 2025) lee `IIEP Programas estabilizacion` y `BM Inflacion anual A` y muestra cuatro cifras, los hallazgos del artículo, una línea de tiempo por país (franja de inflación anual por clases y cada programa con la forma de su resultado; período completo o 1980–1995 y tres órdenes; un clic en una marca filtra la tabla), la tabla de los 46 programas con filtros por país y resultado, un Excel (Programas, Inflación anual, Definiciones), el CSV de programas y las definiciones. En celular la línea de tiempo mide 720 px y se desliza. En las hojas de eventos de la base (`IIEP Inflacion brotes`, `IIEP Programas estabilizacion`) la columna `fecha` es el mes y su día es el orden del evento dentro del mes (columna `Orden en el mes`), no una fecha real; el mes está en `Mes`.

La base publicada contiene únicamente series graficables. Las fuentes documentales se incorporarán más adelante con un esquema específico. La tarjeta Daniel Heymann se alimenta de la serie mensual histórica del IIEP: usa `Importación (implícito)` reescalada antes de enero de 1997 y el promedio mensual oficial `ITCRB Estados Unidos` del BCRA desde esa fecha. SeriesMacro la localiza por su ID estable en `Codificacion`.

Las series de Hacienda están temporalmente excluidas de la búsqueda hasta que se reemplace su scraper.

## Excel de coyuntura

`coyuntura/coyuntura iiep reemplazar.xlsx` es el libro del informe de coyuntura que actualiza SeriesScraper (`python -m coyuntura.actualizador` lo copia acá). No tiene enlace visible: en Series Macro, escribir «abrete sesamo» en el buscador y pulsar Enter muestra el botón **Descargar Excel de coyuntura** (`utils.pide_coyuntura` ignora tildes, mayúsculas y espacios). Si el archivo no está en el repositorio, la app lo descarga de `COYUNTURA_URL` (con `COYUNTURA_TOKEN` como Bearer si hace falta) definidos en `.streamlit/secrets.toml`, lo que permite servirlo sin versionarlo en un repositorio público; si tampoco está configurado, avisa que todavía no se publicó.

Las series del IMIG propio (`mecon-imig`) se publican; el resto de Hacienda sigue oculto hasta que se reemplace su scraper.

## Pendientes de limpieza

- `estetica/DH.png` no está referenciado por el código. Se conserva por decisión del usuario; puede borrarse más adelante si se confirma que no hace falta.

## Pruebas

`venv\Scripts\python.exe -m unittest discover -s tests` corre las pruebas unitarias y los flujos de navegación con `AppTest` sobre la base publicada en `bds/` (tardan alrededor de un minuto).
