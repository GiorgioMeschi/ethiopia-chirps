

#%%
import rasterio as rio
import numpy as np
import pandas as pd
from home import DATAPATH, VS
import json
from itertools import combinations


dem_file = f'{DATAPATH}/raw/dem/dem_ispra_100m_32632_v2.tif'

#%%

'''
compare ussceptibilty maps of june 2025 with june 2024 and 2021 
'''

# Define file paths
susc_files = {
    'June 2025': f'{DATAPATH}/susceptibility/{VS}/susc_2025_6.tif',
    'June 2024': f'{DATAPATH}/susceptibility/{VS}/susc_2024_6.tif',
    'June 2021': f'{DATAPATH}/susceptibility/{VS}/susc_2021_6.tif',
}

threshold_file = f'{DATAPATH}/susceptibility/{VS}/thresholds/thresholds.json'
lv1, lv2 = json.load(open(threshold_file))['lv1'], json.load(open(threshold_file))['lv2']


# ---- Utility functions ---- #
def eval_susc(susc_file, lv1, lv2):
    with rio.open(susc_file) as src:
        arr = src.read(1)
        vals = arr[arr != -1]
        mean = np.mean(vals)
        std = np.std(vals)
        p25 = np.percentile(vals, 25)
        p75 = np.percentile(vals, 75)
        p99 = np.percentile(vals, 99)
        high_px = np.where(vals >= lv2, 1, 0).sum()
        low_px = np.where(vals < lv1, 1, 0).sum()
        medium_px = vals.size - high_px - low_px
        tot_px = vals.size
    return mean, std, p25, p75, p99, high_px/tot_px*100, low_px/tot_px*100, medium_px/tot_px*100

def pairwise_corr(file1, file2):
    with rio.open(file1) as src1, rio.open(file2) as src2:
        a1 = src1.read(1).astype(float)
        a2 = src2.read(1).astype(float)
        mask = (a1 != -1) & (a2 != -1)
        return np.corrcoef(a1[mask], a2[mask])[0, 1]

def class_agreement(file1, file2, lv1, lv2):
    def classify(arr):
        return np.where(arr < lv1, 1, np.where(arr < lv2, 2, 3))

    with rio.open(file1) as src1, rio.open(file2) as src2:
        a1 = classify(src1.read(1))
        a2 = classify(src2.read(1))
        mask = (a1 != -1) & (a2 != -1)
        return (a1[mask] == a2[mask]).sum() / mask.sum() * 100

# ---- Collect statistics ---- #
df_dict = {}
for name, path in susc_files.items():
    mean, std, p25, p75, p99, high_px, low_px, med_px = eval_susc(path, lv1, lv2)
    df_dict[name] = {
        'mean': round(mean, 3),
        'std': round(std, 3),
        'p25': round(p25, 3),
        'p75': round(p75, 3),
        'p99': round(p99, 3),
        'class 3 (%)': round(high_px, 0),
        'class 2 (%)': round(med_px, 0),
        'class 1 (%)': round(low_px, 0),
    }

# ---- Add pairwise correlation and agreement ---- #
# Loop through combinations
for (name1, file1), (name2, file2) in combinations(susc_files.items(), 2):
    corr = pairwise_corr(file1, file2)
    agree = class_agreement(file1, file2, lv1, lv2)
    
    df_dict[name1][f'corr with {name2}'] = round(corr, 2)
    df_dict[name1][f'agree with {name2} (%)'] = round(agree, 0)

    df_dict[name2][f'corr with {name1}'] = round(corr, 3)
    df_dict[name2][f'agree with {name1} (%)'] = round(agree, 0)

# ---- Final DataFrame ---- #
df = pd.DataFrame(df_dict).T
#repalce nan with '-'
df = df.fillna('-')
folder = f'{DATAPATH}/susceptibility/{VS}/regional_statistics/june'
os.makedirs(folder, exist_ok=True)
df.to_csv(f'{folder}//regional_statistics_june.csv')


#%% extent class 3 per month over years


import os
import glob
import re
from typing import List, Tuple, Union

import numpy as np
import pandas as pd
import rasterio
import matplotlib.pyplot as plt

import statsmodels.api as sm

def parse_filename(fn: str) -> Tuple[Union[int,None], Union[int,None]]:
    """Extract (year, month) from filename. Returns (None,None) if not found."""
    base = os.path.basename(fn)
    # common patterns: susc_2018_4..., susc-2018-04..., 2018_04 etc.
    m = re.search(r'(\d{4})[_\-]?(\d{1,2})', base)
    if m:
        try:
            year = int(m.group(1))
            month = int(m.group(2))
            if 1 <= month <= 12:
                return year, month
        except Exception:
            return None, None
    return None, None


def compute_class_extent(fn: str, target_class: int = 3) -> Tuple[float, bool, float]:
    """
    Compute extent of target_class in the raster file.
    Returns (value, is_area_bool, pixel_area_m2_or_None)
      - if raster CRS is projected -> value is area in m^2 and is_area_bool=True
      - if raster CRS is geographic/no-crs -> value is pixel count and is_area_bool=False
    """
    with rasterio.open(fn) as src:
        arr = src.read(1, masked=True)  # masked array
        # safe mask handling
        valid_mask = ~arr.mask
        class_mask = (arr == target_class) & valid_mask
        count = int(class_mask.sum())

        tr = src.transform
        pix_w = tr.a
        pix_h = tr.e
        pix_area = abs(pix_w * pix_h)

        return count * pix_area, pix_area

def gather_files(root_or_files: Union[str, List[str]], pattern: str = '*.tif') -> List[str]:
    """
    If root_or_files is a folder path -> glob for pattern inside it (non-recursive).
    If it's a list -> return the list (filtered to existing files).
    If it's a string that is a file -> return [that file].
    """
    if isinstance(root_or_files, list):
        files = [f for f in root_or_files if os.path.isfile(f)]
        return sorted(files)
    if isinstance(root_or_files, str):
        if os.path.isdir(root_or_files):
            p = os.path.join(root_or_files, pattern)
            return sorted(glob.glob(p))
        if os.path.isfile(root_or_files):
            return [root_or_files]
        # allow a glob string as input (e.g. '/path/*susc*.tif')
        if any(c in root_or_files for c in ['*','?','[']):
            return sorted(glob.glob(root_or_files))
    return []

def make_pivot_from_files(files: List[str], target_class: int = 3,
                          year_min: int = None, year_max: int = None) -> Tuple[pd.DataFrame, bool]:
    """
    Process list of files and return:
      - pivot dataframe: index=year, columns=month (1..12), values=extent (area m^2 or pixel counts)
      - is_area: True if values are areas (m^2), False if pixel counts
    """
    records = []
    for f in files:
        y, m = parse_filename(f)
        if y is None or m is None:
            continue
        if year_min is not None and y < year_min:
            continue
        if year_max is not None and y > year_max:
            continue
        try:
            val, _ = compute_class_extent(f, target_class=target_class)
            records.append({'year': y, 'month': m, 'value': val})
        except Exception as e:
            print(f"Warning: cannot read {f}: {e}")
            continue

    if not records:
        raise RuntimeError("No readable files / no matching class values found.")

    df = pd.DataFrame(records)
    pivot = df.pivot_table(index='year', columns='month', values='value', aggfunc='first')
    pivot = pivot.sort_index().reindex(columns=range(1,13))
    return pivot


# helper: OLS forecast with 95% prediction interval
def forecast_ols_with_ci(series: pd.Series, horizon: int = 5, alpha: float = 0.05):
    """
    Fit OLS (value ~ year) to series (indexed by integer years).
    Returns:
      - res: the fitted statsmodels RegressionResults
      - df_forecast: DataFrame with index=future_years and columns ['mean','mean_ci_lower','mean_ci_upper']
      - future_years: numpy array of future integer years
    If there are fewer than 2 points, returns (None, None, None).
    """
    y = series.dropna()
    if y.shape[0] < 2:
        return None, None, None
    X = sm.add_constant(y.index.astype(float))
    model = sm.OLS(y.values.astype(float), X)
    res = model.fit()
    future_years = np.arange(y.index.max() + 1, y.index.max() + 1 + horizon)
    Xp = sm.add_constant(future_years.astype(float))
    pred = res.get_prediction(Xp)
    pf = pred.summary_frame(alpha=alpha)  # contains mean, mean_ci_lower, mean_ci_upper
    df_forecast = pd.DataFrame({
        'mean': pf['mean'].values,
        'mean_ci_lower': pf['mean_ci_lower'].values,
        'mean_ci_upper': pf['mean_ci_upper'].values
    }, index=future_years)
    return res, df_forecast, future_years

# updated plotting function with OLS forecast (defaults horizon=5)
def plot_monthly_trends(df_pivot: pd.DataFrame, target_class: int = 3,
                        outpath: str = None, figsize=(16,12), show=True,
                        horizon: int = 5, alpha: float = 0.05):
    """Plot 3x4 monthly trends with OLS forecast of `horizon` years and 95% prediction intervals."""
    years = df_pivot.index.values
    months = list(range(1,13))
    month_names = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    fig, axes = plt.subplots(3,4, figsize=figsize, constrained_layout=False)
    axes = axes.flatten()

    # convert to km^2 (your original choice)
    df_plot = df_pivot / 1e6
    y_label = f'Area of class {target_class} (km²)'

    for i, month in enumerate(months):
        ax = axes[i]
        series = df_plot.get(month)
        ax.set_title(month_names[i])
        if series is None or series.dropna().empty:
            ax.text(0.5, 0.5, 'no data', ha='center', va='center')
            continue

        s = series.dropna()
        xs = s.index.values.astype(float)
        ys = s.values.astype(float)

        # plot observed
        ax.plot(xs, ys, marker='o', linestyle='-',) #  label='observed'

        # OLS forecast + CI
        res, df_forecast, future_years = forecast_ols_with_ci(s, horizon=horizon, alpha=alpha)
        if res is not None:
            # slope & intercept from model (params: [const, year])
            try:
                intercept = float(res.params[0])
                slope = float(res.params[1])
            except Exception:
                # fallback to polyfit if params missing
                slope, intercept = np.polyfit(xs, ys, 1)

            # regression line across observed + future span
            x_line = np.linspace(xs.min(), future_years.max(), 100)
            y_line = intercept + slope * x_line
            ax.plot(x_line, y_line, linestyle='--', linewidth=1.2, ) # label='OLS trend (extrap.)'

            # plot predicted mean values for future years and shaded CI
            ax.plot(future_years, df_forecast['mean'].values, linestyle='--', marker='s', markersize=4,
                    ) # label=f'OLS forecast ({horizon}y)'
            ax.fill_between(future_years,
                            df_forecast['mean_ci_lower'].values,
                            df_forecast['mean_ci_upper'].values,
                            alpha=0.25, label=f'{int((1-alpha)*100)}% pred. interval')

            # annotate slope (units per year) and p-value for slope if available
            pval = None
            try:
                pval = float(res.pvalues[1])
            except Exception:
                pval = None
            slope_text = f"slope={slope:.3f} /yr"
            if pval is not None:
                slope_text += f" (p={pval:.3f})"
            ax.text(0.02, 0.95, slope_text, transform=ax.transAxes, fontsize=8, va='top')

        else:
            # fallback slope if OLS not possible
            if len(xs) >= 2:
                slope, intercept = np.polyfit(xs, ys, 1)
                x_line = np.linspace(xs.min(), xs.max(), 100)
                y_line = slope * x_line + intercept
                ax.plot(x_line, y_line, linestyle='--', linewidth=1.0)

        ax.set_xlabel('Year')
        ax.set_ylabel(y_label)
        ax.grid(True)

        # tidy xticks
        # show combined xticks: observed years + future years (if OLS produced forecast)
        if res is not None:
            xticks = np.concatenate([xs, future_years])
        else:
            xticks = xs
        ax.set_xticks(xticks)
        ax.set_xticklabels([str(int(x)) for x in xticks], rotation=45, fontsize=8)

        # I dont want legend
        # ax.legend(fontsize=7, loc='best')

    # remove any extra axes (defensive)
    for j in range(len(months), len(axes)):
        try:
            fig.delaxes(axes[j])
        except Exception:
            pass

    fig.suptitle(f'Time series of high susceptibility extent by month (OLS {horizon}-yr forecast)', fontsize=14)
    fig.tight_layout(rect=[0,0.03,1,0.96])

    if outpath:
        fig.savefig(outpath, dpi=200)
        print(f"Saved figure to: {outpath}")
    if show:
        plt.show()
    plt.close(fig)

def process_and_plot(root_or_files: Union[str, List[str]],
                     target_class: int = 3,
                     pattern: str = '*_reproj_smoothed.tif',
                     year_min: int = None,
                     year_max: int = None,
                     outpath: str = None,
                     show: bool = True) -> pd.DataFrame:
    """
    Convenience function:
      - gather files from a folder or accept a list of files
      - build pivot dataframe and plot monthly trends
    Returns the pivot dataframe (index=year, columns=month).
    """
    files = gather_files(root_or_files, pattern=pattern)
    if not files:
        raise RuntimeError("No files found. Check path or pattern.")
    pivot = make_pivot_from_files(files, target_class=target_class,
                                        year_min=year_min, year_max=year_max)
    plot_monthly_trends(pivot, target_class=target_class, outpath=outpath, show=show)
    return pivot

if __name__ == '__main__':
    # Example 1: folder path
    root = f'{DATAPATH}/susceptibility/{VS}/susc_merged'
    out_png = f'{DATAPATH}/susceptibility/{VS}/regional_statistics/susc_monthly_trends_class3_future.png'
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    pivot_df = process_and_plot(root, target_class=3, pattern='*_reproj_smoothed.tif', outpath=out_png)


#%% do the same using SPI 1m


import os
import glob
import re
from typing import List, Tuple, Union

import numpy as np
import pandas as pd
import rasterio
import matplotlib.pyplot as plt

import statsmodels.api as sm

# -------------------------
# Filename parsing
# -------------------------
def parse_filename(fn: str) -> Tuple[Union[int,None], Union[int,None]]:
    """
    Extract (year, month) from filename.
    Handles patterns with YYYYMMDD (e.g. SPI1-MCM_20170630.tif) and falls back
    to patterns like ..._2018_04... if needed.
    """
    base = os.path.basename(fn)
    # prefer YYYYMMDD anywhere in filename
    m = re.search(r'(\d{4})(\d{2})(\d{2})', base)
    if m:
        try:
            year = int(m.group(1))
            month = int(m.group(2))
            if 1 <= month <= 12:
                return year, month
        except Exception:
            pass
    # fallback: patterns like 2018_4 or 2018-04
    m2 = re.search(r'(\d{4})[_\-]?(\d{1,2})', base)
    if m2:
        try:
            year = int(m2.group(1))
            month = int(m2.group(2))
            if 1 <= month <= 12:
                return year, month
        except Exception:
            pass
    return None, None


# -------------------------
# Extent computation: values < 0
# -------------------------
def compute_negative_extent(fn: str) -> Tuple[float, float]:
    """
    Compute extent (area) of pixels where raster value < 0.
    Returns (area_value, pixel_area) where:
      - area_value = number_of_pixels_where_value<0 * pixel_area
      - pixel_area = abs(transform.a * transform.e) (map units^2 per pixel)
    Note: does NOT reproject. If raster CRS is geographic, pixel_area will be in degree^2.
    """
    with rasterio.open(fn) as src:
        arr = src.read(1, masked=True)
        # handle masked arrays safely
        try:
            valid_mask = ~arr.mask
        except Exception:
            valid_mask = np.ones(arr.shape, dtype=bool)

        mask_neg = (arr < 0) & valid_mask
        count = int(mask_neg.sum())

        tr = src.transform
        pix_w = tr.a
        pix_h = tr.e
        pix_area = abs(pix_w * pix_h)

        area = count * pix_area
        return area, pix_area


# -------------------------
# File gathering + pivot
# -------------------------
def gather_files(root_or_files: Union[str, List[str]], pattern: str = '*.tif') -> List[str]:
    """
    If root_or_files is a folder path -> glob for pattern inside it (non-recursive).
    If it's a list -> return list of existing files.
    If it's a file -> return that file in a list.
    If it's a glob string -> expand it.
    """
    if isinstance(root_or_files, list):
        files = [f for f in root_or_files if os.path.isfile(f)]
        return sorted(files)
    if isinstance(root_or_files, str):
        if os.path.isdir(root_or_files):
            p = os.path.join(root_or_files, pattern)
            return sorted(glob.glob(p))
        if os.path.isfile(root_or_files):
            return [root_or_files]
        # allow a glob string as input (e.g. '/path/*SPI*.tif')
        if any(c in root_or_files for c in ['*','?','[']):
            return sorted(glob.glob(root_or_files))
    return []


def make_pivot_from_files(files: List[str],
                          year_min: int = None, year_max: int = None) -> pd.DataFrame:
    """
    Process list of files and return pivot dataframe:
      index = year, columns = month (1..12), values = area_in_m2 (or map units^2)
    """
    records = []
    for f in files:
        y, m = parse_filename(f)
        if y is None or m is None:
            # skip files that don't match the expected naming
            continue
        if year_min is not None and y < year_min:
            continue
        if year_max is not None and y > year_max:
            continue
        try:
            val, _ = compute_negative_extent(f)
            records.append({'year': y, 'month': m, 'value': val})
        except Exception as e:
            print(f"Warning: cannot read {f}: {e}")
            continue

    if not records:
        raise RuntimeError("No readable files / no matching values found.")

    df = pd.DataFrame(records)
    pivot = df.pivot_table(index='year', columns='month', values='value', aggfunc='first')
    pivot = pivot.sort_index().reindex(columns=range(1,13))
    return pivot


# -------------------------
# OLS forecast helper
# -------------------------
def forecast_ols_with_ci(series: pd.Series, horizon: int = 5, alpha: float = 0.05):
    """
    Fit OLS (value ~ year) to series (indexed by integer years).
    Returns:
      - res: fitted statsmodels RegressionResults (or None)
      - df_forecast: DataFrame indexed by future_years with columns ['mean','mean_ci_lower','mean_ci_upper']
      - future_years: numpy array
    """
    y = series.dropna()
    if y.shape[0] < 2:
        return None, None, None
    X = sm.add_constant(y.index.astype(float))
    model = sm.OLS(y.values.astype(float), X)
    res = model.fit()
    future_years = np.arange(y.index.max() + 1, y.index.max() + 1 + horizon)
    Xp = sm.add_constant(future_years.astype(float))
    pred = res.get_prediction(Xp)
    pf = pred.summary_frame(alpha=alpha)  # contains mean, mean_ci_lower, mean_ci_upper
    df_forecast = pd.DataFrame({
        'mean': pf['mean'].values,
        'mean_ci_lower': pf['mean_ci_lower'].values,
        'mean_ci_upper': pf['mean_ci_upper'].values
    }, index=future_years)
    return res, df_forecast, future_years


# -------------------------
# Plotting (3x4 with OLS forecasts)
# -------------------------
def plot_monthly_trends(df_pivot: pd.DataFrame,
                        outpath: str = None,
                        figsize=(16,12),
                        show=True,
                        horizon: int = 5,
                        alpha: float = 0.05):
    """
    Plot the 12 monthly panels showing yearly area (where value<0) and OLS 5-year forecast.
    The dataframe input should be in m^2 (map units^2). The function converts to km^2 for plotting.
    """
    months = list(range(1,13))
    month_names = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    fig, axes = plt.subplots(3,4, figsize=figsize, constrained_layout=False)
    axes = axes.flatten()

    # convert to km^2 for plotting
    df_plot = df_pivot / 1e6
    y_label = 'Area (km²) where value < 0'

    for i, month in enumerate(months):
        ax = axes[i]
        series = df_plot.get(month)
        ax.set_title(month_names[i])
        if series is None or series.dropna().empty:
            ax.text(0.5, 0.5, 'no data', ha='center', va='center')
            continue

        s = series.dropna()
        xs = s.index.values.astype(float)
        ys = s.values.astype(float)

        # plot observed
        ax.plot(xs, ys, marker='o', linestyle='-')

        # OLS forecast + CI
        res, df_forecast, future_years = forecast_ols_with_ci(s, horizon=horizon, alpha=alpha)
        if res is not None:
            try:
                intercept = float(res.params[0])
                slope = float(res.params[1])
            except Exception:
                slope, intercept = np.polyfit(xs, ys, 1)

            x_line = np.linspace(xs.min(), future_years.max(), 100)
            y_line = intercept + slope * x_line
            ax.plot(x_line, y_line, linestyle='--', linewidth=1.2)

            # plot predicted mean values for future years and shaded CI
            ax.plot(future_years, df_forecast['mean'].values, linestyle='--', marker='s', markersize=4)
            ax.fill_between(future_years,
                            df_forecast['mean_ci_lower'].values,
                            df_forecast['mean_ci_upper'].values,
                            alpha=0.25)

            # annotate slope and p-value
            pval = None
            try:
                pval = float(res.pvalues[1])
            except Exception:
                pval = None
            slope_text = f"slope={slope:.3f} /yr"
            if pval is not None:
                slope_text += f" (p={pval:.3f})"
            ax.text(0.02, 0.95, slope_text, transform=ax.transAxes, fontsize=8, va='top')
        else:
            # fallback draw regression across observed only
            if len(xs) >= 2:
                slope, intercept = np.polyfit(xs, ys, 1)
                x_line = np.linspace(xs.min(), xs.max(), 100)
                y_line = slope * x_line + intercept
                ax.plot(x_line, y_line, linestyle='--', linewidth=1.0)

        ax.set_xlabel('Year')
        ax.set_ylabel(y_label)
        ax.grid(True)

        # xticks include future years if forecast present
        if res is not None:
            xticks = np.concatenate([xs, future_years])
        else:
            xticks = xs
        ax.set_xticks(xticks)
        ax.set_xticklabels([str(int(x)) for x in xticks], rotation=45, fontsize=8)

        # no legend as requested

    # tidy up
    for j in range(len(months), len(axes)):
        try:
            fig.delaxes(axes[j])
        except Exception:
            pass

    fig.suptitle(f'Time series of area where value < 0 by month (OLS {horizon}-yr forecast)', fontsize=14)
    fig.tight_layout(rect=[0,0.03,1,0.96])

    if outpath:
        fig.savefig(outpath, dpi=200)
        print(f"Saved figure to: {outpath}")
    if show:
        plt.show()
    plt.close(fig)


# -------------------------
# Convenience runner
# -------------------------
def process_and_plot(root_or_files: Union[str, List[str]],
                     pattern: str = '*.tif',
                     year_min: int = None,
                     year_max: int = None,
                     outpath: str = None,
                     show: bool = True,
                     horizon: int = 5) -> pd.DataFrame:
    """
    Gather files, build pivot, plot monthly trends with forecasts.
    Returns pivot dataframe (area in m^2).
    """
    files = gather_files(root_or_files, pattern=pattern)
    if not files:
        raise RuntimeError("No files found. Check path or pattern.")
    pivot = make_pivot_from_files(files, year_min=year_min, year_max=year_max)
    plot_monthly_trends(pivot, outpath=outpath, show=show, horizon=horizon)
    return pivot


# -------------------------
# Example usage
# -------------------------
if __name__ == '__main__':
    # path that matches your example filenames
    root = '/mnt/drought-ita-share/archive/Italy/SPI/MCM/maps'
    # you might prefer a glob that includes subfolders by year/month, e.g.:
    pattern = os.path.join(root, '*', '*', '*', 'SPI1-MCM_*.tif')  # recursive glob by building path
    # or simply:
    # pattern = '/mnt/drought-ita-share/archive/Italy/SPI/MCM/maps/*/*/*/SPI1-MCM_*.tif'

    # output
    # out_png = '/tmp/spi_negative_extent_monthly_trends.png'
    os.makedirs(os.path.dirname(out_png), exist_ok=True)

    # gather by providing the glob directly:
    pivot_df = process_and_plot(pattern, pattern=pattern, outpath=None, show=True, horizon=5)
    # pivot_df contains area in map units^2 (rows=year, cols=month)






# %%


import os
import glob
import re
from typing import List, Tuple, Union, Optional

import numpy as np
import pandas as pd
import rasterio
import matplotlib.pyplot as plt

import statsmodels.api as sm

# -------------------------
# Filename parsing
# -------------------------
def parse_filename(fn: str) -> Tuple[Union[int,None], Union[int,None]]:
    """
    Extract (year, month) from filename.
    Handles patterns with YYYYMMDD (e.g. SPI1-MCM_20170630.tif) and falls back
    to patterns like ..._2018_04... if needed.
    """
    base = os.path.basename(fn)
    # prefer YYYYMMDD anywhere in filename
    m = re.search(r'(\d{4})(\d{2})(\d{2})', base)
    if m:
        try:
            year = int(m.group(1))
            month = int(m.group(2))
            if 1 <= month <= 12:
                return year, month
        except Exception:
            pass
    # fallback: patterns like 2018_4 or 2018-04
    m2 = re.search(r'(\d{4})[_\-]?(\d{1,2})', base)
    if m2:
        try:
            year = int(m2.group(1))
            month = int(m2.group(2))
            if 1 <= month <= 12:
                return year, month
        except Exception:
            pass
    return None, None


# -------------------------
# Extent computation: count pixels < 0 with optional crop
# -------------------------
def compute_negative_count(fn: str, crop: Optional[Tuple[int,int,int,int]] = None) -> int:
    """
    Count number of pixels where raster value < 0.
    If crop is provided, it must be (row_start, row_stop, col_start, col_stop)
    and the array is cropped before counting.

    Returns:
      - count: integer number of pixels where value < 0 inside (cropped) array.

    Notes:
    - This function returns pixel counts only (no area calculation).
    - If crop yields an empty slice, raises ValueError.
    """
    with rasterio.open(fn) as src:
        arr = src.read(1, masked=True)  # masked array

        # apply crop in pixel coordinates if requested
        if crop is not None:
            r0, r1, c0, c1 = crop
            # clamp to array bounds
            r0_clamped = max(0, r0)
            c0_clamped = max(0, c0)
            r1_clamped = min(arr.shape[0], r1)
            c1_clamped = min(arr.shape[1], c1)
            if r0_clamped >= r1_clamped or c0_clamped >= c1_clamped:
                raise ValueError(f"Crop {crop} outside array bounds {arr.shape} or empty after clamping.")
            arr = arr[r0_clamped:r1_clamped, c0_clamped:c1_clamped]

        if arr.size == 0:
            raise ValueError("Cropped array is empty.")

        # handle masked arrays safely
        try:
            valid_mask = ~arr.mask
        except Exception:
            valid_mask = np.ones(arr.shape, dtype=bool)

        mask_neg = (arr < 0) & valid_mask
        count = int(mask_neg.sum())
        return count


# -------------------------
# File gathering + pivot
# -------------------------
def gather_files(root_or_files: Union[str, List[str]], pattern: str = '*.tif') -> List[str]:
    """
    If root_or_files is a folder path -> glob for pattern inside it (non-recursive).
    If it's a list -> return list of existing files.
    If it's a file -> return that file in a list.
    If it's a glob string -> expand it.
    """
    if isinstance(root_or_files, list):
        files = [f for f in root_or_files if os.path.isfile(f)]
        return sorted(files)
    if isinstance(root_or_files, str):
        if os.path.isdir(root_or_files):
            p = os.path.join(root_or_files, pattern)
            return sorted(glob.glob(p))
        if os.path.isfile(root_or_files):
            return [root_or_files]
        # allow a glob string as input (e.g. '/path/*SPI*.tif')
        if any(c in root_or_files for c in ['*','?','[']):
            return sorted(glob.glob(root_or_files))
    return []


def make_pivot_from_files(files: List[str],
                          crop: Optional[Tuple[int,int,int,int]] = None,
                          year_min: int = None,
                          year_max: int = None) -> pd.DataFrame:
    """
    Process list of files and return pivot dataframe:
      index = year, columns = month (1..12), values = pixel counts (where value < 0)
    Accepts optional `crop` (row_start,row_stop,col_start,col_stop) applied to every raster.
    """
    records = []
    for f in files:
        y, m = parse_filename(f)
        if y is None or m is None:
            # skip files that don't match the expected naming
            continue
        if year_min is not None and y < year_min:
            continue
        if year_max is not None and y > year_max:
            continue
        try:
            val = compute_negative_count(f, crop=crop)
            records.append({'year': y, 'month': m, 'value': val})
        except ValueError as ve:
            # crop produced empty array or was outside bounds -> skip this file but warn
            print(f"Warning: skipping {f}: {ve}")
            continue
        except Exception as e:
            print(f"Warning: cannot read {f}: {e}")
            continue

    if not records:
        raise RuntimeError("No readable files / no matching values found.")

    df = pd.DataFrame(records)
    pivot = df.pivot_table(index='year', columns='month', values='value', aggfunc='first')
    pivot = pivot.sort_index().reindex(columns=range(1,13))
    return pivot


# -------------------------
# OLS forecast helper (unchanged)
# -------------------------
def forecast_ols_with_ci(series: pd.Series, horizon: int = 5, alpha: float = 0.05):
    """
    Fit OLS (value ~ year) to series (indexed by integer years).
    Returns:
      - res: fitted statsmodels RegressionResults (or None)
      - df_forecast: DataFrame indexed by future_years with columns ['mean','mean_ci_lower','mean_ci_upper']
      - future_years: numpy array
    """
    y = series.dropna()
    if y.shape[0] < 2:
        return None, None, None
    X = sm.add_constant(y.index.astype(float))
    model = sm.OLS(y.values.astype(float), X)
    res = model.fit()
    future_years = np.arange(y.index.max() + 1, y.index.max() + 1 + horizon)
    Xp = sm.add_constant(future_years.astype(float))
    pred = res.get_prediction(Xp)
    pf = pred.summary_frame(alpha=alpha)  # contains mean, mean_ci_lower, mean_ci_upper
    df_forecast = pd.DataFrame({
        'mean': pf['mean'].values,
        'mean_ci_lower': pf['mean_ci_lower'].values,
        'mean_ci_upper': pf['mean_ci_upper'].values
    }, index=future_years)
    return res, df_forecast, future_years


# -------------------------
# Plotting (3x4 with OLS forecasts) — now pixel counts
# -------------------------
def plot_monthly_trends(df_pivot: pd.DataFrame,
                        outpath: str = None,
                        figsize=(16,12),
                        show=True,
                        horizon: int = 5,
                        alpha: float = 0.05):
    """
    Plot the 12 monthly panels showing yearly pixel counts (where value<0) and OLS forecast.
    The dataframe input should contain pixel counts (integers).
    """
    months = list(range(1,13))
    month_names = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    fig, axes = plt.subplots(3,4, figsize=figsize, constrained_layout=False)
    axes = axes.flatten()

    y_label = 'Pixel count where value < 0'

    for i, month in enumerate(months):
        ax = axes[i]
        series = df_pivot.get(month)
        ax.set_title(month_names[i])
        if series is None or series.dropna().empty:
            ax.text(0.5, 0.5, 'no data', ha='center', va='center')
            continue

        s = series.dropna()
        xs = s.index.values.astype(float)
        ys = s.values.astype(float)

        # plot observed
        ax.plot(xs, ys, marker='o', linestyle='-')

        # OLS forecast + CI
        res, df_forecast, future_years = forecast_ols_with_ci(s, horizon=horizon, alpha=alpha)
        if res is not None:
            try:
                intercept = float(res.params[0])
                slope = float(res.params[1])
            except Exception:
                slope, intercept = np.polyfit(xs, ys, 1)

            x_line = np.linspace(xs.min(), future_years.max(), 100)
            y_line = intercept + slope * x_line
            ax.plot(x_line, y_line, linestyle='--', linewidth=1.2)

            # plot predicted mean values for future years and shaded CI
            ax.plot(future_years, df_forecast['mean'].values, linestyle='--', marker='s', markersize=4)
            ax.fill_between(future_years,
                            df_forecast['mean_ci_lower'].values,
                            df_forecast['mean_ci_upper'].values,
                            alpha=0.25)

            # annotate slope and p-value
            pval = None
            try:
                pval = float(res.pvalues[1])
            except Exception:
                pval = None
            slope_text = f"slope={slope:.3f} /yr"
            if pval is not None:
                slope_text += f" (p={pval:.3f})"
            ax.text(0.02, 0.95, slope_text, transform=ax.transAxes, fontsize=8, va='top')
        else:
            # fallback draw regression across observed only
            if len(xs) >= 2:
                slope, intercept = np.polyfit(xs, ys, 1)
                x_line = np.linspace(xs.min(), xs.max(), 100)
                y_line = slope * x_line + intercept
                ax.plot(x_line, y_line, linestyle='--', linewidth=1.0)

        ax.set_xlabel('Year')
        ax.set_ylabel(y_label)
        ax.grid(True)

        # xticks include future years if forecast present
        if res is not None:
            xticks = np.concatenate([xs, future_years])
        else:
            xticks = xs
        ax.set_xticks(xticks)
        ax.set_xticklabels([str(int(x)) for x in xticks], rotation=45, fontsize=8)

        # no legend

    # tidy up
    for j in range(len(months), len(axes)):
        try:
            fig.delaxes(axes[j])
        except Exception:
            pass

    fig.suptitle(f'SPI-1 Sardegna: Time series of pixel counts where value < 0 by month (OLS {horizon}-yr forecast)', fontsize=14)
    fig.tight_layout(rect=[0,0.03,1,0.96])

    if outpath:
        fig.savefig(outpath, dpi=200)
        print(f"Saved figure to: {outpath}")
    if show:
        plt.show()
    plt.close(fig)


# -------------------------
# Convenience runner (accepts crop)
# -------------------------
def process_and_plot(root_or_files: Union[str, List[str]],
                     pattern: str = '*.tif',
                     crop: Optional[Tuple[int,int,int,int]] = None,
                     year_min: int = None,
                     year_max: int = None,
                     outpath: str = None,
                     show: bool = True,
                     horizon: int = 5) -> pd.DataFrame:
    """
    Gather files, build pivot (optionally cropping each raster), plot monthly trends with forecasts.
    Returns pivot dataframe (pixel counts).
    """
    files = gather_files(root_or_files, pattern=pattern)
    if not files:
        raise RuntimeError("No files found. Check path or pattern.")
    pivot = make_pivot_from_files(files, crop=crop, year_min=year_min, year_max=year_max)
    plot_monthly_trends(pivot, outpath=outpath, show=show, horizon=horizon)
    return pivot


# -------------------------
# Example usage
# -------------------------
if __name__ == '__main__':
    # path that matches your example filenames
    root = '/mnt/drought-ita-share/archive/Italy/SPI/MCM/maps'
    # glob to include subfolders (year/month/day)
    pattern = os.path.join(root, '*', '*', '*', 'SPI1-MCM_*.tif')

    # output
    # out_png = '/tmp/spi_negative_count_monthly_trends_cropped.png'
    # os.makedirs(os.path.dirname(out_png), exist_ok=True)

    # define crop exactly as you requested: arr[600:900, 200:500]
    mycrop = (600, 900, 200, 500)  # (row_start, row_stop, col_start, col_stop)

    # run using the glob string as input
    pivot_df = process_and_plot(pattern, pattern=pattern, crop=mycrop, outpath=out_png, show=True, horizon=5)
    # pivot_df contains pixel counts (rows=year, cols=month)


# %%
