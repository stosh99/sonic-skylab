# Parallel Agent Execution Strategy

## Overview
Running multiple AI agents in parallel is critical for reducing processing time from hours to minutes. This document explains the strategies, technical implementation, and best practices.

---

## Why Parallel Processing?

### Sequential Processing (Baseline)
- **1,057 items × 15 seconds per item = 4.4 hours**
- One agent processes one item at a time
- Simple but slow

### Parallel Processing (Target)
- **~20-30 minutes total**
- Multiple agents work simultaneously
- Complex but 10-15x faster

---

## Three-Level Parallelization Strategy

### Level 1: Product Line Parallelism (PRIMARY STRATEGY)
**Concept:** Each product line is handled by its own specialist agent, all running concurrently.

```python
# Pseudocode example
async def process_all_product_lines():
    tasks = []
    for product_line in all_product_lines:  # 60 product lines
        task = process_product_line_async(product_line)
        tasks.append(task)
    
    # Run all 60 product line agents in parallel
    results = await asyncio.gather(*tasks)
    return results
```

**Benefits:**
- Natural parallelization boundary (product lines are independent)
- Each agent is specialized for its category
- No data conflicts between agents

**Constraints:**
- Limited by API rate limits (can't do 60 truly simultaneous calls)
- Need to batch/throttle to ~20 concurrent agents

**Implementation:**
```python
from asyncio import Semaphore

# Limit concurrent agents to 20
semaphore = Semaphore(20)

async def process_product_line_with_limit(product_line):
    async with semaphore:  # Only 20 can run at once
        return await process_product_line(product_line)

# Now we can safely launch all 60, but only 20 run at a time
tasks = [process_product_line_with_limit(pl) for pl in product_lines]
results = await asyncio.gather(*tasks)
```

---

### Level 2: Item Batching Within Product Line
**Concept:** For large product lines (e.g., 353 corrugated boxes), process items in batches.

```python
async def process_product_line(product_line_items):
    # Break into batches of 20
    batches = chunk_list(product_line_items, batch_size=20)
    
    # Process batches in parallel
    batch_tasks = []
    for batch in batches:
        task = process_batch_async(batch)
        batch_tasks.append(task)
    
    results = await asyncio.gather(*batch_tasks)
    return flatten(results)
```

**Why batch?**
- Send multiple items to LLM in one request (cheaper and faster)
- LLM can process 20 descriptions in one call
- Reduces API overhead

**Example Batch Request:**
```json
{
  "task": "Extract attributes from these 20 corrugated box descriptions",
  "items": [
    {"id": "001", "desc": "14 x 10 x 6 RSC 32ECT..."},
    {"id": "002", "desc": "12 x 12 x 8 RSC 44ECT..."},
    // ... 18 more items
  ]
}
```

---

### Level 3: Async Agent Crew Execution
**Concept:** Use CrewAI's built-in async capabilities for agent communication.

```python
from crewai import Crew, Agent, Task

# Define agents
extractor_agent = Agent(...)
standardizer_agent = Agent(...)
qc_agent = Agent(...)

# Create tasks with dependencies
extract_task = Task(agent=extractor_agent, ...)
standardize_task = Task(agent=standardizer_agent, context=[extract_task])
qc_task = Task(agent=qc_agent, context=[standardize_task])

# CrewAI handles parallel execution automatically
crew = Crew(agents=[...], tasks=[...])
result = await crew.kickoff_async()  # Async execution
```

---

## Technical Implementation Options

### Option A: Python asyncio (RECOMMENDED)
**Best for:** Most flexible, works with any LLM API

```python
import asyncio
from openai import AsyncOpenAI

client = AsyncOpenAI()

async def extract_attributes(item_description):
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": f"Extract attributes: {item_description}"}]
    )
    return response.choices[0].message.content

# Run multiple extractions in parallel
async def process_batch(items):
    tasks = [extract_attributes(item['description']) for item in items]
    results = await asyncio.gather(*tasks)
    return results

# Execute
items = load_items()
results = asyncio.run(process_batch(items))
```

**Pros:**
- Native Python async/await
- Works with OpenAI, Anthropic, Google APIs
- Fine-grained control over concurrency

**Cons:**
- Requires async programming knowledge
- More code to write

---

### Option B: Python ThreadPoolExecutor
**Best for:** Simpler code, good enough for most use cases

```python
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI

client = OpenAI()

def extract_attributes(item):
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": f"Extract: {item['description']}"}]
    )
    return {"item_id": item['id'], "result": response.choices[0].message.content}

# Run with thread pool
items = load_items()
with ThreadPoolExecutor(max_workers=20) as executor:
    futures = [executor.submit(extract_attributes, item) for item in items]
    results = [future.result() for future in as_completed(futures)]
```

**Pros:**
- Easier to understand
- No async/await complexity
- Works with standard OpenAI client

**Cons:**
- Threads have overhead
- Less efficient than async for I/O-bound tasks

---

### Option C: CrewAI Parallel Crews (HYBRID APPROACH)
**Best for:** Leveraging CrewAI's built-in parallelism + custom async

```python
import asyncio
from crewai import Crew, Agent, Task

async def create_and_run_crew(product_line_data):
    """Each product line gets its own crew"""
    
    # Create specialist agent for this product line
    specialist = Agent(
        role=f"{product_line_data['name']} Specialist",
        goal="Extract product attributes accurately",
        backstory=f"Expert in {product_line_data['name']} products",
        llm="gpt-4o-mini"
    )
    
    # Create extraction task
    task = Task(
        description=f"Extract attributes from {len(product_line_data['items'])} items",
        agent=specialist,
        expected_output="JSON array of extracted attributes"
    )
    
    # Create crew and run
    crew = Crew(agents=[specialist], tasks=[task])
    result = await crew.kickoff_async()
    return result

# Run all product lines in parallel
async def process_all():
    product_lines = load_product_lines()
    
    # Create crew for each product line
    crew_tasks = [create_and_run_crew(pl) for pl in product_lines]
    
    # Run all crews in parallel (with semaphore limit)
    semaphore = asyncio.Semaphore(20)
    
    async def run_with_limit(task):
        async with semaphore:
            return await task
    
    limited_tasks = [run_with_limit(task) for task in crew_tasks]
    results = await asyncio.gather(*limited_tasks)
    
    return results

# Execute
results = asyncio.run(process_all())
```

**Pros:**
- Best of both worlds (CrewAI + custom parallel control)
- CrewAI handles agent communication
- We control product line parallelism

**Cons:**
- Most complex implementation
- Need to understand both CrewAI and asyncio

---

## Rate Limiting & API Constraints

### OpenAI Rate Limits (Pay-as-you-go Tier)

| Limit Type | GPT-4o | GPT-4o-mini |
|------------|--------|-------------|
| Requests per minute (RPM) | 500 | 500 |
| Tokens per minute (TPM) | 30,000 | 200,000 |
| Requests per day (RPD) | 10,000 | 10,000 |

### Our Requirements
- **60 product lines** × **~500 tokens/request** = 30,000 tokens
- If all fire simultaneously: **30,000 TPM** (at the limit!)
- **Solution:** Limit to 20 concurrent agents = 10,000 TPM (safe)

### Rate Limiting Implementation

```python
from asyncio import Semaphore
from tenacity import retry, stop_after_attempt, wait_exponential

class RateLimiter:
    def __init__(self, max_concurrent=20, tokens_per_minute=30000):
        self.semaphore = Semaphore(max_concurrent)
        self.token_budget = tokens_per_minute
        self.last_reset = time.time()
    
    async def acquire(self, estimated_tokens):
        async with self.semaphore:
            # Check token budget
            now = time.time()
            if now - self.last_reset > 60:
                self.token_budget = 30000  # Reset every minute
                self.last_reset = now
            
            if self.token_budget < estimated_tokens:
                sleep_time = 60 - (now - self.last_reset)
                await asyncio.sleep(sleep_time)
                self.token_budget = 30000
            
            self.token_budget -= estimated_tokens
            return True

# Usage
rate_limiter = RateLimiter(max_concurrent=20)

async def call_llm_with_rate_limit(prompt):
    await rate_limiter.acquire(estimated_tokens=500)
    return await call_llm(prompt)
```

---

## Error Handling in Parallel Execution

### Problem: One failure shouldn't stop everything

```python
async def safe_process_product_line(product_line):
    try:
        return await process_product_line(product_line)
    except Exception as e:
        logger.error(f"Failed to process {product_line['name']}: {e}")
        return {
            "product_line": product_line['name'],
            "status": "failed",
            "error": str(e),
            "items": []
        }

# All tasks run to completion, failures are captured
tasks = [safe_process_product_line(pl) for pl in product_lines]
results = await asyncio.gather(*tasks, return_exceptions=False)
```

### Retry Logic with Exponential Backoff

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
async def call_llm_with_retry(prompt):
    """Automatically retries on failure with exponential backoff"""
    response = await client.chat.completions.create(...)
    return response
```

---

## Progress Tracking for Parallel Tasks

```python
from tqdm.asyncio import tqdm_asyncio

async def process_with_progress():
    product_lines = load_product_lines()
    
    tasks = [process_product_line(pl) for pl in product_lines]
    
    # Show progress bar
    results = await tqdm_asyncio.gather(
        *tasks,
        desc="Processing product lines",
        total=len(tasks)
    )
    
    return results
```

**Output:**
```
Processing product lines: 45/60 [75%] ━━━━━━━━━━━━━━━╸━━━━━  [00:12<00:04]
```

---

## Checkpointing & Recovery

### Save Progress After Each Product Line

```python
import json
from pathlib import Path

async def process_with_checkpointing():
    checkpoint_dir = Path("data/cache/checkpoints")
    checkpoint_dir.mkdir(exist_ok=True)
    
    results = []
    
    for product_line in product_lines:
        checkpoint_file = checkpoint_dir / f"{product_line['code']}.json"
        
        # Check if already processed
        if checkpoint_file.exists():
            logger.info(f"Loading cached result for {product_line['name']}")
            with open(checkpoint_file) as f:
                result = json.load(f)
        else:
            # Process and save
            result = await process_product_line(product_line)
            with open(checkpoint_file, 'w') as f:
                json.dump(result, f)
        
        results.append(result)
    
    return results
```

**Benefits:**
- If run fails at product line 45/60, resume from 46
- Save money on API calls
- Faster iteration during development

---

## Performance Comparison

### Test: 100 Items, 3 Product Lines

| Strategy | Time | Cost | Complexity |
|----------|------|------|------------|
| Sequential | 25 min | $0.60 | Low |
| Thread Pool (10) | 8 min | $0.60 | Medium |
| Asyncio (20) | 4 min | $0.60 | High |
| Product Line Parallel | 3 min | $0.60 | Medium |

**Winner:** Product line parallelism (natural boundaries + good speed)

### Full Dataset: 1,057 Items, 60 Product Lines

| Strategy | Estimated Time | Risk |
|----------|----------------|------|
| Sequential | 4.5 hours | Rate limit safe |
| 20 Concurrent Agents | 25 minutes | Within limits |
| 60 Concurrent Agents | 10 minutes | WILL hit rate limits |

**Recommended:** 20 concurrent agents with semaphore control

---

## Implementation Architecture

### Final Recommended Approach

```python
"""
Multi-level parallelization:
1. Product line level: 20 concurrent crews (asyncio + semaphore)
2. Within product line: Batch process items (20 items per LLM call)
3. Agent communication: CrewAI handles internally
"""

import asyncio
from asyncio import Semaphore

# Global rate limiter
MAX_CONCURRENT = 20
semaphore = Semaphore(MAX_CONCURRENT)

async def process_product_line_batch(product_line, items):
    """Process one product line's items in batches"""
    async with semaphore:  # Limit global concurrency
        # Create specialist crew for this product line
        crew = create_specialist_crew(product_line)
        
        # Batch items into groups of 20
        batches = chunk_items(items, size=20)
        
        # Process batches sequentially (within this product line)
        results = []
        for batch in batches:
            result = await crew.kickoff_async(inputs={"items": batch})
            results.append(result)
        
        return flatten(results)

async def main():
    # Load data
    df = pd.read_excel('AgenticAI_ItemAttributes.xlsx')
    
    # Group by product line
    grouped = df.groupby(['productline', 'ProductLineDesc'])
    
    # Create tasks for each product line
    tasks = []
    for (pl_code, pl_desc), items in grouped:
        task = process_product_line_batch(
            product_line={'code': pl_code, 'name': pl_desc},
            items=items.to_dict('records')
        )
        tasks.append(task)
    
    # Run all product lines in parallel (max 20 at a time)
    results = await asyncio.gather(*tasks)
    
    return results

# Execute
if __name__ == "__main__":
    results = asyncio.run(main())
```

---

## Monitoring & Debugging Parallel Execution

### Real-time Monitoring Dashboard

```python
from rich.console import Console
from rich.live import Live
from rich.table import Table

console = Console()

class ProgressMonitor:
    def __init__(self, total_product_lines):
        self.total = total_product_lines
        self.completed = 0
        self.in_progress = 0
        self.failed = 0
    
    def get_table(self):
        table = Table(title="Agent Processing Status")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="magenta")
        
        table.add_row("Total Product Lines", str(self.total))
        table.add_row("Completed", str(self.completed))
        table.add_row("In Progress", str(self.in_progress))
        table.add_row("Failed", str(self.failed))
        table.add_row("Progress", f"{self.completed/self.total*100:.1f}%")
        
        return table

# Usage in async loop
monitor = ProgressMonitor(60)

with Live(monitor.get_table(), refresh_per_second=4) as live:
    # Update as tasks complete
    monitor.completed += 1
    live.update(monitor.get_table())
```

---

## Key Takeaways

### ✅ DO:
1. Use semaphores to limit concurrent API calls to 20
2. Implement retry logic with exponential backoff
3. Save checkpoints after each product line
4. Monitor progress in real-time
5. Handle errors gracefully (one failure shouldn't stop all)

### ❌ DON'T:
1. Launch 60+ simultaneous API calls (will hit rate limits)
2. Process all 1,057 items in one giant batch
3. Forget error handling
4. Skip checkpointing (crashes waste money)
5. Ignore API rate limit warnings

---

## Summary

**Recommended Strategy:**
- **20 concurrent product line agents** (async with semaphore)
- **Batch items within each product line** (20 per LLM call)
- **Checkpointing** after each product line
- **Retry logic** for failed calls
- **Total time: 20-30 minutes** for 1,057 items

This balances speed, reliability, and cost while staying well within API limits.
