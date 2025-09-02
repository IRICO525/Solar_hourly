import streamlit as st
import requests
import pandas as pd
from datetime import datetime
from io import BytesIO

# ----------------- Functions -----------------

def geocode_address(address):
    """Convert address to lat/lon using OpenStreetMap Nominatim API."""
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": address, "format": "json", "limit": 1}
    r = requests.get(url, params=params, headers={"User-Agent": "solar-app"})
    r.raise_for_status()
    results = r.json()
    if results:
        return float(results[0]["lat"]), float(results[0]["lon"])
    else:
        raise ValueError("Address not found")

def hourly_solar_data_multi_year(address, start_year, end_year,
                                 system_capacity_kw=1, tilt=35, azimuth=180,
                                 losses=14, api_key="YOUR_API_KEY"):
    """Get hourly solar irradiance for multiple years (using TMY repeated)."""
    lat, lon = geocode_address(address)

    # Call PVWatts once (TMY data)
    url = "https://developer.nrel.gov/api/pvwatts/v6.json"
    params = {
        "api_key": api_key,
        "lat": lat,
        "lon": lon,
        "system_capacity": system_capacity_kw,
        "azimuth": azimuth,
        "tilt": tilt,
        "array_type": 1,
        "module_type": 1,
        "losses": losses,
        "timeframe": "hourly"
    }
    r = requests.get(url, params=params)
    r.raise_for_status()
    data = r.json()["outputs"]

    poa = data["poa"]  # W/m²
    ac = data["ac"]    # kWh

    # Base year (dummy)
    base_df = pd.DataFrame({
        "hour": pd.date_range("2001-01-01", periods=8760, freq="H"),
        "poa_Wm2": poa,
        "poa_kWhm2": [x / 1000.0 for x in poa],
        "ac_kWh": ac
    })

    all_years = []
    for year in range(start_year, end_year + 1):
        df_year = base_df.copy()
        df_year["time"] = df_year["hour"].apply(lambda d: d.replace(year=year))
        df_year["epoch"] = df_year["time"].apply(lambda d: int(datetime.timestamp(d)))
        df_year["year"] = year
        all_years.append(df_year[["epoch", "time", "year", "poa_Wm2", "poa_kWhm2", "ac_kWh"]])

    final_df = pd.concat(all_years, ignore_index=True)
    return final_df

# ----------------- Streamlit UI -----------------

st.title("☀️ Solar Irradiance & PV Production Data")

st.write("Enter an address (or latitude,longitude), select year range and system size to get hourly solar data.")

address = st.text_input("Enter address or coordinates (lat,lon):", "Toronto, ON, Canada")
year_range = st.text_input("Enter year range (e.g. 2023-2025):", "2023-2025")
system_capacity_kw = st.number_input("System capacity (kW):", min_value=1.0, value=100.0, step=10.0)

API_KEY = "NiW6JjfVhrZdFMiNwsQfNVuEveL67iy2Jmq9Gopz"

if st.button("Generate Data"):
    try:
        if "-" in year_range:
            start_year, end_year = map(int, year_range.split("-"))
        else:
            start_year = end_year = int(year_range)

        df = hourly_solar_data_multi_year(address, start_year, end_year,
                                          system_capacity_kw=system_capacity_kw,
                                          api_key=API_KEY)

        st.success(f"Generated data for {address} ({start_year}-{end_year}), {system_capacity_kw} kW system.")

        st.subheader("📊 Preview (first 50 rows)")
        st.dataframe(df.head(50))

        # Add annual totals
        st.subheader("📈 Annual totals (kWh)")
        annual_totals = df.groupby("year")["ac_kWh"].sum().reset_index()
        st.table(annual_totals)

        # Download as CSV
        output = BytesIO()
        df.to_csv(output, index=False)
        st.download_button(
            label="⬇️ Download full CSV",
            data=output.getvalue(),
            file_name=f"solar_hourly_{start_year}_{end_year}.csv",
            mime="text/csv"
        )

    except Exception as e:
        st.error(f"Error: {e}")
