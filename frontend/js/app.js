const API_BASE = "http://localhost:5000";
const LIMITE_MAPA = 1200;
const LIMITE_LISTA = 80;

const formatoNumero = new Intl.NumberFormat("es-CO");
const severidades = ["critica", "alta", "media", "baja"];
let reportesActuales = [];
let capturaActiva = false;
let sesion = leerSesion();
const capasDiferidas = {};
let capasContexto = {
    limite: null,
    claseSuelo: null,
    vias: null,
    hidrografia: null,
    equipamientos: null,
    coberturaVegetal: null,
    focosCalor: null,
    perdidaBosque: null,
};

const map = L.map("map").setView([1.335, -74.846], 9);

const osm = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap",
}).addTo(map);

const reportLayer = L.geoJSON(null, {
    pointToLayer: (feature, latlng) => {
        const severidad = feature.properties.severidad;
        return L.marker(latlng, {
            icon: L.divIcon({
                className: "",
                html: `<div class="risk-marker ${severidad}" style="background:${colorSeveridad(severidad)}"></div>`,
                iconSize: [28, 28],
                iconAnchor: [14, 14],
            }),
        });
    },
    onEachFeature: (feature, layer) => {
        const p = feature.properties;
        layer.bindPopup(popupReporte(p));
    },
}).addTo(map);

const influenceLayer = L.layerGroup();
const densityLayer = L.layerGroup();
const clusterLayer = L.layerGroup();
const captureLayer = L.layerGroup().addTo(map);
const turfLayer = L.layerGroup();
const limiteLayer = L.geoJSON(null, {
    style: {
        color: "#111827",
        weight: 2,
        fillOpacity: 0,
    },
});
const claseSueloLayer = L.geoJSON(null, {
    style: {
        color: "#16a34a",
        weight: 1,
        fillColor: "#86efac",
        fillOpacity: 0.08,
    },
});
const viasLayer = L.geoJSON(null, {
    style: {
        color: "#475569",
        weight: 1.4,
        opacity: 0.75,
    },
});
const hidrografiaLayer = L.geoJSON(null, {
    style: {
        color: "#0284c7",
        weight: 1.8,
        opacity: 0.85,
    },
});
const equipamientosLayer = L.geoJSON(null, {
    pointToLayer: (_feature, latlng) =>
        L.circleMarker(latlng, {
            radius: 5,
            color: "#ffffff",
            weight: 1,
            fillColor: "#7c3aed",
            fillOpacity: 0.9,
        }),
    style: {
        color: "#7c3aed",
        weight: 1,
        fillOpacity: 0.18,
    },
    onEachFeature: (feature, layer) => {
        const p = feature.properties || {};
        layer.bindPopup(`<strong>Equipamiento</strong><br>${p.name || p.amenity || p.healthcare || "Sin nombre"}`);
    },
});
const coberturaVegetalLayer = L.geoJSON(null, {
    style: (feature) => ({
        color: "#14532d",
        weight: 0.6,
        fillColor: colorCoberturaVegetal(feature.properties || {}),
        fillOpacity: 0.28,
    }),
    onEachFeature: (feature, layer) => {
        const p = feature.properties || {};
        layer.bindPopup(
            `<strong>Cobertura vegetal</strong><br>` +
            `${p.clase_nombre || p.clase_wc || "Sin clase"}<br>` +
            `Combustible: ${p.combustible_vegetal || p.combustible || "Sin dato"}`
        );
    },
});
const focosCalorLayer = L.geoJSON(null, {
    pointToLayer: (feature, latlng) =>
        L.circleMarker(latlng, {
            radius: 6,
            color: "#7f1d1d",
            weight: 1,
            fillColor: "#ef4444",
            fillOpacity: 0.9,
        }),
    onEachFeature: (feature, layer) => {
        const p = feature.properties || {};
        layer.bindPopup(
            `<strong>Foco de calor FIRMS</strong><br>` +
            `Fuente: ${p.capa || "GEE"}<br>` +
            `Intensidad: ${p.T21 || p.count || "Sin dato"}`
        );
    },
});
const perdidaBosqueLayer = L.geoJSON(null, {
    style: {
        color: "#b45309",
        weight: 0.8,
        fillColor: "#f97316",
        fillOpacity: 0.22,
    },
    onEachFeature: (feature, layer) => {
        const p = feature.properties || {};
        layer.bindPopup(
            `<strong>Perdida de bosque</strong><br>` +
            `Anio: ${p.lossyear ? 2000 + Number(p.lossyear) : p.anio_perdida || "Sin dato"}`
        );
    },
});

L.control.layers(
    { OpenStreetMap: osm },
    {
        "Limite municipal DANE": limiteLayer,
        "Clase suelo DANE": claseSueloLayer,
        "Vias OSM": viasLayer,
        "Rios / agua OSM": hidrografiaLayer,
        "Equipamientos OSM": equipamientosLayer,
        "Cobertura vegetal GEE": coberturaVegetalLayer,
        "Focos de calor GEE": focosCalorLayer,
        "Perdida bosque GEE": perdidaBosqueLayer,
        "Reportes tematicos": reportLayer,
        "Influencia 2 km": influenceLayer,
        "Densidad simple": densityLayer,
        "Agrupacion por tipo": clusterLayer,
        "Analisis Turf.js": turfLayer,
    },
    { collapsed: false }
).addTo(map);

document.getElementById("loginForm").addEventListener("submit", iniciarSesion);
document.getElementById("btnCerrarSesion").addEventListener("click", cerrarSesion);
document.getElementById("btnAplicar").addEventListener("click", cargarDatos);
document.getElementById("formReporte").addEventListener("submit", crearReporte);
document.getElementById("btnCapturarMapa").addEventListener("click", activarCapturaMapa);
document.getElementById("btnActualizarReporte").addEventListener("click", actualizarReporteAdmin);
document.getElementById("btnEliminarReporte").addEventListener("click", eliminarReporteAdmin);
document.getElementById("adminReporte").addEventListener("change", sincronizarFormularioAdmin);

map.on("overlayadd", (evento) => {
    cargarCapaDiferida(evento.name);
    if (evento.layer === influenceLayer) renderInfluencia(reportesActuales);
    if (evento.layer === densityLayer) renderDensidad(reportesActuales);
    if (evento.layer === clusterLayer) renderClustersPorTipo(reportesActuales);
    if (evento.layer === turfLayer) renderAnalisisTurf(reportesActuales);
});

map.on("click", (evento) => {
    if (!capturaActiva) return;
    document.getElementById("latReporte").value = evento.latlng.lat.toFixed(6);
    document.getElementById("lonReporte").value = evento.latlng.lng.toFixed(6);
    captureLayer.clearLayers();
    L.marker(evento.latlng).addTo(captureLayer).bindPopup("Punto capturado para nuevo reporte").openPopup();
    capturaActiva = false;
    document.getElementById("btnCapturarMapa").textContent = "Capturar punto en mapa";
});

function colorSeveridad(severidad) {
    const colores = {
        baja: "#22c55e",
        media: "#eab308",
        alta: "#f97316",
        critica: "#dc2626",
    };
    return colores[severidad] || "#64748b";
}

function pesoSeveridad(severidad) {
    const pesos = {
        baja: 1,
        media: 2,
        alta: 3,
        critica: 4,
    };
    return pesos[severidad] || 1;
}

function numero(valor) {
    if (valor === null || valor === undefined || valor === "") return "--";
    return formatoNumero.format(Number(valor));
}

function textoCapital(valor) {
    if (!valor) return "--";
    return valor.charAt(0).toUpperCase() + valor.slice(1).replaceAll("_", " ");
}

function textoTipo(valor) {
    const nombres = {
        inundacion: "Inundacion",
        incendio: "Incendio",
        deforestacion: "Deforestacion",
        ocupacion_vulnerable: "Ocupacion vulnerable",
        movimiento_masa: "Movimiento en masa",
    };
    return nombres[valor] || textoCapital(valor);
}

function colorCoberturaVegetal(propiedades) {
    const clase = Number(propiedades.clase_wc || propiedades.Map || propiedades.label);
    const colores = {
        10: "#166534",
        20: "#a16207",
        30: "#84cc16",
        40: "#e879f9",
        50: "#dc2626",
        60: "#a8a29e",
        70: "#e5e7eb",
        80: "#0284c7",
        90: "#0f766e",
        95: "#059669",
        100: "#fde68a",
    };
    return colores[clase] || "#86efac";
}

function popupReporte(p) {
    return `
        <strong>${p.codigo_reporte} - ${p.titulo}</strong><br>
        Tipo: ${textoTipo(p.tipo_riesgo)}<br>
        Severidad: ${textoCapital(p.severidad)}<br>
        Estado: ${textoCapital(p.estado)}<br>
        Personas expuestas: ${numero(p.personas_expuestas)}<br>
        Indice: ${p.indice_riesgo ?? "Sin calculo"}<br>
        <hr>
        Agua: ${numero(p.distancia_agua_m)} m<br>
        Lluvia: ${numero(p.precipitacion_mm)} mm<br>
        Focos calor 5 km: ${numero(p.cantidad_focos_5km)}
        <hr>
        Via cercana: ${numero(p.distancia_via_m)} m<br>
        Construcciones 500 m: ${numero(p.construcciones_500m)}<br>
        Equipamientos 2 km: ${numero(p.equipamientos_2km)}<br>
        Clase suelo: ${p.clase_suelo || "Sin dato"}<br>
        Cobertura vegetal: ${p.cobertura_vegetal || "Sin dato"}<br>
        Combustible vegetal: ${p.combustible_vegetal || "Sin dato"}<br>
        Perdida bosque cercana: ${numero(p.distancia_perdida_bosque_m)} m
    `;
}

async function apiJson(path, options = {}) {
    const headers = {
        "Content-Type": "application/json",
        ...(options.headers || {}),
    };
    if (sesion?.token) {
        headers.Authorization = `Bearer ${sesion.token}`;
    }

    const respuesta = await fetch(`${API_BASE}${path}`, {
        ...options,
        headers,
    });
    const data = await respuesta.json();
    if (!respuesta.ok) {
        throw new Error(data.error || `Error HTTP ${respuesta.status}`);
    }
    return data;
}

function filtrosQuery() {
    const params = new URLSearchParams();
    const tipo = document.getElementById("tipoFiltro").value;
    const severidad = document.getElementById("severidadFiltro").value;
    if (tipo) params.set("tipo", tipo);
    if (severidad) params.set("severidad", severidad);
    params.set("limite", LIMITE_MAPA);
    return params.toString();
}

async function cargarDatos() {
    try {
        document.getElementById("estadoApi").textContent = "Cargando";
        const query = filtrosQuery();
        const suffix = query ? `?${query}` : "";
        const solicitudes = [
            apiJson(`/api/reportes${suffix}`),
            apiJson("/api/resumen"),
            apiJson(`/api/reportes_geojson${suffix}`),
            apiJson("/api/priorizacion?limite=20").catch(() => []),
            apiJson("/api/contexto/resumen").catch(() => []),
        ];

        if (esAdmin()) {
            solicitudes.push(apiJson("/api/admin/usuarios_activos"));
            solicitudes.push(apiJson("/api/admin/tendencia_categoria"));
        }

        const [reportes, resumen, geojson, priorizacion = [], contexto = [], usuarios = [], tendencia = []] = await Promise.all(solicitudes);

        reportesActuales = reportes;
        renderReportes(reportes);
        renderResumenSeveridad(reportes, resumen);
        renderPrioridades(priorizacion.length > 0 ? priorizacion : reportes);
        renderLectura(reportes);
        renderMetricas(reportes, resumen);
        renderContextoResumen(contexto);
        renderMapa(geojson, reportes);
        if (esAdmin()) {
            renderAdminSelect(reportes);
            renderUsuariosActivos(usuarios);
            renderTendencia(tendencia);
        }

        document.getElementById("estadoApi").textContent = "Activa";
    } catch (error) {
        document.getElementById("estadoApi").textContent = "Error";
        console.error(error);
        if (String(error.message).toLowerCase().includes("sesion") || String(error.message).toLowerCase().includes("permisos")) {
            cerrarSesion();
            alert("La sesion no es valida o expiro. Inicia sesion nuevamente.");
        } else {
            alert("No se pudo cargar la informacion. Verifica que Flask este activo y que hayas iniciado sesion.");
        }
    }
}

function renderMapa(geojson, reportes) {
    reportLayer.clearLayers();
    influenceLayer.clearLayers();
    densityLayer.clearLayers();
    clusterLayer.clearLayers();
    turfLayer.clearLayers();

    reportLayer.addData(geojson);
    if (map.hasLayer(influenceLayer)) renderInfluencia(reportes);
    if (map.hasLayer(densityLayer)) renderDensidad(reportes);
    if (map.hasLayer(clusterLayer)) renderClustersPorTipo(reportes);
    if (map.hasLayer(turfLayer)) renderAnalisisTurf(reportes);

    if (reportLayer.getLayers().length > 0) {
        map.fitBounds(reportLayer.getBounds(), { padding: [55, 55], maxZoom: 12 });
    }
}

function renderInfluencia(reportes) {
    reportes
        .filter((reporte) => ["alta", "critica"].includes(reporte.severidad))
        .slice(0, 500)
        .forEach((reporte) => {
        L.circle([reporte.latitud, reporte.longitud], {
            radius: 2000,
            color: colorSeveridad(reporte.severidad),
            weight: 1,
            fillColor: colorSeveridad(reporte.severidad),
            fillOpacity: 0.08,
        }).addTo(influenceLayer);
    });
}

function renderDensidad(reportes) {
    reportes
        .filter((reporte) => ["alta", "critica"].includes(reporte.severidad))
        .slice(0, 600)
        .forEach((reporte) => {
        const peso = pesoSeveridad(reporte.severidad);
        L.circle([reporte.latitud, reporte.longitud], {
            radius: 1200 + peso * 650,
            color: "transparent",
            fillColor: colorSeveridad(reporte.severidad),
            fillOpacity: 0.16 + peso * 0.025,
        }).addTo(densityLayer);
    });
}

function renderClustersPorTipo(reportes) {
    const grupos = {};
    reportes.forEach((reporte) => {
        if (!grupos[reporte.tipo_riesgo]) {
            grupos[reporte.tipo_riesgo] = { lat: 0, lon: 0, total: 0 };
        }
        grupos[reporte.tipo_riesgo].lat += Number(reporte.latitud);
        grupos[reporte.tipo_riesgo].lon += Number(reporte.longitud);
        grupos[reporte.tipo_riesgo].total += 1;
    });

    Object.entries(grupos).forEach(([tipo, grupo]) => {
        const latlng = [grupo.lat / grupo.total, grupo.lon / grupo.total];
        L.marker(latlng, {
            icon: L.divIcon({
                className: "",
                html: `<div class="cluster-marker">${grupo.total}</div>`,
                iconSize: [42, 42],
                iconAnchor: [21, 21],
            }),
        }).addTo(clusterLayer).bindPopup(`<strong>${textoTipo(tipo)}</strong><br>${grupo.total} reporte(s) agrupados.`);
    });
}

function renderMetricas(reportes, resumen = {}) {
    const severidadGlobal = resumen.por_severidad || [];
    const prioritariosGlobal = severidadGlobal
        .filter((fila) => ["alta", "critica"].includes(fila.categoria))
        .reduce((total, fila) => total + Number(fila.total || 0), 0);
    const prioritarios = prioritariosGlobal || reportes.filter((r) => ["alta", "critica"].includes(r.severidad)).length;
    const personas = resumen.exposicion_estimada ??
        reportes.reduce(
            (total, r) => total + Math.max(Number(r.personas_expuestas || 0), Number(r.construcciones_500m || 0) * 4),
            0
        );

    document.getElementById("totalReportes").textContent = numero(resumen.total_reportes ?? reportes.length);
    document.getElementById("riesgoPrioritario").textContent = numero(prioritarios);
    document.getElementById("personasExpuestas").textContent = numero(personas);
}

function renderContextoResumen(contexto) {
    const contenedor = document.getElementById("contextoResumen");
    if (!contenedor) return;

    if (!Array.isArray(contexto) || contexto.length === 0) {
        const estado = document.getElementById("capasContextoEstado");
        if (estado) {
            estado.textContent = "Capas visibles desde archivos GeoJSON. Ejecuta SQL/importador para ver conteos de PostGIS.";
        }
        return;
    }

    contenedor.innerHTML = "";
    contexto.forEach((fila) => {
        const row = document.createElement("div");
        row.className = "context-row";
        row.innerHTML = `<span>${textoCapital(fila.capa)}</span><strong>${numero(fila.total_elementos)}</strong>`;
        contenedor.appendChild(row);
    });
}

function renderAnalisisTurf(reportes) {
    const contenedor = document.getElementById("turfResumen");
    if (!contenedor) return;

    if (!window.turf) {
        contenedor.innerHTML = "<span>Turf.js no esta disponible. Revisa la conexion al CDN.</span>";
        return;
    }

    const puntos = reportes
        .filter((reporte) => reporte.latitud && reporte.longitud)
        .map((reporte) =>
            turf.point([Number(reporte.longitud), Number(reporte.latitud)], {
                id_reporte: reporte.id_reporte,
                codigo_reporte: reporte.codigo_reporte,
                titulo: reporte.titulo,
                tipo_riesgo: reporte.tipo_riesgo,
                severidad: reporte.severidad,
                indice_riesgo: Number(reporte.indice_riesgo || 0),
            })
        );

    if (puntos.length === 0) {
        contenedor.innerHTML = "<span>No hay reportes para analizar con Turf.js.</span>";
        return;
    }

    const fcReportes = turf.featureCollection(puntos);
    const prioritarios = puntos.filter((punto) => ["alta", "critica"].includes(punto.properties.severidad));
    const resumen = [];

    const coberturas = reportes.reduce((acum, reporte) => {
        const cobertura = reporte.cobertura_vegetal || "Sin cobertura";
        acum[cobertura] = (acum[cobertura] || 0) + 1;
        return acum;
    }, {});
    const lecturaCobertura = Object.entries(coberturas)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 3)
        .map(([nombre, total]) => `${nombre}: ${total}`)
        .join("; ");
    if (lecturaCobertura) {
        resumen.push(`Cobertura vegetal en reportes: ${lecturaCobertura}.`);
    }

    if (prioritarios.length > 0) {
        const buffers = prioritarios.map((punto) => {
            const buffer = turf.buffer(punto, 2, { units: "kilometers" });
            buffer.properties = {
                titulo: punto.properties.titulo,
                codigo_reporte: punto.properties.codigo_reporte,
            };
            return buffer;
        });

        L.geoJSON(turf.featureCollection(buffers), {
            style: {
                color: "#9333ea",
                weight: 2,
                dashArray: "6 6",
                fillColor: "#c084fc",
                fillOpacity: 0.12,
            },
            onEachFeature: (feature, layer) => {
                layer.bindPopup(`<strong>Buffer Turf.js 2 km</strong><br>${feature.properties.codigo_reporte} - ${feature.properties.titulo}`);
            },
        }).addTo(turfLayer);

        resumen.push(`Buffers Turf.js: ${prioritarios.length} reporte(s) alto/critico(s) con radio de 2 km.`);
    }

    if (prioritarios.length >= 3) {
        const envolvente = turf.convex(turf.featureCollection(prioritarios));
        if (envolvente) {
            L.geoJSON(envolvente, {
                style: {
                    color: "#581c87",
                    weight: 2,
                    fillColor: "#a855f7",
                    fillOpacity: 0.08,
                },
            }).addTo(turfLayer).bindPopup("Envolvente convexa Turf.js de reportes prioritarios");
            resumen.push("Envolvente convexa: delimita concentracion de reportes prioritarios.");
        }
    }

    const equipamientos = puntosEquipamientosTurf();
    if (equipamientos.features.length > 0) {
        const base = prioritarios.length > 0 ? prioritarios : puntos.slice(0, 5);
        const distancias = [];

        base.slice(0, 5).forEach((punto) => {
            const cercano = turf.nearestPoint(punto, equipamientos);
            const distanciaKm = turf.distance(punto, cercano, { units: "kilometers" });
            distancias.push(distanciaKm);

            const linea = turf.lineString([
                punto.geometry.coordinates,
                cercano.geometry.coordinates,
            ], {
                reporte: punto.properties.codigo_reporte,
                equipamiento: cercano.properties.name || cercano.properties.amenity || cercano.properties.healthcare || "Equipamiento cercano",
                distancia_km: distanciaKm,
            });

            L.geoJSON(linea, {
                style: {
                    color: "#9333ea",
                    weight: 3,
                    opacity: 0.85,
                },
                onEachFeature: (feature, layer) => {
                    layer.bindPopup(
                        `<strong>Linea Turf.js al equipamiento cercano</strong><br>` +
                        `${feature.properties.reporte}<br>` +
                        `${feature.properties.equipamiento}<br>` +
                        `${feature.properties.distancia_km.toFixed(2)} km`
                    );
                },
            }).addTo(turfLayer);
        });

        if (distancias.length > 0) {
            const promedio = distancias.reduce((total, valor) => total + valor, 0) / distancias.length;
            resumen.push(`Distancia promedio a equipamiento cercano: ${promedio.toFixed(2)} km.`);
        }
    } else {
        resumen.push("Equipamientos: aun no hay GeoJSON cargado para calcular cercania.");
    }

    const bbox = turf.bbox(fcReportes);
    const areaBbox = turf.area(turf.bboxPolygon(bbox)) / 1000000;
    resumen.push(`Extension de reportes: ${areaBbox.toFixed(1)} km2 aprox. usando bbox Turf.js.`);

    contenedor.innerHTML = "";
    resumen.forEach((texto) => {
        const row = document.createElement("div");
        row.className = "context-row";
        row.innerHTML = `<span>${texto}</span>`;
        contenedor.appendChild(row);
    });
}

function puntosEquipamientosTurf() {
    const features = [];
    const equipamientos = capasContexto.equipamientos?.features || [];

    equipamientos.forEach((feature, index) => {
        if (!feature.geometry) return;

        let punto;
        if (feature.geometry.type === "Point") {
            punto = turf.point(feature.geometry.coordinates, feature.properties || {});
        } else {
            punto = turf.centroid(feature);
            punto.properties = feature.properties || {};
        }

        punto.properties._idx = index;
        features.push(punto);
    });

    return turf.featureCollection(features);
}

function renderLectura(reportes) {
    const contenedor = document.getElementById("lecturaRiesgo");
    if (reportes.length === 0) {
        contenedor.textContent = "No hay reportes con los filtros seleccionados.";
        return;
    }

    const prioritarios = reportes.filter((r) => ["alta", "critica"].includes(r.severidad));
    const tipos = [...new Set(reportes.map((r) => textoTipo(r.tipo_riesgo)))].join(", ");
    const mayorIndice = Math.max(...reportes.map((r) => Number(r.indice_riesgo || 0)));

    if (prioritarios.length > 0) {
        contenedor.textContent = `Se identifican ${prioritarios.length} reportes de atencion prioritaria. Los eventos visibles se concentran en ${tipos}. El indice maximo registrado es ${mayorIndice.toFixed(2)}.`;
    } else {
        contenedor.textContent = `Los reportes filtrados no presentan severidad alta o critica. Los tipos registrados son ${tipos}.`;
    }
}

function renderResumenSeveridad(reportes, resumen) {
    const contenedor = document.getElementById("resumenSeveridad");
    contenedor.innerHTML = "";

    const conteos = Object.fromEntries(severidades.map((s) => [s, 0]));
    reportes.forEach((reporte) => {
        conteos[reporte.severidad] = (conteos[reporte.severidad] || 0) + 1;
    });

    const maximo = Math.max(...Object.values(conteos), 1);

    severidades.forEach((severidad) => {
        const total = conteos[severidad] || 0;
        const ancho = Math.max((total / maximo) * 100, total > 0 ? 8 : 0);
        const row = document.createElement("div");
        row.className = "severity-row";
        row.innerHTML = `
            <span>${textoCapital(severidad)}</span>
            <div class="severity-track">
                <div class="severity-fill" style="width:${ancho}%; background:${colorSeveridad(severidad)}"></div>
            </div>
            <strong>${total}</strong>
        `;
        contenedor.appendChild(row);
    });

    if (resumen.total_reportes !== undefined && reportes.length !== resumen.total_reportes) {
        const nota = document.createElement("small");
        nota.textContent = `Filtro activo: ${reportes.length} de ${resumen.total_reportes} reportes totales.`;
        contenedor.appendChild(nota);
    }
}

function renderPrioridades(reportes) {
    const contenedor = document.getElementById("prioridades");
    contenedor.innerHTML = "";

    const prioridades = [...reportes]
        .sort((a, b) => Number(b.indice_riesgo || 0) - Number(a.indice_riesgo || 0))
        .slice(0, 3);

    if (prioridades.length === 0) {
        contenedor.innerHTML = "<p>No hay prioridades con los filtros seleccionados.</p>";
        return;
    }

    prioridades.forEach((reporte, index) => {
        const item = document.createElement("article");
        item.className = "priority";
        item.dataset.severidad = reporte.severidad;
        item.innerHTML = `
            <strong>${index + 1}. ${reporte.titulo}</strong>
            <span>${textoTipo(reporte.tipo_riesgo)} | ${textoCapital(reporte.severidad)} | indice ${reporte.indice_riesgo ?? "--"}</span>
            <small>${reporte.unidad_territorial || "Unidad territorial sin dato"} - exposicion estimada ${numero(reporte.exposicion_estimada ?? Math.max(Number(reporte.personas_expuestas || 0), Number(reporte.construcciones_500m || 0) * 4))}</small>
            <small>${accionSugerida(reporte)}</small>
        `;
        item.addEventListener("click", () => acercarAReporte(reporte.id_reporte));
        contenedor.appendChild(item);
    });
}

function renderReportes(reportes) {
    const contenedor = document.getElementById("listaReportes");
    contenedor.innerHTML = "";

    if (reportes.length === 0) {
        contenedor.innerHTML = "<p>No hay reportes para mostrar.</p>";
        return;
    }

    if (reportes.length > LIMITE_LISTA) {
        const nota = document.createElement("p");
        nota.className = "hint";
        nota.textContent = `Se muestran ${LIMITE_LISTA} reportes priorizados de ${reportes.length} cargados en el visor. Usa filtros para reducir la consulta.`;
        contenedor.appendChild(nota);
    }

    reportes.slice(0, LIMITE_LISTA).forEach((reporte) => {
        const item = document.createElement("article");
        item.className = "report";
        item.dataset.severidad = reporte.severidad;
        item.innerHTML = `
            <h3>${reporte.codigo_reporte} - ${reporte.titulo}</h3>
            <p><strong>Tipo:</strong> ${textoTipo(reporte.tipo_riesgo)}</p>
            <p><strong>Severidad:</strong> ${textoCapital(reporte.severidad)} | <strong>Estado:</strong> ${textoCapital(reporte.estado)}</p>
            <p><strong>Indice:</strong> ${reporte.indice_riesgo ?? "Sin calculo"} | <strong>Exposicion estimada:</strong> ${numero(reporte.exposicion_estimada ?? Math.max(Number(reporte.personas_expuestas || 0), Number(reporte.construcciones_500m || 0) * 4))}</p>
            <p><strong>Factores:</strong> agua ${numero(reporte.distancia_agua_m)} m, lluvia ${numero(reporte.precipitacion_mm)} mm, pendiente ${numero(reporte.pendiente_grados)} grados.</p>
            <p><strong>Exposicion:</strong> ${numero(reporte.construcciones_500m)} construcciones a 500 m, ${numero(reporte.equipamientos_2km)} equipamientos a 2 km.</p>
            <p><strong>Acceso:</strong> via a ${numero(reporte.distancia_via_m)} m | suelo: ${reporte.clase_suelo || "Sin dato"}.</p>
            <p><strong>Cobertura:</strong> ${reporte.cobertura_vegetal || "Sin dato"} | combustible: ${reporte.combustible_vegetal || "Sin dato"}.</p>
            <p><strong>Accion:</strong> ${accionSugerida(reporte)}</p>
        `;
        item.addEventListener("click", () => acercarAReporte(reporte.id_reporte));
        contenedor.appendChild(item);
    });
}

function renderAdminSelect(reportes) {
    const select = document.getElementById("adminReporte");
    const valorPrevio = select.value;
    select.innerHTML = "";
    reportes.forEach((reporte) => {
        const option = document.createElement("option");
        option.value = reporte.id_reporte;
        option.textContent = `${reporte.codigo_reporte} - ${reporte.titulo}`;
        select.appendChild(option);
    });
    if (valorPrevio) select.value = valorPrevio;
    sincronizarFormularioAdmin();
}

function renderUsuariosActivos(usuarios) {
    const contenedor = document.getElementById("usuariosActivos");
    contenedor.innerHTML = "";
    usuarios.forEach((fila) => {
        const row = document.createElement("div");
        row.className = "admin-row";
        row.innerHTML = `<span>${fila.usuario} (${fila.rol})</span><strong>${fila.total_reportes}</strong>`;
        contenedor.appendChild(row);
    });
}

function renderTendencia(tendencia) {
    const contenedor = document.getElementById("tendenciaCategoria");
    contenedor.innerHTML = "";
    const maximo = Math.max(...tendencia.map((fila) => Number(fila.total)), 1);
    tendencia.forEach((fila) => {
        const ancho = (Number(fila.total) / maximo) * 100;
        const row = document.createElement("div");
        row.className = "chart-row";
        row.innerHTML = `
            <strong>${textoTipo(fila.tipo_riesgo)}</strong>
            <span>${fila.fecha} | ${fila.total} reporte(s)</span>
            <div class="bar"><i style="width:${ancho}%"></i></div>
        `;
        contenedor.appendChild(row);
    });
}

function sincronizarFormularioAdmin() {
    const id = Number(document.getElementById("adminReporte").value);
    const reporte = reportesActuales.find((item) => item.id_reporte === id);
    if (!reporte) return;
    document.getElementById("adminEstado").value = reporte.estado;
    document.getElementById("adminSeveridad").value = reporte.severidad;
}

async function crearReporte(evento) {
    evento.preventDefault();
    if (!sesion) {
        alert("Debe iniciar sesion para registrar reportes.");
        return;
    }

    const formData = new FormData(evento.target);
    const data = Object.fromEntries(formData.entries());
    limpiarNumericos(data, [
        "latitud",
        "longitud",
        "personas_expuestas",
        "distancia_agua_m",
        "precipitacion_mm",
        "cantidad_focos_5km",
    ]);

    await apiJson("/api/reportes", {
        method: "POST",
        body: JSON.stringify(data),
    });
    evento.target.reset();
    document.getElementById("latReporte").value = "1.335";
    document.getElementById("lonReporte").value = "-74.846";
    captureLayer.clearLayers();
    await cargarDatos();
    alert("Reporte registrado en PostGIS y publicado en el visor.");
}

async function actualizarReporteAdmin() {
    if (!esAdmin()) {
        alert("Solo el rol administrador puede modificar reportes.");
        return;
    }

    const id = document.getElementById("adminReporte").value;
    if (!id) return;
    await apiJson(`/api/reportes/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
            estado: document.getElementById("adminEstado").value,
            severidad: document.getElementById("adminSeveridad").value,
            observacion_admin: "Actualizacion realizada desde el prototipo web.",
        }),
    });
    await cargarDatos();
    alert("Reporte actualizado.");
}

async function eliminarReporteAdmin() {
    if (!esAdmin()) {
        alert("Solo el rol administrador puede eliminar reportes.");
        return;
    }

    const id = document.getElementById("adminReporte").value;
    if (!id) return;
    if (!confirm("Esta accion elimina el reporte seleccionado. Usala solo con datos de prueba. Deseas continuar?")) {
        return;
    }
    await apiJson(`/api/reportes/${id}`, { method: "DELETE" });
    await cargarDatos();
    alert("Reporte eliminado.");
}

function limpiarNumericos(data, campos) {
    campos.forEach((campo) => {
        if (data[campo] === "") {
            data[campo] = null;
        } else if (data[campo] !== undefined) {
            data[campo] = Number(data[campo]);
        }
    });
}

function activarCapturaMapa() {
    capturaActiva = true;
    document.getElementById("btnCapturarMapa").textContent = "Haz clic sobre el mapa";
}

function acercarAReporte(idReporte) {
    reportLayer.eachLayer((layer) => {
        if (layer.feature.properties.id_reporte === idReporte) {
            map.setView(layer.getLatLng(), 13);
            layer.openPopup();
        }
    });
}

function accionSugerida(reporte) {
    const acciones = {
        inundacion: "Priorizar verificacion en campo, drenajes y zonas cercanas a cuerpos de agua.",
        incendio: "Revisar focos de calor, cobertura vegetal y accesos para respuesta temprana.",
        deforestacion: "Contrastar perdida de bosque con imagenes satelitales y presencia institucional.",
        ocupacion_vulnerable: "Cruzar con informacion catastral y condiciones de exposicion de hogares.",
        movimiento_masa: "Verificar pendiente, estabilidad del terreno y exposicion de viviendas.",
    };
    return acciones[reporte.tipo_riesgo] || "Revisar variables territoriales y validar con informacion de campo.";
}

function leerSesion() {
    try {
        return JSON.parse(localStorage.getItem("riesgoSesion"));
    } catch {
        return null;
    }
}

function guardarSesion(data) {
    sesion = data;
    localStorage.setItem("riesgoSesion", JSON.stringify(data));
}

function esAdmin() {
    return sesion?.usuario?.rol === "administrador";
}

async function iniciarSesion(evento) {
    evento.preventDefault();
    const formData = new FormData(evento.target);
    const data = Object.fromEntries(formData.entries());
    try {
        const respuesta = await apiJson("/api/auth/login", {
            method: "POST",
            body: JSON.stringify(data),
        });
        guardarSesion({
            token: respuesta.token,
            usuario: respuesta.usuario,
        });
        aplicarSesion();
    } catch (error) {
        alert(error.message || "No fue posible iniciar sesion.");
    }
}

function cerrarSesion() {
    sesion = null;
    localStorage.removeItem("riesgoSesion");
    aplicarSesion();
}

function aplicarSesion() {
    const loginScreen = document.getElementById("loginScreen");
    const appLayout = document.getElementById("appLayout");
    const adminPanel = document.getElementById("adminPanel");
    const adminIndicadores = document.getElementById("adminIndicadores");

    if (!sesion) {
        loginScreen.classList.remove("hidden");
        appLayout.classList.add("hidden");
        return;
    }

    loginScreen.classList.add("hidden");
    appLayout.classList.remove("hidden");
    document.getElementById("usuarioActual").textContent =
        `${sesion.usuario.nombre} | Rol: ${textoCapital(sesion.usuario.rol)}`;

    adminPanel.classList.toggle("hidden", !esAdmin());
    adminIndicadores.classList.toggle("hidden", !esAdmin());

    setTimeout(() => map.invalidateSize(), 80);
    cargarDatos();
}

aplicarSesion();
cargarCapasContexto();

async function cargarCapasContexto() {
    const capas = [
        {
            nombre: "limite municipal",
            control: "Limite municipal DANE",
            url: "../geodata/datos_reales/dane/limite_cartagena_chaira_dane_mgn2025.geojson",
            layer: limiteLayer,
            visible: true,
        },
        {
            nombre: "clase de suelo",
            control: "Clase suelo DANE",
            url: "../geodata/datos_reales/dane/clase_suelo_cartagena_chaira_dane_mgn2025.geojson",
            layer: claseSueloLayer,
            visible: false,
        },
        {
            nombre: "vias",
            control: "Vias OSM",
            url: "../geodata/datos_reales/osm/osm_vias_cartagena_chaira.geojson",
            layer: viasLayer,
            visible: true,
        },
        {
            nombre: "hidrografia",
            control: "Rios / agua OSM",
            url: "../geodata/datos_reales/osm/osm_hidrografia_cartagena_chaira.geojson",
            layer: hidrografiaLayer,
            visible: true,
        },
        {
            nombre: "equipamientos",
            control: "Equipamientos OSM",
            url: "../geodata/datos_reales/osm/osm_equipamientos_cartagena_chaira.geojson",
            layer: equipamientosLayer,
            visible: true,
        },
        {
            nombre: "cobertura vegetal",
            control: "Cobertura vegetal GEE",
            url: "../geodata/datos_reales/gee/chaira_cobertura_vegetal_worldcover_2021_geojson.geojson",
            layer: coberturaVegetalLayer,
            visible: false,
            diferida: true,
        },
        {
            nombre: "focos de calor",
            control: "Focos de calor GEE",
            url: `${API_BASE}/api/contexto/capas?capa=focos_calor_firms_2024_2026&limite=1000`,
            layer: focosCalorLayer,
            visible: true,
        },
        {
            nombre: "perdida de bosque",
            control: "Perdida bosque GEE",
            url: `${API_BASE}/api/contexto/capas?capa=perdida_bosque_2021_2025&limite=1500`,
            layer: perdidaBosqueLayer,
            visible: false,
            diferida: true,
        },
    ];

    const cargadas = [];
    for (const capa of capas) {
        if (capa.diferida && !capa.visible) {
            capasDiferidas[capa.control] = capa;
            continue;
        }
        try {
            const total = await cargarCapaContexto(capa);
            if (capa.visible) capa.layer.addTo(map);
            cargadas.push(`${capa.nombre}: ${total}`);
        } catch (error) {
            console.warn(`No se pudo cargar ${capa.nombre}`, error);
        }
    }

    const estado = document.getElementById("capasContextoEstado");
    if (estado && cargadas.length > 0) {
        estado.textContent = `GeoJSON cargados: ${cargadas.join(", ")}.`;
    }

    renderAnalisisTurf(reportesActuales);
}

async function cargarCapaContexto(capa) {
    if (capa.cargada) {
        return capa.total || 0;
    }
    const respuesta = await fetch(capa.url);
    if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
    const geojson = await respuesta.json();
    guardarCapaContexto(capa.nombre, geojson);
    capa.layer.addData(geojson);
    capa.cargada = true;
    capa.total = geojson.features?.length || 0;
    return capa.total;
}

async function cargarCapaDiferida(nombreControl) {
    const capa = capasDiferidas[nombreControl];
    if (!capa || capa.cargada) return;
    const estado = document.getElementById("capasContextoEstado");
    if (estado) estado.textContent = `Cargando ${capa.nombre} bajo demanda...`;
    try {
        const total = await cargarCapaContexto(capa);
        if (estado) estado.textContent = `${textoCapital(capa.nombre)} cargada bajo demanda: ${numero(total)} elemento(s).`;
    } catch (error) {
        console.warn(`No se pudo cargar ${capa.nombre}`, error);
        if (estado) estado.textContent = `No se pudo cargar ${capa.nombre}. Revisa API o archivo.`;
    }
}

function guardarCapaContexto(nombre, geojson) {
    const claves = {
        "limite municipal": "limite",
        "clase de suelo": "claseSuelo",
        vias: "vias",
        hidrografia: "hidrografia",
        equipamientos: "equipamientos",
        "cobertura vegetal": "coberturaVegetal",
        "focos de calor": "focosCalor",
        "perdida de bosque": "perdidaBosque",
    };
    const clave = claves[nombre];
    if (clave) {
        capasContexto[clave] = geojson;
    }
}
