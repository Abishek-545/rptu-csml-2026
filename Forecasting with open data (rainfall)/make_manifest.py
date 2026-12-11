"""Record data lineage: where every raw file came from, when, and its checksum (Stage 1 guide, section 1)."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from rainfall.chirps import BASE_URL

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
md5 = lambda p: hashlib.md5(Path(p).read_bytes()).hexdigest()

chirps = []
for f in sorted(Path("data/raw/chirps/CMR").glob("chirps_*.tif")):
    y, m = map(int, re.findall(r"(\d{4})_(\d{2})", f.name)[0])
    chirps.append({"file": f.name, "source_url": BASE_URL.format(region="africa", y=y, m=m),
                   "downloaded": datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d"),
                   "sha256_of_crop": sha(f)})

manifest = {
    "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "chirps": {"product": "CHIRPS v3.0 monthly, Africa domain, 0.05 deg, mm/month",
               "note": "Each file is the original GeoTIFF cropped to Cameroon's bounding box + 0.1 deg; "
                       "values are unchanged. Re-running run_pipeline.py reproduces the crops.",
               "n_files": len(chirps), "files": chirps},
    "boundaries": {"source": "geoBoundaries gbOpen CMR ADM1/ADM2 (CC BY 4.0)",
                   "api": "https://www.geoboundaries.org/api/current/gbOpen/CMR/ADM2/",
                   "files": {f.name: sha(f) for f in sorted(Path("data/raw/boundaries").glob("*.geojson"))}},
}
hf = Path("data/raw/hfid/HFID_hv1.csv")
if hf.exists():
    manifest["hfid"] = {"source": "https://zenodo.org/records/15017473", "release": "v1.1.1",
                        "file": hf.name, "md5": md5(hf), "md5_published_on_zenodo": "d81893f15fbbbe4830824308f2ca00e7"}
fx = Path("data/raw/fewsnet_ipc")
if fx.exists():
    manifest["fewsnet_ipc"] = {"source": "Group 2 benchmark task set, https://github.com/Asim-2000/rptu-csml-2026 "
                                         "commit c949fd3, folder Asim/ (FEWS NET current situation, cleaned)",
                               "files": {f.name: sha(f) for f in sorted(fx.iterdir()) if f.is_file()}}
Path("data/raw/MANIFEST.json").write_text(json.dumps(manifest, indent=2))
print(f"Wrote data/raw/MANIFEST.json ({len(chirps)} CHIRPS files)")
