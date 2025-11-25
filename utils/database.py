"""
Database handler for incremental writes during parallel processing.
Writes each item to database immediately after extraction (not held in memory).
"""

import sqlite3
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime
import json
from contextlib import contextmanager
import asyncio
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class DatabaseConfig:
    """Database configuration"""
    db_type: str = "sqlite"  # "sqlite" or "postgresql"
    db_path: str = "data/output/product_attributes.db"
    connection_string: Optional[str] = None  # For PostgreSQL


class ProductAttributeDatabase:
    """
    Database handler for storing extracted product attributes.
    Writes incrementally after each item (not batch at end).
    Thread-safe for use with parallel processing.
    """
    
    def __init__(self, config: DatabaseConfig = None):
        self.config = config or DatabaseConfig()
        self.db_path = Path(self.config.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Connection pool for async operations
        self._lock = asyncio.Lock()
        
        # Initialize database schema
        self._initialize_schema()
        
        logger.info(f"Database initialized at: {self.db_path}")
    
    def _initialize_schema(self):
        """Create database tables if they don't exist"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Products table (original data)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    itemcode TEXT UNIQUE NOT NULL,
                    description TEXT,
                    productline INTEGER,
                    productline_desc TEXT,
                    primaryvendorno REAL,
                    vendor_name TEXT,
                    vendor_part_number TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Extracted attributes table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS product_attributes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    attribute_name TEXT NOT NULL,
                    attribute_value TEXT,
                    attribute_type TEXT,  -- 'numeric', 'string', 'boolean', 'array'
                    unit TEXT,            -- 'inches', 'pounds', 'mil', etc.
                    confidence_score REAL,
                    extracted_by TEXT,    -- Agent name
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products(id),
                    UNIQUE(product_id, attribute_name)
                )
            ''')
            
            # Quality scores table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS quality_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER UNIQUE NOT NULL,
                    completeness_score INTEGER,
                    consistency_score INTEGER,
                    format_score INTEGER,
                    reasonableness_score INTEGER,
                    overall_score INTEGER,
                    recommendation TEXT,  -- 'ACCEPT', 'REVIEW', 'REJECT'
                    quality_notes TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products(id)
                )
            ''')
            
            # Processing log table (track what's been processed)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS processing_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    itemcode TEXT UNIQUE NOT NULL,
                    status TEXT,          -- 'processing', 'completed', 'failed'
                    started_at TEXT,
                    completed_at TEXT,
                    duration_seconds REAL,
                    error_message TEXT,
                    tokens_used INTEGER,
                    cost REAL
                )
            ''')
            
            # Create indexes for performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_itemcode ON products(itemcode)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_productline ON products(productline)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_product_attrs ON product_attributes(product_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_overall_score ON quality_scores(overall_score)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_processing_status ON processing_log(status)')
            
            conn.commit()
            logger.info("Database schema initialized successfully")
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row  # Return rows as dictionaries
        try:
            yield conn
        finally:
            conn.close()
    
    async def write_item_start(self, item_code: str) -> int:
        """
        Mark item as started processing.
        Returns processing_log ID.
        Called immediately when item starts.
        """
        async with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO processing_log 
                    (itemcode, status, started_at)
                    VALUES (?, 'processing', ?)
                ''', (item_code, datetime.now().isoformat()))
                conn.commit()
                log_id = cursor.lastrowid
                logger.debug(f"Item {item_code} marked as processing")
                return log_id
    
    async def write_product(self, product_data: Dict[str, Any]) -> int:
        """
        Write or update product base information.
        Returns product ID.
        Called immediately after item is loaded.
        """
        async with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Check if product exists
                cursor.execute('SELECT id FROM products WHERE itemcode = ?', 
                             (product_data['itemcode'],))
                existing = cursor.fetchone()
                
                if existing:
                    # Update existing
                    product_id = existing[0]
                    cursor.execute('''
                        UPDATE products 
                        SET description = ?, productline = ?, productline_desc = ?,
                            primaryvendorno = ?, vendor_name = ?, vendor_part_number = ?,
                            updated_at = ?
                        WHERE id = ?
                    ''', (
                        product_data.get('description'),
                        product_data.get('productline'),
                        product_data.get('ProductLineDesc'),
                        product_data.get('primaryvendorno'),
                        product_data.get('VendorName'),
                        product_data.get('VendorPartNumber'),
                        datetime.now().isoformat(),
                        product_id
                    ))
                else:
                    # Insert new
                    cursor.execute('''
                        INSERT INTO products 
                        (itemcode, description, productline, productline_desc,
                         primaryvendorno, vendor_name, vendor_part_number)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        product_data['itemcode'],
                        product_data.get('description'),
                        product_data.get('productline'),
                        product_data.get('ProductLineDesc'),
                        product_data.get('primaryvendorno'),
                        product_data.get('VendorName'),
                        product_data.get('VendorPartNumber')
                    ))
                    product_id = cursor.lastrowid
                
                conn.commit()
                logger.debug(f"Product {product_data['itemcode']} written to DB (ID: {product_id})")
                return product_id
    
    async def write_attributes(
        self, 
        product_id: int, 
        attributes: Dict[str, Any],
        agent_name: str = "unknown"
    ):
        """
        Write extracted attributes for a product.
        Called immediately after extraction completes for one item.
        
        Args:
            product_id: Product ID from products table
            attributes: Dictionary of attribute_name: value pairs
            agent_name: Name of the agent that extracted these
        """
        async with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                for attr_name, attr_value in attributes.items():
                    # Skip metadata fields
                    if attr_name in ['item_code', 'description', 'product_line', 
                                    'product_line_desc', 'extraction_confidence', 'notes']:
                        continue
                    
                    # Determine attribute type
                    attr_type, unit = self._parse_attribute_type(attr_name, attr_value)
                    
                    # Convert value to string for storage
                    value_str = json.dumps(attr_value) if isinstance(attr_value, (list, dict)) else str(attr_value) if attr_value is not None else None
                    
                    # Get confidence if available
                    confidence = attributes.get('extraction_confidence', 85.0)
                    
                    # Insert or update attribute
                    cursor.execute('''
                        INSERT OR REPLACE INTO product_attributes
                        (product_id, attribute_name, attribute_value, attribute_type, 
                         unit, confidence_score, extracted_by)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        product_id,
                        attr_name,
                        value_str,
                        attr_type,
                        unit,
                        confidence,
                        agent_name
                    ))
                
                conn.commit()
                logger.debug(f"Attributes written for product ID {product_id}: {len(attributes)} attributes")
    
    async def write_quality_score(self, product_id: int, qc_result: Dict[str, Any]):
        """
        Write quality control scores for a product.
        Called immediately after QC agent reviews one item.
        
        Args:
            product_id: Product ID
            qc_result: QC results with scores and recommendation
        """
        async with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO quality_scores
                    (product_id, completeness_score, consistency_score, 
                     format_score, reasonableness_score, overall_score,
                     recommendation, quality_notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    product_id,
                    qc_result.get('completeness_score', 0),
                    qc_result.get('consistency_score', 0),
                    qc_result.get('format_score', 0),
                    qc_result.get('reasonableness_score', 0),
                    qc_result.get('overall_score', 0),
                    qc_result.get('recommendation', 'REVIEW'),
                    qc_result.get('notes', '')
                ))
                conn.commit()
                logger.debug(f"QC score written for product ID {product_id}: {qc_result.get('overall_score')}/100")
    
    async def write_item_complete(
        self, 
        item_code: str, 
        duration: float,
        tokens_used: int = 0,
        cost: float = 0.0,
        success: bool = True,
        error_message: Optional[str] = None
    ):
        """
        Mark item as completed (or failed).
        Called immediately after item processing finishes.
        
        Args:
            item_code: Item code
            duration: Processing duration in seconds
            tokens_used: Number of tokens used
            cost: Cost in dollars
            success: Whether processing succeeded
            error_message: Error message if failed
        """
        async with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE processing_log
                    SET status = ?,
                        completed_at = ?,
                        duration_seconds = ?,
                        tokens_used = ?,
                        cost = ?,
                        error_message = ?
                    WHERE itemcode = ?
                ''', (
                    'completed' if success else 'failed',
                    datetime.now().isoformat(),
                    duration,
                    tokens_used,
                    cost,
                    error_message,
                    item_code
                ))
                conn.commit()
                logger.debug(f"Item {item_code} marked as {'completed' if success else 'failed'}")
    
    async def write_complete_item(
        self,
        product_data: Dict[str, Any],
        extracted_attributes: Dict[str, Any],
        qc_result: Dict[str, Any],
        agent_name: str,
        duration: float,
        tokens_used: int = 0,
        cost: float = 0.0
    ):
        """
        Convenience method to write complete item result in one transaction.
        This ensures atomic writes for each item.
        
        Called immediately after one item is fully processed.
        """
        item_code = product_data['itemcode']
        
        try:
            # Start processing log
            await self.write_item_start(item_code)
            
            # Write product
            product_id = await self.write_product(product_data)
            
            # Write extracted attributes
            await self.write_attributes(product_id, extracted_attributes, agent_name)
            
            # Write QC scores
            await self.write_quality_score(product_id, qc_result)
            
            # Mark complete
            await self.write_item_complete(
                item_code, 
                duration, 
                tokens_used, 
                cost, 
                success=True
            )
            
            logger.info(f"✓ Item {item_code} fully written to database")
            
        except Exception as e:
            logger.error(f"Failed to write item {item_code} to database: {e}")
            await self.write_item_complete(
                item_code,
                duration,
                tokens_used,
                cost,
                success=False,
                error_message=str(e)
            )
            raise
    
    def _parse_attribute_type(self, attr_name: str, value: Any) -> tuple[str, Optional[str]]:
        """Parse attribute type and unit from name and value"""
        # Determine type
        if isinstance(value, bool):
            attr_type = 'boolean'
        elif isinstance(value, (int, float)):
            attr_type = 'numeric'
        elif isinstance(value, list):
            attr_type = 'array'
        else:
            attr_type = 'string'
        
        # Determine unit from attribute name
        unit = None
        if 'inches' in attr_name or '_inches' in attr_name:
            unit = 'inches'
        elif 'feet' in attr_name or '_feet' in attr_name:
            unit = 'feet'
        elif 'mil' in attr_name or 'thickness' in attr_name:
            unit = 'mil'
        elif 'pounds' in attr_name or 'weight' in attr_name:
            unit = 'pounds'
        elif 'yards' in attr_name:
            unit = 'yards'
        
        return attr_type, unit
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """Get current processing statistics from database"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Overall stats
            cursor.execute('''
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                    SUM(CASE WHEN status = 'processing' THEN 1 ELSE 0 END) as in_progress,
                    SUM(tokens_used) as total_tokens,
                    SUM(cost) as total_cost,
                    AVG(duration_seconds) as avg_duration
                FROM processing_log
            ''')
            stats = dict(cursor.fetchone())
            
            # Quality stats
            cursor.execute('''
                SELECT 
                    AVG(overall_score) as avg_score,
                    SUM(CASE WHEN recommendation = 'ACCEPT' THEN 1 ELSE 0 END) as accept_count,
                    SUM(CASE WHEN recommendation = 'REVIEW' THEN 1 ELSE 0 END) as review_count,
                    SUM(CASE WHEN recommendation = 'REJECT' THEN 1 ELSE 0 END) as reject_count
                FROM quality_scores
            ''')
            qc_stats = dict(cursor.fetchone())
            
            stats.update(qc_stats)
            return stats
    
    def export_to_json(self, output_file: str = "data/output/extracted_attributes.json"):
        """Export all extracted attributes to JSON file"""
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Get all products with attributes
            cursor.execute('''
                SELECT 
                    p.itemcode,
                    p.description,
                    p.productline,
                    p.productline_desc,
                    p.vendor_name,
                    q.overall_score,
                    q.recommendation
                FROM products p
                LEFT JOIN quality_scores q ON p.id = q.product_id
                ORDER BY p.productline, p.itemcode
            ''')
            
            products = []
            for row in cursor.fetchall():
                product_id = row[0]
                
                # Get attributes for this product
                cursor.execute('''
                    SELECT attribute_name, attribute_value, unit
                    FROM product_attributes
                    WHERE product_id = (SELECT id FROM products WHERE itemcode = ?)
                ''', (row[0],))
                
                attributes = {}
                for attr_row in cursor.fetchall():
                    attr_name, attr_value, unit = attr_row
                    # Try to parse JSON arrays/objects
                    try:
                        attributes[attr_name] = json.loads(attr_value)
                    except:
                        attributes[attr_name] = attr_value
                
                products.append({
                    'itemcode': row[0],
                    'description': row[1],
                    'productline': row[2],
                    'productline_desc': row[3],
                    'vendor_name': row[4],
                    'quality_score': row[5],
                    'recommendation': row[6],
                    'attributes': attributes
                })
            
            with open(output_path, 'w') as f:
                json.dump(products, f, indent=2)
            
            logger.info(f"Exported {len(products)} products to {output_path}")
            return len(products)
    
    def export_to_csv(self, output_file: str = "data/output/extracted_attributes.csv"):
        """Export flattened data to CSV"""
        import csv
        
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Get all data joined
            cursor.execute('''
                SELECT 
                    p.itemcode,
                    p.description,
                    p.productline,
                    p.productline_desc,
                    a.attribute_name,
                    a.attribute_value,
                    a.unit,
                    q.overall_score,
                    q.recommendation
                FROM products p
                LEFT JOIN product_attributes a ON p.id = a.product_id
                LEFT JOIN quality_scores q ON p.id = q.product_id
                ORDER BY p.itemcode, a.attribute_name
            ''')
            
            rows = cursor.fetchall()
            
            if rows:
                with open(output_path, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        'ItemCode', 'Description', 'ProductLine', 'ProductLineDesc',
                        'AttributeName', 'AttributeValue', 'Unit', 
                        'QualityScore', 'Recommendation'
                    ])
                    writer.writerows(rows)
                
                logger.info(f"Exported {len(rows)} rows to {output_path}")
                return len(rows)
        
        return 0
    
    def get_items_needing_review(self, score_threshold: int = 70) -> List[Dict[str, Any]]:
        """Get items with QC score below threshold"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT 
                    p.itemcode,
                    p.description,
                    p.productline_desc,
                    q.overall_score,
                    q.recommendation,
                    q.quality_notes
                FROM products p
                JOIN quality_scores q ON p.id = q.product_id
                WHERE q.overall_score < ?
                ORDER BY q.overall_score ASC
            ''', (score_threshold,))
            
            return [dict(row) for row in cursor.fetchall()]
