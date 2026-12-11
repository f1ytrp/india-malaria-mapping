"""Inspect Himachal Pradesh boundary fields in the QGIS Python console."""
from qgis.core import QgsVectorLayer
lyr = QgsVectorLayer("/home/flytrap/study/sop/states/Himachal Pradesh/HIMACHAL PRADESH_DISTRICTS.geojson", "test", "ogr")
print([f.name() for f in lyr.fields()])
