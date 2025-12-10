import os
import json
import numpy as np
from geospatial_tools import FF_tools as ff
from geospatial_tools import geotools as gt

from settings import DATAPATH, VS

fft = ff.FireTools()
Raster = gt.Raster()

#%%

folder_susc = f'{DATAPATH}/susceptibility/{VS}'
susc_names = [i for i in os.listdir(folder_susc) if i.endswith('.tif')]
threashold_file = f'{DATAPATH}/susceptibility/{VS}/thresholds/thresholds.json'
thresholds = json.load(open(threashold_file))
tr1, tr2 = thresholds['lv1'], thresholds['lv2']
veg_path = f'{DATAPATH}/raw/vegetation/global_lc_sadc_etiopia_500m.tif'
mapping_path = f'{DATAPATH}/raw/vegetation/veg_to_ft.json' # already the input is with aggregation
out_folder = f'{DATAPATH}/fuel_maps/{VS}'
os.makedirs(out_folder, exist_ok=True)
susc_class_oufolder = f'{DATAPATH}/susceptibility/{VS}/susc_classified'
ft_outfolder = f'{DATAPATH}/fuel_type_4cl/{VS}'
os.makedirs(susc_class_oufolder, exist_ok=True)
os.makedirs(ft_outfolder, exist_ok=True)

# get hazards
def hazard(susc_filename):
    
    susc_file = f"{folder_susc}/{susc_filename}"
    hazard_filename = susc_filename.replace('susc', 'fuel')

    inputs = dict(
        susc_path = susc_file,
        thresholds= [tr1, tr2],
        veg_path = veg_path,
        mapping_path = mapping_path,
        out_hazard_file = f"{out_folder}/{hazard_filename}"
        )

    _, susc_class, ft_arr = fft.hazard_12cl_assesment(**inputs)
    # save
    Raster.save_raster_as(susc_class, 
                          f'{susc_class_oufolder}/{susc_filename}',
                          susc_file, dtype = np.int8(), nodata =0)
    
    Raster.save_raster_as(susc_class, 
                          f'{susc_class_oufolder}/{susc_filename}',
                          susc_file, dtype = np.int8(), nodata =0)
    
    ft_filename = 'ft.tif'
    if not os.path.exists(f'{ft_outfolder}/{ft_filename}'):
        Raster.save_raster_as(ft_arr,
                                f'{ft_outfolder}/{ft_filename}',
                                susc_file, dtype = np.int8(), nodata =0)

import multiprocessing as mp
with mp.Pool(processes=15) as pool:
    pool.map(hazard, susc_names)

