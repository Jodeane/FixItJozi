"""Local service context shared by HTML pages and the API."""

MIDRAND_CENTER = (-25.9992, 28.1263)
MIDRAND_BOUNDS = (27.95, -26.12, 28.30, -25.85)  # map/search viewport, not a municipal boundary
TEAM_BY_CATEGORY = {
    "roads": "roads", "traffic": "roads", "water": "water", "electricity": "electricity",
    "waste": "waste", "parks": "parks", "transport": "transport", "gas": "general",
}
NEIGHBOURHOODS = [(name, name) for name in ["Halfway House", "Halfway Gardens", "Vorna Valley", "Noordwyk", "Carlswald", "Rabie Ridge", "Kaalfontein", "Ivory Park", "Ebony Park", "Waterfall", "Other Midrand area"]]
