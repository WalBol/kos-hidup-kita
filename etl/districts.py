"""Canonical district / state names and cross-source alias maps.

Canonical names follow DOSM's population_district table (160 districts + the
three federal territories and Perlis).
"""
from __future__ import annotations

STATE_ALIASES = {
    "W.P Labuan": "W.P. Labuan",
    "W.P. Labuan ": "W.P. Labuan",
    "Wp Putrajaya": "W.P. Putrajaya",
    "WP Putrajaya": "W.P. Putrajaya",
    "WP Kuala Lumpur": "W.P. Kuala Lumpur",
    "W.P. Kuala Lumpur ": "W.P. Kuala Lumpur",
    "Pulau Pinang ": "Pulau Pinang",
}

# (pricecatcher/premise state, premise district) -> (canonical state, canonical district)
DISTRICT_ALIASES = {
    ("Johor", "Ledang"): ("Johor", "Tangkak"),
    ("Kelantan", "Dabong"): ("Kelantan", "Kuala Krai"),
    ("Kelantan", "Lojing"): ("Kelantan", "Kecil Lojing"),
    ("Negeri Sembilan", "Bahau"): ("Negeri Sembilan", "Jempol"),
    ("Negeri Sembilan", "Gemas"): ("Negeri Sembilan", "Tampin"),
    ("Negeri Sembilan", "Johol"): ("Negeri Sembilan", "Kuala Pilah"),
    ("Negeri Sembilan", "Rompin"): ("Negeri Sembilan", "Jempol"),
    ("Perak", "Gerik"): ("Perak", "Hulu Perak"),
    ("Perak", "Larut, Matang & Selama"): ("Perak", "Larut Dan Matang"),
    ("Perak", "Parit Buntar"): ("Perak", "Kerian"),
    ("Perak", "Tapah"): ("Perak", "Batang Padang"),
    ("Perlis", "Arau"): ("Perlis", "Perlis"),
    ("Perlis", "Kangar"): ("Perlis", "Perlis"),
    ("Perlis", "Padang Besar"): ("Perlis", "Perlis"),
    ("Sabah", "Kimanis"): ("Sabah", "Papar"),
    ("Sabah", "Sook"): ("Sabah", "Nabawan"),
    ("Sabah", "Tamparuli"): ("Sabah", "Tuaran"),
    ("Sarawak", "Balingian"): ("Sarawak", "Mukah"),
    ("Sarawak", "Batu Niah"): ("Sarawak", "Subis"),
    ("Sarawak", "Bekenu"): ("Sarawak", "Subis"),
    ("Sarawak", "Engkelili"): ("Sarawak", "Lubok Antu"),
    ("Sarawak", "Kota Padawan"): ("Sarawak", "Kuching"),
    ("Sarawak", "Kota Samarahan"): ("Sarawak", "Samarahan"),
    ("Sarawak", "Meradong"): ("Sarawak", "Maradong"),
    ("Sarawak", "Sibujaya"): ("Sarawak", "Sibu"),
    ("Selangor", "Hulu Langat"): ("Selangor", "Ulu Langat"),
    ("Selangor", "Hulu Selangor"): ("Selangor", "Ulu Selangor"),
    ("Selangor", "Petaling Jaya"): ("Selangor", "Petaling"),
    ("Selangor", "Rawang"): ("Selangor", "Gombak"),
    ("Selangor", "Cyberjaya"): ("Selangor", "Sepang"),
    ("W.P. Kuala Lumpur", "Bandar Tun Razak"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Batu"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Bukit Bintang"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Cheras"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Kepong"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Lembah Pantai"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Segambut"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Seputeh"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Setiawangsa"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Titiwangsa"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Kuala Lumpur", "Wangsa Maju"): ("W.P. Kuala Lumpur", "W.P. Kuala Lumpur"),
    ("W.P. Labuan", "Kawasan Bandar"): ("W.P. Labuan", "W.P. Labuan"),
    ("W.P. Labuan", "Kawasan Luar Bandar"): ("W.P. Labuan", "W.P. Labuan"),
    ("W.P. Labuan", "W.P Labuan"): ("W.P. Labuan", "W.P. Labuan"),
    ("W.P. Putrajaya", "Cyberjaya"): ("W.P. Putrajaya", "W.P. Putrajaya"),
    ("W.P. Putrajaya", "Wp Putrajaya"): ("W.P. Putrajaya", "W.P. Putrajaya"),
}

# geoBoundaries ADM2 shapeName -> canonical district name
GEO_ALIASES = {
    "Kuala Lumpur": "W.P. Kuala Lumpur",
    "Labuan": "W.P. Labuan",
    "Kulaijaya": "Kulai",
    "Larut dan Matang": "Larut Dan Matang",
    "Ledang": "Tangkak",
    "Nabawan / Persiangan": "Nabawan",
}


def clean_state(value: str) -> str:
    value = str(value).strip()
    return STATE_ALIASES.get(value, value)


def clean_district(state: str, district: str) -> tuple[str, str]:
    state = clean_state(state)
    district = str(district).strip()
    return DISTRICT_ALIASES.get((state, district), (state, district))
