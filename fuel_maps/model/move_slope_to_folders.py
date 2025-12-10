

'''
move the slope already created from each tile to each tile folder to avoind the gdal bug when generating the slope
'''

from settings import TILES_DIR, DATAPATH, VS
import os

tiles = os.listdir(TILES_DIR)

for tile in tiles:
    print(tile)
    input_folder = f'{DATAPATH}/model/{VS}'
    input_path = os.path.join(input_folder, tile, 'slope.tif')
    out_path = os.path.join(TILES_DIR, tile, 'susceptibility', VS, 'slope.tif')
    # copy
    os.system(f'cp {input_path} {out_path}')

