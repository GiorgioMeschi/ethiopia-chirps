#!/bin/bash
for year in {2018..2024}; do #
    for TS in 1 3 6; do
        aws s3 cp s3://edogdo/store/spi/chirps2/spi/spi${TS}/${year}/ \
            /home/sadc/share/project/ethiopia/data/drought/spi/${TS}/${year}/ \
            --recursive \
            --exclude "*" \
            --include "*CHIRPS2-SPI${TS}_*_tile4.tif" \
            
    done
done
