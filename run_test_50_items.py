"""
50-Item Test Run - Proof of Concept
Extracts attributes from 50 product items using parallel processing.
Writes to database incrementally after each item.
"""

import asyncio
import os
import time
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Import utilities
from utils.data_loader import ProductDataLoader
from utils.database import ProductAttributeDatabase, DatabaseConfig
from utils.monitoring import ProcessingMonitor
from utils.parallel_processor import ProductLineParallelProcessor

# Import OpenAI for LLM calls
from openai import AsyncOpenAI

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))


async def extract_attributes_simple(item: dict) -> dict:
    """
    Simple extraction function for testing.
    Uses GPT-4o-mini to extract attributes from product description.
    """
    description = item.get('Description', '')
    product_line = item.get('ProductLineDesc', 'Unknown')
    
    prompt = f"""Extract structured attributes from this product description.

Product Line: {product_line}
Description: {description}

Extract all relevant attributes such as:
- Dimensions (length, width, height in inches)
- Weight 
- Material
- Color
- Quantities (per bundle, per pallet, etc.)
- Technical specifications (ECT rating, flute type, thickness, etc.)

Return as JSON with attribute names in snake_case.
Include units in the attribute name (e.g., "length_inches" not just "length").
Only include attributes that are clearly stated in the description.

Return ONLY the JSON object, no other text."""

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a product attribute extraction specialist. Extract structured data from product descriptions."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=500
        )
        
        import json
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
        print(f"Error extracting attributes for {item.get('itemcode')}: {e}")
        return {
            '_meta': {'tokens_used': 0, 'cost': 0.0},
            'error': str(e)
        }


async def quality_check_simple(item: dict, extracted: dict) -> dict:
    """
    Simple quality check for testing.
    Scores the extraction quality.
    """
    # Simple scoring based on number of attributes extracted
    num_attributes = len([k for k in extracted.keys() if not k.startswith('_')])
    
    # Basic scoring
    completeness_score = min(40, num_attributes * 5)
    consistency_score = 25 if 'error' not in extracted else 0
    format_score = 18
    reasonableness_score = 10
    
    overall_score = completeness_score + consistency_score + format_score + reasonableness_score
    
    if overall_score >= 80:
        recommendation = 'ACCEPT'
    elif overall_score >= 60:
        recommendation = 'REVIEW'
    else:
        recommendation = 'REJECT'
    
    return {
        'completeness_score': completeness_score,
        'consistency_score': consistency_score,
        'format_score': format_score,
        'reasonableness_score': reasonableness_score,
        'overall_score': overall_score,
        'recommendation': recommendation,
        'quality_notes': f"Extracted {num_attributes} attributes"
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
        
        # Step 1: Extract attributes
        print(f"  Processing {item_code}...")
        print(f"  Description: '{item.get('Description', 'MISSING')}'")
        extracted = await extract_attributes_simple(item)
        
        # Step 2: Quality check
        qc_result = await quality_check_simple(item, extracted)
        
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
            agent_name=f"SimpleExtractor",
            duration=duration,
            tokens_used=tokens_used,
            cost=cost
        )
        
        # Step 5: Update monitoring
        monitor.record_item_complete(item_code, product_line_key, duration)
        monitor.update_costs(tokens_used, cost)
        
        print(f"  ✓ {item_code} - Score: {qc_result['overall_score']} - {qc_result['recommendation']}")
        
        return True
        
    except Exception as e:
        duration = time.time() - start_time
        print(f"  ✗ {item_code} - Error: {e}")
        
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
    Each item is written to DB immediately after processing.
    """
    for item in items:
        await process_single_item(item, db, monitor, product_line_key)
    
    return True


async def main():
    """
    Main test function: Process 50 items with incremental DB writes.
    """
    print("=" * 80)
    print("50-ITEM TEST RUN - Proof of Concept")
    print("=" * 80)
    print()
    
    # Check for API key
    if not os.getenv("OPENAI_API_KEY"):
        print("❌ ERROR: OPENAI_API_KEY not found in .env file")
        print("Please add your OpenAI API key to the .env file")
        return
    
    print("✓ OpenAI API key found")
    print()
    
    # Initialize components
    print("Initializing components...")
    
    # Database (incremental writes)
    db_config = DatabaseConfig(
        db_type="sqlite",
        db_path="data/output/test_50_items.db"
    )
    db = ProductAttributeDatabase(config=db_config)
    print("✓ Database initialized (incremental writes enabled)")
    
    # Data loader
    loader = ProductDataLoader("AgenticAI_ItemAttributes.xlsx")
    loader.load_data()
    print(f"✓ Data loaded: {len(loader.df)} total items")
    
    # Get 50 sample items (distributed across product lines)
    sample_df = loader.get_sample_data(product_lines=None, items_per_line=17)  # Top 3 product lines x ~17 items = ~50
    sample_items = sample_df.to_dict('records')
    print(f"✓ Selected {len(sample_items)} sample items for testing")
    
    # Group by product line
    from collections import defaultdict
    grouped = defaultdict(list)
    for item in sample_items:
        pl_key = f"{item['productline']}_{item['ProductLineDesc']}"
        grouped[pl_key].append(item)
    
    print(f"✓ Items grouped into {len(grouped)} product lines")
    print()
    
    # Monitoring (15-minute updates)
    monitor = ProcessingMonitor(
        update_interval_seconds=900,  # 15 minutes
        log_file="logs/test_50_items_monitor.log"
    )
    
    # Register product lines for monitoring
    for pl_key, pl_items in grouped.items():
        monitor.register_product_line(
            code=pl_key.split('_')[0],
            name='_'.join(pl_key.split('_')[1:]),
            total_items=len(pl_items)
        )
    
    print("✓ Monitoring system initialized")
    await monitor.start_monitoring()
    print()
    
    # Parallel processor
    processor = ProductLineParallelProcessor(
        max_concurrent_product_lines=5,  # Process 5 product lines at once
        batch_size_per_line=10  # 10 items per batch
    )
    print("✓ Parallel processor initialized (max 5 concurrent)")
    print()
    
    print("=" * 80)
    print("STARTING EXTRACTION")
    print("=" * 80)
    print()
    
    start_time = time.time()
    
    try:
        # Define a wrapper function that extracts product line from items
        async def process_batch_wrapper(items):
            """Process a batch and write to DB. Extract product line from first item."""
            if not items:
                return True
            
            # Get product line key from first item
            first_item = items[0]
            pl_key = f"{first_item['productline']}_{first_item['ProductLineDesc']}"
            
            # Process the batch
            await process_batch(items, db, monitor, pl_key)
            return items  # Return list of items processed, not True
        
        # Process all product lines in parallel
        # Each item written to DB immediately after extraction
        results = await processor.process_by_product_line(
            grouped_items=dict(grouped),
            process_func=process_batch_wrapper
        )
        
        duration = time.time() - start_time
        
        print()
        print("=" * 80)
        print("TEST COMPLETE!")
        print("=" * 80)
        print()
        
        # Get final statistics from database
        stats = db.get_processing_stats()
        
        print(f"Processing Time: {duration:.1f} seconds")
        print()
        print("Database Statistics:")
        print(f"  ✓ Completed: {stats['completed']}")
        print(f"  ✗ Failed: {stats['failed']}")
        print(f"  📊 Average Score: {stats.get('avg_score', 0):.1f}")
        print(f"  💰 Total Cost: ${stats.get('total_cost', 0):.4f}")
        print(f"  🔖 Total Tokens: {stats.get('total_tokens', 0):,}")
        print()
        
        # Export results
        print("Exporting results...")
        db.export_to_json("data/output/test_50_items_results.json")
        db.export_to_csv("data/output/test_50_items_results.csv")
        print("✓ Results exported to data/output/")
        print()
        
        # Get items needing review
        needs_review = db.get_items_needing_review(score_threshold=70)
        print(f"Items Needing Review: {len(needs_review)}")
        if needs_review:
            for item in needs_review[:5]:  # Show first 5
                print(f"  - {item['itemcode']}: Score {item['overall_score']}")
        print()
        
        print("✅ Test run completed successfully!")
        print()
        print("Next steps:")
        print("  1. Review results in data/output/test_50_items_results.csv")
        print("  2. Check database: data/output/test_50_items.db")
        print("  3. If results look good, run full 1,057 item extraction")
        print()
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        # Stop monitoring
        await monitor.stop_monitoring()
        print("\n✓ Monitoring stopped")


if __name__ == "__main__":
    asyncio.run(main())
