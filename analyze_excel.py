import pandas as pd

# Read the Excel file
df = pd.read_excel('AgenticAI_ItemAttributes.xlsx')

# Display basic information
print("=" * 80)
print("EXCEL FILE ANALYSIS: AgenticAI_ItemAttributes.xlsx")
print("=" * 80)
print(f"\nTotal Rows: {len(df)}")
print(f"Total Columns: {len(df.columns)}")
print(f"\nColumn Names:")
for i, col in enumerate(df.columns, 1):
    print(f"  {i}. {col}")

print("\n" + "=" * 80)
print("DATA TYPES")
print("=" * 80)
print(df.dtypes)

print("\n" + "=" * 80)
print("FIRST 10 ROWS")
print("=" * 80)
pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 80)
print(df.head(10))

print("\n" + "=" * 80)
print("SUMMARY STATISTICS")
print("=" * 80)
print(df.describe(include='all'))

print("\n" + "=" * 80)
print("MISSING VALUES")
print("=" * 80)
print(df.isnull().sum())

print("\n" + "=" * 80)
print("UNIQUE VALUES IN KEY COLUMNS")
print("=" * 80)
for col in df.columns:
    unique_count = df[col].nunique()
    print(f"{col}: {unique_count} unique values")
    if unique_count <= 10:
        print(f"  Values: {df[col].unique().tolist()}")
