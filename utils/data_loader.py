"""
Data loader utilities for reading and preparing product data
"""

import pandas as pd
import logging
from typing import Dict, List, Any
from pathlib import Path

logger = logging.getLogger(__name__)


class ProductDataLoader:
    """Load and prepare product data from Excel file"""
    
    def __init__(self, excel_path: str = "AgenticAI_ItemAttributes.xlsx"):
        self.excel_path = Path(excel_path)
        self.df = None
        
    def load_data(self) -> pd.DataFrame:
        """Load Excel file into DataFrame"""
        logger.info(f"Loading data from {self.excel_path}")
        
        if not self.excel_path.exists():
            raise FileNotFoundError(f"Excel file not found: {self.excel_path}")
        
        self.df = pd.read_excel(self.excel_path)
        logger.info(f"Loaded {len(self.df)} items from {len(self.df['productline'].unique())} product lines")
        
        return self.df
    
    def get_product_line_summary(self) -> pd.DataFrame:
        """Get summary statistics by product line"""
        if self.df is None:
            self.load_data()
        
        summary = self.df.groupby(['productline', 'ProductLineDesc']).agg({
            'itemcode': 'count',
            'primaryvendorno': lambda x: x.notna().sum()
        }).reset_index()
        
        summary.columns = ['ProductLine', 'ProductLineDesc', 'ItemCount', 'ItemsWithVendor']
        summary = summary.sort_values('ItemCount', ascending=False)
        
        return summary
    
    def group_by_product_line(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Group items by product line and return as dictionary.
        
        Returns:
            Dictionary mapping product_line_code to list of items
        """
        if self.df is None:
            self.load_data()
        
        grouped = {}
        for (pl_code, pl_desc), group_df in self.df.groupby(['productline', 'ProductLineDesc']):
            key = f"{pl_code}_{pl_desc.replace(' ', '_')}"
            items = group_df.to_dict('records')
            grouped[key] = {
                'product_line_code': pl_code,
                'product_line_desc': pl_desc,
                'item_count': len(items),
                'items': items
            }
        
        logger.info(f"Grouped items into {len(grouped)} product lines")
        return grouped
    
    def get_sample_data(
        self,
        product_lines: List[int] = None,
        items_per_line: int = 10
    ) -> pd.DataFrame:
        """
        Get sample data for testing.
        
        Args:
            product_lines: List of product line codes to include (None = top 3)
            items_per_line: Number of items per product line
        
        Returns:
            DataFrame with sample items
        """
        if self.df is None:
            self.load_data()
        
        if product_lines is None:
            # Get top 3 product lines by item count
            top_lines = self.df.groupby('productline').size().nlargest(3).index.tolist()
            product_lines = top_lines
        
        sample_dfs = []
        for pl_code in product_lines:
            pl_data = self.df[self.df['productline'] == pl_code].head(items_per_line)
            sample_dfs.append(pl_data)
        
        sample_df = pd.concat(sample_dfs, ignore_index=True)
        logger.info(f"Created sample dataset: {len(sample_df)} items from {len(product_lines)} product lines")
        
        return sample_df
    
    def get_product_line_items(self, product_line_code: int) -> List[Dict[str, Any]]:
        """Get all items for a specific product line"""
        if self.df is None:
            self.load_data()
        
        pl_df = self.df[self.df['productline'] == product_line_code]
        return pl_df.to_dict('records')
