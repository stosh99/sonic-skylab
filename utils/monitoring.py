"""
Real-time monitoring and progress tracking for parallel agent execution.
Provides periodic updates, current status, and beautiful console output.
"""

import asyncio
import time
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
from rich.layout import Layout
from rich.text import Text
import json
from pathlib import Path

logger = logging.getLogger(__name__)
console = Console()


@dataclass
class ItemProcessingEvent:
    """Event tracking individual item processing"""
    item_code: str
    product_line: str
    timestamp: float
    status: str  # 'started', 'completed', 'failed'
    duration_seconds: Optional[float] = None
    error: Optional[str] = None


@dataclass
class ProductLineStatus:
    """Status for a single product line"""
    code: str
    name: str
    total_items: int
    completed_items: int = 0
    failed_items: int = 0
    status: str = 'queued'  # 'queued', 'in_progress', 'completed', 'failed'
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    current_item: Optional[str] = None
    last_updated: float = field(default_factory=time.time)
    
    def get_progress_percent(self) -> float:
        """Calculate progress percentage"""
        if self.total_items == 0:
            return 0.0
        return (self.completed_items / self.total_items) * 100
    
    def get_duration(self) -> float:
        """Get processing duration"""
        if self.start_time is None:
            return 0.0
        end = self.end_time if self.end_time else time.time()
        return end - self.start_time


class ProcessingMonitor:
    """
    Real-time monitoring system for parallel agent execution.
    Tracks progress, logs periodic updates, and displays beautiful console output.
    """
    
    def __init__(
        self,
        update_interval_seconds: int = 900,  # 15 minutes
        log_file: str = "logs/processing_monitor.log",
        enable_live_display: bool = True
    ):
        self.update_interval = update_interval_seconds
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.enable_live_display = enable_live_display
        
        # Tracking data
        self.product_lines: Dict[str, ProductLineStatus] = {}
        self.recent_events: deque = deque(maxlen=100)  # Last 100 events
        self.start_time: Optional[float] = None
        self.total_items: int = 0
        self.total_completed: int = 0
        self.total_failed: int = 0
        
        # Current processing
        self.last_processed_item: Optional[ItemProcessingEvent] = None
        self.currently_processing: List[str] = []
        
        # Statistics
        self.total_cost: float = 0.0
        self.total_tokens: int = 0
        
        # Background monitoring task
        self.monitoring_task: Optional[asyncio.Task] = None
        self.running = False
        
        logger.info(f"ProcessingMonitor initialized with {update_interval_seconds}s update interval")
    
    def register_product_line(self, code: str, name: str, total_items: int):
        """Register a product line for tracking"""
        self.product_lines[code] = ProductLineStatus(
            code=code,
            name=name,
            total_items=total_items
        )
        self.total_items += total_items
        logger.debug(f"Registered product line {code}: {name} ({total_items} items)")
    
    def start_product_line(self, code: str):
        """Mark product line as started"""
        if code in self.product_lines:
            self.product_lines[code].status = 'in_progress'
            self.product_lines[code].start_time = time.time()
            self.product_lines[code].last_updated = time.time()
            logger.info(f"Started processing product line {code}")
    
    def complete_product_line(self, code: str):
        """Mark product line as completed"""
        if code in self.product_lines:
            self.product_lines[code].status = 'completed'
            self.product_lines[code].end_time = time.time()
            self.product_lines[code].last_updated = time.time()
            logger.info(f"Completed product line {code} in {self.product_lines[code].get_duration():.1f}s")
    
    def record_item_start(self, item_code: str, product_line: str):
        """Record that an item has started processing"""
        event = ItemProcessingEvent(
            item_code=item_code,
            product_line=product_line,
            timestamp=time.time(),
            status='started'
        )
        self.recent_events.append(event)
        
        if product_line in self.product_lines:
            self.product_lines[product_line].current_item = item_code
            self.product_lines[product_line].last_updated = time.time()
        
        self.currently_processing.append(item_code)
    
    def record_item_complete(self, item_code: str, product_line: str, duration: float = 0):
        """Record that an item completed successfully"""
        event = ItemProcessingEvent(
            item_code=item_code,
            product_line=product_line,
            timestamp=time.time(),
            status='completed',
            duration_seconds=duration
        )
        self.recent_events.append(event)
        self.last_processed_item = event
        
        if product_line in self.product_lines:
            self.product_lines[product_line].completed_items += 1
            self.product_lines[product_line].last_updated = time.time()
        
        self.total_completed += 1
        
        if item_code in self.currently_processing:
            self.currently_processing.remove(item_code)
    
    def record_item_failed(self, item_code: str, product_line: str, error: str):
        """Record that an item failed"""
        event = ItemProcessingEvent(
            item_code=item_code,
            product_line=product_line,
            timestamp=time.time(),
            status='failed',
            error=error
        )
        self.recent_events.append(event)
        
        if product_line in self.product_lines:
            self.product_lines[product_line].failed_items += 1
            self.product_lines[product_line].last_updated = time.time()
        
        self.total_failed += 1
        
        if item_code in self.currently_processing:
            self.currently_processing.remove(item_code)
        
        logger.error(f"Item {item_code} failed: {error}")
    
    def update_costs(self, tokens_used: int, cost: float):
        """Update running cost and token totals"""
        self.total_tokens += tokens_used
        self.total_cost += cost
    
    async def start_monitoring(self):
        """Start background monitoring task"""
        self.running = True
        self.start_time = time.time()
        self.monitoring_task = asyncio.create_task(self._periodic_update_loop())
        logger.info("Monitoring started")
    
    async def stop_monitoring(self):
        """Stop background monitoring task"""
        self.running = False
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        logger.info("Monitoring stopped")
        
        # Final summary
        self.print_summary()
    
    async def _periodic_update_loop(self):
        """Background task that prints updates every N seconds"""
        try:
            while self.running:
                await asyncio.sleep(self.update_interval)
                self.print_periodic_update()
        except asyncio.CancelledError:
            logger.debug("Monitoring loop cancelled")
    
    def print_periodic_update(self):
        """Print periodic status update (every 15 minutes)"""
        console.print("\n" + "="*80)
        console.print(f"[bold cyan]⏰ PERIODIC UPDATE - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/bold cyan]")
        console.print("="*80)
        
        # Last processed item
        if self.last_processed_item:
            console.print(f"\n[green]✓ Last Item Processed:[/green]")
            console.print(f"  Item Code: {self.last_processed_item.item_code}")
            console.print(f"  Product Line: {self.last_processed_item.product_line}")
            console.print(f"  Completed: {datetime.fromtimestamp(self.last_processed_item.timestamp).strftime('%H:%M:%S')}")
            if self.last_processed_item.duration_seconds:
                console.print(f"  Duration: {self.last_processed_item.duration_seconds:.2f}s")
        
        # Currently processing
        if self.currently_processing:
            console.print(f"\n[yellow]⚙️  Currently Processing ({len(self.currently_processing)} items):[/yellow]")
            for item in self.currently_processing[:5]:  # Show first 5
                console.print(f"  - {item}")
            if len(self.currently_processing) > 5:
                console.print(f"  ... and {len(self.currently_processing) - 5} more")
        
        # Overall progress
        progress = (self.total_completed / self.total_items * 100) if self.total_items > 0 else 0
        console.print(f"\n[bold]📊 Overall Progress:[/bold]")
        console.print(f"  Completed: {self.total_completed} / {self.total_items} ({progress:.1f}%)")
        console.print(f"  Failed: {self.total_failed}")
        console.print(f"  In Progress: {len(self.currently_processing)}")
        
        # Timing
        if self.start_time:
            elapsed = time.time() - self.start_time
            items_per_second = self.total_completed / elapsed if elapsed > 0 else 0
            remaining_items = self.total_items - self.total_completed
            eta_seconds = remaining_items / items_per_second if items_per_second > 0 else 0
            
            console.print(f"\n[bold]⏱️  Timing:[/bold]")
            console.print(f"  Elapsed: {self._format_duration(elapsed)}")
            console.print(f"  Est. Remaining: {self._format_duration(eta_seconds)}")
            console.print(f"  Speed: {items_per_second:.2f} items/second")
        
        # Costs
        console.print(f"\n[bold]💰 Costs:[/bold]")
        console.print(f"  Total Tokens: {self.total_tokens:,}")
        console.print(f"  Total Cost: ${self.total_cost:.4f}")
        
        console.print("="*80 + "\n")
        
        # Also log to file
        self._log_to_file()
    
    def print_summary(self):
        """Print final summary with Rich formatting"""
        console.print("\n" + "="*80)
        console.print("[bold green]✅ PROCESSING COMPLETE - FINAL SUMMARY[/bold green]")
        console.print("="*80 + "\n")
        
        # Create summary table
        table = Table(title="Product Line Summary", show_header=True, header_style="bold magenta")
        table.add_column("Product Line", style="cyan")
        table.add_column("Items", justify="right")
        table.add_column("Completed", justify="right", style="green")
        table.add_column("Failed", justify="right", style="red")
        table.add_column("Success Rate", justify="right")
        table.add_column("Duration", justify="right")
        
        for pl in sorted(self.product_lines.values(), key=lambda x: x.total_items, reverse=True):
            success_rate = (pl.completed_items / pl.total_items * 100) if pl.total_items > 0 else 0
            duration = self._format_duration(pl.get_duration())
            
            table.add_row(
                f"{pl.code} - {pl.name[:30]}",
                str(pl.total_items),
                str(pl.completed_items),
                str(pl.failed_items),
                f"{success_rate:.1f}%",
                duration
            )
        
        console.print(table)
        
        # Overall statistics
        total_duration = time.time() - self.start_time if self.start_time else 0
        overall_success = (self.total_completed / self.total_items * 100) if self.total_items > 0 else 0
        
        console.print(f"\n[bold]📊 Overall Statistics:[/bold]")
        console.print(f"  Total Items: {self.total_items}")
        console.print(f"  Completed: {self.total_completed} ({overall_success:.1f}%)")
        console.print(f"  Failed: {self.total_failed}")
        console.print(f"  Total Duration: {self._format_duration(total_duration)}")
        console.print(f"  Average Speed: {self.total_completed/total_duration:.2f} items/second" if total_duration > 0 else "N/A")
        
        console.print(f"\n[bold]💰 Final Costs:[/bold]")
        console.print(f"  Total Tokens: {self.total_tokens:,}")
        console.print(f"  Total Cost: ${self.total_cost:.4f}")
        console.print(f"  Cost per Item: ${self.total_cost/self.total_completed:.4f}" if self.total_completed > 0 else "N/A")
        
        console.print("\n" + "="*80 + "\n")
        
        # Save final report
        self._save_final_report()
    
    def get_live_display(self) -> Table:
        """Generate a live display table for Rich Live"""
        table = Table(title="🚀 Real-Time Processing Monitor", 
                     show_header=True, 
                     header_style="bold cyan",
                     title_style="bold magenta")
        
        table.add_column("Product Line", style="cyan", width=15)
        table.add_column("Status", width=12)
        table.add_column("Progress", width=30)
        table.add_column("Current Item", width=20)
        table.add_column("Duration", justify="right")
        
        for pl in sorted(self.product_lines.values(), key=lambda x: x.last_updated, reverse=True)[:10]:
            # Status with color
            if pl.status == 'completed':
                status = "[green]✓ Done[/green]"
            elif pl.status == 'in_progress':
                status = "[yellow]⚙️  Active[/yellow]"
            elif pl.status == 'failed':
                status = "[red]✗ Failed[/red]"
            else:
                status = "[dim]⏸️  Queued[/dim]"
            
            # Progress bar
            progress_pct = pl.get_progress_percent()
            bar_length = 20
            filled = int(bar_length * progress_pct / 100)
            bar = "█" * filled + "░" * (bar_length - filled)
            progress_str = f"{bar} {progress_pct:.0f}%"
            
            # Current item (truncated)
            current = (pl.current_item[:17] + "...") if pl.current_item and len(pl.current_item) > 20 else (pl.current_item or "-")
            
            # Duration
            duration = self._format_duration(pl.get_duration()) if pl.start_time else "-"
            
            table.add_row(
                pl.code,
                status,
                progress_str,
                current,
                duration
            )
        
        return table
    
    def _format_duration(self, seconds: float) -> str:
        """Format duration in human-readable format"""
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            return f"{seconds/60:.1f}m"
        else:
            hours = int(seconds / 3600)
            minutes = int((seconds % 3600) / 60)
            return f"{hours}h {minutes}m"
    
    def _log_to_file(self):
        """Log current status to file"""
        try:
            with open(self.log_file, 'a') as f:
                log_entry = {
                    'timestamp': datetime.now().isoformat(),
                    'total_items': self.total_items,
                    'completed': self.total_completed,
                    'failed': self.total_failed,
                    'in_progress': len(self.currently_processing),
                    'last_processed': self.last_processed_item.item_code if self.last_processed_item else None,
                    'total_cost': self.total_cost,
                    'total_tokens': self.total_tokens
                }
                f.write(json.dumps(log_entry) + '\n')
        except Exception as e:
            logger.error(f"Failed to write to log file: {e}")
    
    def _save_final_report(self):
        """Save final report to JSON"""
        report_file = Path("data/output/processing_report.json")
        report_file.parent.mkdir(parents=True, exist_ok=True)
        
        report = {
            'summary': {
                'total_items': self.total_items,
                'completed': self.total_completed,
                'failed': self.total_failed,
                'success_rate': (self.total_completed / self.total_items * 100) if self.total_items > 0 else 0,
                'total_duration_seconds': time.time() - self.start_time if self.start_time else 0,
                'total_cost': self.total_cost,
                'total_tokens': self.total_tokens,
                'timestamp': datetime.now().isoformat()
            },
            'product_lines': [
                {
                    'code': pl.code,
                    'name': pl.name,
                    'total_items': pl.total_items,
                    'completed': pl.completed_items,
                    'failed': pl.failed_items,
                    'duration_seconds': pl.get_duration()
                }
                for pl in self.product_lines.values()
            ]
        }
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        console.print(f"[green]✓ Final report saved to: {report_file}[/green]")


# Convenience function for simple monitoring
async def run_with_monitoring(
    async_func,
    product_lines: Dict[str, int],  # {code: item_count}
    update_interval_minutes: int = 15
):
    """
    Run an async function with monitoring enabled.
    
    Args:
        async_func: Async function to run
        product_lines: Dictionary of {product_line_code: item_count}
        update_interval_minutes: How often to print updates (default 15)
    """
    monitor = ProcessingMonitor(update_interval_seconds=update_interval_minutes * 60)
    
    # Register all product lines
    for code, count in product_lines.items():
        monitor.register_product_line(code, code, count)
    
    # Start monitoring
    await monitor.start_monitoring()
    
    try:
        # Run the main function
        result = await async_func(monitor)
        return result
    finally:
        # Stop monitoring and print summary
        await monitor.stop_monitoring()
