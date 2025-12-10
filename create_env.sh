#!/bin/bash

BASEP=/home/sadc/share/project/ethiopia

# Exit on error
set -e

echo "🔧 Creating conda environment with Python 3.12.1 and GDAL..."
conda create --prefix $BASEP/.venv/ python=3.12.1 gdal -y

echo "🔁 Activating the new conda environment..."
# Ensure conda.sh is sourced
source /home/sadc/share/miniconda3/miniconda3/etc/profile.d/conda.sh 
conda activate $BASEP/.venv

echo "📦 Installing ipykernel..."
pip install ipykernel

# Prompt for Annual_Wildfire_Susceptibility installation
read -p "👉 Do you want to install 'Annual_Wildfire_Susceptibility'? (y/n): " install_aws
if [[ "$install_aws" =~ ^[Yy]$ ]]; then
    echo "📥 Installing Annual_Wildfire_Susceptibility..."
    python -m pip install --no-cache-dir -U git+https://github.com/GiorgioMeschi/Annual_Wildfire_Susceptibility.git
    pip install numpy==1.26
fi

# Prompt for geospatial_tools installation
read -p "👉 Do you want to install 'geospatial_tools'? (y/n): " install_tools
if [[ "$install_tools" =~ ^[Yy]$ ]]; then
    echo "📥 Installing geospatial_tools..."
    python -m pip install --no-cache-dir -U git+https://github.com/GiorgioMeschi/geospatial_tools
    pip install numpy==1.26
fi

echo "Setup complete"