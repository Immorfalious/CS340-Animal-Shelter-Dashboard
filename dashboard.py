"""Animal Shelter dashboard for the Grazioso Salvare project."""
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
import pandas as pd
import plotly.graph_objects as go
import dash_leaflet as dl
from dash import Dash, Input, Output, dash_table, dcc, html

from CRUD_Python_Module import AnimalShelter
from animal_search import RESCUE_RULES, build_query, paging, safe_rows, summarize

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DEFAULT_CENTER = [30.75, -97.48]

def get_rescue_query(category):
    # Keep the original helper available for the older notebooks.
    from animal_search import rescue_query
    return rescue_query(category)

def clean_records(records):
    """Remove database-specific IDs before passing records to Dash."""
    if not records:
        return []
    return safe_rows(records)

def breed_figure(rows):
    """Build a pie chart from the rows currently passed to this helper."""
    counts = Counter(str(row.get("breed") or "Unknown") for row in (rows or []))
    fig = go.Figure()
    if counts:
        common = counts.most_common(10)
        other = sum(counts.values()) - sum(n for _, n in common)
        if other:
            common.append(("Other breeds", other))
        fig.add_trace(go.Pie(labels=[k for k, _ in common],
                             values=[n for _, n in common], hole=0.25))
        fig.update_layout(title="Breed distribution", margin=dict(l=15, r=15, t=55, b=10))
    else:
        fig.add_annotation(text="No animals match this filter", x=0.5, y=0.5, showarrow=False)
        fig.update_layout(title="Breed distribution", xaxis=dict(visible=False), yaxis=dict(visible=False))
    return fig

# The map follows the selected table row and skips invalid coordinates.
def map_layers(rows, selected_rows):
    """Show the selected animal's location when coordinates are available."""
    base = [dl.TileLayer()]
    if not rows:
        return base
    idx = (selected_rows or [0])[0]
    if not isinstance(idx, int) or not 0 <= idx < len(rows):
        idx = 0
    animal = rows[idx]
    try:
        lat, lon = float(animal["location_lat"]), float(animal["location_long"])
        if pd.isna(lat) or pd.isna(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return base
    except (KeyError, ValueError, TypeError):
        return base
    name = str(animal.get("name") or "Unnamed animal")
    breed = str(animal.get("breed") or "Unknown breed")
    return base + [dl.Marker(position=[lat, lon], children=[
        dl.Tooltip(breed), dl.Popup([html.B(name), html.P(breed)]),
    ])]

# Build approved filters, then let MongoDB handle sorting and paging.
def load_page(category, name, animal_type, sex, min_age, max_age, page, size, sort_by):
    try:
        query = build_query(category, name, animal_type, sex, min_age, max_age)
        sort_spec = sort_by[0] if sort_by else {"column_id": "name", "direction": "asc"}
        options = paging(page, size, sort_spec["column_id"], sort_spec["direction"])
        shelter = AnimalShelter()
        shelter.client.admin.command("ping")
        rows = safe_rows(shelter.search_page(query, options))
        total = shelter.count_matches(query)
        # Chart totals use all matching records, not just the visible table page.
        summary = summarize(shelter.breed_counts(query))
        return rows, total, summary, None
    except ValueError as exc:
        return [], 0, {"total": 0, "breed_counts": []}, str(exc)
    except Exception:
        return [], 0, {"total": 0, "breed_counts": []}, "Could not load records from MongoDB. Check your connection settings."

def summary_figure(summary):
    # Show the top breeds and group the smaller ones under Other.
    counts = (summary or {}).get("breed_counts", [])
    top = counts[:10]
    other = sum(item["count"] for item in counts[10:])
    if other:
        top = top + [{"breed": "Other breeds", "count": other}]
    figure = go.Figure()
    if top:
        figure.add_trace(go.Pie(labels=[item["breed"] for item in top],
                                values=[item["count"] for item in top], hole=0.25))
    else:
        figure.add_annotation(text="No animals match this filter", x=0.5, y=0.5, showarrow=False)
    figure.update_layout(title="Breed distribution", margin=dict(l=15, r=15, t=55, b=10))
    return figure

app = Dash(__name__, assets_folder=str(ROOT / "assets"), suppress_callback_exceptions=False)
app.title = "Grazioso Salvare | Animal Shelter"
app.layout = html.Div([
    html.Header([
        html.A(html.Img(src="/assets/grazioso-salvare.svg", style={"maxWidth": "390px", "width": "100%"}),
               href="https://www.snhu.edu/", target="_blank", title="Grazioso Salvare logo"),
        html.Div([html.H1("Animal Shelter Dashboard", style={"marginBottom": "4px"}),
                  html.P("Dashboard created by Gabriel Vasquez", style={"marginTop": "0"})]),
    ], style={"display": "flex", "alignItems": "center", "gap": "24px", "flexWrap": "wrap"}),
    html.Hr(),
    html.Label("Rescue category", htmlFor="rescue-type", style={"fontWeight": "bold"}),
    dcc.RadioItems(id="rescue-type", options=[
        {"label": "Water Rescue", "value": "water"},
        {"label": "Mountain / Wilderness Rescue", "value": "mountain"},
        {"label": "Disaster / Individual Tracking", "value": "tracking"},
        {"label": "Reset", "value": "reset"},
    ], value="reset", inline=True,
        style={"display": "flex", "flexWrap": "wrap", "gap": "20px", "padding": "14px 0"}),
    html.Div(id="status-message", role="status",
             style={"paddingBottom": "10px", "color": "#5b4b36"}),
    html.Div([
        dcc.Input(id="name-search", type="text", placeholder="Search animal names", maxLength=80),
        dcc.Dropdown(id="animal-type",
                     options=[{"label": v, "value": v} for v in ["Dog", "Cat", "Other"]],
                     placeholder="Animal type", clearable=True, style={"width": "190px"}),
        dcc.Dropdown(id="animal-sex",
                     options=[{"label": v, "value": v} for v in ["Intact Male", "Intact Female", "Neutered Male", "Spayed Female", "Unknown"]],
                     placeholder="Sex", clearable=True, style={"width": "190px"}),
        dcc.Input(id="min-age", type="number", min=0, max=1500, step=1, placeholder="Min age (weeks)"),
        dcc.Input(id="max-age", type="number", min=0, max=1500, step=1, placeholder="Max age (weeks)"),
    ], style={"display": "flex", "flexWrap": "wrap", "gap": "10px", "marginBottom": "12px"}),
    dcc.Store(id="summary-data"),
    dash_table.DataTable(
        id="datatable-id", data=[], columns=[],
        row_selectable="single", selected_rows=[],
        page_action="custom", page_current=0, page_size=10, page_count=0,
        sort_action="custom", sort_mode="single", sort_by=[], filter_action="none",
        style_table={"overflowX": "auto"},
        style_cell={"textAlign": "left", "padding": "7px", "minWidth": "110px", "maxWidth": "240px", "whiteSpace": "normal"},
        style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#f5f8f7"}],
        style_header={"fontWeight": "bold", "backgroundColor": "#e4eeeb"},
    ),
    html.Div([
        html.Div(dcc.Graph(id="breed-chart"), style={"flex": "1 1 380px", "minWidth": "0"}),
        html.Div(dl.Map(id="map-id", center=DEFAULT_CENTER, zoom=10,
                        style={"height": "430px", "width": "100%"}, children=[dl.TileLayer()]),
                 style={"flex": "1 1 380px", "minWidth": "0"}),
    ], style={"display": "flex", "flexWrap": "wrap", "gap": "20px", "marginTop": "22px"}),
], style={"fontFamily": "Arial, sans-serif", "maxWidth": "1400px",
          "margin": "auto", "padding": "24px"})

@app.callback(
    Output("datatable-id", "page_current"),
    Input("rescue-type", "value"), Input("name-search", "value"),
    Input("animal-type", "value"), Input("animal-sex", "value"),
    Input("min-age", "value"), Input("max-age", "value"),
)
def reset_page_on_filter_change(*_filters):
    # Start at page one again whenever a filter changes.
    return 0

@app.callback(
    Output("datatable-id", "data"), Output("datatable-id", "columns"),
    Output("datatable-id", "selected_rows"), Output("datatable-id", "page_count"),
    Output("status-message", "children"), Output("summary-data", "data"),
    Input("rescue-type", "value"), Input("name-search", "value"),
    Input("animal-type", "value"), Input("animal-sex", "value"),
    Input("min-age", "value"), Input("max-age", "value"),
    Input("datatable-id", "page_current"), Input("datatable-id", "page_size"),
    Input("datatable-id", "sort_by"),
)
def update_table(category, name, animal_type, sex, min_age, max_age, page, size, sort_by):
    # Update the table and summary together so the chart matches the filters.
    rows, total, summary, error = load_page(
        category, name or "", animal_type or "", sex or "",
        min_age, max_age, page or 0, size or 10, sort_by or [])
    fields = ["name", "animal_type", "breed", "sex_upon_outcome",
              "age_upon_outcome_in_weeks", "location_lat", "location_long"]
    cols = [{"name": field.replace("_", " ").title(), "id": field} for field in fields]
    pages = (total + (size or 10) - 1) // (size or 10)
    return rows, cols, ([0] if rows else []), pages, (error or f"{total} matching records"), summary

@app.callback(Output("breed-chart", "figure"), Input("summary-data", "data"))
def update_chart(summary):
    # Use the same search results as the table.
    return summary_figure(summary)

@app.callback(
    Output("map-id", "children"), Input("datatable-id", "data"),
    Input("datatable-id", "selected_rows"),
)
def update_map(rows, selected_rows):
    # Move the marker when another animal is selected.
    return map_layers(rows or [], selected_rows)

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=8050)
