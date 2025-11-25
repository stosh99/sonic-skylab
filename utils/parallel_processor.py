"""
Parallel processing utilities for running multiple agents concurrently.
Implements rate limiting, semaphores, and error handling.
"""

import asyncio
import time
import logging
from typing import List, Callable, Any, Dict
from asyncio import Semaphore
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class ProcessingMetrics:
    """Track processing metrics for monitoring"""
    total_tasks: int = 0
    completed: int = 0
    failed: int = 0
    in_progress: int = 0
    start_time: float = 0
    total_tokens_used: int = 0
    total_cost: float = 0.0
    
    def get_progress_percent(self) -> float:
        """Calculate progress percentage"""
        if self.total_tasks == 0:
            return 0.0
        return (self.completed / self.total_tasks) * 100
    
    def get_elapsed_time(self) -> float:
        """Get elapsed time in seconds"""
        return time.time() - self.start_time
    
    def get_eta_seconds(self) -> float:
        """Estimate time remaining"""
        if self.completed == 0:
            return 0.0
        avg_time_per_task = self.get_elapsed_time() / self.completed
        remaining_tasks = self.total_tasks - self.completed
        return avg_time_per_task * remaining_tasks


class RateLimiter:
    """
    Rate limiter to stay within API constraints.
    Handles both request-per-minute and tokens-per-minute limits.
    """
    
    def __init__(
        self,
        max_requests_per_minute: int = 500,
        max_tokens_per_minute: int = 30000,
        max_concurrent: int = 20
    ):
        self.max_rpm = max_requests_per_minute
        self.max_tpm = max_tokens_per_minute
        self.semaphore = Semaphore(max_concurrent)
        
        # Tracking
        self.request_times: List[float] = []
        self.token_usage: List[tuple[float, int]] = []
        
        logger.info(f"RateLimiter initialized: {max_concurrent} concurrent, "
                   f"{max_requests_per_minute} RPM, {max_tokens_per_minute} TPM")
    
    async def acquire(self, estimated_tokens: int = 500):
        """Acquire permission to make an API call"""
        async with self.semaphore:
            # Wait if we're at rate limits
            await self._wait_if_needed(estimated_tokens)
            
            # Record this request
            now = time.time()
            self.request_times.append(now)
            self.token_usage.append((now, estimated_tokens))
            
            # Clean old entries (older than 1 minute)
            self._cleanup_old_entries()
    
    async def _wait_if_needed(self, estimated_tokens: int):
        """Wait if we're approaching rate limits"""
        now = time.time()
        
        # Check RPM limit
        recent_requests = [t for t in self.request_times if now - t < 60]
        if len(recent_requests) >= self.max_rpm * 0.9:  # 90% threshold
            wait_time = 60 - (now - recent_requests[0])
            logger.warning(f"Approaching RPM limit, waiting {wait_time:.1f}s")
            await asyncio.sleep(wait_time)
        
        # Check TPM limit
        recent_tokens = sum(tokens for t, tokens in self.token_usage if now - t < 60)
        if recent_tokens + estimated_tokens >= self.max_tpm * 0.9:  # 90% threshold
            oldest_token_time = min(t for t, _ in self.token_usage if now - t < 60)
            wait_time = 60 - (now - oldest_token_time)
            logger.warning(f"Approaching TPM limit, waiting {wait_time:.1f}s")
            await asyncio.sleep(wait_time)
    
    def _cleanup_old_entries(self):
        """Remove tracking entries older than 1 minute"""
        now = time.time()
        self.request_times = [t for t in self.request_times if now - t < 60]
        self.token_usage = [(t, tokens) for t, tokens in self.token_usage if now - t < 60]


class CheckpointManager:
    """
    Manages checkpointing to save progress and enable recovery.
    """
    
    def __init__(self, checkpoint_dir: str = "data/cache/checkpoints"):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"CheckpointManager initialized at {self.checkpoint_dir}")
    
    def save_checkpoint(self, key: str, data: Any):
        """Save checkpoint data"""
        checkpoint_file = self.checkpoint_dir / f"{key}.json"
        try:
            with open(checkpoint_file, 'w') as f:
                json.dump({
                    'timestamp': datetime.now().isoformat(),
                    'data': data
                }, f, indent=2)
            logger.debug(f"Checkpoint saved: {key}")
        except Exception as e:
            logger.error(f"Failed to save checkpoint {key}: {e}")
    
    def load_checkpoint(self, key: str) -> Any:
        """Load checkpoint data if it exists"""
        checkpoint_file = self.checkpoint_dir / f"{key}.json"
        if checkpoint_file.exists():
            try:
                with open(checkpoint_file, 'r') as f:
                    checkpoint = json.load(f)
                logger.info(f"Loaded checkpoint: {key} (from {checkpoint['timestamp']})")
                return checkpoint['data']
            except Exception as e:
                logger.error(f"Failed to load checkpoint {key}: {e}")
                return None
        return None
    
    def has_checkpoint(self, key: str) -> bool:
        """Check if checkpoint exists"""
        checkpoint_file = self.checkpoint_dir / f"{key}.json"
        return checkpoint_file.exists()
    
    def clear_checkpoints(self):
        """Clear all checkpoints"""
        for checkpoint_file in self.checkpoint_dir.glob("*.json"):
            checkpoint_file.unlink()
        logger.info("All checkpoints cleared")


class ParallelProcessor:
    """
    Main parallel processing coordinator.
    Runs multiple async tasks with rate limiting, error handling, and progress tracking.
    """
    
    def __init__(
        self,
        max_concurrent: int = 20,
        rate_limiter: RateLimiter = None,
        checkpoint_manager: CheckpointManager = None,
        enable_checkpointing: bool = True
    ):
        self.max_concurrent = max_concurrent
        self.rate_limiter = rate_limiter or RateLimiter(max_concurrent=max_concurrent)
        self.checkpoint_manager = checkpoint_manager or CheckpointManager()
        self.enable_checkpointing = enable_checkpointing
        self.metrics = ProcessingMetrics()
        
        logger.info(f"ParallelProcessor initialized with {max_concurrent} max concurrent tasks")
    
    async def process_batch(
        self,
        items: List[Any],
        process_func: Callable,
        checkpoint_key_func: Callable[[Any], str] = None,
        use_checkpoints: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Process a batch of items in parallel with rate limiting and checkpointing.
        
        Args:
            items: List of items to process
            process_func: Async function to process each item
            checkpoint_key_func: Function to generate checkpoint key from item
            use_checkpoints: Whether to use checkpointing
        
        Returns:
            List of results
        """
        self.metrics.total_tasks = len(items)
        self.metrics.start_time = time.time()
        self.metrics.completed = 0
        self.metrics.failed = 0
        
        results = []
        
        # Create tasks
        tasks = []
        for item in items:
            task = self._process_item_with_checkpoint(
                item=item,
                process_func=process_func,
                checkpoint_key_func=checkpoint_key_func,
                use_checkpoints=use_checkpoints and self.enable_checkpointing
            )
            tasks.append(task)
        
        # Process with rate limiting
        logger.info(f"Starting parallel processing of {len(items)} items "
                   f"(max {self.max_concurrent} concurrent)")
        
        # Use gather to run all tasks, but semaphore limits concurrency
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions and log them
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Task {i} failed with exception: {result}")
                self.metrics.failed += 1
                processed_results.append({
                    'status': 'failed',
                    'error': str(result),
                    'item_index': i
                })
            else:
                processed_results.append(result)
        
        logger.info(f"Parallel processing complete: {self.metrics.completed} succeeded, "
                   f"{self.metrics.failed} failed in {self.metrics.get_elapsed_time():.1f}s")
        
        return processed_results
    
    async def _process_item_with_checkpoint(
        self,
        item: Any,
        process_func: Callable,
        checkpoint_key_func: Callable,
        use_checkpoints: bool
    ) -> Dict[str, Any]:
        """Process a single item with checkpointing and rate limiting"""
        
        # Generate checkpoint key
        if checkpoint_key_func and use_checkpoints:
            checkpoint_key = checkpoint_key_func(item)
            
            # Check if already processed
            cached_result = self.checkpoint_manager.load_checkpoint(checkpoint_key)
            if cached_result is not None:
                logger.debug(f"Using cached result for {checkpoint_key}")
                self.metrics.completed += 1
                return cached_result
        else:
            checkpoint_key = None
        
        # Acquire rate limit permission
        await self.rate_limiter.acquire(estimated_tokens=500)
        
        # Mark as in progress
        self.metrics.in_progress += 1
        
        try:
            # Process the item
            result = await process_func(item)
            
            # Save checkpoint
            if checkpoint_key and use_checkpoints:
                self.checkpoint_manager.save_checkpoint(checkpoint_key, result)
            
            # Update metrics
            self.metrics.completed += 1
            self.metrics.in_progress -= 1
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing item: {e}")
            self.metrics.failed += 1
            self.metrics.in_progress -= 1
            raise


class ProductLineParallelProcessor:
    """
    Specialized processor for product lines.
    Groups items by product line and processes each line in parallel.
    """
    
    def __init__(
        self,
        max_concurrent_product_lines: int = 20,
        batch_size_per_line: int = 20
    ):
        self.max_concurrent = max_concurrent_product_lines
        self.batch_size = batch_size_per_line
        self.processor = ParallelProcessor(max_concurrent=max_concurrent_product_lines)
        
        logger.info(f"ProductLineParallelProcessor initialized: "
                   f"{max_concurrent_product_lines} concurrent lines, "
                   f"{batch_size_per_line} items per batch")
    
    async def process_by_product_line(
        self,
        grouped_items: Dict[str, List[Any]],
        process_func: Callable
    ) -> Dict[str, List[Any]]:
        """
        Process items grouped by product line in parallel.
        
        Args:
            grouped_items: Dictionary of {product_line_key: [items]}
            process_func: Async function to process a batch of items
        
        Returns:
            Dictionary of {product_line_key: [results]}
        """
        logger.info(f"Processing {len(grouped_items)} product lines in parallel")
        
        # Create tasks for each product line
        async def process_product_line(pl_key: str, items: List[Any]) -> tuple[str, List[Any]]:
            """Process one product line's items"""
            logger.info(f"Processing product line {pl_key}: {len(items)} items")
            
            # Batch items if needed
            if len(items) > self.batch_size:
                batches = [items[i:i + self.batch_size] 
                          for i in range(0, len(items), self.batch_size)]
                logger.info(f"Split {pl_key} into {len(batches)} batches")
            else:
                batches = [items]
            
            # Process batches sequentially within this product line
            all_results = []
            for batch_idx, batch in enumerate(batches):
                logger.debug(f"Processing {pl_key} batch {batch_idx + 1}/{len(batches)}")
                batch_results = await process_func(batch)
                all_results.extend(batch_results)
            
            return pl_key, all_results
        
        # Process all product lines in parallel
        all_results = await self.processor.process_batch(
            items=list(grouped_items.items()),
            process_func=lambda item: process_product_line(item[0], item[1]),
            checkpoint_key_func=lambda item: f"product_line_{item[0]}",
            use_checkpoints=True
        )
        
        # Convert back to dictionary
        results_dict = {}
        for result in all_results:
            if isinstance(result, dict) and result.get('status') == 'failed':
                continue
            pl_key, pl_results = result
            results_dict[pl_key] = pl_results
        
        return results_dict
