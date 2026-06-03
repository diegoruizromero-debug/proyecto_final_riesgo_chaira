# Ruta de datos reales y cumplimiento de objetivos

## Proposito

La plataforma no debe quedarse como un visor con datos de ejemplo. Para que responda al planteamiento del problema, debe integrar informacion real o derivada de fuentes abiertas y convertirla en insumos utiles para la gestion del riesgo territorial.

## Problema que se atiende

En Cartagena del Chaira la informacion territorial relevante para la gestion del riesgo se encuentra dispersa entre reportes locales, datos ambientales, imagenes satelitales y cartografia institucional. La plataforma aporta una primera solucion al organizar esos datos en una base espacial, clasificarlos por severidad y permitir su visualizacion para priorizar zonas de revision.

## Flujo de solucion propuesto

1. Obtener datos reales de fuentes abiertas.
2. Procesar variables ambientales en Google Earth Engine.
3. Exportar resultados como GeoJSON o GeoTIFF.
4. Cargar las capas en QGIS y PostGIS.
5. Convertir alertas satelitales en reportes de riesgo derivados.
6. Registrar reportes de usuario desde la interfaz web.
7. Cruzar reportes con variables ambientales y catastrales basicas.
8. Visualizar prioridades en el mapa y en paneles alfanumericos.
9. Permitir que el administrador revise, valide, descarte o cierre reportes.

## Reportes reales o derivados

La plataforma puede alimentar la tabla `reporte_riesgo` desde tres entradas:

| Entrada | Mecanismo | Ejemplo |
| --- | --- | --- |
| Usuario | Formulario web | Un habitante reporta inundacion, incendio o erosion. |
| Coordenada espacial | Clic sobre el mapa | Se ubica un punto de riesgo sin escribir coordenadas manualmente. |
| Sensor remoto | Earth Engine + PostGIS | Foco de calor FIRMS o perdida de bosque Hansen. |

## Como se cumple cada objetivo especifico

### Objetivo 1: base de datos espacial

Se cumple con PostgreSQL/PostGIS mediante tablas para usuarios, roles, reportes, variables ambientales, informacion catastral, evidencias, historial y zonas de riesgo.

Evidencia sugerida: pantallazo de DBeaver mostrando el esquema `riesgo_chaira` y la vista `v_reportes_riesgo`.

### Objetivo 2: interfaz cliente-servidor con roles

Se cumple con un frontend Leaflet servido por Apache y una API Flask que conecta con PostGIS. El rol `usuario` registra y consulta reportes. El rol `administrador` revisa, modifica y elimina registros.

Evidencia sugerida: pantallazos de inicio de sesion como usuario y como administrador.

### Objetivo 3: ingreso de reportes

Se cumple con tres mecanismos:

- formulario alfanumerico;
- coordenadas manuales;
- captura de ubicacion mediante clic en el mapa.

Evidencia sugerida: crear un reporte nuevo y mostrarlo en el mapa.

### Objetivo 4: visualizacion espacial

Se cumple con:

- simbolizacion tematica por severidad;
- circulos de influencia de 2 km;
- densidad simple de reportes;
- agrupacion por tipo de riesgo.

Evidencia sugerida: mapa con capas activadas y leyenda.

### Objetivo 5: visualizacion alfanumerica

Se cumple con:

- indicadores de total de reportes, severidad y personas expuestas;
- lista filtrable de reportes;
- lectura rapida del estado territorial;
- panel de prioridades;
- indicadores administrativos por usuario y categoria.

Evidencia sugerida: pantallazo del panel lateral con filtros y metricas.

### Objetivo 6: variables ambientales reales

Se cumple incorporando datos de Earth Engine:

- focos de calor para incendios;
- perdida de bosque para deforestacion;
- lluvia acumulada para contexto hidrometeorologico;
- pendiente para condicion del terreno;
- agua superficial para exposicion a cuerpos de agua.

Evidencia sugerida: pantallazo de Earth Engine con las capas y pantallazo de QGIS/PostGIS despues de cargarlas.

### Objetivo 7: priorizacion territorial

Se cumple con el indice de riesgo y la generacion de zonas prioritarias. El prototipo no reemplaza estudios oficiales, pero ayuda a ordenar donde revisar primero.

Evidencia sugerida: tabla de prioridades y zona de riesgo generada desde reportes altos o criticos.

## Que debes explicar en el informe

1. La plataforma integra informacion que antes estaba dispersa.
2. Los reportes de usuario representan conocimiento local.
3. Las alertas de Earth Engine aportan evidencia satelital.
4. La base PostGIS permite almacenar y cruzar datos espaciales.
5. Leaflet permite visualizar los resultados de forma liviana.
6. El administrador agrega control de calidad porque puede validar, descartar o cerrar reportes.
7. El sistema entrega una priorizacion inicial para orientar verificacion en campo.

## Advertencia metodologica

Los focos de calor y las perdidas de bosque son alertas derivadas de sensores remotos. En el informe deben presentarse como insumos para revision y no como eventos oficialmente confirmados, a menos que se contrasten con informacion institucional o de campo.
