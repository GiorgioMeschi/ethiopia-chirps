
#%%
'''
implement logic of fuel map creation if new spi/spei are available
select the tile covering italy and clip + reproject over tiles
generate susceptibility per tile using the library
merge the suscpetibilities 
generate the fuel map 
generate 1 time only aspect and slope for risico txt
add to risico txt the fuel type 
'''

#%%

import os
import sys
import multiprocessing as mp
import geopandas as gpd
from datetime import datetime as dt
from datetime import timedelta
import logging
import pyproj

try: 
    from osgeo import gdal
except Exception as e:
    logging.info(e)
    logging.info('trying importing gdal direclty')
    import gdal

# chdir to filename repo directory to fix all the imports
f =  os.path.dirname(
        os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)
                            )))
                            
sys.path.append(f)
os.chdir(f)
print(f)

from settings import HOME, DATAPATH, TILES_DIR, SPI_DATA, VS
from fuel_maps.model.run_model import compute_susceptibility
from fuel_maps.risico_operational.pipeline_functions import ( download_spi,
                                                    get_spi6_rawfile, get_spi1_rawfile, get_spi3_rawfile,
                                                    find_latest,
                                                    clip_to_tiles, merge_susc_tiles, categorize_susc,
                                                    smooth_susc,
                                                    generate_fuel_map,
                                                    write_risico_files, reproject_raster_as, remove_borders)

from fuel_maps.risico_operational.plot import plot_maps

pyproj_path = pyproj.datadir.get_data_dir()
os.environ["GTIFF_SRS_SOURCE"] = "EPSG"
os.environ["PROJ_DATA"] = pyproj_path


#%%

AGGREGATIONS = [1, 3, 6] # month of aggregation for 1 index 
AOI_PATH = f'{DATAPATH}/aoi'
MERGED_SUSC_DIR = f'{DATAPATH}/susceptibility/{VS}' # path to save the merged susceptibility maps
# SUSC_THRESHOLD_DIR = f'{MERGED_SUSC_DIR}/thresholds' # path to the thresholds
TOPOGRAPHIC_DATA = f'{DATAPATH}/raw/dem' # path to the topographic data
OUTPUT_DIR = f'{DATAPATH}/risico/{VS}' # path to save the output files

# if true go and change manually the current date of your choice and it will produce fuel map and risico points for that month
# NOTE: if you are in a month m and there a re already the drought data for the end of the previous month (M-1) then select 60 days back to get the previus month maps (this will use data of M-2 to get M-1)
HISTORICAL_RUN = False 


def pipeline(date):

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    year = date.year
    month = date.month
    logging.info(f'Running for date: {date}')
    print(os.getcwd()) 

    # dowload spi from s3
    if not HISTORICAL_RUN:
        sh_file = './fuel_maps/risico_operational/download_spi.sh'
        download_spi(sh_file)
    else:
        logging.warning('Skipping download spi for historical run - assume you already have data downloaded')

    try:
        spi1_rawpath, found_date = find_latest(get_spi1_rawfile, date)
        spi1_actualmonth = found_date.strftime('%m')
        spi1_actualyear = found_date.strftime('%Y')
    except ValueError:
        raise Exception("Could not find data for spi1 in the latest 90 days")
    
    try:
        spi3_rawpath, found_date = find_latest(get_spi3_rawfile, date)
        spi3_actualmonth = found_date.strftime('%m')
        spi3_actualyear = found_date.strftime('%Y')
    except ValueError:        
        raise Exception("Could not find data for spi3 in the latest 90 days")
    
    try:
        spi6_rawpath, found_date = find_latest(get_spi6_rawfile, date)
        spi6_actualmonth = found_date.strftime('%m')
        spi6_actualyear = found_date.strftime('%Y')
    except ValueError:        
        raise Exception("Could not find data for spi6 in the latest 90 days")


    logging.info(f'''
    found 
        SPI1: {spi1_rawpath}
        SPI3: {spi3_rawpath}
        SPI6: {spi6_rawpath}
    ''')

    # if fuel map not already computed with found indeces do it
    out_monthly_fuel_folder = f'{OUTPUT_DIR}/monthly_fuel_maps'
    os.makedirs(out_monthly_fuel_folder, exist_ok=True)
    fuel_filename = (
        f'fuel12cl_{year}_{month}_'
        f'spi1-{spi1_actualmonth}_'
        f'spi3-{spi3_actualmonth}_'
        f'spi6-{spi6_actualmonth}.tif' 
         )
    
    fuel12cl_path = f'{out_monthly_fuel_folder}/{fuel_filename}'

    # write a txt with the fuel name
    fuel12cl_txt = f'{OUTPUT_DIR}/metadata.txt'
    if os.path.exists(fuel12cl_txt):
        os.remove(fuel12cl_txt)
    with open(fuel12cl_txt, 'w') as f:
        f.write(f'{fuel_filename}\n')
    
    # init run state file (false)
    new_run_txt = f'{OUTPUT_DIR}/run.txt'
    with open(new_run_txt, 'w') as f:
        f.write('False')
    
    # generate susc, fuel and risico points if fuel not already present 
    if not os.path.isfile(fuel12cl_path):
        
        # update run state 
        new_run_txt = f'{OUTPUT_DIR}/run.txt'
        with open(new_run_txt, 'w') as f:
            f.write('True')
  
        tiles = os.listdir(TILES_DIR)
        tile_df = gpd.read_file(f'{AOI_PATH}/grid_clean.geojsonl.json', driver='GeoJSONSeq')
        tile_df_wgs = tile_df.to_crs('EPSG:4326') #proj of the input SPI

        # get the current months for spi and spei data on different aggregations
        logging.info(f'preparing droung data per tile')
        valid_months = [spi1_actualmonth, spi3_actualmonth, spi6_actualmonth]
        valid_years = [spi1_actualyear, spi3_actualyear, spi6_actualyear]
        pairs = [(_aggr, _year, _month) for _aggr, _year, _month in zip(AGGREGATIONS, valid_years, valid_months)]
        for _aggr, _year, _month in pairs:
            with mp.Pool(30) as p:
                p.starmap(clip_to_tiles, [(_aggr, _year, _month, tile, tile_df_wgs, year, month)
                                                                                for tile in tiles
                                                                                ])

        # get susceptibility map - includes already dynamic multiprocessing in the func
        logging.info(f'\nstart computiong susceptibility per tile\n')
        compute_susceptibility(years = [year], months = [month])
            
        # remove pixel border that was previouly buffered to avoid no issues at edges due to reprojections
        remove_borders(tiles, year, month) 

        # Merge susceptibility maps
        logging.info(f'\nget susceptibility\n')
        # merged_dir = os.path.join(MERGED_SUSC_DIR, str(cl))
        merged_susc_file = merge_susc_tiles(tiles, year, month, MERGED_SUSC_DIR)
        treshold_file = os.path.join(MERGED_SUSC_DIR, 'thresholds', 'thresholds.json')
        susc_class_oufolder = f'{DATAPATH}/susceptibility/{VS}/susc_classified'
        categorize_susc(merged_susc_file, treshold_file, susc_class_oufolder)
        
        # smooth ssuc classes!
        smoothed_susc_merged_classified = smooth_susc(susc_class_oufolder, year, month)

        # reproj as dem mantaining the same name
        dem_path = f'{TOPOGRAPHIC_DATA}/dem_500m_20137.tif'
        merged_susc_file_notfixed = smoothed_susc_merged_classified.replace('.tif', '_notfixed.tif')
        os.rename(smoothed_susc_merged_classified, merged_susc_file_notfixed)
        
        reproject_raster_as(merged_susc_file_notfixed, smoothed_susc_merged_classified, dem_path,
                            input_crs='EPSG:20137', working_crs='EPSG:20137')
        os.remove(merged_susc_file_notfixed)

        # get final fuel map
        logging.info(f'\nget fuel map\n')
        ft_path = f'{DATAPATH}/fuel_type_4cl/{VS}/ft.tif'
        generate_fuel_map(smoothed_susc_merged_classified, ft_path, fuel12cl_path)


        #input/output for risico.txt
        dem_wgs_path = f'{TOPOGRAPHIC_DATA}/dem_500m_wgs84.tif'
        slope_wgs_path = f'{TOPOGRAPHIC_DATA}/slope_500m_wgs84.tif'
        aspect_wgs_path = f'{TOPOGRAPHIC_DATA}/aspect_500m_wgs84.tif'
        force_grid_file = f'{OUTPUT_DIR}/input_grid_risico.txt'

        if not os.path.exists(force_grid_file):
            force_grid_file = None  # let the function decide the grid points
            logging.info(f'RISICO POINTS NOT FORCED TO ANY EXTERNAL GRID')

        # reproject fuel map to wgs84
        fuel12_wgs_path = f'{OUTPUT_DIR}/fuel12cl_wgs84.tif'
        if os.path.exists(fuel12_wgs_path):
            os.remove(fuel12_wgs_path)
        reproject_raster_as(fuel12cl_path, fuel12_wgs_path, dem_wgs_path, 
                            input_crs='EPSG:20137', working_crs='EPSG:4326')
        logging.info(f'Fuel12cl reprojected to {fuel12_wgs_path}')
        # copy to fuel not wgs folder
        fuel12cl_path_wgs = fuel12cl_path.replace('.tif', '_wgs84.tif')
        os.system(f'cp {fuel12_wgs_path} {fuel12cl_path_wgs}')


        # create a txt file in which each row has x and y coordinates and the value of the hazard
        risico_outfile = f'{OUTPUT_DIR}/risico.txt'
        logging.info(f'Write risico file to {risico_outfile}')
        if os.path.exists(risico_outfile):
            os.remove(risico_outfile)

        write_risico_files(fuel12_wgs_path, slope_wgs_path, aspect_wgs_path, risico_outfile, force_grid_file)
        logging.info(f'{risico_outfile} created!!!')    

    
        if HISTORICAL_RUN:
            # rename susc with plus 1 month
            logging.info('Renaming the smoothed susc file with +1 month for historical runs')
            logging.info(f'from {smoothed_susc_merged_classified}')
            new_month = int(month) + 1
            newname = smoothed_susc_merged_classified.replace(f'_{year}_{month}_smoothed.tif', f'_{year}_{new_month}_smoothed.tif')
            os.rename(smoothed_susc_merged_classified, newname)
            logging.info(f'to {newname}')

        # generate png and move to viewer
        dyn_output_folder, static_output_folder = plot_maps(year, month, OUTPUT_DIR, HISTORICAL_RUN)
        name = 'ethiopia-medwesa'
        destination_folder = os.path.join( os.path.dirname(HOME), 'data_for_viewer')
        destination_subfolder = os.path.join(destination_folder, "data", name) 
        os.makedirs(destination_subfolder, exist_ok=True)
        os.system(f"cp -r {dyn_output_folder} {destination_subfolder}")
        os.system(f"cp -r {static_output_folder} {destination_subfolder}")

       

if __name__ == '__main__':

    # get the current date
    days = [0]  # days to go back for historical runs (start with the most recent in order to not overwrite the old susceptibilities)
    output_dir_backup = OUTPUT_DIR

    for prev_day in days:
        date = dt.now() - timedelta(days=prev_day)  
        
        if HISTORICAL_RUN:
            date_str = date.strftime('%Y%m%d')
            # if historical run, use the first day of the month
            OUTPUT_DIR = f'{output_dir_backup}/RUN_HIST_{date_str}'

        log_filename = f'{OUTPUT_DIR}/logs/logging.log'
        os.makedirs(os.path.dirname(log_filename), exist_ok=True)
        logging.basicConfig(level=logging.INFO,
                            format = '[%(asctime)s] %(filename)s: {%(lineno)d} %(levelname)s - %(message)s',
                            datefmt ='%H:%M:%S',
                            filename = log_filename,
                            filemode='w')
        logging.info(f"datalog: {date.strftime('%Y-%m-%d')} \n")
        
        pipeline(date)

# # read risico file lines
# with open(f'{OUTPUT_DIR}/risico.txt', 'r') as f:
#     lines = f.readlines()
#     for line in lines[200:220]:  # print first 10 lines
#         print(line.strip())



# ras.save_raster_as(rio.open(dem_wgs_path).read(1), dem_wgs_path.replace('.tif', '_fixed.tif'), dem_wgs_path, dtype = 'float32')


