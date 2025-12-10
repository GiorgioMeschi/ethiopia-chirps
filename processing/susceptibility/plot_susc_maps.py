#%%

import geopandas as gpd
import matplotlib.pyplot as plt
from geospatial_tools import FF_tools as ff
import json
import multiprocessing 

from settings import DATAPATH, VS

#%% plot all the single maps

def plot_susc(VS, fires, total_ba, outfolder, tr1, tr2, year, month):

    path = f'{DATAPATH}/susceptibility/{VS}/susc_{year}_{month}.tif'
    # outputlike = f'{outfolder}/susc_plot_{year}{month}.png'
    # if not os.path.exists(outputlike):
    settings = dict(
        fires_file= fires,
        fires_col= 'date', # 'finaldate',
        crs= 'epsg:20137',
        susc_path= path,
        xboxmin_hist= 0,
        yboxmin_hist= 0,
        xboxmin_pie= 0,
        yboxmin_pie= 0.7,
        threshold1= tr1,
        threshold2= tr2,
        out_folder= outfolder,
        year= year,
        month= month,
        season= False,
        total_ba_period= total_ba,
        susc_nodata= -1,
        pixel_to_ha_factor= 1,
        allow_hist= True,
        allow_pie= True,
        allow_fires= True,
        normalize_over_y_axis= 1,
        limit_barperc_to_show= 1,
    )

    fft.plot_susc_with_bars(**settings)
    plt.close('all')


if __name__ == '__main__':

    fft = ff.FireTools()
    fires_file = f'{DATAPATH}/raw/burned_area/fires_copernicus_1km_20137.shp'
    # fires_file = f'{DATAPATH}/raw/burned_area/2024_effis/calabria_effis_2024.shp'
    total_ba = gpd.read_file(fires_file).area.sum() / 10000
    tr_path = f'{DATAPATH}/susceptibility/{VS}/thresholds/thresholds.json'
    thresholds = json.load(open(tr_path))
    tr1, tr2 = thresholds['lv1'], thresholds['lv2']

    with multiprocessing.Pool(processes=20) as pool:
        pool.starmap(
            plot_susc,
            [
                (   VS,
                    fires_file,
                    total_ba,
                    f'{DATAPATH}/susceptibility/{VS}/PNG',
                    tr1,
                    tr2,
                    year,
                    month
                )
                for year in range(2019, 2025)
                for month in range(1, 13)
            ]
        )



#%%  merge pngs by year

import os
from geospatial_tools import geotools as gt

#images
Img = gt.Imtools()

basep = f'{DATAPATH}/susceptibility/{VS}/PNG'
out_folder = f'{DATAPATH}/susceptibility/{VS}/PNG/MERGED'
years = list(range(2019, 2025))
months = list(range(1, 13))

os.makedirs(out_folder, exist_ok=True)

yearmonths = [f"{year}{month}" for year in years for month in months]
year_filenames = [f'susc_plot_{yrm}' for yrm in yearmonths]
year_files = [f"{basep}/{filename}.png" for filename in year_filenames]

fig = Img.merge_images(year_files, ncol=12, nrow=6)
# save image (Image object)
fig.save(f"{out_folder}/susc_plot_2019-2024.png")




#%%