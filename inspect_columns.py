import pandas as pd

df = pd.read_excel("AgenticAI_ItemAttributes.xlsx")
print("Columns found in Excel file:")
for col in df.columns:
    print(f"- {col}")
