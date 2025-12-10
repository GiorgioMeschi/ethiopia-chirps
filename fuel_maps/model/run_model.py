

#%%
# import os
# os.chdir('/home/drought/workspaces/GM/sardegna2/fuel_maps/sardegna2-monthly-fuels')
# import sys
# sys.path.append('/home/drought/workspaces/GM/sardegna2/fuel_maps/sardegna2-monthly-fuels')


from annual_wildfire_susceptibility.susceptibility import Susceptibility
from settings import TILES_DIR, DATAPATH, VS

import os
import multiprocessing
import psutil
import time
import logging
from functools import wraps
import shutil
import pandas as pd

import pyproj
pyproj_path = pyproj.datadir.get_data_dir()
import os
os.environ["GTIFF_SRS_SOURCE"] = "EPSG"
os.environ["PROJ_DATA"] = pyproj_path


#%% inputs

CONFIG = {     
    "batches" : 1, 
    "nb_codes_list" :[11, 13, 15, 16, 17],
    "list_features_to_remove" : ["veg_0"], # lat lon removed after
    "convert_to_month" : 1, # we turn on here here the month setting 
    "aggr_seasonal": 0, # we turn off the seasonal analysis.
    "wildfire_years" : [2019, 2020, 2021, 2022, 2023, 2024], 
    "nordic_countries" : {}, # nothing to exclude
    "save_dataset" : 0, # no intermediate df to save
    "reduce_fire_points" : 25, #sampling of fires
    "gridsearch" : 0,
    "ntree" : 100,
    "max_depth" : 15,
    "drop_neg_and_na_annual": 0, # we dont process negative values, they are present in the spi
    "name_col_y_fires" : "date",
    "make_CV" : 0,
    "make_plots" : 0, 
    # settings for validation - skipped    
    "validation_ba_dict" :   {
                                "fires10" : "",
                                "fires90" : ""
                                    },
    "country_name" : "", 
    "pixel_size" : 100, 
    "user_email" : "",
    "email_pwd" : "" 
}  


# define if 'historical' of 'operational'
RUN = 'operational'

WORKING_DIR = f'{TILES_DIR}/susceptibility/{VS}'
MODEL_PATH = f'{DATAPATH}/model/{VS}/RF_bil_100t_15d_25samples.sav'
X_PATH = f"{DATAPATH}/model/{VS}/X_no_coords_clip.csv"

if not os.path.exists(X_PATH):
    x_path = f"{DATAPATH}/model/{VS}/X_merged_no_coords.csv"
    #open save 3 lines and save it as clip
    df = pd.read_csv(x_path, index_col=0)
    df = df.iloc[0:3,:]
    df.to_csv(X_PATH)


def memory_watch_psutil_v2(func, interval=1):
    import threading
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Get the process information for memory tracking
        process = psutil.Process()

        # Record memory usage before function call
        mem_before = process.memory_info().rss / (1024 * 1024)  # Convert to MB
        mem_peak = mem_before

        # Record the starting time
        start_time = time.time()

        # Function to monitor memory usage periodically
        def monitor_memory():
            nonlocal mem_peak
            while monitoring:
                mem_current = process.memory_info().rss / (1024 * 1024)  # Convert to MB
                mem_peak = max(mem_peak, mem_current)  # Update peak memory if current usage is higher
                time.sleep(interval)  # Wait for the next interval to check memory again

        # Start monitoring in a separate thread
        monitoring = True
        monitor_thread = threading.Thread(target=monitor_memory)
        monitor_thread.start()

        # Execute the main function
        try:
            result = func(*args, **kwargs)
        finally:
            # Stop memory monitoring after function execution
            monitoring = False
            monitor_thread.join()

        # Record memory usage after function call
        mem_after = process.memory_info().rss / (1024 * 1024)  # Convert to MB
        end_time = time.time()

        logging.info(f"Peak memory usage during '{func.__name__}': {mem_peak - mem_before:.2f} MB")
        logging.info(f"Memory usage change after '{func.__name__}': {mem_after - mem_before:.2f} MB")
        logging.info(f"Execution time for '{func.__name__}': {(end_time - start_time)/60:.2f} minutes")

        return result
    return wrapper



#%% run in parallel

@memory_watch_psutil_v2
def compute_month_susceptibility(tile, year, month):

    monthly_variable_names = [ 'spi_1m', 'spi_3m', 'spi_6m',
                                ]
    
    climate_foldername = 'climate_1m_shift' if RUN == 'historical' else 'climate' # climate_1m_shift to historical run, climate for operational run
    monthly_files = {f'{year}_{month}': {tiffile : f'{TILES_DIR}/{tile}/{climate_foldername}/{year}_{month}/{tiffile}_bilinear_epsg20137.tif'
                        for tiffile in monthly_variable_names}
                            }                         

    dem_path = f"{TILES_DIR}/{tile}/dem/dem_500m_20137.tif"
    veg_path = f"{TILES_DIR}/{tile}/veg/veg_500m_20137.tif"
    optional_input_dict = {'natural_reg': [f"{TILES_DIR}/{tile}/veg/nat_reg_500m_20137.tif", True]}

    working_directory = f'{DATAPATH}/ML/{tile}/susceptibility/{VS}/{year}_{month}'
    # output_like = f'{working_directory}/susceptibility/annual_maps/Annual_susc_{year}_{month}.tif'
    # if not os.path.exists(output_like):

    os.makedirs(working_directory, exist_ok=True)
    susceptibility = Susceptibility(dem_path, veg_path, # mandatory vars
                                    working_dir = working_directory,
                                    optional_input_dict = optional_input_dict, # optional layers
                                    config = CONFIG # configuration file
                                    ) 

    susceptibility.run_existed_model_annual(MODEL_PATH, 
                                            annual_features_paths = monthly_files,
                                            training_df_path = X_PATH,
                                            start_year = f'{year}_{month}')

    logging.info(f"Finished computing susceptibility for {tile} in {year}_{month}\n")
    time.sleep(1)
    



# adaptive multiprocessing
def monitor_memory():
    """Returns available memory percentage."""
    return psutil.virtual_memory().available / psutil.virtual_memory().total * 100


def dynamic_worker(task_queue, min_workers=4, max_workers=40, check_interval=5):
    """
    Dynamically adjusts how many new tasks are launched based on available memory.
    Every 'check_interval' seconds it checks memory and adjusts the allowed number of
    concurrent worker processes. Running processes are allowed to complete.
    """
    allowed_workers = 5  # starting allowed concurrent workers
    running_processes = []

    while not task_queue.empty() or running_processes:
        # Check memory and adjust allowed_workers
        available_mem = monitor_memory()
        print(f"Available memory: {available_mem:.2f}%")
        if available_mem < 15:
            allowed_workers = max(min_workers, allowed_workers - 4) #3
        elif available_mem > 30:
            allowed_workers = min(max_workers, allowed_workers + 2)
        print(f"Allowed workers: {allowed_workers}")

        # Remove any processes that have finished
        running_processes = [p for p in running_processes if p.is_alive()]

        # Launch new tasks if we haven't reached the current allowed limit
        while not task_queue.empty() and len(running_processes) < allowed_workers:
            year, month, tile = task_queue.get()
            p = multiprocessing.Process(target=compute_month_susceptibility, args=(tile, year, month))
            p.start()
            running_processes.append(p)

        # Wait for the check interval before re-assessing memory
        time.sleep(check_interval)

    # Wait for any remaining processes to finish
    for p in running_processes:
        p.join()


# main function 
def compute_susceptibility(years, months):

    if RUN == 'historical':
        # set logging
        log_filename = f'{DATAPATH}/susceptibility/{VS}/susc.log'
        os.makedirs(os.path.dirname(log_filename), exist_ok=True)
        logging.basicConfig(level=logging.INFO,
                            format = '[%(asctime)s] %(filename)s: {%(lineno)d} %(levelname)s - %(message)s',
                            datefmt ='%H:%M:%S',
                            filename = log_filename)

    # turn off all the worning of rasterio and gdal
    logging.getLogger('rasterio').setLevel(logging.ERROR)
    logging.getLogger('osgeo').setLevel(logging.ERROR)

    tiles = os.listdir(TILES_DIR)
    tiles = [tile for tile in tiles if os.path.isdir(os.path.join(TILES_DIR, tile))]
    # tiles = [tile for tile in tiles if tile in ['tile_3', 'tile_7']]

    task_queue = multiprocessing.Queue()
    for year in years:
        for month in months:
            for tile in tiles:
                task_queue.put((year, month, tile))

    dynamic_worker(task_queue, 
                   check_interval=6,
                   max_workers=60)


if RUN == 'historical':
    years = list(range(2019, 2025))
    months = list(range(1, 13))

    if __name__ == "__main__":
        compute_susceptibility(years, months)



#%%

