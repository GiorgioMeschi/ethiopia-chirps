#%%

from geospatial_tools import FF_tools
from settings import DATAPATH, VS
from matplotlib import pyplot as plt
import os
ft = FF_tools.FireTools()

#%%



def plot_fuel(fires, fire_col, out_folder, _crs, _year, _month):

    hazard_file = f'{DATAPATH}/fuel_maps/{VS}/fuel_{_year}_{_month}.tif'
    outputlike = f'{out_folder}/haz_plot_{_year}{_month}.png'

    if not os.path.exists(outputlike):
        settings = dict(
            fires_file=         fires,
            fires_col=          fire_col,
            crs=                _crs,
            hazard_path=         hazard_file,
            xboxmin_hist=       0,
            yboxmin_hist=       0,
            xboxmin_pie=        0,
            yboxmin_pie=        0.7,
            out_folder=         out_folder,
            year=               _year,
            month=              _month,
            season=             False,
            haz_nodata=         0,
            pixel_to_ha_factor= 25,
            allow_hist=         False,
            allow_pie=          True,
            allow_fires=        False,
        )
        
        ft.plot_haz_with_bars(**settings)
        plt.close('all')

import multiprocessing as mp

#%% 2025

haz_basep = f'{DATAPATH}/risico/{VS}'
hazard_files = [f'{DATAPATH}/risico/{VS}/RUN_HIST_20250126/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250225/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250327/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250426/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250526/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250625/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250725/fuel12cl_wgs84.tif',
                f'{DATAPATH}/risico/{VS}/RUN_HIST_20250824/fuel12cl_wgs84.tif']

out = f'{DATAPATH}/streamlit_view'
f = os.listdir(out)
# order by month from the oldest
f = [f for f in f if f != 'static']
f.sort(key=lambda x: int(x.split('-')[1]))
f = f[0:-1]
output_folders = [f'{out}/{ff}' for ff in f if f != 'static']

year = 2025
months = list(range(2, 10))
crs = 'EPSG:32632'
fires_file = f'{DATAPATH}/raw/burned_area/fires_copernicus_1km_20137.shp'
fire_col = 'date'

for hazard_file, month, out_folder in zip(hazard_files, months, output_folders):

    print(hazard_file, month, out_folder)
    print()

    settings = dict(
        fires_file=         fires_file,
        fires_col=          fire_col,
        crs=                'EPSG:4326',
        hazard_path=         hazard_file,
        xboxmin_hist=       0,
        yboxmin_hist=       0,
        xboxmin_pie=        0,
        yboxmin_pie=        0.7,
        out_folder=         out_folder,
        year=               year,
        month=              month,
        season=             False,
        haz_nodata=         0,
        pixel_to_ha_factor= 25,
        allow_hist=         False,
        allow_pie=          True,
        allow_fires=        False,
    )

    ft.plot_haz_with_bars(**settings)
    plt.close('all')


# files to move:
haz_plots = [f'{ff}/{_all}' for ff in output_folders for _all in os.listdir(ff) if _all.startswith('haz_plot_')]
import shutil
_out_folder = '/home/sadc/share/project/data_for_viewer/data/ethiopia-medwesa'
for file in haz_plots:
    _out = os.path.join(_out_folder, os.path.basename( os.path.dirname(file) ), os.path.basename(file))
    shutil.copy2(file, _out)


#%% hist
if __name__ == '__main__':
    years = list(range(2011, 2025))
    months = list(range(1, 13))
    crs = 'EPSG:32632'
    fires_file = f'{DATAPATH}/raw/burned_area/incendi_dpc_2007_2023_sardegna_32632.shp'
    fire_col = 'date_iso'
    out = f'{DATAPATH}/fuel_maps/{VS}/PNG'

    with mp.Pool(processes=20) as pool:
        pool.starmap(
            plot_fuel,
            [
                (   
                    fires_file,
                    fire_col,
                    out,
                    crs,
                    year,
                    month
                )
                for year in years
                for month in months
            ]
        )

#%%

import os
from geospatial_tools import geotools as gt

#images
Img = gt.Imtools()

out_folder = f'{out}/MERGED'
years = list(range(2011, 2025))
months = list(range(1, 13))

os.makedirs(out_folder, exist_ok=True)

yearmonths = [f"{year}{month}" for year in years for month in months]
year_filenames = [f'haz_plot_{yrm}' for yrm in yearmonths]
year_files = [f"{out}/{filename}.png" for filename in year_filenames]

fig = Img.merge_images(year_files, ncol=12, nrow=14)
# save image (Image object)
fig.save(f"{out_folder}/fuel_plot_2011-2024.png")



#%%
