"""Explorador de Áreas Naturales Protegidas del Perú (Streamlit)."""
import json
import unicodedata
from pathlib import Path

import folium
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium

ROOT = Path(__file__).parent
st.set_page_config(page_title="ANP Perú · Explorador", page_icon="🌿", layout="wide")

COLORES = {
    "Parque Nacional": "#1b5e20",
    "Santuario Nacional": "#2e7d32",
    "Santuario Histórico": "#8d6e63",
    "Reserva Nacional": "#558b2f",
    "Reserva Paisajística": "#7cb342",
    "Refugio de Vida Silvestre": "#00897b",
    "Reserva Comunal": "#a1887f",
    "Bosque de Protección": "#33691e",
    "Coto de Caza": "#6d4c41",
    "Zona Reservada": "#bf9b30",
}

DEFINICIONES = {
    "Parque Nacional": "Protege muestras representativas de la diversidad natural del país. Uso indirecto: investigación científica, educación y turismo en zonas apropiadas.",
    "Santuario Nacional": "Protege con carácter intangible el hábitat de una especie o comunidad de flora y fauna, y formaciones naturales de interés científico y paisajístico.",
    "Santuario Histórico": "Protege espacios que contienen valores naturales relevantes y constituyen el entorno de sitios de especial significación nacional, por su contenido histórico y monumental.",
    "Reserva Nacional": "Conserva la diversidad biológica y permite el aprovechamiento sostenible de flora y fauna bajo planes de manejo (uso directo).",
    "Reserva Paisajística": "Protege ambientes cuya integridad geográfica muestra una armoniosa relación entre el hombre y la naturaleza.",
    "Refugio de Vida Silvestre": "Asegura las condiciones ambientales para mantener o recuperar poblaciones de especies de flora y fauna silvestre.",
    "Reserva Comunal": "Conserva la flora y fauna silvestre en beneficio de las poblaciones rurales vecinas, que la cogestionan con el Estado.",
    "Bosque de Protección": "Protege cuencas altas, riberas y tierras frágiles contra la erosión, permitiendo usos que no pongan en riesgo ese fin.",
    "Coto de Caza": "Área destinada al aprovechamiento de fauna silvestre mediante la práctica regulada de la caza deportiva.",
    "Zona Reservada": "Área que reúne condiciones para ser ANP pero requiere estudios complementarios para definir su categoría final (transitoria).",
}

FUENTES = [
    ("SERNANP – Portal oficial", "https://www.gob.pe/sernanp"),
    ("SERNANP – Listado oficial de ANP", "https://www.gob.pe/institucion/sernanp/informes-publicaciones/2560580-listado-oficial-de-las-areas-naturales-protegidas"),
    ("SERNANP – Geovisor (Geo ANP)", "https://geo.sernanp.gob.pe/visorsernanp/"),
    ("MINAM – Ministerio del Ambiente", "https://www.gob.pe/minam"),
    ("SINIA – Sistema Nacional de Información Ambiental", "https://sinia.minam.gob.pe/"),
    ("Ley N° 26834 – Ley de Áreas Naturales Protegidas", "https://www.leyes.congreso.gob.pe/documentos/leyes/26834.pdf"),
]

st.markdown(
    """
<style>
:root{--verde:#1b5e20;--verde2:#2e7d32;--crema:#f6f1e7;--tierra:#8d6e63;--arena:#e9dfcb}
.stApp{background:var(--crema)}
h1,h2,h3{color:var(--verde)!important}
.hero{background:linear-gradient(120deg,#1b5e20 0%,#388e3c 60%,#8d6e63 130%);color:#fff;border-radius:18px;padding:28px 30px;margin-bottom:18px}
.hero h1{color:#fff!important;margin:0 0 6px 0;font-size:2rem}
.hero p{margin:0;opacity:.95}
.card{background:#fff;border:1px solid var(--arena);border-left:6px solid var(--verde2);border-radius:12px;padding:12px 14px;margin-bottom:10px}
.card b{color:var(--verde)}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;color:#fff;font-size:.78rem;margin-right:6px}
.kpi{background:#fff;border:1px solid var(--arena);border-radius:12px;padding:10px 14px;text-align:center}
.kpi .n{font-size:1.5rem;font-weight:700;color:var(--verde)}
.aviso{background:#fff8e1;border:1px solid #e6d28a;border-radius:10px;padding:10px 14px;font-size:.88rem}
@media (max-width:640px){.hero{padding:18px}.hero h1{font-size:1.4rem}}
</style>
""",
    unsafe_allow_html=True,
)


def norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(s).lower()) if not unicodedata.combining(c))


@st.cache_data
def cargar():
    base = json.loads((ROOT / "data" / "base.json").read_text(encoding="utf-8"))
    det = json.loads((ROOT / "data" / "detalles.json").read_text(encoding="utf-8"))
    for r in base:
        d = det.get(r["id"], {})
        r["detalle"] = d
        r["destacada"] = bool(d.get("destacada"))
        r["provincias"] = d.get("provincias", "")
        texto = " ".join([
            r["nombre"], r["categoria"], " ".join(r["departamentos"]), r["provincias"],
            d.get("descripcion", ""), " ".join(d.get("flora", [])), " ".join(d.get("fauna", [])),
            d.get("ecosistemas", ""), " ".join(d.get("turismo", [])), " ".join(d.get("amenazas", [])),
        ])
        r["_busqueda"] = norm(texto)
    return base


@st.cache_data(ttl=86400, show_spinner=False)
def foto_wikipedia(titulo: str):
    """Foto principal desde Wikipedia (se consulta en vivo; no se guardan imágenes)."""
    if not titulo:
        return None
    try:
        r = requests.get(
            "https://es.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(titulo.replace(" ", "_")),
            timeout=6, headers={"User-Agent": "anp-peru-explorador/1.0"},
        )
        if r.ok:
            j = r.json()
            img = (j.get("originalimage") or j.get("thumbnail") or {}).get("source")
            return {"src": img, "pagina": j.get("content_urls", {}).get("desktop", {}).get("page")}
    except Exception:
        pass
    return None


def ha(x):
    return f"{x:,.2f}".replace(",", " ")


def fecha_es(f):
    y, m, d = f.split("-")
    meses = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","setiembre","octubre","noviembre","diciembre"]
    return f"{int(d)} de {meses[int(m)-1]} de {y}"


def badge(cat):
    return f'<span class="badge" style="background:{COLORES[cat]}">{cat}</span>'


def mapa(areas, centro=None, zoom=5, resaltar=None):
    m = folium.Map(location=centro or [-9.5, -75.0], zoom_start=zoom, tiles="OpenStreetMap", control_scale=True)
    folium.TileLayer("OpenTopoMap", name="Topográfico", attr="© OpenTopoMap").add_to(m)
    for r in areas:
        sel = resaltar == r["id"]
        folium.CircleMarker(
            [r["lat"], r["lon"]],
            radius=11 if sel else 7,
            color="#fff" if not sel else "#000",
            weight=1.5, fill=True, fill_color=COLORES[r["categoria"]], fill_opacity=.9,
            tooltip=f'{r["categoria"]} {r["nombre"]}',
            popup=folium.Popup(
                f'<b>{r["nombre_oficial"]}</b><br>{r["categoria"]}<br>{", ".join(r["departamentos"])}<br>{ha(r["superficie_ha"])} ha',
                max_width=260),
        ).add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    return m


def ficha(r):
    d = r["detalle"]
    st.markdown(f"## {r['nombre_oficial']}")
    st.markdown(badge(r["categoria"]) + (" ⭐ Destacada" if r["destacada"] else ""), unsafe_allow_html=True)
    c1, c2 = st.columns([3, 2])
    with c1:
        foto = foto_wikipedia(d.get("wiki", ""))
        if foto and foto.get("src"):
            st.image(foto["src"], use_container_width=True,
                     caption=f"Fotografía: Wikipedia/Wikimedia Commons · {foto.get('pagina') or ''}")
        else:
            st.info("No se pudo cargar la fotografía (requiere conexión). Consulta la galería oficial del SERNANP en los enlaces al final.")
    with c2:
        st.markdown(f"""
<div class="card"><b>Categoría</b><br>{r['categoria']}<br><br>
<b>Ubicación</b><br>Departamento(s): {', '.join(r['departamentos'])}<br>
Provincia(s): {r['provincias'] or 'Ver listado oficial (SERNANP)'}<br>
Distrito(s): consultar ficha oficial / Geo ANP<br><br>
<b>Superficie</b><br>{ha(r['superficie_ha'])} ha<br><br>
<b>Creación</b><br>{fecha_es(r['fecha_creacion'])}<br>
<b>Norma legal</b><br>{r['norma_creacion']}<br>
{('<b>Modificaciones</b><br>' + r['modificaciones'] + '<br>') if r['modificaciones'] else ''}
<b>Código SERNANP</b>: {r['codigo']} · Ámbito: {r['ambito']}</div>""", unsafe_allow_html=True)

    t = st.tabs(["📖 Descripción", "🌱 Flora y fauna", "🧭 Turismo", "⚠️ Estado y amenazas", "🗺️ Mapa", "🔗 Fuentes"])
    with t[0]:
        st.write(d.get("descripcion") or f"{r['categoria']}: " + DEFINICIONES[r["categoria"]])
        st.markdown("**¿Qué significa esta categoría?** " + DEFINICIONES[r["categoria"]])
        if d.get("ecosistemas"):
            st.markdown("**Ecosistemas y biodiversidad:** " + d["ecosistemas"])
        st.markdown("**Objetivos de conservación:** " + d.get("objetivos", "Conservar la diversidad biológica y los valores asociados al área, conforme a la Ley N° 26834 y su plan maestro."))
        if not d:
            st.markdown('<div class="aviso">Ficha ampliada en preparación. Los datos básicos (categoría, superficie, norma, ubicación) son oficiales; para flora, fauna y plan maestro consulta al SERNANP.</div>', unsafe_allow_html=True)
    with t[1]:
        if d:
            a, b = st.columns(2)
            a.markdown("**Flora representativa**"); [a.markdown(f"- {x}") for x in d.get("flora", [])]
            b.markdown("**Fauna representativa**"); [b.markdown(f"- {x}") for x in d.get("fauna", [])]
        else:
            st.info("Aún no hay listado curado de especies para esta área. Consulta el plan maestro en el portal del SERNANP.")
    with t[2]:
        if d.get("turismo"):
            for x in d["turismo"]:
                st.markdown(f"- {x}")
        else:
            st.info("Consulta al SERNANP las actividades permitidas y zonas de uso turístico según el plan maestro y zonificación del área.")
        st.caption("Verifica horarios, tarifas y permisos antes de visitar. Algunas áreas tienen acceso restringido.")
    with t[3]:
        st.markdown("**Estado de conservación:** " + d.get("estado", "Consultar informes de gestión del SERNANP."))
        if d.get("amenazas"):
            st.markdown("**Amenazas identificadas:**")
            for x in d["amenazas"]:
                st.markdown(f"- {x}")
    with t[4]:
        st_folium(mapa([r], [r["lat"], r["lon"]], 8, r["id"]), height=420, use_container_width=True, returned_objects=[])
        st.caption("Marcador aproximado (punto representativo). Los límites oficiales están en el Geovisor del SERNANP.")
    with t[5]:
        q = r["nombre"].replace(" ", "+")
        for n, u in FUENTES:
            st.markdown(f"- [{n}]({u})")
        st.markdown(f"- [Buscar «{r['nombre']}» en gob.pe/sernanp](https://www.gob.pe/busquedas?term={q}&institucion=sernanp)")
    st.markdown('<div class="aviso">Datos básicos: SERNANP, listado oficial de ANP (actualizado a 2025) y normas legales de creación. Textos descriptivos: resumen educativo; verifica detalles en las fuentes oficiales.</div>', unsafe_allow_html=True)


data = cargar()
df = pd.DataFrame(data)

st.markdown(
    '<div class="hero"><h1>🌿 Áreas Naturales Protegidas del Perú</h1>'
    "<p>Busca, explora y aprende sobre las 78 áreas del SINANPE de administración nacional: parques, reservas, santuarios y más.</p></div>",
    unsafe_allow_html=True,
)

k = st.columns(4)
k[0].markdown(f'<div class="kpi"><div class="n">{len(df)}</div>Áreas</div>', unsafe_allow_html=True)
k[1].markdown(f'<div class="kpi"><div class="n">{df.categoria.nunique()}</div>Categorías</div>', unsafe_allow_html=True)
k[2].markdown(f'<div class="kpi"><div class="n">{df.superficie_ha.sum()/1e6:.1f} M</div>Hectáreas (terr. + mar)</div>', unsafe_allow_html=True)
deptos = sorted({d for r in data for d in r["departamentos"] if "(" not in d and "mar" not in d.lower()})
k[3].markdown(f'<div class="kpi"><div class="n">{len(deptos)}</div>Departamentos</div>', unsafe_allow_html=True)

tab_buscar, tab_mapa, tab_dest, tab_cat, tab_acerca = st.tabs(["🔎 Buscar", "🗺️ Mapa interactivo", "⭐ Destacadas", "📚 Categorías", "ℹ️ Acerca de"])

cats =list(COLORES.keys())


def filtrar(q, cs, ds, prov, min_ha):
    out = []
    for r in data:
        if cs and r["categoria"] not in cs:
            continue
        if ds and not set(ds) & set(r["departamentos"]):
            continue
        if prov and norm(prov) not in norm(r["provincias"]):
            continue
        if r["superficie_ha"] < min_ha:
            continue
        if q and not all(w in r["_busqueda"] for w in norm(q).split()):
            continue
        out.append(r)
    return out


with st.sidebar:
    st.header("Filtros")
    q = st.text_input("Nombre o palabra clave", placeholder="jaguar, glaciar, manglar, Manu…")
    cs = st.multiselect("Categoría", cats)
    ds = st.multiselect("Departamento", deptos)
    prov = st.text_input("Provincia", placeholder="Cusco, Oxapampa…")
    min_ha = st.number_input("Superficie mínima (ha)", min_value=0, value=0, step=1000)
    orden = st.selectbox("Ordenar por", ["Nombre", "Superficie (mayor)", "Fecha de creación (reciente)", "Fecha de creación (antigua)"])
    st.caption("La búsqueda por provincia usa los datos curados de cada ficha. Para el resto, consulta el listado oficial.")

res = filtrar(q, cs, ds, prov, min_ha)
claves = {
    "Nombre": lambda r: norm(r["nombre"]),
    "Superficie (mayor)": lambda r: -r["superficie_ha"],
    "Fecha de creación (reciente)": lambda r: -int(r["fecha_creacion"].replace("-", "")),
    "Fecha de creación (antigua)": lambda r: int(r["fecha_creacion"].replace("-", "")),
}
res.sort(key=claves[orden])

if "sel" not in st.session_state:
    st.session_state.sel = None

with tab_buscar:
    st.caption(f"{len(res)} resultado(s)")
    opciones = {f'{r["nombre_oficial"]} · {", ".join(r["departamentos"][:2])}': r["id"] for r in res}
    cols = st.columns([2, 3])
    with cols[0]:
        for r in res[:60]:
            st.markdown(
                f'<div class="card">{badge(r["categoria"])}<br><b>{r["nombre"]}</b><br>'
                f'{", ".join(r["departamentos"])} · {ha(r["superficie_ha"])} ha</div>',
                unsafe_allow_html=True,
            )
            if st.button("Ver ficha", key="b_" + r["id"]):
                st.session_state.sel = r["id"]
        if not res:
            st.warning("Sin resultados. Prueba quitar algún filtro.")
    with cols[1]:
        sel = next((r for r in data if r["id"] == st.session_state.sel), None)
        if sel:
            ficha(sel)
        else:
            st.info("👈 Elige un área para ver su ficha completa.")

with tab_mapa:
    st.caption("Los filtros de la barra lateral también se aplican al mapa. Toca un punto para ver datos.")
    st_folium(mapa(res), height=560, use_container_width=True, returned_objects=[])
    st.markdown(" ".join(badge(c) for c in cats), unsafe_allow_html=True)
    if res:
        por_depto = pd.Series([d for r in res for d in r["departamentos"]]).value_counts().head(10)
        st.markdown("**Departamentos con más áreas (en la selección)**")
        st.bar_chart(por_depto)

with tab_dest:
    st.subheader("Áreas destacadas")
    dest = [r for r in data if r["destacada"]]
    cols = st.columns(3)
    for i, r in enumerate(dest):
        with cols[i % 3]:
            f = foto_wikipedia(r["detalle"].get("wiki", ""))
            if f and f.get("src"):
                st.image(f["src"], use_container_width=True)
            st.markdown(f'{badge(r["categoria"])}<br><b>{r["nombre"]}</b><br><small>{r["detalle"]["descripcion"][:150]}…</small>', unsafe_allow_html=True)
            if st.button("Ver ficha", key="d_" + r["id"]):
                st.session_state.sel = r["id"]
                st.info("Ficha cargada: ve a la pestaña «Buscar».")

with tab_cat:
    st.subheader("Categorías de conservación")
    cnt = df.groupby("categoria").agg(n=("id", "count"), ha=("superficie_ha", "sum"))
    for c in cats:
        n = int(cnt.loc[c, "n"])
        st.markdown(f'<div class="card">{badge(c)} <b>{n} área(s)</b> · {ha(cnt.loc[c,"ha"])} ha<br>{DEFINICIONES[c]}</div>', unsafe_allow_html=True)
    st.caption("El SINANPE también incluye Áreas de Conservación Regional (ACR) y Áreas de Conservación Privada (ACP), administradas por gobiernos regionales y privados; esta versión cubre las de administración nacional.")

with tab_acerca:
    st.markdown("""
**Fuente de datos.** Categoría, superficie, fecha y norma de creación provienen del *Listado oficial de ANP* del SERNANP (actualizado a junio de 2025), más el D.S. N° 020-2025-MINAM (Reserva Comunal Bajo Putumayo Yaguas).

**Qué incluye.** 78 ANP de administración nacional (70 de categoría definitiva + 8 zonas reservadas). Las superficies de las reservas marinas incluyen mar.

**Limitaciones.** Los puntos del mapa son referenciales (no son límites). Provincia y distrito solo están disponibles en las fichas curadas; las descripciones, flora, fauna y amenazas son resúmenes educativos y no sustituyen a los planes maestros. Las fotografías se cargan en vivo desde Wikipedia/Wikimedia.
""")
    for n, u in FUENTES:
        st.markdown(f"- [{n}]({u})")
