import streamlit as st
import geopandas as gpd
import leafmap.foliumap as leafmap
import os
from shapely.geometry import Point
from geopy.geocoders import Nominatim
from streamlit_folium import st_folium

st.set_page_config(page_title="CheckTee - Land Risk Analysis", layout="wide")

st.markdown("""
    <style>
    .stDeployButton {display:none;}
    footer {visibility: hidden;}
    .stButton>button { width: 100%; border-radius: 10px; height: 3.5em; background-color: #FF4B4B; color: white; font-weight: bold; }
    .stNumberInput { border-radius: 10px; }
    </style>
    """, unsafe_allow_html=True)

st.title("🛡️ CheckTee")
st.caption("High-Precision Land Risk Analysis System (Chiang Mai Data)")

if "lat" not in st.session_state: st.session_state.lat = 18.78830
if "lon" not in st.session_state: st.session_state.lon = 98.98530

@st.cache_data
def load_data(filename):
    if os.path.exists(filename):
        try:
            gdf = gpd.read_file(filename)
            if gdf.crs is None: gdf.set_crs(epsg=4326, inplace=True)
            elif gdf.crs != "EPSG:4326": gdf = gdf.to_crs(epsg=4326)
            
            gdf.geometry = gdf.geometry.simplify(0.0005)
            return gdf
        except: return None
    return None

water_data = load_data("chiang_mai_risk.geojson")
landslide_data = load_data("landslide_risk.geojson")
fault_data = load_data("active_faults.geojson")

def fast_distance(gdf, point):
    nearest_idx = gdf.sindex.nearest(point)[1][0]
    return gdf.geometry.iloc[nearest_idx].distance(point) * 111319

col_map, col_ctrl = st.columns([2.5, 1])

with col_ctrl:
    st.subheader("🔍 Search Location")
    search_query = st.text_input("Enter location name", placeholder="e.g., Chiang Mai Airport, Doi Suthep")
    
    if st.button("Search"):
        if search_query:
            geolocator = Nominatim(user_agent="checktee_app")
            location = geolocator.geocode(search_query + " Chiang Mai, Thailand")
            if location:
                st.session_state.lat = location.latitude
                st.session_state.lon = location.longitude
                st.rerun() 
            else:
                st.error("Location not found. Please try a more specific name.")
    st.divider()

    st.subheader("📍 Current Coordinates")
    lat = st.number_input("Latitude (Lat)", value=st.session_state.lat, format="%.5f")
    lon = st.number_input("Longitude (Lon)", value=st.session_state.lon, format="%.5f")
    
    if lat != st.session_state.lat or lon != st.session_state.lon:
        st.session_state.lat = lat
        st.session_state.lon = lon
        st.rerun()

    buffer_val = st.slider("Waterway Buffer Zone (meters)", 50, 1000, 100)
    analyze_btn = st.button("🚨 Start CheckTee Analysis")

    if analyze_btn:
        p = Point(st.session_state.lon, st.session_state.lat)
        st.subheader("📊 Analysis Results")
        
        if landslide_data is not None:
            possible_matches_index = list(landslide_data.sindex.intersection(p.bounds))
            possible_matches = landslide_data.iloc[possible_matches_index]
            is_in_ls = possible_matches.contains(p).any()
            
            dist_ls = fast_distance(landslide_data, p)
            if is_in_ls or dist_ls < 50: st.error("### 🚨 DANGER!\nLocated within a Landslide Risk Zone.")
            elif dist_ls < 200: st.warning(f"### ⚠️ WARNING!\n{dist_ls:.1f} m from Landslide Zone.")
            else: st.success("✅ Safe from Landslides")

        if water_data is not None:
            dist_wt = fast_distance(water_data, p)
            if dist_wt < (buffer_val/2): st.error(f"### 🚨 HIGH FLOOD RISK!\n{dist_wt:.1f} m from Waterway.")
            elif dist_wt < buffer_val: st.warning(f"### ⚠️ FLOOD WARNING!\n{dist_wt:.1f} m from Waterway.")
            else: st.success("✅ Safe from Waterway Flooding")

        if fault_data is not None:
            dist_fl = fast_distance(fault_data, p)
            if dist_fl < 300: st.error(f"### 🚨 SEISMIC DANGER!\nOnly {dist_fl:.1f} m from Active Fault Line.")
            elif dist_fl < 1000: st.warning(f"### ⚠️ SEISMIC WARNING!\n{dist_fl:.1f} m from Active Fault Line.")
            else: st.success(f"✅ Seismically Safe")

with col_map:
    with st.expander("🛠️ Map Display Settings"):
        show_ls = st.checkbox("Show Landslide Zones", value=True)
        show_wt = st.checkbox("Show Waterway Networks", value=True)
        show_fl = st.checkbox("Show Active Faults", value=True)

    m = leafmap.Map(center=[st.session_state.lat, st.session_state.lon], zoom=14)
    m.add_basemap("HYBRID")
    m.add_marker(location=[st.session_state.lat, st.session_state.lon], tooltip="Target Location")

    if show_wt and water_data is not None: m.add_gdf(water_data, layer_name="Waterways", style={'color': '#00fbff', 'weight': 2})
    if show_ls and landslide_data is not None: m.add_gdf(landslide_data, layer_name="Landslide Risk", style={'fillColor': '#ff4b4b', 'color': '#ff0000', 'fillOpacity': 0.3})
    if show_fl and fault_data is not None: m.add_gdf(fault_data, layer_name="Fault Lines", style={'color': '#FF00FF', 'weight': 4})
    
    map_data = st_folium(m, use_container_width=True, height=700, returned_objects=["last_clicked"])
    
    if map_data and map_data.get("last_clicked"):
        click_lat = map_data["last_clicked"]["lat"]
        click_lon = map_data["last_clicked"]["lng"]
        if click_lat != st.session_state.lat or click_lon != st.session_state.lon:
            st.session_state.lat = click_lat
            st.session_state.lon = click_lon
            st.rerun()