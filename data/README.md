# Download the data

Open [Solar Power Generation Data on Kaggle](https://www.kaggle.com/datasets/anikannal/solar-power-generation-data), choose Download, and extract the archive here. Keep the original filenames.

- Plant_1_Generation_Data.csv
- Plant_1_Weather_Sensor_Data.csv
- Plant_2_Generation_Data.csv
- Plant_2_Weather_Sensor_Data.csv

Git ignores everything in this directory except this guide.

## California validation

Download the original release for DOE PVDAQ Farm Solar Array (site 2107).
Run from the repository root. The electrical download is about 439 MB.

```bash
mkdir -p data/california
base=https://oedi-data-lake.s3.amazonaws.com/pvdaq/2023-solar-data-prize/2107_OEDI/data
curl -fL "$base/2107_electrical_data.csv" -o data/california/electrical.csv
curl -fL "$base/2107_irradiance_data.csv" -o data/california/irradiance.csv
```

[Dataset tutorial](https://solar-data-tools.readthedocs.io/en/v2.0.1/getting_started/notebooks/tutorial.html#data-loading) · [Sensor units and site metadata](https://oedi-data-lake.s3.amazonaws.com/pvdaq/2023-solar-data-prize/2107_OEDI/metadata/2107_system_metadata.json)

After downloading, open `notebooks/california_validation.ipynb` using the project environment and choose **Restart Kernel and Run All Cells**.
