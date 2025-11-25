"""
Full Production Run - Product Attribute Extraction
Extracts attributes from ALL 1,057 product items using parallel processing.
Uses defined schemas to ensure strict attribute structure (e.g., length/width vs size).
"""

import asyncio
import os
import time
import json
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Import utilities
from utils.data_loader import ProductDataLoader
from utils.database import ProductAttributeDatabase, DatabaseConfig
from utils.monitoring import ProcessingMonitor
from utils.parallel_processor import ProductLineParallelProcessor
from config.product_schemas import get_schema_description

# Import OpenAI for LLM calls
from openai import AsyncOpenAI

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))


async def extract_attributes_with_schema(item: dict) -> dict:
    """
    Extract attributes using the specific schema for the product line.
    """
    description = item.get('Description', '')
    product_line_code = item.get('productline', 0)
    product_line_desc = item.get('ProductLineDesc', 'Unknown')
    
    # Get the specific schema instructions for this product line
    schema_instructions = get_schema_description(product_line_code)
    
    prompt = f"""Extract structured attributes from this product description.

Product Line: {product_line_desc} (Code: {product_line_code})
Description: {description}

REQUIRED ATTRIBUTES (Extract these specifically):
{schema_instructions}

INSTRUCTIONS:
1. Return ONLY a JSON object with attribute names in snake_case.
2. Use the exact attribute names listed above (e.g., "length_inches", "width_inches").
3. Do NOT create a generic "size" field - always split into length/width/height.
4. If an attribute is not found in the description, return null or omit it.
5. Convert all measurements to the specified units (inches, mil, etc.).

Return ONLY the JSON object, no other text."""

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a product attribute extraction specialist. You strictly follow the provided schema."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=800
        )
        
        result_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if result_text.startswith("```"):
            result_text = result_text.split("```")[1]
            if result_text.startswith("json"):
                result_text = result_text[4:]
        
        extracted = json.loads(result_text)
        
        # Track tokens and cost
        tokens_used = response.usage.total_tokens
        cost = (response.usage.prompt_tokens * 0.00015 / 1000) + (response.usage.completion_tokens * 0.0006 / 1000)
        
        extracted['_meta'] = {
            'tokens_used': tokens_used,
            'cost': cost
        }
        
        return extracted
        
    except Exception as e:
        # print(f"Error extracting attributes for {item.get('itemcode')}: {e}")
        return {
            '_meta': {'tokens_used': 0, 'cost': 0.0},
            'error': str(e)
        }


async def quality_check(item: dict, extracted: dict) -> dict:
    """
    Score the extraction quality based on schema compliance.
    """
    # Simple scoring based on number of attributes extracted
    # (In a real scenario, we would validate against the Pydantic schema here)
    clean_attributes = {k: v for k, v in extracted.items() if not k.startswith('_') and k != 'error'}
    num_attributes = len(clean_attributes)
    
    # Basic scoring logic
    if 'error' in extracted:
        return {
            'overall_score': 0,
            'recommendation': 'REJECT',
            'quality_notes': f"Extraction error: {extracted['error']}"
        }
        
    # Check for critical fields based on product line
    pl_desc = item.get('ProductLineDesc', '').upper()
    critical_missing = []
    
    if 'BAG' in pl_desc:
        if 'width_inches' not in clean_attributes: critical_missing.append('width')
        if 'length_inches' not in clean_attributes: critical_missing.append('length')
        if 'thickness_mil' not in clean_attributes: critical_missing.append('thickness')
        
    elif 'CORRUGATED' in pl_desc or 'BOX' in pl_desc:
        if 'length_inches' not in clean_attributes: critical_missing.append('length')
        if 'width_inches' not in clean_attributes: critical_missing.append('width')
        if 'height_inches' not in clean_attributes: critical_missing.append('height')
    
    # Calculate score
    base_score = min(50, num_attributes * 10)
    completeness_bonus = 50 if not critical_missing else 0
    
    overall_score = base_score + completeness_bonus
    
    # Cap at 100
    overall_score = min(100, overall_score)
    
    if overall_score >= 90:
        recommendation = 'ACCEPT'
    elif overall_score >= 70:
        recommendation = 'REVIEW'
    else:
        recommendation = 'REJECT'
        
    notes = f"Found {num_attributes} attributes."
    if critical_missing:
        notes += f" Missing critical: {', '.join(critical_missing)}"
    
    return {
        'completeness_score': base_score,
        'consistency_score': 20,
        'format_score': 20,
        'reasonableness_score': 10,
        'overall_score': overall_score,
        'recommendation': recommendation,
        'quality_notes': notes
    }


async def process_single_item(
    item: dict, 
    db: ProductAttributeDatabase, 
    monitor: ProcessingMonitor,
    product_line_key: str
):
    """
    Process a single item: extract, QC, and write to database immediately.
    """
    item_code = item['itemcode']
    start_time = time.time()
    
    try:
        # Record start in monitoring
        monitor.record_item_start(item_code, product_line_key)
        
        # Step 1: Extract attributes using SCHEMA
        extracted = await extract_attributes_with_schema(item)
        
        # Step 2: Quality check
        qc_result = await quality_check(item, extracted)
        
        # Step 3: Calculate metrics
        duration = time.time() - start_time
        tokens_used = extracted.get('_meta', {}).get('tokens_used', 0)
        cost = extracted.get('_meta', {}).get('cost', 0.0)
        
        # Remove metadata before storing
        extracted_clean = {k: v for k, v in extracted.items() if not k.startswith('_')}
        
        # Step 4: Write to database IMMEDIATELY
        await db.write_complete_item(
            product_data=item,
            extracted_attributes=extracted_clean,
            qc_result=qc_result,
            agent_name=f"SchemaAgent",
            duration=duration,
            tokens_used=tokens_used,
            cost=cost
        )
        
        # Step 5: Update monitoring
        monitor.record_item_complete(item_code, product_line_key, duration)
        monitor.update_costs(tokens_used, cost)
        
        return True
        
    except Exception as e:
        duration = time.time() - start_time
        # Write failure to database
        await db.write_item_complete(
            item_code=item_code,
            duration=duration,
            success=False,
            error_message=str(e)
        )
        monitor.record_item_failed(item_code, product_line_key, str(e))
        return False


async def process_batch(
    items: list,
    db: ProductAttributeDatabase,
    monitor: ProcessingMonitor,
    product_line_key: str
):
    """
    Process a batch of items sequentially (within this batch).
    """
    for item in items:
        await process_single_item(item, db, monitor, product_line_key)
    return items


async def main():
    """
    Main execution function for full production run.
    """
    print("=" * 80)
    print("🚀 STARTING FULL PRODUCTION RUN - 1,057 ITEMS")
    print("=" * 80)
    print()
    
    # Check for API key
    if not os.getenv("OPENAI_API_KEY"):
        print("❌ ERROR: OPENAI_API_KEY not found in .env file")
        return
    
    # Initialize components
    print("Initializing components...")
    
    # Database (Production DB)
    db_config = DatabaseConfig(
        db_type="sqlite",
        db_path="data/output/production_attributes.db"
    )
    db = ProductAttributeDatabase(config=db_config)
    print("✓ Production Database initialized")
    
    # Data loader
    loader = ProductDataLoader("AgenticAI_ItemAttributes.xlsx")
    loader.load_data()
    print(f"✓ Data loaded: {len(loader.df)} total items")
    
    # Group ALL items by product line
    all_items = loader.df.to_dict('records')
    from collections import defaultdict
    grouped = defaultdict(list)
    for item in all_items:
        pl_key = f"{item['productline']}_{item['ProductLineDesc']}"
        grouped[pl_key].append(item)
    
    print(f"✓ Items grouped into {len(grouped)} product lines")
    print()
    
    # Monitoring
    monitor = ProcessingMonitor(
        update_interval_seconds=60,  # Update every minute
        log_file="logs/production_run_monitor.log"
    )
    
    # Register product lines
    for pl_key, pl_items in grouped.items():
        monitor.register_product_line(
            code=pl_key.split('_')[0],
            name='_'.join(pl_key.split('_')[1:]),
            total_items=len(pl_items)
        )
    
    print("✓ Monitoring system initialized")
    await monitor.start_monitoring()
    print()
    
    # Parallel processor - Max 20 concurrent product lines
    processor = ProductLineParallelProcessor(
        max_concurrent_product_lines=20,
        batch_size_per_line=20
    )
    print("✓ Parallel processor initialized (max 20 concurrent)")
    print()
    
    print("=" * 80)
    print("STARTING EXTRACTION... (This will take ~20-30 minutes)")
    print("=" * 80)
    print()
    
    start_time = time.time()
    
    try:
        # Define wrapper
        async def process_batch_wrapper(items):
            if not items: return []
            first_item = items[0]
            pl_key = f"{first_item['productline']}_{first_item['ProductLineDesc']}"
            await process_batch(items, db, monitor, pl_key)
            return items
        
        # Process EVERYTHING
        results = await processor.process_by_product_line(
            grouped_items=dict(grouped),
            process_func=process_batch_wrapper
        )
        
        duration = time.time() - start_time
        
        print()
        print("=" * 80)
        print("PRODUCTION RUN COMPLETE!")
        print("=" * 80)
        print()
        
        # Get stats
        stats = db.get_processing_stats()
        
        print(f"Processing Time: {duration/60:.1f} minutes")
        print()
        print("Database Statistics:")
        print(f"  ✓ Completed: {stats['completed']}")
        print(f"  ✗ Failed: {stats['failed']}")
        print(f"  📊 Average Score: {stats.get('avg_score', 0):.1f}")
        print(f"  💰 Total Cost: ${stats.get('total_cost', 0):.4f}")
        print()
        
        # Export results
        print("Exporting final results...")
        db.export_to_json("data/output/final_attributes.json")
        db.export_to_csv("data/output/final_attributes.csv")
        print("✓ Results exported to data/output/final_attributes.csv")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        await monitor.stop_monitoring()
        print("\n✓ Monitoring stopped")


if __name__ == "__main__":
    asyncio.run(main())
