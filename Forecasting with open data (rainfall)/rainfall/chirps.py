"""Download CHIRPS monthly GeoTIFFs and crop them to a bounding box."""
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import rasterio
import requests
from rasterio.windows import from_bounds
from tqdm import tqdm

# CHIRPS v3.0 monthly, Africa domain (20W-55E, 40S-40N), 0.05 deg (~5.5 km), units: mm/month.
# Use region="global" for countries outside Africa.
BASE_URL = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/{region}/tifs/chirps-v3.0.{y}.{m:02d}.tif"
NODATA = -9999.0  # ocean/no-data value; NOT declared in the file metadata, so we set it ourselves


def month_range(start: str, end: str):
    """'1981-01', '2026-10' -> list of (year, month)."""
    return [(d.year, d.month) for d in pd.date_range(start, end, freq="MS")]


def _download(url: str, fh, retries: int = 6):
    """Stream url into file handle fh, backing off when the server rate-limits (HTTP 429/5xx)."""
    for attempt in range(retries):
        try:
            with requests.get(url, stream=True, timeout=300) as r:
                if r.status_code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(int(r.headers.get("Retry-After", 0)) or 5 * 2**attempt)
                    continue
                r.raise_for_status()
                fh.seek(0); fh.truncate()
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
                return
        except (requests.ConnectionError, requests.Timeout):  # dropped / timed-out connection: retry
            if attempt == retries - 1:
                raise
            time.sleep(5 * 2**attempt)


def fetch_month(year: int, month: int, bbox, out_dir: Path, region: str = "africa", buffer: float = 0.1) -> Path:
    """Download one month, crop it to bbox (+buffer), save the small file, discard the large one."""
    out = out_dir / f"chirps_{year}_{month:02d}.tif"
    if out.exists():
        return out
    url = BASE_URL.format(region=region, y=year, m=month)
    with tempfile.NamedTemporaryFile(suffix=".tif") as tmp:
        _download(url, tmp)
        tmp.flush()
        with rasterio.open(tmp.name) as src:
            minx, miny, maxx, maxy = bbox
            win = from_bounds(minx - buffer, miny - buffer, maxx + buffer, maxy + buffer, src.transform)
            win = win.round_offsets().round_lengths()
            data = src.read(1, window=win)
            profile = src.profile | {
                "height": data.shape[0], "width": data.shape[1],
                "transform": src.window_transform(win), "nodata": NODATA,
                "blockysize": 1, "tiled": False,
            }
    tmp_out = out.with_suffix(".part")
    with rasterio.open(tmp_out, "w", **profile) as dst:
        dst.write(data, 1)
    tmp_out.rename(out)  # atomic: a crash never leaves a half-written file behind
    return out


def fetch_all(months, bbox, out_dir: Path, region: str = "africa", workers: int = 2):
    out_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(fetch_month, y, m, bbox, out_dir, region) for y, m in months]
        return [f.result() for f in tqdm(futs, desc="CHIRPS download")]


def _crop_to(src, bbox, out: Path, buffer: float = 0.1):
    """Write the bbox (+buffer) window of an open CHIRPS raster to out (atomic)."""
    minx, miny, maxx, maxy = bbox
    win = from_bounds(minx - buffer, miny - buffer, maxx + buffer, maxy + buffer, src.transform)
    win = win.round_offsets().round_lengths()
    data = src.read(1, window=win)
    profile = src.profile | {
        "height": data.shape[0], "width": data.shape[1],
        "transform": src.window_transform(win), "nodata": NODATA,
        "blockysize": 1, "tiled": False, "compress": "deflate",
    }
    tmp_out = out.with_suffix(".part")
    with rasterio.open(tmp_out, "w", **profile) as dst:
        dst.write(data, 1)
    tmp_out.rename(out)


def fetch_month_multi(year: int, month: int, boxes: dict, out_root: Path, region: str = "global") -> dict:
    """Download one month ONCE and crop it to every box: out_root/{key}/chirps_YYYY_MM.tif."""
    outs = {k: out_root / k / f"chirps_{year}_{month:02d}.tif" for k in boxes}
    todo = [k for k, p in outs.items() if not p.exists()]
    if todo:
        url = BASE_URL.format(region=region, y=year, m=month)
        with tempfile.NamedTemporaryFile(suffix=".tif") as tmp:
            _download(url, tmp)
            tmp.flush()
            with rasterio.open(tmp.name) as src:
                for k in todo:
                    _crop_to(src, boxes[k], outs[k])
    return outs


def fetch_all_multi(months, boxes: dict, out_root: Path, region: str = "global", workers: int = 3):
    """fetch_month_multi for many months; returns {(y, m): {key: path}}."""
    for k in boxes:
        (out_root / k).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(workers) as ex:
        futs = {(y, m): ex.submit(fetch_month_multi, y, m, boxes, out_root, region) for y, m in months}
        return {ym: f.result() for ym, f in tqdm(futs.items(), desc="CHIRPS global")}
