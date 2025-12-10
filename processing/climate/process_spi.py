

#%% imports
 
import os
import numpy as np
from geospatial_tools import geotools as gt
import rasterio as rio
from rasterio.merge import merge
import geopandas as gpd 
from rasterio.mask import mask as riomask
import multiprocessing as mp
import time
import boto3
import os
import subprocess

from settings import HOME, DATAPATH, TILES_DIR

#%% inputs

# DATAPATH = '/home/sadc/share/project/sadc/processing/data/raw/spi'
CORES = 48

months_aggregation = [1, 3, 6] #, 12]
years = list(range(2018, 2025))
months = list(range(1, 13))
clim_tile_nums = [2, 4, 5]
# tiles to clip the data on 
tiles = os.listdir(TILES_DIR)
tiles = [tile for tile in tiles if os.path.isdir(os.path.join(TILES_DIR, tile))]

Raster = gt.Raster()


#%% dowload data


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
    
    
    try:
        subprocess.run(["bash", sh_file], check=True)
    except subprocess.CalledProcessError as e:
        pass


sh_file = f'{HOME}/ethiopia-chirps/processing/climate/download_spi.sh'
download_spi(sh_file)




#%% clip the merged file to each African tile and save it in the proper month folder
# then delete the input merged africa file 


def clip_to_tiles(aggr, year, month, tile: str, tile_df: gpd.GeoDataFrame):

    interpol = 'bilinear'
    base_folderpath = os.path.join(DATAPATH, 'drought', 'spi', str(aggr), str(year), f'{month:02}')
    day_of_interest = os.listdir(base_folderpath)[-1]
    folderpath = os.path.join(base_folderpath, day_of_interest)
    big_tile_file = os.path.join(folderpath, f'CHIRPS2-SPI{aggr}_{year}{month:02}{day_of_interest}_tile4.tif')
    out_folder = os.path.join(TILES_DIR, tile, 'climate', f'{year}_{month}')
    os.makedirs(out_folder, exist_ok=True)
    wgs_file = os.path.join(out_folder, f'spi_{aggr}m_wgs.tif')
    reproj_out_file = os.path.join(out_folder, f'spi_{aggr}m_{interpol}_epsg20137.tif')

    if not os.path.exists(reproj_out_file):

        # clip and reproject
        tile_geom = tile_df[tile_df['id_sorted'] == int(tile[5:])].geometry.values[0]
        # buffer
        tile_geom = tile_geom.buffer(0.25)
        with rio.open(big_tile_file) as src:
            out_image, out_transform = riomask(src, [tile_geom], crop = True)
            out_meta = src.meta.copy()
            out_meta.update({
                'height': out_image.shape[1],
                'width': out_image.shape[2],
                'transform': out_transform
            })
            with rio.open(wgs_file, 'w', **out_meta) as dst:
                dst.write(out_image)
        
        # reference_file_wgs = os.path.join(TILES_DIR, tile, 'dem', 'dem_wgs.tif')
        reference_file = os.path.join(TILES_DIR, tile, 'dem', 'dem_500m_20137.tif')
        with rio.open(reference_file) as ref:
            bounds = ref.bounds  # Extract bounds (left, bottom, right, top)
            xres = ref.transform[0]  # Pixel width
            yres = ref.transform[4]  # Pixel height
            working_crs = 'EPSG:20137'  # Target CRS

        # Use gdalwarp to reproject and match the bounds and resolution of the reference file
        os.system(
            f'gdalwarp -t_srs {working_crs} -te {bounds.left} {bounds.bottom} {bounds.right} {bounds.top} '
            f'-tr {xres} {yres} -r {interpol} -of GTiff '
            f'-co COMPRESS=LZW -co TILED=YES -co BLOCKXSIZE=256 -co BLOCKYSIZE=256 '
            f'{wgs_file} {reproj_out_file}'
        )

        time.sleep(2)
        os.remove(wgs_file)
        # os.remove(temp_merged_file)
    else:
        print(f'File {reproj_out_file} already exists')




with mp.Pool(CORES) as p:
    # open the tiles already in WGS 84
    tile_df = gpd.read_file(os.path.join(DATAPATH, 'aoi', 'grid_clean.geojsonl.json'), driver='GeoJSONSeq').to_crs('EPSG:4326') 
    # use all the cores to clip the data
    p.starmap(clip_to_tiles, [(aggr, year, month, tile, tile_df) for aggr in months_aggregation
                                                                for year in years
                                                                for month in months
                                                                for tile in tiles
                                                               ])


#%% check file existance

for aggr in months_aggregation:
    for year in years:
        for month in months:
            for tile in tiles:
                # base_folderpath = os.path.join(DATAPATH, str(aggr), str(year), f'{month:02}')
                # day_of_interest = os.listdir(base_folderpath)[-1]
                out_folder = os.path.join(TILES_DIR, tile, 'climate', f'{year}_{month}')
                reproj_out_file = os.path.join(out_folder, f'spi_{aggr}m_epsg20137.tif')
                if not os.path.exists(reproj_out_file):
                    print(f'File {reproj_out_file} does not exist')


#%%

