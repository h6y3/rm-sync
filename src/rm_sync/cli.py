import logging
import sys
import click
from rich.console import Console
from rich.logging import RichHandler
from pathlib import Path

from .config import Settings
from .sync import SyncManager
from .client import RmapiClient

console = Console()

def setup_logging(verbose: bool):
    """Configure rich logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True)]
    )

@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
@click.option("--config", "-c", type=click.Path(exists=True, dir_okay=False), help="Path to config file")
@click.pass_context
def cli(ctx, verbose, config):
    """reMarkable Sync & Convert Tool."""
    setup_logging(verbose)
    
    # Load settings
    config_path = Path(config) if config else None
    settings = Settings.load(config_path)
    
    ctx.obj = {"settings": settings}

@cli.command()
@click.pass_context
def sync(ctx):
    """Sync files from Cloud to Local."""
    settings = ctx.obj["settings"]
    manager = SyncManager(settings)
    
    console.print(f"[bold green]Starting sync...[/bold green]")
    console.print(f"Root: {settings.storage.root_path}")
    
    try:
        report = manager.sync()
        console.print("\n[bold]Sync Complete![/bold]")
        console.print(f"Downloaded: {report.files_downloaded}")
        console.print(f"Converted:  {report.files_converted}")
        console.print(f"Failed:     {report.files_failed}")
        
        if report.errors:
            console.print("\n[red]Errors:[/red]")
            for err in report.errors:
                console.print(f"- {err}")
                
    except Exception as e:
        console.print(f"[bold red]Sync Failed:[/bold red] {e}")
        if settings.conversion.enabled:
             logging.exception("Detailed error:")
        sys.exit(1)

@cli.command()
@click.pass_context
def list(ctx):
    """List files on reMarkable cloud."""
    settings = ctx.obj["settings"]
    client = RmapiClient(settings)
    
    console.print("[bold]Fetching file list...[/bold]")
    files = client.list_files("/")
    
    for f in files:
        ftype = "[blue]DIR [/blue]" if f.type == "Collection" else "[green]FILE[/green]"
        console.print(f"{ftype} {f.path} ({f.id})")

@cli.command()
@click.pass_context
def config(ctx):
    """Show current configuration."""
    settings = ctx.obj["settings"]
    console.print(settings.model_dump_json(indent=2))

if __name__ == "__main__":
    cli()
