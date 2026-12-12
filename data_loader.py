import pandas as pd

REQUIRED_COLUMNS = [
    "site_id", "name", "city", "province", "era", "era_start", "era_end",
    "site_type", "latitude", "longitude", "description", "source_url", "accessed_on",
]

def load_and_check(path="data/heritage_sites.csv"):
    df = pd.read_csv(path)
    problems = []

    # 1. Are all the columns there?
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        problems.append(f"Missing columns: {missing_cols}")
        return df, problems

    # 2. Are any required cells empty?
    for i, row in df.iterrows():
        for col in REQUIRED_COLUMNS:
            if pd.isna(row[col]) or str(row[col]).strip() == "":
                problems.append(f"Row {i + 2}: '{col}' is empty")

    # 3. Are any site IDs repeated?
    dupes = df[df["site_id"].duplicated(keep=False)]["site_id"].unique()
    for d in dupes:
        problems.append(f"Duplicate site_id: {d}")

    # 4. Are the coordinates inside Pakistan? (rough box)
    for i, row in df.iterrows():
        lat, lon = row["latitude"], row["longitude"]
        if not (23.5 <= lat <= 37.5 and 60.8 <= lon <= 77.9):
            problems.append(f"Row {i + 2}: coordinates {lat}, {lon} are outside Pakistan")

    return df, problems

if __name__ == "__main__":
    df, problems = load_and_check()
    print(f"Records checked: {len(df)}")
    if problems:
        print(f"Problems found: {len(problems)}")
        for p in problems:
            print(" -", p)
    else:
        print("No problems found.")