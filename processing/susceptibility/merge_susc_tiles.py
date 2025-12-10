
import os
from geospatial_tools import geotools as gt
import numpy as np
import rasterio as rio

from settings import TILES_DIR, DATAPATH, VS

tiles = os.listdir(TILES_DIR)
tiles = [tile for tile in tiles if os.path.isdir(os.path.join(TILES_DIR, tile))]

years = list(range(2019, 2025))
months = list(range(1, 13))

ras = gt.Raster()

from rasterio.windows import Window
import scipy.ndimage as ndimage

def remove_borders(tile, year, month):

    path = os.path.join(TILES_DIR, tile, 'susceptibility', VS, f'{year}_{month}', 'annual_maps', f'Annual_susc_{year}_{month}.tif')
    with rio.open(path) as src:
        width = src.width
        height = src.height

        # removing pixels per side: 8 for x and y, so 16 in total to subtract to width and height
        removing = 8
        window = Window(removing, removing, width - (removing*2), height - (removing*2) )

        # Read the data within the window
        data = src.read(1, window=window)
        profile = src.profile

        # Update the profile with new width, height, and transform
        profile.update({
            'height': data.shape[0],
            'width': data.shape[1],
            'transform': src.window_transform(window)
        })

    # Save the clipped tile (overwrite)
    os.remove(path)
    with rio.open(path, 'w', **profile) as dst:
        dst.write(data, 1)


# prepare function to run in parallel per each month 
def merge_susc_tiles(year, month):
    print(f"{year}-{month:02d}...")
    outfile = f'{DATAPATH}/susceptibility/{VS}/susc_{year}_{month}.tif'
    if not os.path.exists(outfile):
        # merge tiles
        files_to_merge = [f"{TILES_DIR}/{tile}/susceptibility/{VS}/{year}_{month}/annual_maps/Annual_susc_{year}_{month}.tif"
                        for tile in tiles]

        out = ras.merge_rasters(outfile, np.nan, 'last', *files_to_merge)

        # fix nan data (nan to -1)
        with rio.open(out) as src:
            arr = src.read(1).astype(float)
            arr[np.isnan(arr)] = np.nan
            arr[arr == -1] = np.nan
            out_meta = src.meta.copy()
            out_meta.update({
                'compress': 'lzw',
                'tiled': True,
                'blockxsize': 256,
                'blockysize': 256,
                'nodata': -1
            })
            arr_smooth = ndimage.generic_filter(arr, np.nanmean, size=3, mode='nearest')
            arr_smooth[np.isnan(arr_smooth)] = -1
            with rio.open(outfile, 'w', **out_meta) as dst:
                dst.write(arr_smooth, 1)


        # with rio.open(outfile) as src:
        #     ras.plot_raster(src)
    else:
        # pass
        # remove
        os.remove(outfile)


import multiprocessing as mp
tiles = os.listdir(TILES_DIR)
with mp.Pool(25) as pool:
    pool.starmap(remove_borders, [(tile, year, month) for tile in tiles for year in years for month in months])

with mp.Pool(25) as pool:
    pool.starmap(merge_susc_tiles, [(year, month) for year in years for month in months])


#%%  







