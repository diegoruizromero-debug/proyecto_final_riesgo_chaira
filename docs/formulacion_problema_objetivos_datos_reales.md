# Formulacion del proyecto y estrategia de datos reales

## Titulo propuesto

Plataforma inteligente para la identificacion y priorizacion de riesgo territorial en Cartagena del Chaira, Caqueta, integrando informacion ambiental, catastral y geoespacial.

## Planteamiento del problema

Cartagena del Chaira se localiza en una zona amazonica con alta importancia ambiental y con dinamicas territoriales complejas asociadas a deforestacion, expansion de actividades agropecuarias, ocupacion rural dispersa, cercania a cuerpos de agua y presencia de eventos asociados a incendios o quemas. Estas condiciones pueden incrementar la exposicion de poblacion, predios e infraestructura frente a diferentes amenazas territoriales.

Uno de los principales problemas para apoyar la gestion del riesgo es que la informacion se encuentra dispersa en diferentes fuentes: reportes comunitarios, bases catastrales, imagenes satelitales, capas de cobertura boscosa, focos de calor, precipitacion, relieve y limites administrativos. Esta dispersion dificulta tener una lectura integrada del territorio, identificar zonas criticas y priorizar acciones preventivas o de verificacion en campo.

Aunque una plataforma de este tipo no reemplaza los estudios tecnicos especializados ni los procesos oficiales de gestion del riesgo, si puede funcionar como un prototipo inicial de apoyo a la decision. Su aporte consiste en integrar datos espaciales y alfanumericos en una sola herramienta web, permitiendo registrar eventos, consultar variables ambientales, clasificar niveles de severidad y orientar la priorizacion territorial.

## Pregunta orientadora

Como puede una plataforma web geoespacial integrar reportes territoriales, variables ambientales y datos catastrales basicos para apoyar la identificacion y priorizacion inicial de zonas con riesgo en Cartagena del Chaira?

## Objetivo general

Desarrollar un prototipo de plataforma web geoespacial para la identificacion, registro, visualizacion y priorizacion inicial de riesgos territoriales en Cartagena del Chaira, integrando informacion ambiental, catastral basica y reportes espaciales mediante tecnologias de codigo libre.

## Objetivos especificos

1. Disenar e implementar una base de datos espacial en PostgreSQL/PostGIS para almacenar usuarios, roles, reportes de riesgo, informacion catastral basica, variables ambientales, evidencias e historial administrativo.
2. Implementar una interfaz web cliente-servidor que permita el acceso diferenciado por roles de usuario y administrador.
3. Permitir el ingreso de reportes de riesgo mediante formulario alfanumerico, coordenadas manuales y captura espacial por clic sobre el mapa.
4. Visualizar la informacion espacial mediante mapas tematicos por severidad, zonas de influencia, densidad simple y agrupacion de reportes por tipo de riesgo.
5. Visualizar la informacion alfanumerica mediante indicadores, listados filtrables, semaforo de severidad, prioridades territoriales e indicadores administrativos.
6. Incorporar variables ambientales reales o derivadas de fuentes oficiales y satelitales, tales como deforestacion, focos de calor, precipitacion, pendiente y cercania a cuerpos de agua.
7. Proponer un flujo de analisis que convierta datos ambientales y reportes territoriales en insumos para priorizar zonas que requieren verificacion en campo o atencion preventiva.

## Alcance del prototipo

La plataforma se plantea como una herramienta inicial de apoyo a la gestion del riesgo. No pretende emitir conceptos oficiales de amenaza, vulnerabilidad o riesgo, sino organizar informacion territorial para ayudar a responder preguntas como:

- Donde se concentran los reportes de riesgo?
- Que reportes tienen mayor severidad?
- Que zonas requieren verificacion prioritaria?
- Que variables ambientales pueden estar asociadas al reporte?
- Que usuarios registran mas informacion?
- Que reportes ya fueron revisados, validados o descartados?

## Estrategia de datos reales

La plataforma puede trabajar con tres tipos de datos:

1. Reportes de usuario: registros creados desde la interfaz web por usuarios de la plataforma.
2. Alertas ambientales derivadas: puntos o poligonos generados a partir de datos satelitales, por ejemplo focos de calor o perdida de bosque.
3. Capas de contexto territorial: limites administrativos, cartografia base, informacion catastral basica, rios, coberturas, relieve y precipitacion.

## Fuentes recomendadas

| Variable | Fuente sugerida | Uso dentro del proyecto |
| --- | --- | --- |
| Limites administrativos | DANE - Marco Geoestadistico Nacional | Delimitar municipio, centros poblados o unidades de analisis. |
| Cartografia base y catastro | IGAC - Datos abiertos geoespaciales / Catastro multiproposito | Contexto predial o territorial, sin exponer informacion sensible. |
| Deforestacion | IDEAM - Sistema de Monitoreo de Bosques y Carbono / RNZD / Hansen Global Forest Change en GEE | Identificar perdida de bosque y zonas de presion ambiental. |
| Focos de calor | NASA FIRMS / VIIRS o MODIS en Google Earth Engine | Convertir focos recientes en alertas de incendio o quema. |
| Precipitacion | CHIRPS en Google Earth Engine | Relacionar eventos con lluvia acumulada. |
| Pendiente | SRTM o NASADEM en Google Earth Engine | Identificar condiciones topograficas asociadas a movimientos en masa o accesibilidad. |
| Agua superficial | JRC Global Surface Water en Google Earth Engine | Medir cercania a cuerpos de agua para alertas de inundacion. |

## Como convertir datos reales en reportes o alertas

### Incendios o quemas

Los puntos de FIRMS/VIIRS pueden cargarse como registros de tipo `incendio`. Cada punto puede almacenarse con fecha, coordenadas, distancia a centros poblados y cantidad de focos en un radio de analisis.

### Deforestacion

Las alertas o poligonos de perdida de bosque pueden convertirse en reportes de tipo `deforestacion`. El indice de riesgo puede aumentar cuando la perdida se ubica cerca de vias, cuerpos de agua, zonas pobladas o areas ambientalmente sensibles.

### Inundacion

No siempre se cuenta con reportes oficiales puntuales. Por eso, para el prototipo se pueden generar alertas derivadas combinando cercania a cuerpos de agua, lluvia acumulada y reportes ciudadanos. Estas alertas deben nombrarse como "zonas potenciales de revision", no como inundaciones confirmadas.

### Ocupacion vulnerable

Se puede analizar con datos catastrales basicos o reportes de campo, identificando predios o asentamientos con poblacion expuesta, materiales vulnerables, baja accesibilidad o proximidad a amenazas ambientales.

## Logica de priorizacion propuesta

El sistema prioriza reportes combinando:

- Severidad reportada.
- Personas expuestas.
- Cercania a cuerpos de agua.
- Presencia de focos de calor.
- Perdida de bosque.
- Pendiente.
- Estado del reporte.

El resultado no es un dictamen oficial, sino un indicador de priorizacion para orientar revision tecnica o trabajo de campo.

## Aporte a la gestion del riesgo

El aporte principal de la plataforma es integrar informacion dispersa y convertirla en una lectura territorial accionable. Esto permite a una entidad, comunidad o equipo tecnico:

- Registrar eventos y evidencias de manera georreferenciada.
- Identificar zonas con mayor concentracion de reportes.
- Clasificar reportes segun severidad y prioridad.
- Consultar variables ambientales asociadas a cada evento.
- Diferenciar funciones entre usuarios que reportan y administradores que validan.
- Generar insumos iniciales para planeacion, visitas de campo o seguimiento ambiental.

## Linea de investigacion futura

Como continuacion, la plataforma podria evolucionar hacia un sistema de monitoreo territorial que combine reportes comunitarios, sensores remotos y datos institucionales. Para ello seria necesario:

1. Validar datos con trabajo de campo.
2. Incorporar series temporales de deforestacion e incendios.
3. Comparar resultados con reportes oficiales de gestion del riesgo.
4. Ajustar el indice de riesgo con apoyo de expertos.
5. Implementar modelos predictivos o de aprendizaje automatico una vez exista suficiente informacion historica.
