"""Malaysia District Living Cost — Streamlit front-end.

Run locally:
    streamlit run streamlit_app.py
Deploy:
    Streamlit Community Cloud → main file `streamlit_app.py`.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app import i18n, pdf, queries, report, simple_pdf
from app.bootstrap import ROOT, ensure_db

st.set_page_config(
    page_title="Malaysia District Living Cost",
    page_icon="🇲🇾",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_db()

C = {
    "primary": "#2563EB",
    "primary_dark": "#1D4ED8",
    "ink": "#18181B",
    "muted": "#6B6B74",
    "amber": "#CA8A04",
    "line": "#E4E4E7",
    "surface": "#FFFFFF",
}
SCALE = ["#DBEAFE", "#93C5FD", "#3B82F6", "#1D4ED8", "#1E3A8A"]

PAGES = ["overview", "map", "district", "calculator", "projection", "opr", "prices", "about"]

PAGE_LABELS = {
    "en": {
        "overview": "Overview",
        "map": "Map & compare",
        "district": "District profile",
        "calculator": "Budget calculator",
        "projection": "5-year projection",
        "opr": "OPR & debt",
        "prices": "Item prices",
        "about": "About",
    },
    "ms": {
        "overview": "Ringkasan",
        "map": "Peta & banding",
        "district": "Profil daerah",
        "calculator": "Kalkulator bajet",
        "projection": "Unjuran 5 tahun",
        "opr": "OPR & hutang",
        "prices": "Harga barangan",
        "about": "Tentang",
    },
}

BASKET = json.loads((ROOT / "etl" / "basket.json").read_text(encoding="utf-8"))

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Poppins:wght@500;600&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif; }
    h1, h2, h3, h4 { font-family: 'Poppins', system-ui, sans-serif !important; letter-spacing: -.01em; }
    [data-testid="stMetricValue"] { font-family: 'Poppins', system-ui, sans-serif; }
    [data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E4E4E7; }
    .block-container { padding-top: 2.2rem; max-width: 1180px; }
    .khk-note { background: #EFF6FF; border-left: 4px solid #2563EB; padding: .7rem 1rem; border-radius: 0 8px 8px 0; font-size: .9rem; }
    .khk-warn { background: #FEFCE8; border-left-color: #CA8A04; }
    .khk-tag { display:inline-block; background:#EFF6FF; color:#1D4ED8; border-radius:999px; padding:2px 10px; font-size:.72rem; font-weight:600; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "lang" not in st.session_state:
    st.session_state.lang = "en"

if "page" not in st.session_state:
    st.session_state.page = "overview"


# ------------------------------- helpers -------------------------------


def T(en: str, ms: str) -> str:
    return ms if st.session_state.lang == "ms" else en


def money(value, decimals: int = 2) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"RM {float(value):,.{decimals}f}"


def pct(value, decimals: int = 1) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{float(value) * 100:.{decimals}f}%"


def month_label(value) -> str:
    return i18n.month_label(value, st.session_state.lang)


def date_label(value) -> str:
    return i18n.date_label(value, st.session_state.lang)


@st.cache_data(show_spinner=False)
def load_summary() -> dict:
    return queries.summary()


@st.cache_data(show_spinner=False)
def load_districts() -> pd.DataFrame:
    return queries.districts()


@st.cache_data(show_spinner=False)
def load_options() -> list[dict]:
    return queries.district_options()


@st.cache_data(show_spinner=False)
def load_district(state: str, district: str) -> dict | None:
    return queries.district(state, district)


@st.cache_data(show_spinner=False)
def load_projection(state: str, district: str) -> dict | None:
    return queries.projection(state, district)


@st.cache_data(show_spinner=False)
def load_compare(a: str, b: str, c: str, d: str) -> dict | None:
    return queries.compare(a, b, c, d)


@st.cache_data(show_spinner=False)
def load_opr() -> dict:
    return queries.opr_history()


@st.cache_data(show_spinner=False)
def load_debt():
    df = queries.debt_composition()
    return df, df.attrs.get("date", ""), df.attrs.get("total", 0.0)


@st.cache_data(show_spinner=False)
def load_states() -> pd.DataFrame:
    return queries.state_loans()


@st.cache_data(show_spinner=False)
def load_items() -> pd.DataFrame:
    return queries.items()


@st.cache_data(show_spinner=False)
def load_item(code: int) -> dict:
    return queries.item_history(code)


@st.cache_data(show_spinner=False)
def load_geo() -> dict:
    from app.geo import rewind_feature_collection

    geo = json.loads((ROOT / "app" / "static" / "geo" / "malaysia_districts.geojson").read_text(encoding="utf-8"))
    return rewind_feature_collection(geo)


@st.cache_data(show_spinner=False, max_entries=24)
def make_pdf(state: str, district: str, lang: str, month: str) -> bytes:
    data = queries.district(state, district)
    proj = queries.projection(state, district)
    if data is None:
        raise RuntimeError("District not found")
    try:
        html = report.district_report_html(
            data["profile"], data["lines"], data["trend"], proj, lang=lang
        )
        target = ROOT / "data" / "exports" / f"streamlit-{state}-{district}-{month}-{lang}.pdf".replace(" ", "-")
        pdf.html_to_pdf(html, target)
        return target.read_bytes()
    except Exception:
        return simple_pdf.district_pdf_bytes(
            data["profile"], data["lines"], data["trend"], proj, lang=lang
        )


def options_frame() -> pd.DataFrame:
    return pd.DataFrame(load_options())


def area_selector(label: str, key: str, default_state="Selangor", default_district="Petaling") -> tuple[str, str, dict]:
    df = options_frame()
    df["label"] = df["district"] + " · " + df["state"] + " — " + df["cost"].map(lambda v: money(v))
    default = f"{default_district} · {default_state}"
    index = int(df.index[df["district"].eq(default_district) & df["state"].eq(default_state)][0]) if (
        (df["district"] == default_district) & (df["state"] == default_state)
    ).any() else 0
    chosen = st.selectbox(label, df["label"].tolist(), index=index, key=key)
    row = df[df["label"] == chosen].iloc[0]
    return row["state"], row["district"], row.to_dict()


def metric_row(cards: list[tuple[str, str, str | None]]) -> None:
    cols = st.columns(len(cards))
    for col, (label, value, help_text) in zip(cols, cards):
        with col:
            st.metric(label, value, help=help_text)


def line_chart(x, y, name: str, color: str = C["primary"], height: int = 320, y_title: str = "RM") -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=x,
            y=y,
            mode="lines",
            name=name,
            line=dict(color=color, width=2.2),
        )
    )
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        showlegend=False,
        yaxis_title=y_title,
        plot_bgcolor="white",
        paper_bgcolor="white",
        hovermode="x unified",
    )
    fig.update_yaxes(gridcolor="#F4F4F5", tickprefix="RM ")
    fig.update_xaxes(showgrid=False)
    return fig


# ------------------------------- sidebar -------------------------------

with st.sidebar:
    st.markdown("### " + "Malaysia District Living Cost")
    st.caption(T("Living costs by district", "Kos sara hidup mengikut daerah"))

    lang_choice = st.radio(
        "Language / Bahasa",
        ["English", "Bahasa Melayu"],
        index=0 if st.session_state.lang == "en" else 1,
        horizontal=True,
        key="lang_radio",
    )
    st.session_state.lang = "en" if lang_choice == "English" else "ms"

    st.divider()
    st.caption(T("Page", "Halaman"))
    for key in PAGES:
        if st.button(
            PAGE_LABELS[st.session_state.lang][key],
            key=f"nav_{key}",
            width="stretch",
            type="primary" if st.session_state.page == key else "secondary",
        ):
            st.session_state.page = key
            st.rerun()

    st.divider()
    summary_side = load_summary()
    st.metric(T("Basic basket", "Bakul asas"), money(summary_side["basket"]), help=month_label(summary_side["basket_month"]))
    st.caption(T("166 districts · 20 items", "166 daerah · 20 barangan"))
    st.caption(
        T(
            "Data: BNM · DOSM · PriceCatcher. Estimates, not an official site.",
            "Data: BNM · DOSM · PriceCatcher. Anggaran, bukan laman rasmi.",
        )
    )

s = load_summary()

# ------------------------------- pages --------------------------------


def page_overview() -> None:
    st.title(T("What does it really cost to live in your area?", "Berapa sebenarnya kos hidup di kawasan anda?"))
    st.write(
        T(
            "We combine everyday prices, household income and interest rates to show the real cost of "
            "living — district by district, month by month.",
            "Kami gabungkan harga barangan harian, pendapatan isi rumah dan kadar faedah untuk menunjukkan "
            "kos sara hidup sebenar — daerah demi daerah, bulan demi bulan.",
        )
    )

    metric_row(
        [
            (T("Basic basket", "Bakul asas"), money(s["basket"]), month_label(s["basket_month"])),
            (T("Current OPR", "OPR semasa"), f"{s['opr']['rate']:.2f}%", date_label(s["opr"]["date"])),
            (T("Inflation (YoY)", "Inflasi (YoY)"), f"{s['cpi']['inflation_yoy']:.1f}%", month_label(s["cpi"]["date"])),
            (T("Household debt", "Hutang isi rumah"), f"RM {s['debt']['total'] / 1e12:.2f}t", month_label(s["debt"]["date"])),
        ]
    )

    st.divider()
    st.subheader(T("Basic basket cost map", "Peta kos bakul asas"))
    df = load_districts().copy()
    df["key"] = df["state"] + "|" + df["district"]
    fig = px.choropleth(
        df,
        geojson=load_geo(),
        locations="key",
        featureidkey="id",
        color="cost",
        color_continuous_scale=SCALE,
        hover_name="district",
        hover_data={
            "state": True,
            "cost": ":,.2f",
            "income_median": ":,.0f",
            "key": False,
        },
    )
    fig.update_geos(fitbounds="geojson", visible=False)
    fig.update_traces(marker_line_color="#FFFFFF", marker_line_width=0.4)
    fig.update_layout(
        height=520,
        margin=dict(l=0, r=0, t=0, b=0),
        coloraxis_colorbar=dict(title="RM"),
        dragmode=False,
    )
    st.plotly_chart(fig, width="stretch")

    left, right = st.columns(2)
    with left:
        st.markdown(f"#### {T('Five most expensive', 'Lima daerah termahal')}")
        top = df.nlargest(5, "cost")[["district", "state", "cost"]]
        st.dataframe(
            top.rename(columns={"district": T("District", "Daerah"), "state": T("State", "Negeri"), "cost": T("Basket", "Bakul")}),
            hide_index=True,
            width="stretch",
            column_config={T("Basket", "Bakul"): st.column_config.NumberColumn(format="RM %.2f")},
        )
    with right:
        st.markdown(f"#### {T('Five cheapest', 'Lima daerah termurah')}")
        low = df.nsmallest(5, "cost")[["district", "state", "cost"]]
        st.dataframe(
            low.rename(columns={"district": T("District", "Daerah"), "state": T("State", "Negeri"), "cost": T("Basket", "Bakul")}),
            hide_index=True,
            width="stretch",
            column_config={T("Basket", "Bakul"): st.column_config.NumberColumn(format="RM %.2f")},
        )

    st.divider()
    left, right = st.columns([1.2, 0.8])
    with left:
        st.subheader(T("Highest burden, not highest price", "Beban tertinggi, bukan harga tertinggi"))
        burden = df.assign(share=df["cost"] / df["income_median"]).nlargest(8, "share")
        st.dataframe(
            burden[["district", "state", "cost", "income_median", "share"]].rename(
                columns={
                    "district": T("District", "Daerah"),
                    "state": T("State", "Negeri"),
                    "cost": T("Basket", "Bakul"),
                    "income_median": T("Median income", "Pendapatan median"),
                    "share": T("Burden", "Beban"),
                }
            ),
            hide_index=True,
            width="stretch",
            column_config={
                T("Basket", "Bakul"): st.column_config.NumberColumn(format="RM %.2f"),
                T("Median income", "Pendapatan median"): st.column_config.NumberColumn(format="RM %.0f"),
                T("Burden", "Beban"): st.column_config.ProgressColumn(format="percent", min_value=0, max_value=0.12),
            },
        )
    with right:
        st.subheader(T("What's in the basket?", "Apa dalam bakul?"))
        basket_df = pd.DataFrame(
            [
                {
                    T("Item", "Barangan"): (item.get("label_en") or item["label"]) if st.session_state.lang == "en" else item["label"],
                    T("Monthly quantity", "Kuantiti bulanan"): f"{item['qty']} × {item['unit']}",
                }
                for item in BASKET["items"]
            ]
        )
        st.dataframe(basket_df, hide_index=True, width="stretch", height=330)

    st.markdown(
        f"<div class='khk-note'>{T('This basket covers basic food only. It excludes rent, utilities, transport, education and healthcare.', 'Bakul ini hanya makanan asas. Ia tidak termasuk sewa, utiliti, pengangkutan, pendidikan dan kesihatan.')}</div>",
        unsafe_allow_html=True,
    )


def page_map() -> None:
    st.title(T("Basic basket cost by district", "Kos bakul asas mengikut daerah"))
    st.write(
        T(
            "Choose two districts to compare them on the map and in a chart.",
            "Pilih dua daerah untuk dibandingkan pada peta dan graf.",
        )
    )

    df = load_districts().copy()
    df["key"] = df["state"] + "|" + df["district"]

    a_state, a_district, a_row = area_selector(T("District A", "Daerah A"), "cmp_a", "Selangor", "Petaling")
    b_state, b_district, b_row = area_selector(T("District B", "Daerah B"), "cmp_b", "Kelantan", "Kota Bharu")

    selected = df[df["key"].isin([f"{a_state}|{a_district}", f"{b_state}|{b_district}"])]
    colors = [C["primary"] if k == f"{a_state}|{a_district}" else C["amber"] for k in df["key"]]

    fig = px.choropleth(
        df,
        geojson=load_geo(),
        locations="key",
        featureidkey="id",
        color="cost",
        color_continuous_scale=SCALE,
        hover_name="district",
        hover_data={"state": True, "cost": ":,.2f", "key": False},
    )
    for _, row in selected.iterrows():
        fig.add_trace(
            go.Choropleth(
                geojson=load_geo(),
                locations=[row["key"]],
                featureidkey="id",
                z=[row["cost"]],
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                showscale=False,
                marker_line_color=C["primary"] if row["key"] == f"{a_state}|{a_district}" else C["amber"],
                marker_line_width=2.5,
                hoverinfo="skip",
            )
        )
    fig.update_geos(fitbounds="geojson", visible=False)
    # Only the base choropleth gets thin white borders; A/B outlines stay visible.
    fig.data[0].marker.line.color = "#FFFFFF"
    fig.data[0].marker.line.width = 0.4
    fig.update_layout(height=520, margin=dict(l=0, r=0, t=0, b=0), coloraxis_colorbar=dict(title="RM"))
    st.plotly_chart(fig, width="stretch")

    comparison = load_compare(a_state, a_district, b_state, b_district)
    if not comparison:
        st.warning(T("Comparison unavailable.", "Perbandingan tidak tersedia."))
        return

    pa, pb = comparison["a"], comparison["b"]
    metric_row(
        [
            (f"{pa['district']} · {T('basket', 'bakul')}", money(pa["cost"]), pct(pa["share_income"]) + " " + T("of income", "daripada pendapatan")),
            (T("Difference", "Perbezaan"), f"{money(pb['cost'] - pa['cost'])}", f"{(pb['cost'] / pa['cost'] - 1) * 100:+.1f}%"),
            (f"{pb['district']} · {T('basket', 'bakul')}", money(pb["cost"]), pct(pb["share_income"]) + " " + T("of income", "daripada pendapatan")),
        ]
    )

    series = comparison["series"]
    chart = go.Figure()
    chart.add_trace(go.Scatter(x=series["months"], y=series["a"], name=pa["district"], line=dict(color=C["primary"], width=2)))
    chart.add_trace(go.Scatter(x=series["months"], y=series["b"], name=pb["district"], line=dict(color=C["amber"], width=2)))
    chart.update_layout(
        height=340,
        margin=dict(l=10, r=10, t=10, b=10),
        yaxis_title="RM",
        hovermode="x unified",
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    chart.update_yaxes(gridcolor="#F4F4F5", tickprefix="RM ")
    chart.update_xaxes(showgrid=False)
    st.plotly_chart(chart, width="stretch")

    table = pd.DataFrame(
        {
            T("Indicator", "Petunjuk"): [
                T("Basic basket", "Bakul asas"),
                T("Median income", "Pendapatan median"),
                T("Basket burden", "Beban bakul"),
                T("Absolute poverty", "Kemiskinan mutlak"),
                T("Price coverage", "Liputan harga"),
                T("Population", "Populasi"),
            ],
            T("District A", "Daerah A"): [
                money(pa["cost"]), money(pa["income_median"], 0), pct(pa["share_income"]),
                f"{pa['poverty_absolute']:.1f}%", pct(pa["coverage"], 0), f"{pa['population'] * 1000:,.0f}",
            ],
            T("District B", "Daerah B"): [
                money(pb["cost"]), money(pb["income_median"], 0), pct(pb["share_income"]),
                f"{pb['poverty_absolute']:.1f}%", pct(pb["coverage"], 0), f"{pb['population'] * 1000:,.0f}",
            ],
        }
    )
    st.dataframe(table, hide_index=True, width="stretch")


def page_district() -> None:
    st.title(T("District profile", "Profil daerah"))
    state, district, row = area_selector(T("Choose a district", "Pilih daerah"), "district_page")
    data = load_district(state, district)
    if data is None:
        st.error(T("District not found.", "Daerah tidak ditemui."))
        return
    p = data["profile"]

    st.subheader(f"{p['district']}, {p['state']}")
    st.caption(month_label(p["month"]))
    metric_row(
        [
            (T("Basic basket cost", "Kos bakul asas"), money(p["cost"]), pct(p["coverage"], 0) + " " + T("district prices", "harga daerah")),
            (T("Basket burden", "Beban bakul"), pct(p["share_income"]), money(p["income_median"], 0)),
            (T("Absolute poverty", "Kemiskinan mutlak"), f"{p['poverty_absolute']:.1f}%", ""),
            (T("Population", "Populasi"), f"{p['population'] * 1000:,.0f}", ""),
        ]
    )

    if p["coverage"] < 0.5:
        st.markdown(
            f"<div class='khk-note khk-warn'><strong>{T('Limited local price coverage.', 'Liputan harga tempatan terhad.')}</strong> {pct(p['coverage'], 0)} {T('of the basket has district prices.', 'bakul mempunyai harga daerah.')}</div>",
            unsafe_allow_html=True,
        )

    left, right = st.columns([1.25, 0.75])
    with left:
        st.subheader(T("Basket breakdown", "Pecahan bakul"))
        lines = pd.DataFrame(data["lines"])
        lines["Item"] = (lines["label_en"].fillna(lines["label"]) if st.session_state.lang == "en" else lines["label"])
        lines["Source"] = lines["source"].map(lambda v: i18n.source_label(v, st.session_state.lang))
        show = lines[["Item", "qty", "unit", "price", "cost", "diff", "Source"]].rename(
            columns={
                "qty": T("Qty", "Kuantiti"),
                "unit": T("Unit", "Unit"),
                "price": T("Price", "Harga"),
                "cost": T("Cost", "Kos"),
                "diff": T("vs KL", "vs KL"),
                "Source": T("Source", "Sumber"),
            }
        )
        st.dataframe(
            show,
            hide_index=True,
            width="stretch",
            column_config={
                T("Price", "Harga"): st.column_config.NumberColumn(format="RM %.2f"),
                T("Cost", "Kos"): st.column_config.NumberColumn(format="RM %.2f"),
                T("vs KL", "vs KL"): st.column_config.NumberColumn(format="%+.1f%%"),
            },
        )
    with right:
        st.subheader(T("Trend", "Trend") + f" ({len(data['trend'])} {T('months', 'bulan')})")
        trend = pd.DataFrame(data["trend"])
        st.plotly_chart(
            line_chart(trend["month"], trend["cost"], T("Basket", "Bakul")),
            width="stretch",
        )
        st.subheader(T("Area profile", "Profil kawasan"))
        profile_df = pd.DataFrame(
            {
                T("Indicator", "Petunjuk"): [
                    T("State", "Negeri"), T("Mean income", "Pendapatan min"),
                    T("Relative poverty", "Kemiskinan relatif"), T("Loans per capita", "Pinjaman per kapita"),
                    T("Basket per person", "Bakul per orang"),
                ],
                T("Value", "Nilai"): [
                    p["state"], money(p["income_mean"], 0), f"{p['poverty_relative']:.1f}%",
                    money(p["loans_per_capita"], 0), money(p["cost"] / 4),
                ],
            }
        )
        st.dataframe(profile_df, hide_index=True, width="stretch")

        with st.spinner(T("Building PDF…", "Menjana PDF…")):
            pdf_bytes = make_pdf(state, district, st.session_state.lang, p["month"])
        st.download_button(
            T("Download PDF report", "Muat turun laporan PDF"),
            data=pdf_bytes,
            file_name=f"living-cost-{district}-{p['month']}.pdf".replace(" ", "-"),
            mime="application/pdf",
            width="stretch",
        )

    st.caption(
        T(
            "Reminder: this basket covers basic food only. Real costs include rent, electricity, transport and education.",
            "Peringatan: bakul ini hanya makanan asas. Kos sebenar termasuk sewa, elektrik, pengangkutan dan pendidikan.",
        )
    )


def page_calculator() -> None:
    st.title(T("What is your monthly budget?", "Berapa bajet bulanan anda?"))
    st.write(
        T(
            "Pick an area and household size. We use the basic basket cost, current fuel prices and "
            "your housing payment to estimate the full budget.",
            "Pilih kawasan dan saiz isi rumah. Kami gunakan kos bakul asas, harga minyak semasa dan "
            "ansuran perumahan anda untuk menganggarkan bajet penuh.",
        )
    )

    state, district, row = area_selector(T("District", "Daerah"), "calc_area")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        size = st.number_input(T("Household size", "Bilangan isi rumah"), 1, 12, 4)
    with col2:
        fuel = st.number_input(T("Petrol (litres/month)", "Petrol (liter/bulan)"), 0, 500, 100, step=10)
    with col3:
        housing = st.number_input(T("Rent / instalment (RM)", "Sewa / ansuran (RM)"), 0, 20000, 0, step=50)
    with col4:
        budi = st.checkbox(T("RON95 at BUDI 95 price", "RON95 harga BUDI 95"))

    fuel_row = s["fuel"]
    fuel_price = float(fuel_row.get("ron95_budi95") if budi and fuel_row.get("ron95_budi95") else fuel_row["ron95"])
    scale = (size / 4) ** 0.85
    basket = float(row["cost"]) * scale
    fuel_cost = fuel * fuel_price
    total = basket + fuel_cost + housing
    income = float(row["income_median"])
    leftover = income - total

    metric_row(
        [
            (T("Estimated monthly cost", "Anggaran kos bulanan"), money(total), f"{pct(total / income)} " + T("of median income", "daripada pendapatan median")),
            (T("Left after costs", "Baki selepas kos"), money(leftover), T("vs median income", "berbanding pendapatan median")),
            (T("Cost per person", "Kos per orang"), money(total / size), ""),
            (T("Fuel price used", "Harga minyak digunakan"), f"RM {fuel_price:.2f}", T("per litre", "seliter")),
        ]
    )

    breakdown = pd.DataFrame(
        {
            T("Category", "Kategori"): [T("Basic food", "Makanan asas"), T("Transport", "Pengangkutan"), T("Housing", "Perumahan")],
            "RM": [basket, fuel_cost, housing],
        }
    )
    fig = px.bar(breakdown, x="RM", y=T("Category", "Kategori"), orientation="h", color_discrete_sequence=[C["primary"]])
    fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", paper_bgcolor="white")
    fig.update_xaxes(tickprefix="RM ")
    st.plotly_chart(fig, width="stretch")

    st.caption(
        T(
            f"Assumptions: four-person basket {money(row['cost'])}; {size} people × factor {scale:.2f}; "
            f"petrol {fuel} L × RM {fuel_price:.2f}; median income {money(income, 0)}. Excludes utilities, insurance, education and healthcare.",
            f"Andaian: bakul 4 orang {money(row['cost'])}; {size} orang × faktor {scale:.2f}; "
            f"petrol {fuel} L × RM {fuel_price:.2f}; pendapatan median {money(income, 0)}. Tidak termasuk utiliti, insurans, pendidikan dan kesihatan.",
        )
    )


def page_projection() -> None:
    st.title(T("Basic basket prices: the next five years", "Harga bakul asas: lima tahun ke depan"))
    st.write(
        T(
            "A 36-month trend model, an 80% range, and a 12-month backtest so you can judge how much to trust it.",
            "Model trend 36 bulan, julat 80%, dan ujian belakang 12 bulan untuk menilai ketepatan.",
        )
    )

    state, district, _ = area_selector(T("District", "Daerah"), "proj_area")
    proj = load_projection(state, district)
    if not proj:
        st.warning(T("Not enough history for this district.", "Data sejarah tidak mencukupi untuk daerah ini."))
        return

    metric_row(
        [
            (T("Current cost", "Kos semasa"), money(proj["actual"][-1]), month_label(proj["months"][-1])),
            (T("2031 projection", "Unjuran 2031"), money(proj["table"][-1]["base"]), f"{proj['table'][-1]['change'] * 100:+.1f}%"),
            (T("Growth rate", "Kadar pertumbuhan"), pct(proj["cagr"]), f"{pct(proj['monthly_growth'], 2)} / " + T("month", "bulan")),
            (T("Backtest MAPE", "MAPE ujian belakang"), pct(proj["mape"]), T("last 12 months", "12 bulan terakhir")),
        ]
    )

    labels = proj["months"] + proj["forecast_months"]
    n = len(proj["actual"])
    actual = proj["actual"] + [None] * len(proj["forecast_months"])
    base = [None] * (n - 1) + [proj["actual"][-1]] + proj["base"]
    low = [None] * (n - 1) + [proj["actual"][-1]] + proj["low"]
    high = [None] * (n - 1) + [proj["actual"][-1]] + proj["high"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=labels, y=low, line=dict(width=0), name="low", showlegend=False, hoverinfo="skip"))
    fig.add_trace(
        go.Scatter(
            x=labels, y=high, line=dict(width=0), fill="tonexty",
            fillcolor="rgba(37,99,235,.14)", name=T("80% range", "Julat 80%"), hoverinfo="skip",
        )
    )
    fig.add_trace(go.Scatter(x=labels, y=actual, name=T("Actual", "Sebenar"), line=dict(color=C["primary"], width=2.2)))
    fig.add_trace(go.Scatter(x=labels, y=base, name=T("Base projection", "Unjuran asas"), line=dict(color=C["amber"], width=2, dash="dash")))
    fig.update_layout(
        height=420, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="RM",
        hovermode="x unified", plot_bgcolor="white", paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    fig.update_yaxes(gridcolor="#F4F4F5", tickprefix="RM ")
    fig.update_xaxes(showgrid=False)
    st.plotly_chart(fig, width="stretch")

    st.subheader(T("Model check: projection vs actual", "Semakan model: unjuran vs sebenar"))
    k = len(proj["backtest_pred"])
    start = n - k - 1
    pred = [None] * max(0, start) + [proj["actual"][start]] + proj["backtest_pred"]
    back = go.Figure()
    back.add_trace(go.Scatter(x=proj["months"], y=proj["actual"], name=T("Actual", "Sebenar"), line=dict(color=C["primary"], width=2)))
    back.add_trace(go.Scatter(x=proj["months"], y=pred, name=T("Model", "Model"), line=dict(color=C["amber"], width=2, dash="dash")))
    back.update_layout(
        height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="RM",
        hovermode="x unified", plot_bgcolor="white", paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    back.update_yaxes(gridcolor="#F4F4F5", tickprefix="RM ")
    back.update_xaxes(showgrid=False)
    st.plotly_chart(back, width="stretch")

    table = pd.DataFrame(
        {
            T("Year", "Tahun"): [row["year"] for row in proj["table"]],
            T("Base", "Asas"): [row["base"] for row in proj["table"]],
            T("Low (80%)", "Rendah (80%)"): [row["low"] for row in proj["table"]],
            T("High (80%)", "Tinggi (80%)"): [row["high"] for row in proj["table"]],
            T("Change", "Perubahan"): [row["change"] for row in proj["table"]],
        }
    )
    st.dataframe(
        table, hide_index=True, width="stretch",
        column_config={
            T("Base", "Asas"): st.column_config.NumberColumn(format="RM %.2f"),
            T("Low (80%)", "Rendah (80%)"): st.column_config.NumberColumn(format="RM %.2f"),
            T("High (80%)", "Tinggi (80%)"): st.column_config.NumberColumn(format="RM %.2f"),
            T("Change", "Perubahan"): st.column_config.NumberColumn(format="%+.1f%%"),
        },
    )

    with st.spinner(T("Building PDF…", "Menjana PDF…")):
        pdf_bytes = make_pdf(state, district, st.session_state.lang, proj["months"][-1])
    st.download_button(
        T("Download PDF report", "Muat turun laporan PDF"),
        data=pdf_bytes,
        file_name=f"living-cost-{district}.pdf".replace(" ", "-"),
        mime="application/pdf",
    )

    st.markdown(
        f"<div class='khk-note khk-warn'><strong>{T('Read with care.', 'Baca dengan berhati-hati.')}</strong> "
        f"{T('This extends historical trends; it is not an official forecast.', 'Ini melanjutkan trend sejarah; bukan ramalan rasmi.')}</div>",
        unsafe_allow_html=True,
    )


def page_opr() -> None:
    st.title(T("OPR and what it means for households", "OPR dan kesannya pada isi rumah"))
    st.write(
        T(
            "The OPR affects loan instalments, deposit rates and financing costs.",
            "OPR mempengaruhi ansuran pinjaman, kadar simpanan dan kos pembiayaan.",
        )
    )

    history = load_opr()
    metric_row(
        [
            (T("Current OPR", "OPR semasa"), f"{s['opr']['rate']:.2f}%", date_label(s["opr"]["date"])),
            (T("Corridor ceiling", "Siling koridor"), f"{s['opr']['ceiling']:.2f}%", ""),
            (T("Corridor floor", "Lantai koridor"), f"{s['opr']['floor']:.2f}%", ""),
            (T("Unemployment", "Pengangguran"), f"{s['lfs']['u_rate']:.1f}%", month_label(s["lfs"]["date"])),
        ]
    )

    series = pd.DataFrame(history["series"])
    inflation = queries.frame('SELECT date, inflation_yoy FROM cpi WHERE division=\'overall\' ORDER BY date')
    inflation = inflation[inflation["date"] >= "2010-01-01"]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=series["date"], y=series["rate"], name="OPR", line=dict(color=C["primary"], width=2), line_shape="hv"))
    fig.add_trace(
        go.Scatter(
            x=inflation["date"], y=inflation["inflation_yoy"], name=T("Inflation", "Inflasi"),
            line=dict(color=C["amber"], width=1.6), yaxis="y2",
        )
    )
    fig.update_layout(
        height=360, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
        plot_bgcolor="white", paper_bgcolor="white",
        yaxis=dict(title="OPR %", gridcolor="#F4F4F5"),
        yaxis2=dict(title=T("Inflation %", "Inflasi %"), overlaying="y", side="right"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    st.plotly_chart(fig, width="stretch")

    st.subheader(T("Instalment simulator", "Simulator ansuran"))
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        amount = st.number_input(T("Loan amount (RM)", "Jumlah pinjaman (RM)"), 10000, 5_000_000, 300_000, step=10_000)
    with col2:
        years = st.number_input(T("Tenure (years)", "Tempoh (tahun)"), 5, 40, 30)
    with col3:
        rate = st.number_input(T("Annual rate (%)", "Kadar setahun (%)"), 0.5, 20.0, 4.54, step=0.05)
    with col4:
        move = st.selectbox(
            T("OPR scenario", "Senario OPR"),
            [-0.5, -0.25, 0.0, 0.25, 0.5],
            index=2,
            format_func=lambda v: f"{v:+.2f} pp" if v else T("No change", "Tiada perubahan"),
        )

    def instalment(principal: float, annual: float, months: int) -> float:
        r = annual / 100 / 12
        return principal / months if r <= 0 else principal * r / (1 - (1 + r) ** (-months))

    months = int(years) * 12
    base_pay = instalment(amount, rate, months)
    scenario_pay = instalment(amount, rate + move, months)
    metric_row(
        [
            (T("Monthly instalment", "Ansuran bulanan"), money(scenario_pay), f"{rate + move:.2f}%"),
            (T("Change", "Perubahan"), f"{scenario_pay - base_pay:+,.2f}", T("vs current", "berbanding semasa")),
            (T("Total interest", "Jumlah faedah"), money(scenario_pay * months - amount, 0), ""),
        ]
    )

    debt, debt_date, debt_total = load_debt()
    st.subheader(T("Where household debt goes", "Ke mana hutang isi rumah pergi"))
    st.caption(f"{month_label(debt_date)} · {money(debt_total / 1e12)} " + T("trillion", "trilion"))
    debt = debt.copy()
    debt["label"] = debt["label_en"].fillna(debt["label"]) if st.session_state.lang == "en" else debt["label"]
    fig = px.bar(debt, x="share", y="label", orientation="h", color_discrete_sequence=[C["primary"]])
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white", paper_bgcolor="white",
                      xaxis_title=T("Share of household debt", "Bahagian hutang isi rumah"), yaxis_title="")
    fig.update_xaxes(tickformat=".0%", gridcolor="#F4F4F5")
    st.plotly_chart(fig, width="stretch")

    st.subheader(T("Loans per capita by state", "Pinjaman per kapita mengikut negeri"))
    states = load_states()[["state", "outstanding", "population", "per_capita"]]
    states["outstanding"] = states["outstanding"] / 1e9
    states["population"] = states["population"] * 1000
    st.dataframe(
        states.rename(
            columns={
                "state": T("State", "Negeri"),
                "outstanding": T("Loans (RM bn)", "Pinjaman (RM bilion)"),
                "population": T("Population", "Populasi"),
                "per_capita": T("Per capita", "Per kapita"),
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            T("Loans (RM bn)", "Pinjaman (RM bilion)"): st.column_config.NumberColumn(format="%.1f"),
            T("Population", "Populasi"): st.column_config.NumberColumn(format="%.0f"),
            T("Per capita", "Per kapita"): st.column_config.NumberColumn(format="RM %.0f"),
        },
    )


def page_prices() -> None:
    st.title(T("Item prices, state by state", "Harga barangan, negeri demi negeri"))
    st.write(
        T(
            "Pick an item to see the national median and compare states.",
            "Pilih barangan untuk melihat median kebangsaan dan perbandingan negeri.",
        )
    )

    items = load_items()
    items["label"] = items["item"] + " (" + items["unit"] + ")"
    labels = items["label"].tolist()
    default_index = int(items.index[items["item_code"] == 1][0]) if (items["item_code"] == 1).any() else 0
    chosen = st.selectbox(T("Choose an item", "Pilih barangan"), labels, index=default_index)
    code = int(items[items["label"] == chosen]["item_code"].iloc[0])
    data = load_item(code)
    info = data["info"]

    metric_row(
        [
            (T("National median", "Median kebangsaan"), money(data["national"][-1]["median"]) if data["national"] else "-", month_label(data["month"])),
            (T("Category", "Kategori"), i18n.group_label(info["item_group"], st.session_state.lang), info["item_category"]),
            (T("States covered", "Negeri diliputi"), str(len(data["states"])), info["unit"]),
        ]
    )

    nat = pd.DataFrame(data["national"])
    if not nat.empty:
        st.plotly_chart(line_chart(nat["month"], nat["median"], info["item"]), width="stretch")

    if data["states"]:
        states = pd.DataFrame(data["states"]).sort_values("median")
        st.dataframe(
            states.rename(columns={"state": T("State", "Negeri"), "median": T("Median", "Median"), "n": T("Obs.", "Bil.")}),
            hide_index=True,
            width="stretch",
            column_config={"Median": st.column_config.NumberColumn(format="RM %.2f")},
        )
    else:
        st.info(
            T(
                "No state-level price data for this item in the selected month.",
                "Tiada data harga peringkat negeri untuk barangan ini pada bulan dipilih.",
            )
        )
    st.caption(
        T(
            "PriceCatcher is price surveillance data, not an inflation measure. Use DOSM CPI for inflation.",
            "PriceCatcher ialah data pengawasan harga, bukan ukuran inflasi. Gunakan CPI DOSM untuk inflasi.",
        )
    )


def page_about() -> None:
    st.title(T("How these numbers are calculated", "Bagaimana angka ini dikira"))
    st.write(
        T(
            "This project combines PriceCatcher prices, DOSM income and population data, and BNM rates.",
            "Projek ini menggabungkan harga PriceCatcher, data pendapatan dan populasi DOSM, serta kadar BNM.",
        )
    )

    col1, col2 = st.columns(2)
    with col1:
        st.subheader(T("Formulas", "Formula"))
        st.markdown(
            f"""
- **{T('Basket cost', 'Kos bakul')}** = Σ ({T('median price', 'harga median')} × {T('monthly quantity', 'kuantiti bulanan')})
- **{T('Price priority', 'Keutamaan harga')}**: {T('district (≥3 premises) → state (≥5) → national', 'daerah (≥3 premis) → negeri (≥5) → kebangsaan')}
- **{T('Burden', 'Beban')}** = {T('basket cost ÷ median household income', 'kos bakul ÷ pendapatan median isi rumah')}
- **{T('Calculator food factor', 'Faktor makanan kalkulator')}** = ({T('household size', 'isi rumah')} ÷ 4)<sup>0.85</sup>
- **{T('Projection', 'Unjuran')}**: log-linear 36-{T('month trend blended 2/3 with CPI food inflation', 'bulan digabung 2/3 dengan inflasi makanan CPI')}
            """
        )
    with col2:
        st.subheader(T("Data sources", "Sumber data"))
        st.markdown(
            f"""
- [BNM](https://data.bnm.gov.my) — OPR, lending rates, household debt, state loans
- [OpenDOSM](https://open.dosm.gov.my) — CPI, HIES income and poverty, population, LFS
- [PriceCatcher (KPDN)](https://data.gov.my/data-catalogue/pricecatcher) — monthly item prices
- [geoBoundaries](https://www.geoboundaries.org) — district boundaries
            """
        )

    st.subheader(T("Caveats", "Had dan peringatan"))
    st.markdown(
        f"""
- {T('The basket is basic food only; it excludes rent, utilities, transport, education and healthcare.', 'Bakul hanya makanan asas; tidak termasuk sewa, utiliti, pengangkutan, pendidikan dan kesihatan.')}
- {T('HIES income is a snapshot updated every 2–3 years.', 'Pendapatan HIES ialah snapshot yang dikemas kini setiap 2–3 tahun.')}
- {T('PriceCatcher is not the CPI.', 'PriceCatcher bukan CPI.')}
- {T('District names differ across sources; state medians are used as a fallback.', 'Nama daerah berbeza antara sumber; median negeri digunakan sebagai sandaran.')}
- {T('Projections extend historical trends, not official forecasts.', 'Unjuran melanjutkan trend sejarah, bukan ramalan rasmi.')}
        """
    )

    st.subheader(T("Data status", "Status data"))
    st.dataframe(
        pd.DataFrame(
            {
                T("Item", "Perkara"): [
                    T("Basket month", "Bulan bakul"),
                    T("Districts", "Daerah"),
                    T("National median basket", "Bakul median kebangsaan"),
                    T("Latest OPR", "OPR terkini"),
                    T("Household debt", "Hutang isi rumah"),
                ],
                T("Value", "Nilai"): [
                    month_label(s["basket_month"]),
                    str(s["districts"]),
                    money(s["basket"]),
                    f"{s['opr']['rate']:.2f}% ({date_label(s['opr']['date'])})",
                    f"{money(s['debt']['total'] / 1e12)} " + T("trillion", "trilion"),
                ],
            }
        ),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        T(
            "Independent project for education and research. Not an official government website or financial advice.",
            "Projek bebas untuk pendidikan dan penyelidikan. Bukan laman rasmi kerajaan atau nasihat kewangan.",
        )
    )


PAGES_FN = {
    "overview": page_overview,
    "map": page_map,
    "district": page_district,
    "calculator": page_calculator,
    "projection": page_projection,
    "opr": page_opr,
    "prices": page_prices,
    "about": page_about,
}

PAGES_FN[st.session_state.page]()
