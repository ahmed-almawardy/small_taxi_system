# Nominatim Self-Hosted — Egypt
# https://github.com/mediagis/nominatim-docker/blob/master/howto.md
## Requirements
- Docker + Docker Compose installed
- 15 GB free disk space
- 4–8 GB RAM
- Ports 8080 free

---

## Step 1 — Start (First Time)

```bash
docker compose up -d
```

This will:
1. Pull the Nominatim Docker image
2. Download Egypt PBF from Geofabrik (~170 MB)
3. Import into PostgreSQL (~1–3 hours)
4. Start the API on port 8080

---

## Step 2 — Watch Import Progress

```bash
docker compose logs -f nominatim
```

You'll see lines like:
```
Starting import of egypt-latest.osm.pbf
Indexing...
Done. Nominatim is ready.
```

---

## Step 3 — Verify It Works

```bash
# Check status
curl http://localhost:8080/status

# Search
curl "http://localhost:8080/search?q=Cairo&format=json&limit=1" | jq '.[0].display_name'

# Reverse geocode
curl "http://localhost:8080/reverse?lat=30.0444&lon=31.2357&format=json" | jq '.display_name'

# Get polygon for area calculation
curl "http://localhost:8080/search?q=Cairo&format=json&polygon_geojson=1&limit=1" | jq '.[0].geojson.type'
```

---

## Step 4 — Use in Python

```bash
pip install requests pyproj shapely
python usage.py
```

---

## Daily Updates (Automatic)

The container automatically syncs with Geofabrik every 24 hours.
No action needed — Egypt map data stays fresh.

---

## Useful Commands

| Command | Description |
|---|---|
| `docker compose up -d` | Start service |
| `docker compose down` | Stop service |
| `docker compose logs -f nominatim` | Watch logs |
| `docker compose down -v` | ⚠️ Full reset (deletes all data) |

---

## Notes

- First import takes 1–3 hours depending on server speed
- After import, API is fast (~50ms per request)
- Change `NOMINATIM_PASSWORD` in docker-compose.yml before deploying
- For production, put Nginx in front of port 8080