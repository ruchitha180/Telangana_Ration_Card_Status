
import pandas as pd
from pathlib import Path

# Dataset location
file_path = Path("dataset/fpshop-card-status_2018.csv")

# Check whether the file exists
if not file_path.exists():
    print("ERROR: Dataset file not found!")
else:
    # Read CSV
    df = pd.read_csv(file_path)

    print("\n========== DATASET SUCCESSFULLY LOADED ==========")

    print("\nTotal records:", len(df))
    print("Total columns:", len(df.columns))

    print("\nDistricts:", df["distName"].nunique())
    print("FPS shops:", df["shopNo"].nunique())

    print("\nAvailable months:")
    print(sorted(df["month"].unique()))

    print("\nAvailable years:")
    print(sorted(df["year"].unique()))

    print("\nDistrict-wise ration card statistics:")
    district_data = df.groupby("distName")["totalRcs"].sum()
    print(district_data.head(10))

    print("\nAAY and PHH statistics:")
    print("AAY cards:", df["rcNfsaAay"].sum())
    print("PHH cards:", df["rcNfsaPhh"].sum())

    print("\nFirst 5 records:")
    print(df.head())

    print("\n==============================================")
