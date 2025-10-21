
from geospatial_tools import geotools as geotools
from home import DATAPATH, VS
import geopandas as gpd
import pandas as pd
import rasterio as rio
import os
import json

gtras = geotools.Raster()



firepath = f'{DATAPATH}/raw/burned_area/incendi_dpc_2007_2023_sardegna_32632.shp'
crs = 'EPSG:32632'
fires_col = 'date_iso'

f = gpd.read_file(firepath).to_crs(crs)
f[fires_col] = pd.to_datetime(f[fires_col])

years = list(range(2011, 2024))
months = list(range(1, 13)) # all months 

# loop over the years
df = pd.DataFrame(index = [1,2,3])
for year in years:

    for month in months: # if annual put months = [None]

        # fires = gpd.read_file(fires_file)
        # # filter only from: 2008 
        # fires[fires_col] = pd.to_datetime(fires[fires_col])
        # fires = fires.to_crs(crs)

        annualfire = f[(f[fires_col].dt.year == year)]
        monthlyfire = annualfire[(annualfire[fires_col].dt.month == month)] 
        susc_path = f'{DATAPATH}/susceptibility/{VS}/susc_merged/susc_{year}_{month}_reproj_smoothed.tif'
        susc_class = rio.open(susc_path).read(1)

        if len(monthlyfire):

            stats = gtras.raster_stats_in_polydiss(susc_class, monthlyfire, reference_file = susc_path)
            # conver column class in index
            stats.index = stats['class']
            stats = stats.drop(columns = 'class')

            # concat adding new column of df
            label = f'{year}_{month}' 
            df = pd.concat([df, stats], axis = 1)
            # rename the new columns
            df = df.rename(columns = {df.columns[-1]: label })

            print(f'done {label}')
        
            
    

# fillna
df = df.fillna(0)
df = df.astype(int)
# get overall df sum
tot = df.sum(axis = 1).sum(axis = 0)
df_perc = df/tot*100
df_perc = df_perc.round(2) 

# # add col 2007 to df
# df = pd.concat([pd.DataFrame([1070, 10800, 105571], index = [1,2,3]), df], axis = 1)
# # rename col 0
# df = df.rename(columns = {0: '2007'})

# add col total per row
df_perc['Total'] = df.sum(axis = 1) / tot * 100
df_perc['Total'] = df_perc['Total'].round(1)

# save 
out_folder = f'{DATAPATH}/susceptibility/{VS}/regional_statistics'
os.makedirs(out_folder, exist_ok = True)
df.to_csv(f'{out_folder}/table_ba_susc.csv')
df_perc.to_csv(f'{out_folder}/table_ba_susc_perc.csv')


