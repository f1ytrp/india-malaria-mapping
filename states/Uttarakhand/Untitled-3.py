import os, glob
for f in glob.glob(r"C:\Users\Samarth Lonar\Downloads\4-2 Bio SOP\Uttarakhand\results\zonal_*.gpkg"):
    os.remove(f)
    print(f"Deleted: {os.path.basename(f)}")