
#%%
import rasterio as rio
import numpy as np
import pandas as pd
from home import DATAPATH, TILES_DIR
import os
import geopandas as gpd
from rasterio.mask import mask as riomask
import matplotlib.pyplot as plt

VS = 'v1'

#%% % of H fuel classes in Sardegna for 3 months

# Define file paths
fuel_files = {
    'July 2025': f'{DATAPATH}/risico/RUN_HIST_20250703/monthly_fuel_maps/fuel12cl_2025_7_spi1-06_spi3-06_spi6-06_spei1-06_spei3-06_spei6-06.tif',
    'July 2024': f'{DATAPATH}/fuel_maps/{VS}/fuel_2024_7.tif',
    'July 2021': f'{DATAPATH}/fuel_maps/{VS}/fuel_2021_7.tif',
}

def get_fuel_class_distribution(fuel_file, classes=range(1, 13)):
    with rio.open(fuel_file) as src:
        arr = src.read(1)
        arr = arr[arr != 0]  # mask nodata
        total = arr.size
        percentages = {}
        for i in classes:
            sum_px = np.where(arr == i, 1, 0).sum() 
            percentages[f'class {i} (%)'] = sum_px / total * 100
    return percentages

# Collect stats
df_dict = {}
for name, path in fuel_files.items():
    df_dict[name] = get_fuel_class_distribution(path)

# Create and format DataFrame
df = pd.DataFrame(df_dict).T
df = df.round(2)

folder = f'{DATAPATH}/fuel_maps/{VS}/regional_stats/july'
os.makedirs(folder, exist_ok=True)
output_file = f'{folder}/fuel_class_distribution_july_sardegna.csv'
df.to_csv(output_file)


#%% Table with statistics of extent and burned area per class


fires_file = f'{DATAPATH}/raw/burned_area/incendi_dpc_2007_2023_sardegna_32632.shp'
fires = gpd.read_file(fires_file)
fires['date_iso'] = pd.to_datetime(fires['date_iso'])

years = list(range(2011, 2025))
months = list(range(1, 13))
classes = list(range(1, 13))  # Assuming classes are from 1 to 12
pixel_to_ha_factor = 1 # 100m pixel

df_area_perc = {}
df_area_burned = {}
for year in years:
    for month in months:
        print(f' {year}, {month}')
        fuel_file = f'{DATAPATH}/fuel_maps/{VS}/fuel_{year}_{month}.tif'
        if not os.path.exists(fuel_file):
            continue
        
        with rio.open(fuel_file) as fuel:
            arr = fuel.read(1)
            arr = arr[arr != 0]  # mask nodata
            
            total_area = arr.size
            percentages = {}
            for i in classes:
                sum_px = np.where(arr == i, 1, 0).sum() 
                percentages[f'class {i} (%)'] = sum_px / total_area * 100

            burned_perc = {}
            for i in classes:
                month_fires = fires[(fires['date_iso'].dt.year == year) & (fires['date_iso'].dt.month == month)]
                if month_fires.empty:
                    burned_area = 0
                else:
                    clip, _ = riomask(fuel, month_fires.geometry, crop=False)
                    burned_area = clip[clip == i].size * pixel_to_ha_factor
                
                burned_perc[f'class {i} (ha)'] = burned_area
        
        df_area_perc[f'{year}-{month:02d}'] = percentages
        df_area_burned[f'{year}-{month:02d}'] = burned_perc
            

df_area_perc_pd = pd.DataFrame(df_area_perc).T
df_area_perc_pd = df_area_perc_pd.round(2)
df_area_burned_pd = pd.DataFrame(df_area_burned).T
df_area_burned_pd = df_area_burned_pd.round(2)

# save
folder = f'{DATAPATH}/fuel_maps/{VS}/regional_stats'
os.makedirs(folder, exist_ok=True)
df_area_perc_pd.to_csv(f'{folder}/fuel_class_distribution_sardegna.csv')
df_area_burned_pd.to_csv(f'{folder}/fuel_class_burned_sardegna.csv')

#%% focus on shrubs, plot class 7 8 9 

# plot the area each month and the burned ha on the second axis

def plot_fuel_classes(df_perc, df_burned, classes, all_classes, color):
    fig, ax1 = plt.subplots(figsize=(25, 6), dpi = 300)

    # Plot percentage of each class
    for cls in classes:
        ax1.plot(df_perc.index, df_perc[f'class {cls} (%)'], label=f'Class {cls} (%)', marker='o',
                 color = color)
    
    # ax1.set_xlabel('Year-Month')
    ax1.set_ylabel('Percentage (%)')
    ax1.set_title('Fuel Class Distribution and Burned Area')
    ax1.legend(loc='upper left')
    # ax1.grid()

    # Create a second y-axis for burned area
    ax2 = ax1.twinx()
    for cls in classes:
        ax2.plot(df_burned.index, df_burned[f'class {cls} (ha)'], label=f'Class {cls} Burned (ha)', linestyle='--',
                 color = color)

    # eval the percentage of burned area wrt classes and plot as text
    tot = df_burned[[f'class {cls} (ha)' for cls in all_classes]].sum(axis=1)
    for cls in classes:
        burned_perc = (df_burned[f'class {cls} (ha)'] / tot * 100).round(2)
        for i, val in enumerate(burned_perc):
            if np.isnan(val):
                val = '-'
            else:
                ax2.text(i, df_burned[f'class {cls} (ha)'][i] + 10, f'{val:.0f}%', ha='center', fontsize=4)
            

    ax2.set_ylabel('Burned Area (ha)')
    ax2.legend(loc='upper right')

    ax1.tick_params(axis='x', rotation=90)
    ax1.set_xlim(df_perc.index[0], df_perc.index[-1])
    ax1.set_ylim(0,)

    plt.tight_layout()
    plt.show()
    
    return fig
# drop lines staarting with 2024

df_area_perc_pd = df_area_perc_pd[~df_area_perc_pd.index.str.startswith('2024')]
df_area_burned_pd = df_area_burned_pd[~df_area_burned_pd.index.str.startswith('2024')]

# light violet
color1 = "#A956BF"
color2 = "#671E7C"
color3 = "#3A0946"
fig1 = plot_fuel_classes(df_area_perc_pd, df_area_burned_pd, classes=[7], all_classes = [7,8,9], color = color1)
fig2 = plot_fuel_classes(df_area_perc_pd, df_area_burned_pd, classes=[8], all_classes = [7,8,9], color = color2)
fig3 = plot_fuel_classes(df_area_perc_pd, df_area_burned_pd, classes=[9], all_classes = [7,8,9], color = color3)        

# save
fig1.savefig(f'{folder}/fuel_class_7_sardegna.png', dpi=300, bbox_inches='tight')
fig2.savefig(f'{folder}/fuel_class_8_sardegna.png', dpi=300, bbox_inches='tight')
fig3.savefig(f'{folder}/fuel_class_9_sardegna.png', dpi=300, bbox_inches='tight')


#%% merge 3 img

import os
from geospatial_tools import geotools as gt

# images
Img = gt.Imtools()


files = [f'{folder}/fuel_class_7_sardegna.png', 
         f'{folder}/fuel_class_8_sardegna.png', 
         f'{folder}/fuel_class_9_sardegna.png']  
fig = Img.merge_images(files, ncol=1, nrow=3)
# save image (Image object)
fig.save(f"{folder}/fuel_class_7_8_9_sardegna.png")


#%% what is the difference of veg 7 and 9? monthly lets see is spi and psei and elevation changes


years = list(range(2011, 2025))
months = list(range(1, 13))
dem_path  = f'{DATAPATH}/raw/dem/dem_ispra_100m_32632_v2.tif'

dem_avg = {}
for year in years:
    for month in months:
        print(f' {year}, {month}')
        fuel_file = f'{DATAPATH}/fuel_maps/{VS}/fuel_{year}_{month}.tif'
        
        with rio.open(fuel_file) as fuel, rio.open(dem_path) as dem:
            fuel_arr = fuel.read(1)
            dem_arr = dem.read(1)
            # take values of dem in calss 7 and 9
            dem_class_7 = np.where(fuel_arr == 7, dem_arr, np.nan)
            dem_class_9 = np.where(fuel_arr == 9, dem_arr, np.nan)
            # mean
            dem_avg_7 = np.nanmean(dem_class_7)
            dem_avg_9 = np.nanmean(dem_class_9)
            dem_avg[f'{year}-{month:02d}'] = {'class 7': dem_avg_7, 'class 9': dem_avg_9}
            

dem_avg_df = pd.DataFrame(dem_avg).T
dem_avg_df = dem_avg_df.round(1)

# plot
fig, ax = plt.subplots(figsize=(25, 6), dpi=300)
ax.plot(dem_avg_df.index, dem_avg_df['class 7'], label='Class 7', marker='o', color='blue')
ax.plot(dem_avg_df.index, dem_avg_df['class 9'], label='Class 9', marker='o', color='red')
ax.set_xlabel('Year-Month')
ax.set_ylabel('Elevation (m)')
ax.set_title('Average Elevation of Fuel Classes 7 and 9')
ax.legend(loc='upper left')
ax.tick_params(axis='x', rotation=90)
ax.set_xlim(dem_avg_df.index[0], dem_avg_df.index[-1])
plt.tight_layout()


#%% letes look now the veg class in fuel 7 and 9 


years = list(range(2011, 2025))
months = list(range(1, 13))
pixel_to_ha_factor = 1 # 100m pixel


veg_path  = f'{DATAPATH}/raw/vegetation/vegetation_ml_32632_asfuel.tif'

veg_class_dict_7 = {}
veg_class_dict_9 = {}
for year in years:
    for month in months:
        print(f' {year}, {month}')
        fuel_file = f'{DATAPATH}/fuel_maps/{VS}/fuel_{year}_{month}.tif'
        
        with rio.open(fuel_file) as fuel, rio.open(veg_path) as veg:
            fuel_arr = fuel.read(1)
            veg_arr = veg.read(1)
            # take values of dem in calss 7 and 9
            veg_class_7 = np.where(fuel_arr == 7, veg_arr, np.nan)
            veg_class_9 = np.where(fuel_arr == 9, veg_arr, np.nan)
            # eval the area of the classes
            area_cls = {}
            for cl in np.unique(veg_class_7):
                sum_cl = np.where(veg_class_7 == cl, 1, 0).sum() * pixel_to_ha_factor # 100m pixel
                if sum_cl > 0:
                    area_cls[f'class {cl} (ha)'] = sum_cl
            veg_class_dict_7[f'{year}-{month:02d}'] = area_cls 

            area_cls = {}
            for cl in np.unique(veg_class_9):
                sum_cl = np.where(veg_class_9 == cl, 1, 0).sum() * pixel_to_ha_factor
                if sum_cl > 0:
                    area_cls[f'class {cl} (ha)'] = sum_cl
            veg_class_dict_9[f'{year}-{month:02d}'] = area_cls




# convert to df 
veg_class_df_7 = pd.DataFrame(veg_class_dict_7).T
veg_class_df_7 = veg_class_df_7.round(0)
veg_class_df_9 = pd.DataFrame(veg_class_dict_9).T
veg_class_df_9 = veg_class_df_9.round(0)


# plot several bar depending on the veg class for each month


veg_class_df_7['Month'] = veg_class_df_7.index
veg_class_df_9['Month'] = veg_class_df_9.index

veg_class_df_7['Fuel Class'] = '7'
veg_class_df_9['Fuel Class'] = '9'

# Melt the dataframes
melted7 = veg_class_df_7.melt(id_vars=['Month', 'Fuel Class'], var_name='Vegetation Class', value_name='Area (ha)')
melted9 = veg_class_df_9.melt(id_vars=['Month', 'Fuel Class'], var_name='Vegetation Class', value_name='Area (ha)')
melted = pd.concat([melted7, melted9], ignore_index=True)

# Convert date format
melted['MonthStr'] = pd.to_datetime(melted['Month'], format='%Y-%m').dt.strftime('%Y-%m')

# Plot
plt.figure(figsize=(30, 8), dpi=300)
veg_classes = sorted(melted['Vegetation Class'].dropna().unique())
fuel_classes = ['7', '9']
x_labels = sorted(melted['MonthStr'].unique())
x = np.arange(len(x_labels))

bar_width = 0.35 / len(veg_classes)

for i, veg in enumerate(veg_classes):
    for j, fuel in enumerate(fuel_classes):
        subset = melted[(melted['Vegetation Class'] == veg) & (melted['Fuel Class'] == fuel)]
        heights = [subset[subset['MonthStr'] == month]['Area (ha)'].sum() for month in x_labels]
        offset = (i * len(fuel_classes) + j) * bar_width - (len(veg_classes) * len(fuel_classes) * bar_width) / 2
        plt.bar(x + offset, heights, width=bar_width, label=f'{veg} - Fuel {fuel}')

plt.xticks(ticks=x, labels=x_labels, rotation=90)
plt.xlabel("Month")
plt.ylabel("Area (ha)")
plt.title("Vegetation Classes in Fuel Class 7 and 9 by Month")
plt.legend(bbox_to_anchor=(1.01, 1), loc='upper left')
plt.tight_layout()

#%% i merge spi and spei and look as the dem the trend in fuel 7 and 9

from geospatial_tools import geotools as gt
Raster = gt.Raster()

import pyproj
pyproj_path = pyproj.datadir.get_data_dir()
import os
os.environ["GTIFF_SRS_SOURCE"] = "EPSG"
os.environ["PROJ_DATA"] = pyproj_path

years = list(range(2011, 2024))
months = list(range(1, 13))

tiles = os.listdir(TILES_DIR)
spi_d = {}
spei_d = {}
for year in years:
    for month in months:
        print(f' {year}, {month}')

        paths_to_merge_spi  = [f'{TILES_DIR}/{tile}/climate_1m_shift/{year}_{month}/SPI_6m_bilinear_epsg32632.tif' 
                               for tile in tiles]
        
        paths_to_merge_spei = [f'{TILES_DIR}/{tile}/climate_1m_shift/{year}_{month}/SPEI_6m_bilinear_epsg32632.tif'
                               for tile in tiles]
        
        out = f'{DATAPATH}/drought/spi/SPI1'
        os.makedirs(out, exist_ok=True)
        filename_spi = f'{out}/SPI_6m_bilinear_epsg32632_{year}_{month}.tif'

        if not os.path.exists(filename_spi):
            Raster.merge_rasters(filename_spi, np.nan, 'first', *paths_to_merge_spi)
        
        out = f'{DATAPATH}/drought/spi/SPEI1'
        os.makedirs(out, exist_ok=True)
        filename_spei = f'{out}/SPEI_6m_bilinear_epsg32632_{year}_{month}.tif'

        _repr = False
        if not os.path.exists(filename_spei):
            Raster.merge_rasters(filename_spei, np.nan, 'first', *paths_to_merge_spei)
            _repr = True
        
        fuel_file = f'{DATAPATH}/fuel_maps/{VS}/fuel_{year}_{month}.tif'

        # reproj
        if _repr:
            new_name = filename_spi.replace('.tif', '_asfuel.tif')
            Raster.reproject_raster_as_v2(filename_spi, new_name, fuel_file, 
                                        input_crs = 'EPSG:32632',
                                        working_crs = 'EPSG:32632')
            os.remove(filename_spi)  # remove the original file
            os.rename(new_name, filename_spi)  # rename the new file
            # now filename-spi is the correct file

            new_name = filename_spei.replace('.tif', '_asfuel.tif')
            Raster.reproject_raster_as_v2(filename_spei, new_name, fuel_file,
                                        input_crs = 'EPSG:32632',
                                        working_crs = 'EPSG:32632')

            os.remove(filename_spei)  # remove the original file
            os.rename(new_name, filename_spei)  # rename the new file   

        
        with rio.open(fuel_file) as fuel, rio.open(filename_spi) as spi, rio.open(filename_spei) as spei:
            fuel_arr = fuel.read(1)
            spi_arr = spi.read(1)
            spei_arr = spei.read(1)
            # take values of dem in calss 7 and 9
            spi_class_7 = np.where(fuel_arr == 7, spi_arr, np.nan)
            spi_class_9 = np.where(fuel_arr == 9, spi_arr, np.nan)
            spei_class_7 = np.where(fuel_arr == 7, spei_arr, np.nan)
            spei_class_9 = np.where(fuel_arr == 9, spei_arr, np.nan)
            # mean
            spi_avg_7 = np.nanmean(spi_class_7)
            spi_avg_9 = np.nanmean(spi_class_9)
            spei_avg_7 = np.nanmean(spei_class_7)
            spei_avg_9 = np.nanmean(spei_class_9)
            spi_d[f'{year}-{month:02d}'] = {'class 7': spi_avg_7, 'class 9': spi_avg_9}
            spei_d[f'{year}-{month:02d}'] = {'class 7': spei_avg_7, 'class 9': spei_avg_9}  

        
# df
spi_df = pd.DataFrame(spi_d).T
spi_df = spi_df.round(2)
spei_df = pd.DataFrame(spei_d).T
spei_df = spei_df.round(2)

# fires data on burned area
fires = gpd.read_file(f'{DATAPATH}/raw/burned_area/incendi_dpc_2007_2023_sardegna_32632.shp')
fires['date_iso'] = pd.to_datetime(fires['date_iso'])
# for year and month store the total area_ha
ba = {}
for year in years:
    for month in months:
        area = fires[(fires['date_iso'].dt.year == year) & (fires['date_iso'].dt.month == month)]['area_ha'].sum()
    
        ba[f'{year}-{month:02d}'] = area

ba_df =  pd.DataFrame(ba, index=['ha']).T
ba_df = ba_df.round(0)



fig, axs = plt.subplots(2, 1, figsize=(25, 6), dpi=300, sharex = True)
axs = axs.flatten()
ax1 = axs[0]
ax2 = axs[1]
ax1.plot(spi_df.index, spi_df['class 7'], label='Class 7 SPI', marker='o', color='blue')
ax1.plot(spi_df.index, spi_df['class 9'], label='Class 9 SPI', marker='o', color='red')


ax2.plot(spei_df.index, spei_df['class 7'], label='Class 7 SPEI', marker='o', color='pink')
ax2.plot(spei_df.index, spei_df['class 9'], label='Class 9 SPEI', marker='o', color='orange')
# plot as text the burned area
# for i, val in enumerate(ba_df['ha']):
#         ax2.text(i, spei_df['class 7'][i] + 0.2, f'{val:.0f}ha', ha='center', fontsize=3)
ax2.set_xlabel('Year-Month')
ax2.set_ylabel('SPEI')
ax2.set_title('Average SPEI of Fuel Classes 7 and 9')
ax2.legend(loc='upper left', fontsize=6)
ax2.tick_params(axis='x', rotation=90)
ax2.set_xlim(spi_df.index[0], spi_df.index[-1])
ax1.set_xlabel('Year-Month')
ax1.set_ylabel('SPI')
ax1.set_title('Average SPI of Fuel Classes 7 and 9')
ax1.legend(loc='upper left', fontsize=6)
ax1.tick_params(axis='x', rotation=90)
ax1.set_xlim(spi_df.index[0], spi_df.index[-1])

# Secondary y-axes for burned area
ax1b = ax1.twinx()
ax1b.bar(ba_df.index, ba_df['ha'], alpha=0.8, color='violet', label='Burned Area (ha)')
ax1b.set_ylabel('Burned Area (ha)', color='gray')
ax1b.tick_params(axis='y', labelcolor='gray')

ax2b = ax2.twinx()
ax2b.bar(ba_df.index, ba_df['ha'], alpha=0.8, color='violet', label='Burned Area (ha)')
ax2b.set_ylabel('Burned Area (ha)', color='gray')
ax2b.tick_params(axis='y', labelcolor='gray')

plt.tight_layout()  

# save
folder = f'{DATAPATH}/fuel_maps/{VS}/regional_stats'
os.makedirs(folder, exist_ok=True)
fig.savefig(f'{folder}/spi6_spei6_fuel_class_7_9_sardegna_v2.png', dpi=300, bbox_inches='tight') 


#%%

from geospatial_tools import geotools as gt
Raster = gt.Raster()

import pyproj
pyproj_path = pyproj.datadir.get_data_dir()
import os
os.environ["GTIFF_SRS_SOURCE"] = "EPSG"
os.environ["PROJ_DATA"] = pyproj_path

years = list(range(2011, 2024))
months = list(range(1, 13))

tiles = os.listdir(TILES_DIR)
temp_d = {}
for year in years:
    for month in months:
        print(f' {year}, {month}')

        name = f'AirT_1m_DROPS_{year}{month:02}_italy.tif'
        path = f'/home/drought/drought_share/data/Italy/output/T_ANOMALY/DROPS/1m/{year}/{name}'
        
        filename_t = f'{out}/T_1m_bilinear_epsg32632_{year}_{month}.tif'
        
        fuel_file = f'{DATAPATH}/fuel_maps/{VS}/fuel_{year}_{month}.tif'

        # reproj
        Raster.reproject_raster_as_v2(path, filename_t, fuel_file, 
                                      input_crs = 'EPSG:4326',
                                      working_crs = 'EPSG:32632',
                                      interpolation = 'bilinear')
        
        with rio.open(fuel_file) as fuel, rio.open(filename_t) as t:
            fuel_arr = fuel.read(1)
            t_arr = t.read(1)
            # take values of dem in calss 7 and 9
            t_class_7 = np.where(fuel_arr == 7, t_arr, np.nan)
            t_class_9 = np.where(fuel_arr == 9, t_arr, np.nan)
            # mean
            t_avg_7 = np.nanmean(t_class_7)
            t_avg_9 = np.nanmean(t_class_9)
            temp_d[f'{year}-{month:02d}'] = {'class 7': t_avg_7, 'class 9': t_avg_9}

        
# df
temp_df = pd.DataFrame(temp_d).T
temp_df = temp_df.round(2)

# plot
fig, ax = plt.subplots(figsize=(25, 6), dpi=300, sharex = True)
ax.plot(temp_df.index, temp_df['class 7'], label='Class 7', marker='o', color='blue')
ax.plot(temp_df.index, temp_df['class 9'], label='Class 9', marker='o', color='red')
ax.set_xlabel('Year-Month')
ax.set_ylabel('Temperature (°C)')
ax.set_title('Average Temperature of Fuel Classes 7 and 9')     
ax.legend(loc='upper left')
ax.tick_params(axis='x', rotation=90)
ax.set_xlim(temp_df.index[0], temp_df.index[-1])
plt.tight_layout()

# save
folder = f'{DATAPATH}/fuel_maps/{VS}/regional_stats'
os.makedirs(folder, exist_ok=True)
fig.savefig(f'{folder}/temp-1m_fuel_class_7_9_sardegna.png', dpi=300, bbox_inches='tight') 





#%%