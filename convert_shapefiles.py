#!/usr/bin/env python3
"""Batch convert ZIP-contained Shapefiles to a simple custom XML and GML.
Requires: geopandas (and its installed I/O backend, pyogrio or Fiona).

Usage:
  python convert_shapefiles.py                 # convert all *.zip in current folder
  python convert_shapefiles.py path/to/folder
  python convert_shapefiles.py POINT.zip LINE.zip --output converted
"""
from __future__ import annotations
import argparse
import json
import sys
import zipfile
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree

try:
    import geopandas as gpd
except ImportError:
    print("Missing geopandas. Install with: python -m pip install geopandas", file=sys.stderr)
    raise SystemExit(2)


def clean_value(value):
    if value is None:
        return None
    # Convert NumPy scalars and dates to XML-friendly values.
    if hasattr(value, "item"):
        try: value = value.item()
        except Exception: pass
    if hasattr(value, "isoformat"):
        try: value = value.isoformat()
        except Exception: pass
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return None
    return value


def convert_one(zip_path: Path, output_dir: Path):
    print(f"Reading: {zip_path.name}")
    try:
        gdf = gpd.read_file(f"zip://{zip_path.resolve()}")
    except Exception as e:
        print(f"  ERROR reading ZIP: {e}", file=sys.stderr)
        return False
    if gdf.empty:
        print("  Empty layer; skipped.")
        return False

    base = zip_path.stem
    xml_path = output_dir / f"{base}.xml"
    gml_path = output_dir / f"{base}.gml"

    # Custom XML: attributes preserved, geometry represented as GeoJSON geometry JSON.
    root = Element("SpatialDataset", version="1.0", source=zip_path.name)
    metadata = SubElement(root, "Metadata")
    SubElement(metadata, "Name").text = base
    SubElement(metadata, "GeometryType").text = str(gdf.geom_type.iloc[0]) if len(gdf) else "Unknown"
    SubElement(metadata, "CRS").text = gdf.crs.to_string() if gdf.crs else "Unknown"
    SubElement(metadata, "FeatureCount").text = str(len(gdf))
    features_el = SubElement(root, "Features")
    for index, row in gdf.iterrows():
        feature = SubElement(features_el, "Feature", id=str(index))
        attrs_el = SubElement(feature, "Attributes")
        for col in gdf.columns:
            if col == gdf.geometry.name:
                continue
            attr = SubElement(attrs_el, "Attribute", name=str(col))
            value = clean_value(row[col])
            attr.text = "" if value is None else str(value)
            if value is None:
                attr.set("null", "true")
        geom = row[gdf.geometry.name]
        geom_el = SubElement(feature, "Geometry")
        if geom is None or geom.is_empty:
            geom_el.set("null", "true")
        else:
            geom_el.set("type", geom.geom_type)
            # JSON representation preserves all geometry types and coordinate nesting.
            geom_el.text = json.dumps(geom.__geo_interface__, ensure_ascii=False, separators=(",", ":"))
    ElementTree(root).write(xml_path, encoding="utf-8", xml_declaration=True)

    # GML: use GeoPandas/OGR writer; output preserves attributes and geometry.
    try:
        gdf.to_file(gml_path, driver="GML", encoding="UTF-8")
    except Exception as e:
        xml_path.unlink(missing_ok=True)
        print(f"  ERROR writing GML: {e}", file=sys.stderr)
        return False
    print(f"  {len(gdf)} features -> {xml_path.name}, {gml_path.name}")
    if gdf.crs is None:
        print("  WARNING: input has no CRS (.prj); output CRS is not declared.")
    return True


def main():
    parser = argparse.ArgumentParser(description="Batch convert zipped Shapefiles to custom XML and GML")
    parser.add_argument("inputs", nargs="*", help="ZIP files or folders (default: current folder)")
    parser.add_argument("--output", "-o", default="converted", help="Output folder (default: converted)")
    args = parser.parse_args()
    output_dir = Path(args.output).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    candidates = []
    if not args.inputs:
        candidates = list(Path.cwd().glob("*.zip"))
    else:
        for item in args.inputs:
            path = Path(item)
            if path.is_dir(): candidates.extend(path.glob("*.zip"))
            elif path.is_file() and path.suffix.lower() == ".zip": candidates.append(path)
            else: print(f"Skipping (not ZIP/folder): {path}")
    # De-duplicate and sort.
    candidates = sorted(set(p.resolve() for p in candidates))
    if not candidates:
        print("No ZIP files found.")
        return
    successes = sum(convert_one(p, output_dir) for p in candidates)
    print(f"\nFinished: {successes}/{len(candidates)} ZIP files converted.")
    print(f"Output folder: {output_dir}")

if __name__ == "__main__":
    main()
