

import os
import numpy as np
from geospatial_tools import FF_tools as ff
from geospatial_tools import geotools as gt
import rasterio as rio
from rasterio.merge import merge
import geopandas as gpd 
from rasterio.mask import mask as riomask
from rasterio.windows import Window
import time
import json
import subprocess
# import boto3
import logging 
from datetime import timedelta
from settings import TILES_DIR, VS, DATAPATH, SPI_DATA
import scipy.ndimage as ndimage
import boto3

def download_spi(sh_file: str):

    def assume_role(role_arn: str, session_name: str, duration_seconds: int = 3600) -> dict:
        """
        Calls AWS STS to assume the given role and returns temporary credentials.
        """
        sts_client = boto3.client("sts")
        response = sts_client.assume_role(
            RoleArn=role_arn,
            RoleSessionName=session_name,
            DurationSeconds=duration_seconds
        )
        return response["Credentials"]

    # Parameters: adjust these as needed
    role_arn = "arn:aws:iam::730335439410:role/giorgios-s3-reader"
    session_name = "Accesso"

    # Step 1: Assume the role and retrieve temporary credentials
    credentials = assume_role(role_arn, session_name)
    
    # Step 2: Export credentials as environment variables (like your manual export commands)
    os.environ["AWS_ACCESS_KEY_ID"] = credentials["AccessKeyId"]
    os.environ["AWS_SECRET_ACCESS_KEY"] = credentials["SecretAccessKey"]
    os.environ["AWS_SESSION_TOKEN"] = credentials["SessionToken"]
    
    logging.info("Temporary credentials acquired and exported to environment variables.")
    
    try:
        subprocess.run(["bash", sh_file], check=True)
        logging.info("download.sh executed successfully.")
    except subprocess.CalledProcessError as e:
        logging.info(f"An error occurred while running download.sh: {e}")


# get raw files from the server for SPI and SPEI variables, check if they exist for that year_month, and return the path.

def get_spi1_rawfile(date): 
    aggr = 1
    year = date.strftime('%Y')
    month = date.strftime('%m')
    basep = f'{SPI_DATA}/{aggr}/{year}/{month}'
    try:
        day = os.listdir(basep)[-1]
    except:
        day = None
    name = f'CHIRPS3-SPI{aggr}_{year}{month}{day}_tile4.tif'
    path = f'{basep}/{day}/{name}'
    return path

def get_spi3_rawfile(date): 
    aggr = 3
    year = date.strftime('%Y')
    month = date.strftime('%m')
    basep = f'{SPI_DATA}/{aggr}/{year}/{month}'
    try:
        day = os.listdir(basep)[-1]
    except:
        day = None
    name = f'CHIRPS3-SPI{aggr}_{year}{month}{day}_tile4.tif'
    path = f'{basep}/{day}/{name}'
    return path

def get_spi6_rawfile(date): 
    aggr = 6
    year = date.strftime('%Y')
    month = date.strftime('%m')
    basep = f'{SPI_DATA}/{aggr}/{year}/{month}'
    try:
        day = os.listdir(basep)[-1]
    except:
        day = None
    name = f'CHIRPS3-SPI{aggr}_{year}{month}{day}_tile4.tif'
    path = f'{basep}/{day}/{name}'
    return path



def find_latest(path_fn, date):
    oldest_date = date - timedelta(days=90)
    current_date = date
    found = False
    while current_date > oldest_date:
        rawpath = path_fn(current_date)
        
        if os.path.isfile(rawpath):
            found = True
            break
        
        current_date = current_date - timedelta(days=15)
    if not found:
        raise ValueError('Could not find data')

    return rawpath, current_date


def clip_to_tiles(aggr, year: str, month: str, tile: str, 
                  tile_df: gpd.GeoDataFrame, current_year: str, current_month: str):

    '''
    clip data on server drought and resample it to 20m resolution.
    it works for SPI and SPEI vars.
    '''

    # folderpath changes depending on the variables
    basep = os.path.join(SPI_DATA, str(aggr), str(year), f'{month:02}')
    day = os.listdir(basep)[-1]
    name = f'CHIRPS3-SPI{aggr}_{year}{month:02}{day}_tile4.tif'
    path = f'{basep}/{day}/{name}'

    out_folder = os.path.join(TILES_DIR, tile, 'climate', f'{current_year}_{current_month}')
    os.makedirs(out_folder, exist_ok=True)
    wgs_file = os.path.join(out_folder, f'spi_{aggr}m_orig.tif')
    reproj_out_file = os.path.join(out_folder, f'spi_{aggr}m_bilinear_epsg20137.tif') # out filename

    # clean files if already existing
    if os.path.exists(wgs_file):
        os.remove(wgs_file)
    if os.path.exists(reproj_out_file):
        os.remove(reproj_out_file)

    # clip and reproject
    tile_geom = tile_df[tile_df['id_sorted'] == int(tile[5:])].geometry.values[0]
    # buffer 5 km in degrees
    tile_geom = tile_geom.buffer(0.05)
    
    with rio.open(path) as src:
        out_image, out_transform = riomask(src, [tile_geom], crop = True)
        out_meta = src.meta.copy()
        out_meta.update({
            'height': out_image.shape[1],
            'width': out_image.shape[2],
            'transform': out_transform
        })
        with rio.open(wgs_file, 'w', **out_meta) as dst:
            dst.write(out_image)
    
    reference_file = os.path.join(TILES_DIR, tile, 'dem', 'dem_500m_20137.tif')
    with rio.open(reference_file) as ref:
        bounds = ref.bounds  # Extract bounds (left, bottom, right, top)
        xres = ref.transform[0]  # Pixel width
        yres = ref.transform[4]  # Pixel height
        working_crs = 'EPSG:20137'  # Target CRS

    # Use gdalwarp to reproject and match the bounds and resolution of the reference file
    interpolation = 'bilinear'  # Interpolation method
    os.system(
        f'gdalwarp -t_srs {working_crs} -te {bounds.left} {bounds.bottom} {bounds.right} {bounds.top} '
        f'-tr {xres} {yres} -r {interpolation} -of GTiff '
        f'-co COMPRESS=LZW -co TILED=YES -co BLOCKXSIZE=256 -co BLOCKYSIZE=256 '
        f'{wgs_file} {reproj_out_file}'
    )

    time.sleep(2)
    os.remove(wgs_file)


def remove_borders(tiles, year, month):

    for tile in tiles:
        path = os.path.join(TILES_DIR, tile, 'susceptibility', VS, f'{year}_{month}', 'annual_maps', f'Annual_susc_{year}_{month}.tif')
        with rio.open(path) as src:
            width = src.width
            height = src.height

            # remove 8 pixels
            removing = 8
            window = Window(removing, removing, width - (removing*2), height - (removing*2) )

            # Read the data within the window
            data = src.read(1, window=window)
            profile = src.profile

            # Update the profile with new width, height, and transform
            profile.update({
                'height': data.shape[0],
                'width': data.shape[1],
                'transform': src.window_transform(window)
            })

        # Save the clipped tile (overwrite or to a new path)
        os.remove(path)
        with rio.open(path, 'w', **profile) as dst:
            dst.write(data, 1)


def merge_susc_tiles(tiles, year, month, outfolder):

    
    files_to_merge = [f"{TILES_DIR}/{tile}/susceptibility/{VS}/{year}_{month}/annual_maps/Annual_susc_{year}_{month}.tif"
                    for tile in tiles]

    outfile = os.path.join(outfolder, f'susc_{year}_{month}.tif')
    # out = ras.merge_rasters(outfile, np.nan, 'first', *files_to_merge)
    ras = [rio.open(i) for i in files_to_merge]
    arr, trans = merge(ras, nodata = np.nan, method = 'first')
    arr[np.isnan(arr)] = -1
    with rio.open(files_to_merge[0]) as src:
        out_meta = src.meta.copy()
        out_meta.update({
            'compress': 'lzw',
            'tiled': True,
            'blockxsize': 256,
            'blockysize': 256,
            'height': arr.shape[1],
            'width': arr.shape[2],
            'transform': trans,
        })
        with rio.open(outfile, 'w', **out_meta) as dst:
            dst.write(arr)
    
    return outfile


def categorize_susc(susc_path, treshold_file, outfolder):

    gtras = gt.Raster()
    
    thresholds = json.load(open(treshold_file))
    tr1, tr2 = thresholds['lv1'], thresholds['lv2']
    susc = gtras.read_1band(susc_path)
    susc_cl = gtras.categorize_raster(susc, [tr1, tr2], nodata = -1)
    # save
    os.makedirs(outfolder, exist_ok=True)
    file1 = os.path.basename(susc_path)
    out1 = f'{outfolder}/{file1}'
    gtras.save_raster_as(susc_cl, out1, reference_file = susc_path, dtype = np.int8(), nodata = 0)



def smooth_susc(folder_classified, year, month):

    basefile = f'{folder_classified}/susc_{year}_{month}.tif'
    outfile = basefile.replace('.tif', '_smoothed.tif')

    with rio.open(basefile) as src:
        arr = src.read(1)
        arr[np.isnan(arr)] = 0
        out_meta = src.meta.copy()
        out_meta.update({
            'compress': 'lzw',
            'tiled': True,
            'blockxsize': 256,
            'blockysize': 256,
        })
        # smooth
        arr_float = arr.astype(float)
        arr_smooth = ndimage.generic_filter(arr_float, np.nanmean, size=3, mode='nearest', cval=0)
        arr_smooth = np.rint(arr_smooth).astype(arr.dtype)
        with rio.open(outfile, 'w', **out_meta) as dst:
            dst.write(arr_smooth, 1)

    return outfile  # return the smoothed file



def generate_fuel_map(susc_path, veg_path, fuel12cl_path):
    gtras = gt.Raster()
    matrix = np.array([ [1, 4, 7, 10],
                        [2, 5, 8, 11],
                        [3, 6, 9, 12]])
    susc_cl = gtras.read_1band(susc_path)
    ft = gtras.read_1band(veg_path)
    hazard = gtras.contigency_matrix_on_array(susc_cl, ft, matrix, nodatax = 0, nodatay = 0)
    gtras.save_raster_as(hazard, fuel12cl_path,
                        reference_file = susc_path, dtype = np.int8(), nodata = 0)

    

def reproject_raster_as(in_file, out_file, reference_file, input_crs = 'EPSG:32632', working_crs = 'EPSG:4326'):

    with rio.open(reference_file) as ref:
        bounds = ref.bounds
        xres = ref.transform[0]  # Pixel width
        yres = ref.transform[4]  # Pixel height
        interpolation = 'near'

    # forse input output crs to avoind gdal internal errors
    os.system(
        f'gdalwarp -s_srs {input_crs} -t_srs {working_crs} -te {bounds.left} {bounds.bottom} {bounds.right} {bounds.top} '
        f'-tr {xres} {yres} -r {interpolation} -of GTiff '
        f'-co COMPRESS=LZW -co TILED=YES -co BLOCKXSIZE=256 -co BLOCKYSIZE=256 '
        f'{in_file} {out_file}'
    )


def write_risico_files(fuel12cl_path, slope_path, aspect_path, outfile, force_grid_file = None):
    # read fuel raster once
    with rio.open(fuel12cl_path, 'r') as src:
        values = src.read(1)
        transform = src.transform
        height, width = src.height, src.width

    if force_grid_file is None:
        # sample pixels avoiding fuel map nodata 
        rows, cols = np.indices((height, width))
        mask = values > 0
        rows = rows[mask]
        cols = cols[mask]
        lon, lat = transform * (cols, rows)
        hazard = values[rows, cols]
    else:
        # load file (skipping comment lines that start with '#')
        pts = np.loadtxt(force_grid_file, comments='#')
        file_lons = pts[:, 0]
        file_lats = pts[:, 1]

        # compute row/col for each lon/lat (assume raster CRS matches coords)
        with rio.open(fuel12cl_path, 'r') as src:
            rc = [src.index(x, y) for x, y in zip(file_lons, file_lats)]
        rows = np.array([r for r, c in rc], dtype=int)
        cols = np.array([c for r, c in rc], dtype=int)

        # sample hazard from the previously-read array (assumes indices valid)
        hazard = values[rows, cols]

        # write the original lon/lat from the file
        lon = file_lons
        lat = file_lats

    # read slope and aspect at those row/col indices
    with rio.open(slope_path) as src:
        slope_vals = src.read(1)
        slope = slope_vals[rows, cols]

    with rio.open(aspect_path) as src:
        aspect_vals = src.read(1)
        aspect = aspect_vals[rows, cols]

    # write output (same format/logic as before)
    with open(outfile, 'w') as ff:
        ff.write('# lon lat slope aspect veg_id \n')
        for i in range(len(hazard)):
            veg_id = hazard[i]
            if veg_id < 0:
                veg_id = 0
            new_line = f'{lon[i]:.5f} {lat[i]:.5f} {slope[i]:.2f} {aspect[i]:.2f} {veg_id}'
            ff.write(f'{new_line}\n')
