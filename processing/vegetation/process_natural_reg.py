

#%%

import json
import os
import numpy as np
from geospatial_tools import geotools as gt
import rasterio as rio
import geopandas as gpd 
import pandas as pd
import multiprocessing as mp
from rasterio.mask import mask as riomask
from settings import DATAPATH, VS

#%% create tif file of vegetation

# rasterize the natural reg file
nat_file = f'{DATAPATH}/raw/natural_reg/natural_regions_20137.shp'
reference_file = f'{DATAPATH}/raw/dem/dem_500m_20137.tif'
nat_gdf = gpd.read_file(nat_file)
regs = nat_gdf['NAT_REGION'].unique()
codes = {reg: i+1 for i, reg in enumerate(regs)}
nat_gdf['myid'] = nat_gdf['NAT_REGION'].map(codes)

nat_arr = gt.Raster().rasterize_gdf_as(nat_gdf,
                                        reference_file = reference_file,
                                        column = 'myid',
                                        all_touched = False
                                       )

# save
nat_raster_file = f'{DATAPATH}/raw/natural_reg/natural_regions_20137.tif'
codes_file = f'{DATAPATH}/raw/natural_reg/natural_regions_codes.json'
gt.Raster().save_raster_as(nat_arr, nat_raster_file,
                           reference_file = reference_file, nodata=0)

with open(codes_file, 'w') as f:
    json.dump(codes, f, indent=4)

#extract the codes used in ML
in_file = nat_raster_file
tiles_file = f'{DATAPATH}/aoi/grid_clean.geojsonl.json'
out_folder = f'{DATAPATH}/ML'
crs = 'EPSG:20137'

# clip veg per tile 
with rio.open(in_file) as veg:
    tiles = gpd.read_file(tiles_file, driver='GeoJSONseq')
    tiles = tiles.to_crs(crs)
    for i, tile in tiles.iterrows():
        print(f'Processing tile {tile["id_sorted"]}')
        # buffer tile of 5 km 
        tile['geometry'] = tile['geometry'].buffer(5000)
        # clip usin rasterio
        tile_geom = tile['geometry']
        _tile, transform = riomask(veg, [tile_geom], crop=True)
        # save clipped dem
        path = f'{out_folder}/tile_{tile["id_sorted"]}/veg'
        os.makedirs(path, exist_ok=True)
        veg_file = f'{path}/nat_reg_500m_20137.tif'
        meta_updated = veg.meta.copy()
        meta_updated.update({
            'transform': transform,
            'height': _tile.shape[1],
            'width': _tile.shape[2],
            # compression
            'compress': 'lzw',
            'tiled': True,
        })
        with rio.open(veg_file, 'w', **meta_updated) as dst:
            dst.write(_tile)
        
        # os.remove(f'{path}/veg_100m_32632.tif')


#%% view one tile veg

veg_file = f'{DATAPATH}/ML/tile_5/veg/nat_reg_500m_20137.tif'
gt.Raster().plot_raster(rio.open(veg_file))

#%%













