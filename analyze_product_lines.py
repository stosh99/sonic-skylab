import pandas as pd

# Read the Excel file
df = pd.read_excel('AgenticAI_ItemAttributes.xlsx')

# Analyze product lines
print("=" * 80)
print("PRODUCT LINE ANALYSIS")
print("=" * 80)

# Group by product line
product_line_summary = df.groupby(['productline', 'ProductLineDesc']).agg({
    'itemcode': 'count',
    'Description': lambda x: list(x.head(3))  # Sample descriptions
}).reset_index()

product_line_summary.columns = ['ProductLineCode', 'ProductLineDesc', 'ItemCount', 'SampleDescriptions']
product_line_summary = product_line_summary.sort_values('ItemCount', ascending=False)

print(f"\nTotal Product Lines: {len(product_line_summary)}\n")

for idx, row in product_line_summary.iterrows():
    print(f"\n{'='*80}")
    print(f"Product Line: {row['ProductLineCode']} - {row['ProductLineDesc']}")
    print(f"Item Count: {row['ItemCount']}")
    print(f"\nSample Descriptions:")
    for i, desc in enumerate(row['SampleDescriptions'][:3], 1):
        desc_short = desc[:120] + "..." if len(desc) > 120 else desc
        print(f"  {i}. {desc_short}")

# Export to CSV for easier viewing
product_line_summary.to_csv('product_line_analysis.csv', index=False)
print(f"\n{'='*80}")
print("Analysis exported to: product_line_analysis.csv")
