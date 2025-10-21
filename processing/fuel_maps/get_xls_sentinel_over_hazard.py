
'''
generate an excel file with the month over a row and the fuel classes over the columns of the number of pixels in the burned areas
later, in the same graph produced with streamlit i want the representation of:
1) num of pixels converted in area (ha) inside the burned area polygons
2) the percentage wrt the total
3) the percentage of burned fuel class wrt the total extent of the fuel class
'''

#%% 

import pandas as pd 
import geopandas as gpd
import rasterio as rio
from rasterio.mask import mask as riomask
import numpy as np


from home import DATAPATH, VS
import os

#%% do for single model run

fires_files = {'Luglio': f'{DATAPATH}/raw/burned_area/sentinel/2025/Luglio/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1753956548442_1753956548442_0d236bb2-6ca9-42e7-a4e3-7e9465cbe8bc.shp',
               'Agosto': f'{DATAPATH}/raw/burned_area/sentinel/2025/Agosto/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1756684500000_1756684500000_8d55d421-cff9-4d87-ae79-f7e849d82ce3.shp',
               'Settembre': f'{DATAPATH}/raw/burned_area/sentinel/2025/Settembre/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1759276500000_1759276500000_8a556a79-b34a-486c-965b-a6553160636f.shp',}
fuel_map_files = {'Luglio': f'{DATAPATH}/risico/monthly_fuel_maps/fuel12cl_2025_7_spi1-06_spi3-06_spi6-06_spei1-06_spei3-06_spei6-06.tif',
                  'Agosto': f'{DATAPATH}/risico/monthly_fuel_maps/fuel12cl_2025_8_spi1-07_spi3-07_spi6-07_spei1-07_spei3-07_spei6-07.tif',
                  'Settembre': f'{DATAPATH}/risico/RUN_HIST_20250806/monthly_fuel_maps/fuel12cl_2025_8_spi1-08_spi3-08_spi6-08_spei1-08_spei3-08_spei6-08.tif'
}

data = pd.DataFrame()

for month, fire_file in fires_files.items():
    fuel_map_file = fuel_map_files[month]
    print(f'processing {month} - {fire_file} - {fuel_map_file}')
    with rio.open(fuel_map_file) as src:
        shapes = gpd.read_file(fire_file)
        shapes = shapes.to_crs('EPSG:32632')
        out_image, out_transform = riomask(src, shapes.geometry)
        out_image = out_image[0]  # assuming single band
        unique, counts = np.unique(out_image[out_image != src.nodata], return_counts=True)
        # add 0 counts for missing classes 8from 1 to 12
        for cls in range(1, 13):
            if cls not in unique:
                unique = np.append(unique, cls)
                counts = np.append(counts, 0)
        # sort by month and class
        sorted_indices = np.argsort(unique)
        unique = unique[sorted_indices]
        counts = counts[sorted_indices]
        month_data = pd.DataFrame({'Fuel_Class': unique, 'Pixel_Count': counts})

        # eval percentage column
        month_data['Area_ha'] = month_data['Pixel_Count'] * (100 * 100) / 10000  # 20m pixel to ha
        month_data['Percentage_of_Burned_Area'] = (month_data['Pixel_Count'] / month_data['Pixel_Count'].sum()) * 100
        # eval percentage of burned fuel class wrt the total extent of the fuel class
        with rio.open(fuel_map_file) as src_full:
            full_image = src_full.read(1)
            full_unique, full_counts = np.unique(full_image[full_image != src_full.nodata], return_counts=True)
            full_dict = dict(zip(full_unique, full_counts))
            month_data['Total_Fuel_Class_Pixels'] = month_data['Fuel_Class'].map(full_dict)
            month_data['Percentage_of_Fuel_Class_Burned'] = (month_data['Pixel_Count'] / month_data['Total_Fuel_Class_Pixels']) * 100

        month_data['Month'] = month


        data = pd.concat([data, month_data], ignore_index=True)

# save data
output = f'{DATAPATH}/fuel_maps/statistics/sentinel_ba_over_fuel_classes.csv'
os.makedirs(os.path.dirname(output), exist_ok=True)
data.to_csv(output, index=False)

# copy to 
copied_folder = '/home/fremen/workspaces/GM/projects/data_for_viewer/data/sardegna-medstar/statistics'
os.makedirs(copied_folder, exist_ok=True)
data.to_csv(f'{copied_folder}/sentinel_ba_over_fuel_classes.csv', index = False)



#%% 4-models run


fires_files = {'Luglio': f'{DATAPATH}/raw/burned_area/sentinel/2025/Luglio/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1753956548442_1753956548442_0d236bb2-6ca9-42e7-a4e3-7e9465cbe8bc.shp',
               'Agosto': f'{DATAPATH}/raw/burned_area/sentinel/2025/Agosto/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1756684500000_1756684500000_8d55d421-cff9-4d87-ae79-f7e849d82ce3.shp',
               'Settembre': f'{DATAPATH}/raw/burned_area/sentinel/2025/Settembre/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1759276500000_1759276500000_8a556a79-b34a-486c-965b-a6553160636f.shp',}
fuel_map_files = {'Luglio': f'{DATAPATH}/risico/{VS}/RUN_HIST_20250810/RUN_HIST_20250711/RUN_HIST_20250611/monthly_fuel_maps/fuel12cl_2025_6_spi1-06_spi3-06_spi6-06_spei1-06_spei3-06_spei6-06.tif',
                  'Agosto': f'{DATAPATH}/risico/{VS}/RUN_HIST_20250810/RUN_HIST_20250711/monthly_fuel_maps/fuel12cl_2025_7_spi1-07_spi3-07_spi6-07_spei1-07_spei3-07_spei6-07.tif',
                  'Settembre': f'{DATAPATH}/risico/{VS}/RUN_HIST_20250810/monthly_fuel_maps/fuel12cl_2025_8_spi1-08_spi3-08_spi6-08_spei1-08_spei3-08_spei6-08.tif',
}

data = pd.DataFrame()

for month, fire_file in fires_files.items():
    fuel_map_file = fuel_map_files[month]
    print(f'processing {month} - {fire_file} - {fuel_map_file}')
    with rio.open(fuel_map_file) as src:
        shapes = gpd.read_file(fire_file)
        shapes = shapes.to_crs('EPSG:32632')
        out_image, out_transform = riomask(src, shapes.geometry)
        out_image = out_image[0]  # assuming single band
        unique, counts = np.unique(out_image[out_image != src.nodata], return_counts=True)
        # add 0 counts for missing classes 8from 1 to 12
        for cls in range(1, 13):
            if cls not in unique:
                unique = np.append(unique, cls)
                counts = np.append(counts, 0)
        # sort by month and class
        sorted_indices = np.argsort(unique)
        unique = unique[sorted_indices]
        counts = counts[sorted_indices]
        month_data = pd.DataFrame({'Fuel_Class': unique, 'Pixel_Count': counts})

        # eval percentage column
        month_data['Area_ha'] = month_data['Pixel_Count'] * (100 * 100) / 10000  # 20m pixel to ha
        month_data['Percentage_of_Burned_Area'] = (month_data['Pixel_Count'] / month_data['Pixel_Count'].sum()) * 100
        # eval percentage of burned fuel class wrt the total extent of the fuel class
        with rio.open(fuel_map_file) as src_full:
            full_image = src_full.read(1)
            full_unique, full_counts = np.unique(full_image[full_image != src_full.nodata], return_counts=True)
            full_dict = dict(zip(full_unique, full_counts))
            month_data['Total_Fuel_Class_Pixels'] = month_data['Fuel_Class'].map(full_dict)
            month_data['Percentage_of_Fuel_Class_Burned'] = (month_data['Pixel_Count'] / month_data['Total_Fuel_Class_Pixels']) * 100

        month_data['Month'] = month


        data = pd.concat([data, month_data], ignore_index=True)

# save data
output = f'{DATAPATH}/fuel_maps/statistics/{VS}/sentinel_ba_over_fuel_classes.csv'
os.makedirs(os.path.dirname(output), exist_ok=True)
data.to_csv(output, index=False)

# copy to 
copied_folder = '/home/fremen/workspaces/GM/projects/data_for_viewer/data/sardegna-medstar/4models/statistics'
os.makedirs(copied_folder, exist_ok=True)
data.to_csv(f'{copied_folder}/sentinel_ba_over_fuel_classes.csv', index = False)

#%%


