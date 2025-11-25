# Monitoring System Documentation

## Overview

The monitoring system provides **real-time progress tracking** with:
- ✅ Periodic updates every 15 minutes (configurable)
- ✅ Last processed item tracking
- ✅ Current processing status
- ✅ Cost and token usage
- ✅ Beautiful console output with Rich library
- ✅ Detailed logging to file
- ✅ Final summary report

---

## Features

### 1. **Periodic Updates** (Every 15 Minutes)

The system automatically prints status updates showing:
- Last item processed (item code, product line, timestamp)
- Currently processing items
- Overall progress percentage
- Elapsed time and ETA
- Token usage and costs

### 2. **Real-Time Display**

Live updating table showing:
- Each product line's status
- Progress bars for each line
- Current item being processed
- Duration for each line

### 3. **Final Summary**

At completion, generates:
- Product line summary table
- Overall statistics
- Cost breakdown
- Processing speed metrics
- Saved JSON report

---

## Usage Examples

### Basic Usage with Monitoring

```python
import asyncio
from utils.monitoring import ProcessingMonitor

async def main():
    # Create monitor
    monitor = ProcessingMonitor(
        update_interval_seconds=900,  # 15 minutes
        enable_live_display=True
    )
    
    # Register product lines
    monitor.register_product_line("1200", "Corrugated Boxes", 353)
    monitor.register_product_line("1400", "Poly Bags", 120)
    
    # Start monitoring
    await monitor.start_monitoring()
    
    try:
        # Your processing code here
        for item in items:
            # Track item start
            monitor.record_item_start(item['itemcode'], item['productline'])
            
            # Process item
            result = await process_item(item)
            
            # Track completion
            monitor.record_item_complete(
                item['itemcode'], 
                item['productline'],
                duration=result['duration']
            )
            
            # Update costs
            monitor.update_costs(
                tokens_used=result['tokens'],
                cost=result['cost']
            )
    
    finally:
        # Stop and show summary
        await monitor.stop_monitoring()

asyncio.run(main())
```

### Integration with Parallel Processor

```python
from utils.parallel_processor import ProductLineParallelProcessor
from utils.monitoring import ProcessingMonitor

async def process_with_monitoring():
    # Setup
    monitor = ProcessingMonitor(update_interval_seconds=900)
    processor = ProductLineParallelProcessor()
    
    # Load data
    grouped_items = load_product_lines()
    
    # Register all product lines
    for pl_key, pl_data in grouped_items.items():
        monitor.register_product_line(
            code=pl_data['product_line_code'],
            name=pl_data['product_line_desc'],
            total_items=pl_data['item_count']
        )
    
    # Start monitoring
    await monitor.start_monitoring()
    
    try:
        # Process function with monitoring hooks
        async def process_batch_monitored(items):
            pl_code = items[0]['productline']
            monitor.start_product_line(str(pl_code))
            
            results = []
            for item in items:
                monitor.record_item_start(item['itemcode'], str(pl_code))
                
                try:
                    result = await extract_attributes(item)
                    monitor.record_item_complete(
                        item['itemcode'], 
                        str(pl_code),
                        duration=result.get('duration', 0)
                    )
                    results.append(result)
                except Exception as e:
                    monitor.record_item_failed(
                        item['itemcode'],
                        str(pl_code),
                        str(e)
                    )
            
            monitor.complete_product_line(str(pl_code))
            return results
        
        # Run parallel processing
        results = await processor.process_by_product_line(
            grouped_items=grouped_items,
            process_func=process_batch_monitored
        )
        
        return results
    
    finally:
        await monitor.stop_monitoring()
```

---

## Periodic Update Output

Every 15 minutes, you'll see:

```
================================================================================
⏰ PERIODIC UPDATE - 2025-11-23 21:45:00
================================================================================

✓ Last Item Processed:
  Item Code: 0011509081
  Product Line: 1200
  Completed: 21:44:58
  Duration: 0.85s

⚙️  Currently Processing (12 items):
  - 0011610091
  - 0011710051
  - 0012008041
  - 0012109061
  - 0012210081
  ... and 7 more

📊 Overall Progress:
  Completed: 687 / 1,057 (65.0%)
  Failed: 3
  In Progress: 12

⏱️  Timing:
  Elapsed: 15m 32s
  Est. Remaining: 8m 15s
  Speed: 0.74 items/second

💰 Costs:
  Total Tokens: 156,420
  Total Cost: $4.23
================================================================================
```

---

## Final Summary Output

At completion:

```
================================================================================
✅ PROCESSING COMPLETE - FINAL SUMMARY
================================================================================

┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━┓
┃ Product Line       ┃ Items ┃ Completed ┃ Failed ┃ Success Rate┃ Duration┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━┩
│ 1200 - Corrugated  │   353 │       351 │      2 │       99.4% │   18.2m │
│ 1400 - Poly Bags   │   120 │       118 │      2 │       98.3% │    6.1m │
│ 1100 - Stretch     │    91 │        91 │      0 │      100.0% │    4.8m │
│ 3020 - EPE Foam    │    78 │        77 │      1 │       98.7% │    4.2m │
│ 3010 - Bubble      │    63 │        63 │      0 │      100.0% │    3.5m │
│ ...                │   ... │       ... │    ... │         ... │     ... │
└────────────────────┴───────┴───────────┴────────┴─────────────┴─────────┘

📊 Overall Statistics:
  Total Items: 1,057
  Completed: 1,048 (99.1%)
  Failed: 9
  Total Duration: 24m 37s
  Average Speed: 0.71 items/second

💰 Final Costs:
  Total Tokens: 278,340
  Total Cost: $6.34
  Cost per Item: $0.0060

================================================================================
```

---

## Log Files

### Real-time Log (`logs/processing_monitor.log`)

JSON lines format for easy parsing:

```json
{"timestamp": "2025-11-23T21:30:00", "total_items": 1057, "completed": 245, "failed": 1, "in_progress": 18, "last_processed": "0011410061", "total_cost": 1.42, "total_tokens": 52340}
{"timestamp": "2025-11-23T21:45:00", "total_items": 1057, "completed": 687, "failed": 3, "in_progress": 12, "last_processed": "0011509081", "total_cost": 4.23, "total_tokens": 156420}
```

### Final Report (`data/output/processing_report.json`)

Complete summary in JSON format:

```json
{
  "summary": {
    "total_items": 1057,
    "completed": 1048,
    "failed": 9,
    "success_rate": 99.15,
    "total_duration_seconds": 1477,
    "total_cost": 6.34,
    "total_tokens": 278340,
    "timestamp": "2025-11-23T22:10:00"
  },
  "product_lines": [
    {
      "code": "1200",
      "name": "CORRUGATED - STOCK",
      "total_items": 353,
      "completed": 351,
      "failed": 2,
      "duration_seconds": 1092
    }
  ]
}
```

---

## Configuration Options

```python
monitor = ProcessingMonitor(
    update_interval_seconds=900,     # How often to print (15 min default)
    log_file="logs/my_log.log",      # Custom log file location
    enable_live_display=True          # Enable Rich live display
)
```

### Recommended Settings

**Development/Testing:**
```python
update_interval_seconds=60  # 1 minute updates
```

**Production:**
```python
update_interval_seconds=900  # 15 minute updates (your preference)
```

**Fast runs (<5 minutes):**
```python
update_interval_seconds=30  # 30 second updates
```

---

## API Reference

### ProcessingMonitor

**Methods:**

- `register_product_line(code, name, total_items)` - Register a product line
- `start_product_line(code)` - Mark product line as started
- `complete_product_line(code)` - Mark product line as completed
- `record_item_start(item_code, product_line)` - Track item start
- `record_item_complete(item_code, product_line, duration)` - Track item completion
- `record_item_failed(item_code, product_line, error)` - Track item failure
- `update_costs(tokens_used, cost)` - Update cost tracking
- `await start_monitoring()` - Start background monitoring
- `await stop_monitoring()` - Stop and show final summary
- `print_periodic_update()` - Manually trigger update (auto-called periodically)
- `print_summary()` - Print final summary

---

## Integration Points

The monitoring system integrates with:

1. **Parallel Processor** - Tracks progress across concurrent agents
2. **CrewAI Agents** - Records each agent's work
3. **Data Loader** - Gets product line information
4. **Cost Tracking** - Monitors API usage and costs

---

## Benefits

✅ **Never wonder what's happening** - Updates every 15 minutes  
✅ **Track the last processed item** - Know exactly where you are  
✅ **Monitor costs in real-time** - No surprises  
✅ **Beautiful output** - Easy to read with Rich formatting  
✅ **Detailed logs** - Full audit trail  
✅ **Final reports** - JSON export for analysis  

---

## Example: Complete Workflow

```python
import asyncio
from utils.data_loader import ProductDataLoader
from utils.parallel_processor import ProductLineParallelProcessor
from utils.monitoring import ProcessingMonitor

async def main():
    # 1. Load data
    loader = ProductDataLoader()
    grouped = loader.group_by_product_line()
    
    # 2. Setup monitoring
    monitor = ProcessingMonitor(update_interval_seconds=900)  # 15 min
    
    for pl_key, pl_data in grouped.items():
        monitor.register_product_line(
            code=str(pl_data['product_line_code']),
            name=pl_data['product_line_desc'],
            total_items=pl_data['item_count']
        )
    
    # 3. Start monitoring
    await monitor.start_monitoring()
    
    try:
        # 4. Process with monitoring
        processor = ProductLineParallelProcessor(max_concurrent_product_lines=20)
        
        async def process_with_tracking(items):
            # Your processing logic
            # Call monitor.record_item_start/complete/failed
            pass
        
        results = await processor.process_by_product_line(
            grouped_items=grouped,
            process_func=process_with_tracking
        )
        
        return results
    
    finally:
        # 5. Stop and show summary
        await monitor.stop_monitoring()

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Troubleshooting

**Q: Updates not printing?**  
A: Check that `start_monitoring()` was called and the interval has passed.

**Q: Log file not created?**  
A: Ensure the `logs/` directory exists (created automatically).

**Q: Want more frequent updates during testing?**  
A: Set `update_interval_seconds=60` for 1-minute updates.

**Q: How to disable live display?**  
A: Set `enable_live_display=False` in constructor.

---

**The monitoring system is now fully integrated and ready to use!** 🎉
