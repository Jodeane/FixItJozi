# Jozi Pulse maps

The map needs no API key or paid account. Leaflet 1.9.4 is served locally; detailed online street tiles come from OpenStreetMap. A locally served vector reference map remains underneath the tiles and keeps principal roads, railway, neighbourhood labels and report markers usable when the external tile service fails. It is not a full offline app: loading the website and new reports still needs access to the Django server.

## Data and behavior

- `/pulse/` shows Midrand report pins, category/status/neighbourhood/search filters, current saved counts and an accessible paginated report list. Reports without coordinates remain in the list. Nearby pins group at the current zoom level, with links to each report in the popup. Zooming separates groups where space permits.
- The map includes up to 500 matching coordinate records; the page explains the cap. The list remains paginated over all matching reports. **Refresh reports** reloads the filtered view so pins, counts and list agree. Nothing claims to be a live municipal feed.
- The broad Midrand viewport is `west=27.95, south=-26.12, east=28.30, north=-25.85`. It is not an official administrative boundary. Reports with a recognised Midrand neighbourhood or Midrand address can remain in the results even without a coordinate pin.
- If tiles error or fail to start within eight seconds, the map uses its reference layer and offers **Retry street map**. Pin selection, zoom/pan, popups and the report list continue to work. If JavaScript is disabled, the list and filters remain usable.
- Reporting loads its map only when the Location step opens. Community's optional map loads on demand. No raster tile prefetch, offline tile archive or automatic failover to another public provider is implemented.

## OpenStreetMap usage

Tiles use `https://tile.openstreetmap.org/{z}/{x}/{y}.png`. Visible attribution remains on the map. The browser uses normal HTTP caching. The site's `strict-origin-when-cross-origin` referrer policy permits an origin Referer for tile requests, and the Content Security Policy allows images from this exact host. Leaflet scripts, CSS and marker assets are local, so a third-party script CDN outage does not disable map controls.

OSM's community tile service is best effort, has no SLA and may restrict heavy use. A free external API cannot guarantee permanent availability. Public deployments must follow the [OSM tile usage policy](https://operations.osmfoundation.org/policies/tiles/) and select a suitable provider or self-hosting setup if traffic exceeds modest usage.

## Reference map and licences

`core/static/data/midrand-roads.geojson` contains selected principal road/rail segments and named places obtained once from Overpass, with its source timestamp and source OSM IDs. Segments are grouped for efficient rendering and coordinates rounded to five decimals. It does not include every residential street or provide navigation. The download link and source date are available in **About this map**.

The data is © OpenStreetMap contributors, available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/); see [OSM copyright](https://www.openstreetmap.org/copyright). The adapted GeoJSON is distributed with this app and directly downloadable. Its source, attribution, licence and timestamp are embedded in the file. Leaflet uses the BSD 2-Clause licence, preserved at `core/static/vendor/leaflet/LICENSE`. The unused source-map reference is removed from the vendored minified script for standalone static packaging.

Operators can manually refresh the bounded extract and vendored assets with `python tools/fetch_map_assets.py` when maintaining the app. This command uses the network. It is not run during installation, page requests, tests or ordinary deployments. Overpass is a shared service, not the live map backend. Read its [resource guidance](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) before refreshing.

Browser checks block external requests to verify the real local vector layer. A separate mocked tile response checks the online code path without loading a large public tile set. These checks establish fallback behavior, not a guarantee of future external service uptime.
