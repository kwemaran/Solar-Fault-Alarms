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

For the meter replay, also download the site's 15-minute revenue meter file (average AC power in kW):

```bash
curl -fL https://oedi-data-lake.s3.amazonaws.com/pvdaq/2023-solar-data-prize/2107_OEDI/data/2107_meter_15m_data.csv -o data/california/meter.csv
```

Run `notebooks/meter_replay.ipynb` top to bottom after downloading all three files. It uses the tracked 2019 neighbor alarm log from the California validation.

## Seven-year California replay

In addition to the original electrical and irradiance files above, download the four incremental files from the same DOE release directory:

```bash
base=https://oedi-data-lake.s3.amazonaws.com/pvdaq/2023-solar-data-prize/2107_OEDI/data
for file in 2107_electrical_data_2024 2107_electrical_data_2025 2107_irradiance_data_2024 2107_irradiance_15m_data_2025
do
    curl -fL "$base/$file.csv" -o "data/california/$file.csv"
done
python -m src.field_years
```

The incremental filenames identify releases. Their measurement dates overlap. The loader converts the newer UTC irradiance series to plant local time, discards ambiguous repeated fall-back timestamps in that series, and gives earlier releases priority at each interval and channel. A quarter-hour average requires three five-minute samples. On days in the incremental files with observations exclusively on the quarter-hour grid, the loader uses the native quarter-hour values. A sparse five-minute day can resemble a native quarter-hour day. Exposure and data completeness vary by year.

## Graz twin-plant test

Source: Hannes Bradl, Katharina Hofer-Schmitz, Pasquale Grippa and Gernot Hofer, [FHC Twin-Plant Photovoltaic Anomaly Detection Dataset](https://doi.org/10.5281/zenodo.18979877), CC BY 4.0. Use this pinned release; the loader checks both published file hashes.

```bash
mkdir -p data/graz
for file in train test; do
    curl -fL "https://zenodo.org/api/records/18979877/files/$file.csv/content" -o "data/graz/$file.csv"
done
python -m src.graz
```

## Pilot audit examples

Use the original California electrical file above. Download all eleven PVDAQ site 2105 inverter exports and the site metadata under `data/hawaii/`:

```bash
mkdir -p data/hawaii
base=https://oedi-data-lake.s3.amazonaws.com/pvdaq/2023-solar-data-prize/2105_OEDI
for id in 01 02 03 04 05 06 07 08 09 10 11; do
    file="2105_inv${id}_data.csv"
    curl -fL "$base/data/$file" -o "data/hawaii/$file"
done
curl -fL "$base/metadata/2105_system_metadata.json" -o data/hawaii/2105_system_metadata.json
python -m src.pilot_examples
```

The public examples use January 2020 as calibration and February 2020 for replay. Maui samples are assigned to five-minute interval ends, requiring consecutive samples and three distinct slots per quarter hour. This conversion is a hypothesis; the capacity conflict is recorded in the output. Raw source files and intermediate site exports stay under data/.

## Persistent-loss replay

After downloading the California electrical file and all eleven Maui inverter files as described above, run `python -m src.persistent` from the repository root. Outputs go to `results/persistent/`. The experiment uses dimensionless ratios throughout so it can include Maui without converting unresolved channel scales into claimed energy losses.
