

'''
using the fires during summer 2025 and 2024 compute the statistics of the classes burned using effis...
'''
#%%
import os
import matplotlib.pyplot as plt

os.chdir('/home/drought/workspaces/GM/sardegna2/processing/sardegna2-processing')

import numpy as np
from home import DATAPATH
import geopandas as gpd
import pandas as pd
import rasterio as rio
from geospatial_tools import geotools as gt
from rasterio.mask import mask as riomask
import calendar
Gdf = gt.Gdf()
Ras = gt.Raster()

#%%
# filepaths for burned area from sentinel2
ba_basepath = '/share/drought/projects/Italy/data/raw/burned_area/autobam/2024' # national dataset
# from january to december using calendar
months_name = [i.lower() for i in calendar.month_name[1:13]]
ba_filenames = [f'{file}.shp' for file in months_name]
ba_filepaths = [f'{ba_basepath}/{month_name}/{filename}' for month_name, filename in zip(months_name, ba_filenames)]


sentinel2_ba_files = dict(zip(months_name, ba_filepaths))

# filepaths of fluel maps MCM and CHIRPS
months = list(range(1,13))
fuel_mcm_basepath = f'{DATAPATH}/fuel_maps/v1'
fuel_mcm_filepaths = [f'{fuel_mcm_basepath}/fuel_2024_{month}.tif' for month in months]
fuel_mcm_files = dict(zip(months_name, fuel_mcm_filepaths))



dfs1 = []
for (month_text, file), firepath in zip(fuel_mcm_files.items(), sentinel2_ba_files.values()):

    sentinel2_ba = gpd.read_file(firepath)
    crs = 'EPSG:32632'
    sentinel2_ba = sentinel2_ba.to_crs(crs)
    
    with rio.open(file) as src:
        fuel = src.read(1)
        stats = Ras.raster_stats_in_polydiss(fuel, sentinel2_ba, reference_file = file)

        total = stats.iloc[:,1].sum()
        stats['perc'] = stats.iloc[:,1] / total * 100
        stats['month'] = month_text
        stats['total_ha'] = total * 1 
        # insert also the total number of pixels fir that class 
        # stats.set_index('class', inplace=True)
        # for cl in stats.index:
        #     if cl in [1,2,3]:
        #         num_pixels = np.where(np.isin(fuel, [1,2,3]), 1, 0).sum()
        #     elif cl in [4,5,6]:
        #         num_pixels = np.where(np.isin(fuel, [4,5,6]), 1, 0).sum()
        #     elif cl in [7,8,9]:
        #         num_pixels = np.where(np.isin(fuel, [7,8,9]), 1, 0).sum()
        #     elif cl in [10,11,12]:
        #         num_pixels = np.where(np.isin(fuel, [10,11,12]), 1, 0).sum()
        #     stats.loc[cl, 'total_pixels'] = num_pixels
        # relative prcentage
        # stats['perc_pixels'] = stats['num_of_burned_pixels'] / stats['total_pixels'] * 100
        # stats.reset_index(inplace=True)
        dfs1.append(stats)
        

        
#%% fancy bar plot for each month comparing mcm and chirps

# split
fig, axs = plt.subplots(4, 3, figsize=(13, 10), sharey=False, dpi = 200)
axes_f = axs.flatten()
i = 0
for df1, month in zip(dfs1, months_name):

    if df1.empty :
        # plot text in the center of ax saying nodata
        axes_f[i].text(0.5, 0.5, 'No FIRES', fontsize=12, ha='center', va='center')
        axes_f[i].set_title(f'Fuel Classes - {month}')
        i = i+1
        continue

    allclasses = list(range(1, 13))
    # insert the class with value 0 if absent in column class
    for cl in allclasses:
        if cl not in df1['class'].values:
            # isnert with loc
            df1.set_index('class', inplace=True)
            df1.loc[cl,:] = [0] * len(df1.columns)
            df1.reset_index(inplace=True)
        
    # sort by class
    df1.sort_values(by='class', inplace=True)

    # plot the bars one shift left one shift right
    df1.plot(x='class', y='perc', kind='bar', ax=axes_f[i], color='blue', label='MCM' , alpha=1, width=0.3)
    axes_f[i].set_title(f'Fuel Classes - {month}')
    axes_f[i].set_xlabel('Fuel Class')
    axes_f[i].set_ylabel('Percentage (%)')
    if i == 0:
        axes_f[i].legend(fontsize=7, loc='upper left')
    else:
        # no legend
        axes_f[i].legend().set_visible(False)
    # set xlim 0 and 13
    axes_f[i].set_xlim(-0.8, 11.5)

    # add total ha in the center of plot
    total_ha = df1['total_ha'].max()
    max_perc = df1['perc'].max()
    axes_f[i].text(10.5, max_perc, f'{total_ha:.0f} ha', fontsize=7, ha='center', va='center', color='black', bbox=dict(facecolor='white', alpha=0.5, edgecolor='black'))
        
    i+=1

plt.tight_layout()
# savefig
file = f'{DATAPATH}/fuel_maps/v1/validation/2024/fuel_classes_validation_2024.png'
os.makedirs(os.path.dirname(file), exist_ok=True)
plt.savefig(file, dpi=150, bbox_inches='tight')

#%%  plot only MCM for 2 2025 valdiation years

fuel_mcm_files = {
    'june': f'{DATAPATH}/risico/monthly_fuel_maps/fuel12cl_2025_6_spi1-05_spi3-05_spi6-05_spei1-05_spei3-05_spei6-05.tif',
    'july': f'{DATAPATH}/risico/monthly_fuel_maps/fuel12cl_2025_7_spi1-06_spi3-06_spi6-06_spei1-06_spei3-06_spei6-06.tif',
}

sentinel2_ba_files = {'june': '/share/drought/projects/calabria2/data/raw/burned_area/autobam/giugno/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1751328000000_1751328000000_e3a7d8fb-8bfb-4e63-842b-e46d57e16563.shp',
                        'july': f'/share/drought/projects/Italy/data/raw/burned_area/autobam/2025/luglio/SENTINEL2_BURNED_20M_CUMUL_SENTINEL2_BURNED_20M_CUMUL_-1_Native_Burned20m_cumul_1753956548442_1753956548442_0d236bb2-6ca9-42e7-a4e3-7e9465cbe8bc.shp',}

dfs1 = []
for (month_text, file), firepath in zip(fuel_mcm_files.items(), sentinel2_ba_files.values()):

    sentinel2_ba = gpd.read_file(firepath)
    crs = 'EPSG:32632'
    sentinel2_ba = sentinel2_ba.to_crs(crs)
    
    with rio.open(file) as src:
        fuel = src.read(1)
        stats = Ras.raster_stats_in_polydiss(fuel, sentinel2_ba, reference_file = file)

        total = stats.iloc[:,1].sum()
        stats['perc'] = stats.iloc[:,1] / total * 100
        stats['month'] = month_text
        stats['total_ha'] = total * 1 
        # insert also the total number of pixels fir that class 
        # stats.set_index('class', inplace=True)
        # for cl in stats.index:
        #     if cl in [1,2,3]:
        #         num_pixels = np.where(np.isin(fuel, [1,2,3]), 1, 0).sum()
        #     elif cl in [4,5,6]:
        #         num_pixels = np.where(np.isin(fuel, [4,5,6]), 1, 0).sum()
        #     elif cl in [7,8,9]:
        #         num_pixels = np.where(np.isin(fuel, [7,8,9]), 1, 0).sum()
        #     elif cl in [10,11,12]:
        #         num_pixels = np.where(np.isin(fuel, [10,11,12]), 1, 0).sum()
        #     stats.loc[cl, 'total_pixels'] = num_pixels
        # relative prcentage
        # stats['perc_pixels'] = stats['num_of_burned_pixels'] / stats['total_pixels'] * 100
        # stats.reset_index(inplace=True)
        dfs1.append(stats)

fig, axs = plt.subplots(1, 2, figsize=(15, 5), sharey=True)
axes_f = axs.flatten()
i = 0
for df1 in dfs1:
    month = df1['month'].iloc[0]


    allclasses = list(range(1, 13))
    # insert the class with value 0 if absent in column class
    for cl in allclasses:
        if cl not in df1['class'].values:
            # isnert with loc
            df1.set_index('class', inplace=True)
            df1.loc[cl,:] = [0] * len(df1.columns)
            df1.reset_index(inplace=True)
    # sort by class
    df1.sort_values(by='class', inplace=True)


    # plot the bars one shift left one shift right

    df1.plot(x='class', y='perc', kind='bar', ax=axs[i], color='orange', alpha=1, width=0.4)
    axes_f[i].set_title(f'Fuel Classes - {month}')
    axes_f[i].set_xlabel('Fuel Class')
    axes_f[i].set_ylabel('Percentage (%)')
    # axes_f[i].legend()
    # set xlim 0 and 13
    axes_f[i].set_xlim(-0.5)

    # add total ha in the center of plot
    total_ha = df1['total_ha'].iloc[0]
    # if i == 0:
    #     half_max_perc = df1['perc'].max() / 0.5
    # else:
    half_max_perc = df1['perc'].max() // 2
    axes_f[i].text(5, half_max_perc, f'Total: {total_ha:.0f} ha', fontsize=9, ha='center', va='center', color='black', bbox=dict(facecolor='white', alpha=0.5, edgecolor='black'))
        
    i+=1


# #%% HISTORICAL normalized per class...

# # group all the months for the differnet years and plot the average with 75 and 25 percentile as erorr bars
# import numpy as np
# import pandas as pd



# years = list(range(2011,2024))
# months = list(range(1,13))

# basepath = f'{DATAPATH}/fuel_maps/v2'

# firepath = f'{DATAPATH}/raw/burned_area/incendi_dpc_2007_2023_calabria_3857.shp'
# fires = gpd.read_file(firepath)
# fires = fires.to_crs('EPSG:3857')
# fires['date_iso'] = pd.to_datetime(fires['date_iso'])

# allclasses = list(range(1, 13))

# dict_years = {}
# for month in months:
#     dict_years[month] = []
#     for year in years:
#         filename = f'fuel_calabria_{year}_{month}.tif'
#         filepath = f'{basepath}/{filename}'

#         # more than 5 hectars
#         fires_f = fires[fires['area_ha'] > 5]
#         fires_f = fires_f[fires_f['date_iso'].dt.year == year]
#         fires_f = fires_f[fires_f['date_iso'].dt.month == month]
#         print(len(fires_f), year, month)

#         # read and eval stats
#         with rio.open(filepath) as raster:
#             fuel = raster.read(1)
#             stats = Ras.raster_stats_in_polydiss(fuel, fires_f, reference_file=filepath)
#             fuel_f = fuel[fuel > 0]
#             cls, nums = np.unique(fuel_f, return_counts=True)
#             # map values of classes in ney column
#             mydict = {cl: num for cl, num in zip(cls, nums)}
#             # mapping
#             stats['tot_num_px'] = stats['class'].map(mydict)

        
#         total = stats.iloc[:,1].sum()
#         stats['perc'] = stats.iloc[:,1] / total * 100
#         stats['year'] = year
#         stats['total_ha'] = total * 0.04 

#         for cl in allclasses:
#             if cl not in stats['class'].values:
#                 # isnert with loc
#                 stats.set_index('class', inplace=True)
#                 stats.loc[cl,:] = [0] * len(stats.columns)
#                 stats.reset_index(inplace=True)
        
#         # sort by class
#         stats.sort_values(by='class', inplace=True)
#         dict_years[month].append(stats)
        


# import pandas as pd
# import matplotlib.pyplot as plt
# import calendar  # For month names

# # Set up 3x4 grid for 12 months
# fig, axes = plt.subplots(1, 4, figsize=(15, 8), sharey=True)
# axes = axes.flatten()  # Make it easier to index

# for idx, month in enumerate(range(6, 10)):
#     dfs = dict_years[month]
#     df_all = pd.concat(dfs, ignore_index=True)

#     # Compute burn ratio per class per year
#     df_all["burn_ratio"] = df_all["num_of_burned_pixels"] / df_all["tot_num_px"] * 1000


#     df_all = df_all.fillna(0)
#     # Aggregate per class
#     agg = df_all.groupby("class")["burn_ratio"].agg(
#         q50=lambda x: x.quantile(0.50),
#         q25=lambda x: x.quantile(0.25),
#         q75=lambda x: x.quantile(0.75)
#     )
    
#     agg = agg.fillna(0)

#     # Plot
#     ax = axes[idx]
#     ax.bar(
#         agg.index,
#         agg["q50"],
#         yerr=[agg["q50"] - agg["q25"], agg["q75"] - agg["q50"]],
#         capsize=5,
#         alpha=0.7
#     )
#     ax.set_title(calendar.month_name[month])
#     # ax.set_xlabel("Class")
#     if month in [1, 5, 9]:  # First column
#         ax.set_ylabel("Burned (x1000)")
#     ax.grid(True, axis='y')
#     ax.set_xticks(agg.index)

# # Overall title
# plt.suptitle("Normalized burn per class for each month (median ± IQR)", fontsize=16)
# plt.tight_layout(rect=[0, 0, 1, 0.95])
# plt.show()





# # %%

# %%
