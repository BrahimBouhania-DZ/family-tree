import os
import urllib.request

def download_file(url: str, dest_path: str):
    print(f"Downloading {url} -> {dest_path}")
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    try:
        urllib.request.urlretrieve(url, dest_path)
        print("Success!")
    except Exception as e:
        print(f"Error downloading {url}: {e}")

def main():
    # Leaflet 1.9.4 assets
    assets = {
        "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js": "static/js/leaflet.js",
        "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css": "static/css/leaflet.css",
        "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png": "static/css/images/marker-icon.png",
        "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png": "static/css/images/marker-icon-2x.png",
        "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png": "static/css/images/marker-shadow.png",
        # Lightweight World Countries GeoJSON (approx. 180 KB)
        "https://raw.githubusercontent.com/datasets/geo-boundaries-world-110m/master/countries.geojson": "static/js/world-countries.json"
    }

    for url, dest in assets.items():
        download_file(url, dest)

if __name__ == "__main__":
    main()
