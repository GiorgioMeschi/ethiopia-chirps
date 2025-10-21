
import json
import os
import numpy as np

from geospatial_tools import FF_tools as ff

from home import DATAPATH, VS

fft = ff.FireTools()

years = list(range(2011, 2024))
months = list(range(1, 13))
allyears = [f"{year}_{month}" for year in years for month in months]

for CL in [1,2,3,4]:

    settings = dict(
        countries = ['sardegna2025'],
        years = allyears,
        folder_before_country = '/home/fremen/workspaces/GM/projects',
        folder_after_country = f'data/susceptibility/{VS}/{CL}',
        fires_paths = 'data/raw/burned_area/incendi_dpc_2007_2023_sardegna_32632.shp',
        name_susc_without_year = 'susc_',
        year_fires_colname = 'date_iso',
        crs = 'epsg:32632',
        year_in_name = True,
        allow_plot = False
    ) 

    data = fft.eval_annual_susc_thresholds(**settings)

    # redefine tr for monthly 
    ba_list = data[3]
    high_vals_years = data[1]
    low_vals_years = data[2]

    avg_ba = np.mean(ba_list)
    mask_over_treashold = [1 if ba > avg_ba else 0 for ba in ba_list]

    # select values from high and  low vals
    mask = np.array(mask_over_treashold)
    high_val_over_tr =  high_vals_years[mask == 1]
    low_val_over_tr =  low_vals_years[mask == 1]
    lv2 = np.mean(high_val_over_tr)
    lv1 = np.mean(low_val_over_tr)

    #std
    # lv1_std = np.std(low_val_over_tr)
    # lv2_std = np.std(high_val_over_tr)

    # save
    thresholds = dict(lv1=lv1, lv2=lv2)
    basep = f'{DATAPATH}/susceptibility/{VS}/{CL}/thresholds'
    os.makedirs(basep, exist_ok=True)
    with open(f'{basep}/thresholds.json', 'w') as f:
        json.dump(thresholds, f, indent=4)


    #%% plot the disctibutions


    import numpy as np
    import matplotlib.pyplot as plt
    import seaborn as sns

    # Convert inputs to numpy arrays with consistent dtype
    high_vals_years = np.array(high_vals_years, dtype=float)
    low_vals_years = np.array(low_vals_years, dtype=float)
    high_val_over_tr = np.array(high_val_over_tr, dtype=float)
    low_val_over_tr = np.array(low_val_over_tr, dtype=float)

    # Means for full years
    mean_high_years = np.mean(high_vals_years)
    mean_low_years = np.mean(low_vals_years)

    # Means for values over threshold
    mean_high_over = np.mean(high_val_over_tr)
    mean_low_over = np.mean(low_val_over_tr)

    # === Plot 1: Full Year Distributions ===
    # fig1, ax1 = plt.subplots(figsize=(10, 6))
    # sns.histplot(high_vals_years, kde=True, stat='density', element='step', fill=True, label='High Values Year', ax=ax1)
    # sns.histplot(low_vals_years, kde=True, stat='density', element='step', fill=True, label='Low Values Year', ax=ax1)
    # ax1.axvline(mean_high_years, color='blue', linestyle='--', label=f'Mean High: {mean_high_years:.2f}')
    # ax1.axvline(mean_low_years, color='orange', linestyle='--', label=f'Mean Low: {mean_low_years:.2f}')
    # ax1.set_title("Distribution: High vs Low Values per Year")
    # ax1.set_xlabel("Susceptibility Value")
    # ax1.set_ylabel("Density")
    # ax1.legend()
    # ax1.grid(True)

    # === Plot 2: Over Threshold Distributions ===
    fig2, ax2 = plt.subplots(figsize=(10, 6))
    sns.histplot(high_val_over_tr, kde=True, stat='density', element='step', fill=True, label='High Values > Avg BA', ax=ax2)
    sns.histplot(low_val_over_tr, kde=True, stat='density', element='step', fill=True, label='Low Values > Avg BA', ax=ax2)
    ax2.axvline(mean_high_over, color='blue', linestyle='--', label=f'Mean High > Avg: {mean_high_over:.2f}')
    ax2.axvline(mean_low_over, color='orange', linestyle='--', label=f'Mean Low > Avg: {mean_low_over:.2f}')
    ax2.set_title("Distribution: High vs Low Values Over Burned Area Threshold")
    ax2.set_xlabel("Susceptibility Value")
    ax2.set_ylabel("Density")
    ax2.legend()
    ax2.grid(True)

    plt.tight_layout()

#%%