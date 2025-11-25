import pandas as pd
import csv

# Read the CSV file, ensuring itemcode is read as string
try:
    df = pd.read_csv('data/output/final_attributes.csv', dtype={'ItemCode': str}, encoding='utf-8')
except UnicodeDecodeError:
    print("UTF-8 failed, trying latin1...")
    df = pd.read_csv('data/output/final_attributes.csv', dtype={'ItemCode': str}, encoding='latin1')

# Function to format for Excel
def format_for_excel(val):
    if pd.isna(val):
        return val
    # Prepend =" and append " to force Excel to treat as string
    return f'="{val}"'

# Apply to itemcode column
df['ItemCode_Excel'] = df['ItemCode'].apply(format_for_excel)

# Reorder columns to put the Excel-friendly itemcode first
cols = list(df.columns)
cols.insert(0, cols.pop(cols.index('ItemCode_Excel')))
df = df[cols]

# Save to new CSV
output_path = 'data/output/final_attributes_excel_ready.csv'
df.to_csv(output_path, index=False)

print(f"Created {output_path}")
print("Open this file in Excel and the itemcodes will preserve leading zeros!")
