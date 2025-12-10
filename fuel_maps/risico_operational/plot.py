
#%%

import json 
import logging
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
import os
import rasterio as rio
from geospatial_tools import geotools as gt
from geospatial_tools import FF_tools

from rasterio.mask import mask as riomask
import geopandas as gpd

ft = FF_tools.FireTools()
Ras = gt.Raster()

from settings import SPI_DATA, DATAPATH, VS

#%%

# define function to plug into get risico point operational function. 
def plot_maps(year, month, outdir, hist_run):
    """
    Plot the fuel maps, susceptibility, dynamic and static inputs.
    """

    aggrs = [1, 3, 6]  # aggregation in months
    savepath = f'{DATAPATH}/streamlit_view/'
    os.makedirs(savepath, exist_ok=True)

    # SPI
    for idx, aggr in enumerate(aggrs):

        basep = os.path.join(SPI_DATA, str(aggr), str(year), f'{month:02}')

        decreased_month = False
        try: # check if aready data in this month (such as the 10th of the month) or there is data but not a file yet
            day = os.listdir(basep)[-1]
            name = f'CHIRPS3-SPI{aggr}_{year}{month:02}{day}_tile4.tif'
            path = f'{basep}/{day}/{name}'
            with rio.open(path) as src:
                pass
        except: # otherwise compute the susc with the drought of previous month (latest data available)
            month = month - 1
            basep = os.path.join(SPI_DATA, str(aggr), str(year), f'{month:02}')
            day = os.listdir(basep)[-1]
            name = f'CHIRPS3-SPI{aggr}_{year}{month:02}{day}_tile4.tif'
            path = f'{basep}/{day}/{name}'
            decreased_month = True

        name = f'CHIRPS3-SPI{aggr}_{year}{month:02}{day}_tile4.tif'
        path = f'{basep}/{day}/{name}'

        
        # set output folder with date of the first file encountered
        if idx == 0:
            outfile = f'{savepath}/{year}-{month:02}-{day}/SPI{aggr}_{year}-{month:02}-{day}.png'
            output_folder_spi = os.path.dirname(outfile)
            os.makedirs(output_folder_spi, exist_ok=True)
        else:
            outfile = f'{output_folder_spi}/SPI{aggr}_{year}-{month:02}-{day}.png'
        
        if not os.path.exists(outfile):

            title = f'SPI{aggr} - {year}/{month:02}/{day}'

            aoi = gpd.read_file(f'{DATAPATH}/aoi/ethiopia.geojsonl.json')
            aoi = aoi.to_crs('EPSG:4326')
            
            try:
                with rio.open(path) as src:
                    arr = src.read(1)  # band 1
                    arr_cropped, _ = riomask(src, aoi.geometry, crop=True)
                    # arr_cropped = arr[600:1000, 600:1100]

                fig, ax = Ras.plot_raster(arr_cropped, cmap='RdBu', title=title,
                                        dpi = 200)

                for img in ax.get_images(): 
                    img.set_clim(vmin=-3, vmax=3)
                ax.figure.canvas.draw_idle()

                fig.savefig(outfile, dpi=200, bbox_inches='tight')
            except Exception as e:
                logging.warning(f'no spi data available for this month to plot!! ({e})')
            
        if decreased_month:
            month = month + 1  # reset month back
        
    ouput_folder = output_folder_spi


    # fuel map
    hazard_file = f'{outdir}/fuel12cl_wgs84.tif'
    crs = 'EPSG:4326'
    fires_file = f'{DATAPATH}/raw/burned_area/fires_copernicus_1km_20137.shp'
    fire_col = 'date'

    # readt filename in metaata.txt
    with open(f'{outdir}/metadata.txt', 'r') as f:
        meta = f.readlines()
        year = int(meta[0].strip().split('_')[1])
        month = int(meta[0].strip().split('_')[2])
        if hist_run:
            month = month + 1 # since the spi data are related to the month already in place.
    
    # year = 2025
    # month = 8

    # save csv with percentage of class 
    with rio.open(hazard_file) as haz:
        haz_arr = haz.read(1)
        haz_ndoata = haz.nodata
        unique, counts = np.unique(haz_arr, return_counts=True)
        total_pixels = np.where(haz_arr==haz_ndoata, 0, 1).sum()
        percentages = {int(k): int((v / total_pixels) * 100) for k, v in zip(unique, counts) if k != haz_ndoata}
    with open(f'{ouput_folder}/fuel_percentage.csv', 'w') as f:
        f.write('Fuel_Class,Percentage\n')
        for k, v in percentages.items():
            f.write(f'{k},{v}\n')


    settings = dict(
        fires_file=         fires_file,
        fires_col=          fire_col,
        crs=                crs,
        hazard_path=         hazard_file,
        xboxmin_hist=        0,
        yboxmin_hist=        0,
        xboxmin_pie=         0,
        yboxmin_pie=         0.7,
        out_folder=         ouput_folder,
        year=               year,
        month=              month,
        season=             False,
        haz_nodata=         0,
        pixel_to_ha_factor= 25,
        allow_hist=         False,
        allow_pie=          True,
        allow_fires=        False,
        show_compressed_legend = True
    )

    ft.plot_haz_with_bars(**settings)

    # susc
    susc_path = f'{DATAPATH}/susceptibility/{VS}/susc_classified/susc_{year}_{month}_smoothed.tif'

    # reproject the susc in epsg4326 to plot not distorted
    dem_file = f'{DATAPATH}/raw/dem/dem_500m_wgs84.tif'
    susc_path_wgs = f'{DATAPATH}/susceptibility/{VS}/susc_{year}_{month}_smoothed_wgs84.tif'
    if os.path.exists(susc_path_wgs):
        os.remove(susc_path_wgs)
    Ras.reproject_raster_as_v2(in_file=susc_path,
                            out_file=susc_path_wgs,
                                reference_file=dem_file, 
                                input_crs = 'EPSG:20137', working_crs = 'EPSG:4326', interpolation = 'near')


    # month_label = datetime(year, month, 1).strftime('%B')
    # fig, ax = Ras.plot_raster(rio.open(susc_path_wgs).read(1),
    #                         # add_to_ax = (fig, ax), 
    #                         # define the settings for discrete plotting
    #                         array_classes = [0, 0.9, 1.1, 2.1, 3.1],
    #                         array_colors = ['#0bd1f700','green', 'yellow', 'red'],
    #                         array_names = [ 'no data', 'Low', 'Medium', 'High'],
    #                         title = f'Susceptibility {year} {month_label}',
    #                         shrink_legend=0.4,
    #                         outpath = f'{ouput_folder}/susc_plot_{year}{month}.png',
    #                         dpi = 200
    #                     )
    
    settings_s = dict(
        fires_file= fires_file,
        fires_col= fire_col, # 'finaldate',
        crs= crs,
        susc_path= susc_path_wgs,
        xboxmin_hist=       0,
        yboxmin_hist=       0,
        xboxmin_pie=        0,
        yboxmin_pie=        0.7,
        threshold1= 0,
        threshold2= 0,
        out_folder= ouput_folder,
        year= year,
        month= month,
        season= False,
        total_ba_period= 1,
        susc_nodata= -1,
        pixel_to_ha_factor= 1,
        allow_hist= False,
        allow_pie= True,
        allow_fires= False,
        normalize_over_y_axis= 10,
        limit_barperc_to_show= 1,
        is_categorical = True
    )

    ft.plot_susc_with_bars(**settings_s)

    #dem slope northing easting
    slope_file = f'{DATAPATH}/raw/dem/slope_500m_wgs84.tif'
    aspect_file = f'{DATAPATH}/raw/dem/aspect_500m_wgs84.tif'
    veg_file = f'{DATAPATH}/raw/vegetation/global_lc_sadc_etiopia_500m.tif'
    static_outfolder = f'{savepath}/static'
    os.makedirs(static_outfolder, exist_ok=True)

    for file, title in zip([dem_file, slope_file, aspect_file], ['DEM', 'Slope', 'Aspect']):

        filename = f'{static_outfolder}/{title}.png'
        if not os.path.exists(filename):
            with rio.open(file) as src:
                arr = src.read(1)  # band 1
                # remove nodata
                arr = arr.astype(float)
                arr[arr <= -10] = np.nan

                Ras.plot_raster(arr,
                                cmap='terrain',
                                title=title,
                                shrink_legend=0.6,
                                outpath=filename,
                                # figsize=(12, 10),
                                dpi = 200)


    # vegatation with discrete palette using matplotlib
    filename = f'{static_outfolder}/vegetation.png'

    if not os.path.exists(filename):

        with rio.open(veg_file) as src:
            # arr = src.read(1)
            aoi_20137 = aoi.to_crs('EPSG:20137')
            arr, _ = riomask(src, aoi_20137.geometry, crop=True)

        values = [-100000,  0.1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 999]

        values_offset = [v + 0.5 for v in values]  # offset to center the values in the color bins
        color_dict = {
            "no data": "#ffffff",   # from negative and 0
            "1": "#b0b0b0",
            "2": "#8c8c8c",
            "3": "#686868",
            "4": "#323232",
            "5": "#ffe680",
            "6": "#e6c200",
            "7": "#998000",
            "8": "#4d3d00",
            "9": "#e23b3b",
            "10": "#ce09dc",
            "11": "#1aa31a",
            "12": "#004700",
            "13": "#002200",
            "14": "#ffa64d",
            "15": "#e17a0b",
            "16": "#106da6",
            "17": "#10f7ec",
            "-": "#ffffff"
            }

        Ras.plot_raster(arr,
                        array_classes = values_offset, array_colors = list(color_dict.values()), array_names = list(color_dict.keys()),
                        title='Vegetation',
                        shrink_legend=0.8,
                        labelsize = 6.5,
                        outpath = f'{static_outfolder}/vegetation.png',
                        # figsize=(12, 10),
                        dpi = 200)
        

    # return the list of output images
    plt.close('all')

    return ouput_folder, static_outfolder
                
    

#%%
