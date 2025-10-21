
import os
from settings import DATAPATH
os.chdir(DATAPATH)

folders_lv1 = ['ML', 'raw', 'model', 'fuel_maps', 'aoi', 'risico', 'drought', 'susceptibility']
for folder in folders_lv1:
    os.makedirs(folder, exist_ok=True)

folders_lv2_raw = ['burned_area', 'dem', 'vegetation']
for folder in folders_lv2_raw:
    os.makedirs(os.path.join('raw', folder), exist_ok=True)




#%%

    


    