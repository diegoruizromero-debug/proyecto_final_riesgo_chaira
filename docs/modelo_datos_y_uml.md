# Modelo de datos y UML

Proyecto: **Plataforma Inteligente para la Identificacion de Riesgo Territorial en Cartagena del Chaira, Caqueta**.

Este documento complementa la propuesta inicial del proyecto final. Presenta el modelo de datos, los actores principales, los casos de uso, la arquitectura cliente-servidor y el flujo de procesamiento de informacion ambiental con Google Earth Engine.

## 1. Modelo conceptual de datos

El sistema se organiza alrededor del **reporte de riesgo territorial**. Cada reporte tiene una geometria puntual, informacion alfanumerica, posible informacion catastral basica, variables ambientales calculadas y evidencias asociadas.

```mermaid
erDiagram
    USUARIO ||--o{ REPORTE_RIESGO : registra
    UNIDAD_TERRITORIAL ||--o{ REPORTE_RIESGO : contiene
    REPORTE_RIESGO ||--o| INFO_CATASTRAL_BASICA : describe
    REPORTE_RIESGO ||--o| VARIABLE_AMBIENTAL : evalua
    REPORTE_RIESGO ||--o{ EVIDENCIA_REPORTE : adjunta
    REPORTE_RIESGO ||--o{ HISTORIAL_REPORTE : registra_cambios
    USUARIO ||--o{ HISTORIAL_REPORTE : administra
    ZONA_RIESGO ||--o{ ZONA_REPORTE : contiene
    REPORTE_RIESGO ||--o{ ZONA_REPORTE : pertenece
    CAPA_AMBIENTAL_GEE }o--o{ VARIABLE_AMBIENTAL : alimenta

    USUARIO {
        bigint id_usuario PK
        varchar nombre
        varchar correo
        varchar rol
        boolean activo
    }

    UNIDAD_TERRITORIAL {
        bigint id_unidad PK
        varchar codigo_dane
        varchar nombre
        varchar tipo
        geometry geom
    }

    REPORTE_RIESGO {
        bigint id_reporte PK
        bigint id_usuario FK
        bigint id_unidad FK
        varchar tipo_riesgo
        varchar severidad
        varchar estado
        geometry geom
    }

    INFO_CATASTRAL_BASICA {
        bigint id_catastral PK
        bigint id_reporte FK
        varchar codigo_predial
        varchar uso_suelo
        varchar tipo_construccion
        integer personas_expuestas
    }

    VARIABLE_AMBIENTAL {
        bigint id_variable PK
        bigint id_reporte FK
        numeric distancia_agua_m
        numeric pendiente_grados
        numeric precipitacion_mm
        integer perdida_bosque_anio
        integer cantidad_focos_5km
    }

    CAPA_AMBIENTAL_GEE {
        bigint id_capa PK
        varchar nombre
        varchar variable
        varchar fuente
        varchar periodo
        geometry geom_cobertura
    }

    ZONA_RIESGO {
        bigint id_zona PK
        varchar nivel_riesgo
        numeric indice_riesgo
        geometry geom
    }

    ZONA_REPORTE {
        bigint id_zona FK
        bigint id_reporte FK
        varchar criterio_asignacion
    }
```

## 2. Diagrama de clases

```mermaid
classDiagram
    class Usuario {
        +id_usuario
        +nombre
        +correo
        +rol
        +registrarReporte()
        +consultarReportes()
    }

    class Administrador {
        +validarReporte()
        +editarReporte()
        +eliminarReporte()
        +generarIndicadores()
    }

    class ReporteRiesgo {
        +id_reporte
        +tipo_riesgo
        +severidad
        +estado
        +geom
        +calcularIndice()
    }

    class InfoCatastralBasica {
        +codigo_predial
        +uso_suelo
        +tipo_construccion
        +personas_expuestas
    }

    class VariableAmbiental {
        +distancia_agua_m
        +pendiente_grados
        +precipitacion_mm
        +perdida_bosque_anio
        +cantidad_focos_5km
    }

    class CapaAmbientalGEE {
        +nombre
        +variable
        +fuente
        +periodo
        +procesar()
        +exportar()
    }

    class ZonaRiesgo {
        +nivel_riesgo
        +indice_riesgo
        +geom
    }

    Usuario <|-- Administrador
    Usuario "1" --> "0..*" ReporteRiesgo : registra
    ReporteRiesgo "1" --> "0..1" InfoCatastralBasica : tiene
    ReporteRiesgo "1" --> "0..1" VariableAmbiental : evalua
    CapaAmbientalGEE "1" --> "0..*" VariableAmbiental : alimenta
    ZonaRiesgo "1" --> "0..*" ReporteRiesgo : agrupa
```

## 3. Casos de uso

```mermaid
flowchart LR
    Usuario([Usuario])
    Admin([Administrador])

    UC1[Registrar reporte de riesgo]
    UC2[Seleccionar ubicacion en mapa]
    UC3[Ingresar informacion catastral basica]
    UC4[Consultar mapa tematico]
    UC5[Consultar tabla y graficos]
    UC6[Filtrar reportes]
    UC7[Validar reporte]
    UC8[Editar reporte]
    UC9[Eliminar reporte]
    UC10[Generar mapa de calor]
    UC11[Consultar zonas criticas]
    UC12[Actualizar capas ambientales]

    Usuario --> UC1
    Usuario --> UC2
    Usuario --> UC3
    Usuario --> UC4
    Usuario --> UC5
    Usuario --> UC6

    Admin --> UC7
    Admin --> UC8
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11
    Admin --> UC12
```

## 4. Arquitectura cliente-servidor

```mermaid
flowchart TB
    subgraph Cliente["Cliente web"]
        HTML[HTML/CSS/JavaScript]
        Leaflet[Leaflet]
        Turf[Turf.js]
        Chart[Chart.js]
    end

    subgraph Servidor["Servidor de aplicacion"]
        Flask[API Flask]
        Auth[Control de roles]
        Servicios[Servicios REST]
    end

    subgraph Datos["Capa de datos"]
        PostGIS[(PostgreSQL/PostGIS)]
        GeoJSON[GeoJSON exportado]
        Raster[Capas raster o CSV]
    end

    subgraph GEE["Google Earth Engine"]
        Hansen[Deforestacion]
        Agua[Agua superficial]
        CHIRPS[Precipitacion]
        SRTM[Pendiente]
        FIRMS[Focos de calor]
    end

    HTML --> Leaflet
    HTML --> Turf
    HTML --> Chart
    Leaflet --> Flask
    Chart --> Flask
    Flask --> Auth
    Flask --> Servicios
    Servicios --> PostGIS
    GEE --> GeoJSON
    GEE --> Raster
    GeoJSON --> PostGIS
    Raster --> PostGIS
```

## 5. Flujo de procesamiento ambiental

```mermaid
sequenceDiagram
    participant GEE as Google Earth Engine
    participant Archivo as GeoJSON/GeoTIFF/CSV
    participant DB as PostGIS
    participant API as Flask API
    participant Web as Leaflet/Turf.js

    GEE->>GEE: Procesar deforestacion, agua, lluvia, pendiente e incendios
    GEE->>Archivo: Exportar capas ambientales
    Archivo->>DB: Cargar capas o indicadores derivados
    Web->>API: Registrar reporte de riesgo
    API->>DB: Guardar geometria y atributos
    DB->>DB: Calcular proximidades e indice preliminar
    API->>Web: Enviar GeoJSON e indicadores
    Web->>Web: Visualizar mapa, graficos, heatmap y clusteres
```

## 6. Diccionario inicial de datos

| Tabla | Proposito | Geometria |
|---|---|---|
| `usuario` | Almacena usuarios y administradores. | No aplica |
| `unidad_territorial` | Representa municipio, veredas, centros poblados o zonas de analisis. | MultiPolygon EPSG:4326 |
| `reporte_riesgo` | Registra eventos o condiciones de riesgo territorial reportadas. | Point EPSG:4326 |
| `info_catastral_basica` | Guarda datos prediales o territoriales ingresados manualmente. | No aplica |
| `variable_ambiental` | Guarda indicadores ambientales calculados para cada reporte. | No aplica |
| `capa_ambiental_gee` | Documenta capas ambientales procesadas desde Earth Engine. | MultiPolygon EPSG:4326 opcional |
| `zona_riesgo` | Representa zonas de riesgo generadas por analisis espacial. | MultiPolygon EPSG:4326 |
| `zona_reporte` | Relaciona zonas de riesgo con reportes incluidos en cada zona. | No aplica |
| `evidencia_reporte` | Guarda rutas de imagenes o documentos asociados al reporte. | No aplica |
| `historial_reporte` | Registra ediciones, validaciones y eliminaciones administrativas. | No aplica |

## 7. Reglas de negocio iniciales

- Todo reporte debe tener ubicacion espacial en EPSG:4326.
- Cada reporte puede tener una ficha catastral basica asociada.
- Cada reporte puede tener variables ambientales calculadas a partir de capas procesadas.
- Los roles permitidos son `usuario` y `administrador`.
- Los niveles de severidad permitidos son `baja`, `media`, `alta` y `critica`.
- El administrador puede validar, editar, descartar o cerrar reportes.
- El indice de riesgo inicial se calcula como una aproximacion combinando severidad, cercania al agua, pendiente, deforestacion y focos de calor.
