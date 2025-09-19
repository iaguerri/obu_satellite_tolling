import base64
import streamlit as st
import pandas as pd
import streamlit.components.v1 as components
import geopandas as gpd
# from keplergl import KeplerGl
import json
import gc
import plotly.express as px
import os
from shapely.geometry import LineString

###================= HEADER =====================
def header():
    logo_path = "data/indra_logo.svg"
    with open(logo_path, "r", encoding="utf-8") as f:
        svg_content = f.read()
    st.markdown(f"""
        <div class="header-vertical" style="margin-bottom: 1.5rem;">
            <div style="width:400px; margin:auto;">{svg_content}</div>
        </div>
    """, unsafe_allow_html=True)

###================= CARGA ESTILOS Y HTML KEPLER =====================
@st.cache_resource
def load_custom_css(path):
    """Carga CSS personalizado para el dashboard"""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return st.error(f"Error: No se encontró el archivo CSS en {path}")

@st.cache_resource
def load_html(filename):
    with open(filename, "r", encoding="utf-8") as f:
        return f.read()
    
###================= CONFIGURACION PAGINA =====================
st.set_page_config(
    page_title="Satellite Tolling", 
    layout="wide", 
    initial_sidebar_state="collapsed",
    page_icon="🛰️")


###================= CARGA DE DATOS =====================

@st.cache_data
def cargar_geovallas():
    return gpd.read_file("./data/geofences_sep2025.shp")


@st.cache_data
def cargar_datos():
    return gpd.read_file("./data/viajes_OBUS_2025_ok.shp")

def calculate_distance_per_trip(gdf_trips):
    trips_grouped = gdf_trips.sort_values('sampletime').groupby('trip_id')
    lines = trips_grouped.apply(lambda x: LineString(zip(x['long'], x['lat'])))
    gdf_lines = gpd.GeoDataFrame({'trip_id': lines.index, 'geometry': lines.values}, crs='EPSG:4326')
    del trips_grouped, lines
    gc.collect()
    gdf_lines = gdf_lines.to_crs(epsg=3857)
    gdf_lines['distance'] = gdf_lines.length
    gdf_lines['distance_km'] = gdf_lines['distance'] / 1000
    gdf_lines = gdf_lines[['trip_id', 'distance_km']]
    return gdf_lines



###================= FUNCIONES DE GRAFICOS =====================
def create_graph(gdf_geofences, gdf_trips):
    gdf_geofences_buffer = gdf_geofences.to_crs(epsg=3857).copy()
    gdf_geofences_buffer["geometry"] = gdf_geofences_buffer["geometry"].buffer(10)
    gdf_geofences_buffer = gdf_geofences_buffer.to_crs(epsg=4326)
    joined = gpd.sjoin(gdf_trips, gdf_geofences_buffer, how="inner", predicate="intersects")
    del gdf_geofences_buffer, gdf_trips
    gc.collect()

    conteo = joined.groupby("geofence_c")["trip_id"].nunique()
    conteo = conteo.reset_index().rename(columns={"trip_id": "num_trips"})
    conteo = conteo.rename(columns={"geofence_c": "Road Name", "num_trips": "Number of trips"})
    return conteo






###================= INICIO APLICACION =====================
header()
st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
st.markdown("<h1 style='text-align: left;'>Satellite Toll System Dashboard</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align: left;font-size: 18px;'>This page shows data collected in the last day. The data collected with Indra's MaaS app over the last day is shown. The data has been properly anonymized</p>", unsafe_allow_html=True)

css_content = load_custom_css("style_dark_demanda.css")
if css_content:
    st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)

gdf_geofences = cargar_geovallas()
gdf_trips = cargar_datos()
gdf_lines = calculate_distance_per_trip(gdf_trips)
conteo=create_graph(gdf_geofences, gdf_trips)
gdf_trips["sampletime"] = pd.to_datetime(gdf_trips["sampletime"])



###================= KPIS =====================
last_update = gdf_trips["sampletime"].max().strftime("%Y-%m-%d")
unique_devices = gdf_trips["deviceid"].nunique()
count_trips = gdf_trips["trip_id"].nunique()
total_distance = gdf_lines["distance_km"].sum().round(2)
median_distance = gdf_lines["distance_km"].median().round(2)


st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
st.markdown("<h3 class='section-title'>KPIs</h3>", unsafe_allow_html=True)
col1, col2, col3, col4, col5, col6  = st.columns(6)
with col1:
    st.metric("Last Update", last_update)
with col2:
    st.metric(label="Unique Users", value=unique_devices) 
with col3:
    st.metric(label="Number of Trips", value=count_trips)
with col4:
    st.metric("Total trip length", f"{total_distance:.0f} km")
with col5:
    st.metric(label="Sales", value="") #tarificacion (??¿)
with col6:
    st.metric(label="Median trip length", value=f"{median_distance:.0f} km")



# ======================== MAPA DE TRAYECTORIAS =========================================
st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
st.markdown('<h3 class="section-title">Trajectories </h3>', unsafe_allow_html=True)
st.markdown("<p style='text-align: left;font-size: 18px;'>This map displays vehicle journeys throughout the day and their passage through toll zones</p>", unsafe_allow_html=True)


with st.container():    
        html_fix = """
    <script>
    setTimeout(() => {
        window.dispatchEvent(new Event('resize'));
    }, 200);
    </script>
    """
        
        hide_side_panel_css = """
        <style>
            div[class*="side-bar__close"] {
                    display: none !important;
            }
                </style>
                """

html_content = load_html("./data/kepler_map_obu_trips.html")
html_inyectado = html_content + html_fix + hide_side_panel_css
components.html(html_inyectado, height=800, width=2000, scrolling=False)

del gdf_trips, gdf_lines, html_inyectado, html_content, html_fix, css_content
gc.collect()

###================= GRAFICO NUMERO DE VIAJES =====================
st.markdown('<div class="chart-title"></div>', unsafe_allow_html=True)
st.markdown('<div class="chart-title"></div>', unsafe_allow_html=True)
st.markdown('<div class="chart-title"></div>', unsafe_allow_html=True)
st.markdown('<h3 class="section-title">Number of Trips by Road</h3>', unsafe_allow_html=True)
st.markdown("<p style='text-align: left;font-size: 18px;'>This graph shows the distribution of trips across different roads</p>", unsafe_allow_html=True)
fig = px.pie(conteo, names='Road Name', values='Number of trips',
            #  color_discrete_sequence=px.colors.qualitative.Pastel_,
        template="plotly_dark")
st.plotly_chart(fig, use_container_width=True)
st.markdown('</div>', unsafe_allow_html=True)




# =================================== INFORMACIÓN ADICIONAL  =====================
with st.expander("Data information", expanded=False):
    st.markdown("""
    **Data Source:** OBU (On-Board Unit) - Device installed in vehicles for traffic data collection
    - **Data Collection Period:** Last 24 hours
    - **Data Anonymization:** All personal data has been anonymized to ensure user privacy
    - **Tolling Zones:** Geofences represent toll zones where charges will apply
    """)

# ======================== FOOTER  ==================================================
st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #94a3b8; font-size: 0.875rem; padding: 1rem 0;">
    Satellite Tolling System Dashboard &nbsp; | &nbsp; Developed by Indra &nbsp; | &nbsp; 2025<br>
    <span style="color: #22c55e;">●</span> Data source: OBU (On-Board Unit) - Device installed in vehicles for traffic data collection<br>
    <span style="color: #3b82f6;">●</span> Tolling zones provide contactless toll detection through satellite positioning technology
</div>""", unsafe_allow_html=True)