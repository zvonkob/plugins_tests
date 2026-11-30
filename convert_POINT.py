"""Convert a zipped Shapefile (POINT.zip) to a custom XML and GML file.

Usage:
    python convert_POINT.py POINT.zip

Dependencies:
    pip install geopandas
"""
from pathlib import Path
import sys
import zipfile
import tempfile
import xml.etree.ElementTree as ET
import geopandas as gpd
import os


def xml_value(value):
    if value is None:
        return ""
    # Handle pandas/numpy NaN and missing values
    try:
        if value != value:
            return ""
    except Exception:
        pass
    return str(value)


def convert(shp_zip):
    inputs_shp_zip = os.path.join("inputs", shp_zip)
    inputs_shp_zip = Path(inputs_shp_zip).resolve()
    shp_zip = Path(shp_zip).resolve()
    output_dir = shp_zip.parent
    stem = shp_zip.stem
    custom_xml = output_dir / f"{stem}.xml"
    gml_file = output_dir / f"{stem}.gml"

    with tempfile.TemporaryDirectory() as tmp:
        # with zipfile.ZipFile(inputs_shp_zip) as archive:
        with zipfile.ZipFile(shp_zip) as archive:
            archive.extractall(tmp)
        shp_files = list(Path(tmp).glob("*.shp"))
        if not shp_files:
            raise FileNotFoundError("ZIP archive contains no .shp file")
        gdf = gpd.read_file(shp_files[0])

        # Custom XML
        root = ET.Element("FeatureCollection", version="1.0")
        meta = ET.SubElement(root, "Metadata")
        ET.SubElement(meta, "SourceFile").text = shp_zip.name
        ET.SubElement(meta, "FeatureType").text = str(gdf.geom_type.iloc[0] if len(gdf) else "Unknown")
        ET.SubElement(meta, "CRS").text = str(gdf.crs) if gdf.crs else "Unknown (not specified in source)"
        features = ET.SubElement(root, "Features")

        for index, row in gdf.iterrows():
            feature = ET.SubElement(features, "Feature", id=str(index + 1))
            attrs = ET.SubElement(feature, "Attributes")
            for column in gdf.columns:
                if column == gdf.geometry.name:
                    continue
                attr = ET.SubElement(attrs, "Attribute", name=str(column))
                attr.text = xml_value(row[column])
            geom = row.geometry
            geometry = ET.SubElement(feature, "Geometry", type=geom.geom_type if geom else "None")
            if geom and geom.geom_type == "Point":
                geometry.set("x", xml_value(geom.x))
                geometry.set("y", xml_value(geom.y))
            elif geom:
                geometry.text = geom.wkt

        ET.indent(root, space="  ")
        ET.ElementTree(root).write(custom_xml, encoding="utf-8", xml_declaration=True)

        # GML: write using GDAL/GeoPandas. CRS is left unspecified if source lacks .prj.
        gdf.to_file(gml_file, driver="GML", encoding="UTF-8")

    print(f"Created: {custom_xml}")
    print(f"Created: {gml_file}")
    print(f"Features: {len(gdf)}")
    if not gdf.crs:
        print("WARNING: source has no CRS (.prj missing); output CRS is not defined.")


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "POINT.zip"
    convert(source)
