

from geospatial_tools import geotools as gt

from settings import DATAPATH, VS
import os

ras = gt.Raster()

years = list(range(2019, 2025))
months = list(range(1, 13))
yearmonths = [f'{year}_{month}' for year in years for month in months]
dem_file = f'{DATAPATH}/raw/dem/dem_500m_20137.tif'
basep = f'{DATAPATH}/susceptibility/{VS}'
    
def reproj_merged_susc(yr):    
    path = f'{basep}/susc_{yr}.tif'
    outpath = f'{basep}/reproj_susc_{yr}.tif'
    ras.reproject_raster_as_v2(path, outpath, dem_file, 'EPSG:20137', 'EPSG:20137', 'nearest')
    os.rename(path, f'{basep}/susc_{yr}_raw.tif')
    os.rename(outpath, path)
    os.remove(f'{basep}/susc_{yr}_raw.tif')


import multiprocessing as mp
with mp.Pool(processes=15) as pool:
    pool.map(reproj_merged_susc, yearmonths)



