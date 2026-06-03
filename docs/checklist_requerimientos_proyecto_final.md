# Checklist de cumplimiento del proyecto final

Proyecto: Plataforma Inteligente para la Identificacion de Riesgo Territorial en Cartagena del Chaira.

## Pautas generales

| Requerimiento | Estado | Evidencia en el proyecto |
| --- | --- | --- |
| Tematica de interes | Cumplido | Gestion del riesgo territorial en Cartagena del Chaira. |
| Metodologia de planeacion | Parcial | Propuesta y modelo definidos. Falta explicarla en la memoria final. |
| Stack tecnologico justificado | Cumplido | PostGIS, Flask, Leaflet, Apache, Turf/Earth Engine como fuentes/analisis planeado. |
| Roles diferenciados | Cumplido | Login con credenciales, token de sesion y permisos diferenciados para usuario/administrador. |
| Interfaces de consulta y visualizacion | Cumplido inicial | Dashboard Leaflet con filtros, indicadores, reportes y capas espaciales. |
| Modelo de datos | Cumplido | SQL con usuarios, reportes, catastro, variables ambientales, zonas, evidencias e historial. |
| Codigo libre | Cumplido | PostgreSQL/PostGIS, Flask, Leaflet, JavaScript, Apache. |
| Arquitectura cliente-servidor | Cumplido | Cliente Leaflet, API Flask, base PostGIS. |

## Rol Usuario

| Requerimiento | Estado | Implementacion |
| --- | --- | --- |
| Ingreso de informacion espacial y alfanumerica, minimo 3 mecanismos | Cumplido inicial | Formulario alfanumerico, coordenadas manuales, captura de punto por clic en mapa, variables ambientales/catastrales basicas. |
| Visualizacion espacial, minimo 3 mecanismos | Cumplido inicial | Mapa tematico por severidad, zonas de influencia de 2 km, densidad simple por severidad, agrupacion por tipo de riesgo. |
| Visualizacion alfanumerica, minimo 3 mecanismos | Cumplido inicial | Indicadores resumen, semaforo de severidad, listado filtrable de reportes, prioridades territoriales. |

## Rol Administrador

| Requerimiento | Estado | Implementacion |
| --- | --- | --- |
| Modificacion o eliminacion de datos, minimo 2 mecanismos | Cumplido | Actualizar estado/severidad de reporte y eliminar reporte desde seccion administrador con sesion de administrador. |
| Visualizacion espacial, minimo 2 mecanismos | Cumplido inicial | Agrupacion por tipo de riesgo y zonas de influencia/densidad. |
| Visualizacion alfanumerica, minimo 2 mecanismos | Cumplido inicial | Usuarios activos y tendencia de reportes por categoria. |

## Entregables

| Entregable | Estado | Falta |
| --- | --- | --- |
| Documento de memoria | Pendiente | Redactar memoria final con problema, metodologia, modelo, tecnologias, interfaces y resultados. |
| Codigo fuente en GitHub | Pendiente | Crear repositorio y subir carpeta del proyecto. |
| Video de sustentacion | Pendiente | Grabar demostracion funcional y explicacion tecnica. |

## Pendientes recomendados para fortalecer la investigacion

1. Reemplazar datos sinteticos por datos reales o semirreales.
2. Incorporar capas ambientales desde Google Earth Engine: deforestacion, focos de calor, agua superficial, pendiente o precipitacion.
3. Publicar al menos una capa en GeoServer como WMS/WFS para reforzar lo visto en clase.
4. Exportar capturas del funcionamiento para la memoria.
5. Preparar una narrativa clara: la plataforma prioriza territorios donde se requiere validacion en campo y respuesta preventiva.

## Usuarios de prueba

| Rol | Correo | Contrasena |
| --- | --- | --- |
| Usuario | usuario.demo@riesgo.local | usuario123 |
| Administrador | admin.demo@riesgo.local | admin123 |
