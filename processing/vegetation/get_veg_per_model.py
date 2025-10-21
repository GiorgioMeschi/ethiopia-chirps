


'''
get the fuel type from normal vegetation.
(in this case I already have it form the previous version)

Then produce 4 raster per each fuel type class.
rasterize the vegetation map.

compute buffer to each of the 4 raster class, of 2 pixels.
now extract the vegetation codes under the buffered rasters in order to get 4 vegetation maps.
'''

#%%
import os

from home import VS, DATAPATH
from geospatial_tools import geotools as gt
import rasterio as rio
import numpy as np
R = gt.Raster()

#%%

ft_file_old = f'{DATAPATH}/fuel_type_4cl/v1/ft.tif'
ft_file = f'{DATAPATH}/fuel_type_4cl/{VS}/ft.tif'
os.makedirs(os.path.dirname(ft_file), exist_ok=True)
os.system(f'cp {ft_file_old} {ft_file}')

veg_file = f'{DATAPATH}/raw/vegetation/vegetation_ml_32632_asfuel.tif'
dem_file = f'{DATAPATH}/raw/dem/dem_ispra_100m_32632_v2.tif'

#%%

with rio.open(ft_file) as ft:
    ft_arr = ft.read(1)
    print(ft_arr.shape)

with rio.open(veg_file) as veg:
    veg_arr = veg.read(1)
    print(veg_arr.shape)

with rio.open(dem_file) as dem:
    dem_arr = dem.read(1)
    print(dem_arr.shape)

ft_classes = [1, 2, 3, 4]

for ft_class in ft_classes:
    ft_class_arr = np.where(ft_arr == ft_class, 1, 0).astype(rio.uint8)
    # buffer using R
    ft_class_arr_buffered = R.raster_buffer(ft_class_arr, pixel_radius = 2)
    veg_ft_class_arr = np.where(ft_class_arr_buffered == 1, veg_arr, 0)
    print(np.unique(ft_class_arr_buffered, return_counts=True))
    print(np.unique(ft_class_arr, return_counts=True))

    outfile = f'{DATAPATH}/raw/vegetation/{VS}/{ft_class}/veg_ft{ft_class}.tif'
    os.makedirs(os.path.dirname(outfile), exist_ok=True)
    R.save_raster_as(veg_ft_class_arr, outfile, veg_file, nodata=0)


#%% 

# only class 1 2 3



ft_file_old = f'{DATAPATH}/fuel_type_4cl/v1/ft.tif'
ft_file = f'{DATAPATH}/fuel_type_4cl/{VS}/ft.tif'
os.makedirs(os.path.dirname(ft_file), exist_ok=True)
os.system(f'cp {ft_file_old} {ft_file}')

veg_file = f'{DATAPATH}/raw/vegetation/vegetation_ml_32632_asfuel.tif'
dem_file = f'{DATAPATH}/raw/dem/dem_ispra_100m_32632_v2.tif'

#

with rio.open(ft_file) as ft:
    ft_arr = ft.read(1)
    print(ft_arr.shape)

with rio.open(veg_file) as veg:
    veg_arr = veg.read(1)
    print(veg_arr.shape)


ft_classes = [2,3,4]

ft_class_arr = np.where(np.isin(ft_arr, [ft_classes]), 1, 0).astype(rio.uint8)
veg_ft_class_arr = np.where(ft_class_arr == 1, veg_arr, 0)

outfile = f'{DATAPATH}/raw/vegetation/{VS}/veg_no_ft1.tif'
os.makedirs(os.path.dirname(outfile), exist_ok=True)
R.save_raster_as(veg_ft_class_arr, outfile, veg_file, nodata=0)


