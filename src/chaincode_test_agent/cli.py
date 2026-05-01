"""CLI entry point for the Fabric Chaincode Test Agent."""

import asyncio
import logging
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from .config import Config
from .agent import ChaincodeTestAgent

console = Console()


@click.group()
@click.option("--config", "-c", type=click.Path(), help="Path to YAML config file")
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
@click.pass_context
def main(ctx, config, verbose):
    """Fabric Chaincode Test Agent — AI-powered chaincode testing.

    Analyze chaincode logic, generate tests, run them, and get coverage reports.
    """
    ctx.ensure_object(dict)
    ctx.obj["config_path"] = config
    ctx.obj["verbose"] = verbose

    if verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(name)s: %(message)s")
    else:
        logging.basicConfig(level=logging.INFO, format="%(message)s")


@main.command()
@click.argument("chaincode_path", type=click.Path(exists=True))
@click.option("--config", "-c", "config_path", type=click.Path(), help="Config file")
@click.pass_context
def analyze(ctx, chaincode_path, config_path):
    """Analyze chaincode and display test case design."""
    config = Config(config_path or ctx.obj.get("config_path"))
    agent = ChaincodeTestAgent(config=config)

    console.print(f"[bold blue]Analyzing chaincode:[/bold blue] {chaincode_path}")
    console.print(f"[dim]AI Backend: {agent.backend.name}[/dim]\n")

    analysis = asyncio.run(agent.analyze(chaincode_path))

    # Display functions
    table = Table(title=f"Detected Functions ({len(analysis.get('functions', []))})")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="magenta")
    table.add_column("Returns")
    for func in analysis.get("functions", []):
        table.add_row(func["name"], func["type"], func.get("returns", ""))
    console.print(table)

    console.print()

    # Display test cases
    test_cases = analysis.get("test_cases", [])
    table2 = Table(title=f"Generated Test Cases ({len(test_cases)})")
    table2.add_column("Name", style="green")
    table2.add_column("Function", style="cyan")
    table2.add_column("Branch", style="yellow")
    table2.add_column("Description")
    for tc in test_cases:
        table2.add_row(
            tc.get("name", ""),
            tc.get("function", ""),
            tc.get("branch", ""),
            tc.get("description", ""),
        )
    console.print(table2)

    # Display branch metrics
    branches = analysis.get("branches", {})
    if branches:
        console.print()
        console.print(Panel(
            f"Branch Metrics: {branches.get('total_branches', 0)} total branches "
            f"({branches.get('if_statements', 0)} if, {branches.get('switch_statements', 0)} switch, "
            f"{branches.get('error_checks', 0)} error checks)",
            title="Code Complexity",
        ))


@main.command()
@click.argument("chaincode_path", type=click.Path(exists=True))
@click.option("--output", "-o", type=click.Path(), help="Output path for test file")
@click.option("--config", "-c", "config_path", type=click.Path(), help="Config file")
@click.pass_context
def generate(ctx, chaincode_path, output, config_path):
    """Generate Go test code from chaincode analysis."""
    config = Config(config_path or ctx.obj.get("config_path"))
    agent = ChaincodeTestAgent(config=config)

    console.print(f"[bold blue]Analyzing chaincode:[/bold blue] {chaincode_path}")
    analysis = asyncio.run(agent.analyze(chaincode_path))

    if output is None:
        chaincode_dir = Path(chaincode_path).parent if Path(chaincode_path).is_file() else Path(chaincode_path)
        output = str(chaincode_dir / f"{chaincode_dir.name}_generated_test.go")

    console.print(f"[bold blue]Generating test code...[/bold blue]")
    test_code = asyncio.run(agent.generate(analysis, output))

    console.print(Panel(
        f"Test file generated: {output}\n"
        f"Size: {len(test_code)} bytes\n"
        f"Test cases: {len(analysis.get('test_cases', []))}",
        title="Generation Complete",
        style="green",
    ))


@main.command()
@click.argument("chaincode_path", type=click.Path(exists=True))
@click.option("--output-dir", "-o", type=click.Path(), help="Output directory for reports")
@click.option("--config", "-c", "config_path", type=click.Path(), help="Config file")
@click.pass_context
def run(ctx, chaincode_path, output_dir, config_path):
    """Run the full testing pipeline (analyze -> generate -> test -> report)."""
    config = Config(config_path or ctx.obj.get("config_path"))
    agent = ChaincodeTestAgent(config=config)

    console.print(f"[bold blue]Starting full test pipeline[/bold blue]")
    console.print(f"[dim]Chaincode: {chaincode_path}[/dim]")
    console.print(f"[dim]AI Backend: {agent.backend.name}[/dim]\n")

    result = asyncio.run(agent.run(chaincode_path, output_dir=output_dir))

    # Summary
    console.print()
    console.print(Panel(
        f"Duration: {result['duration']:.1f}s\n"
        f"Tests: {'PASSED' if result['test_results']['success'] else 'FAILED'}\n"
        f"Coverage: {result['coverage_report'].percentage if result['coverage_report'] else 'N/A'}%\n"
        f"Report: {result['report_path']}",
        title="Pipeline Complete",
        style="green" if result["test_results"]["success"] else "red",
    ))


@main.command()
@click.argument("coverage_file", type=click.Path(exists=True))
@click.option("--output", "-o", type=click.Path(), help="Output report path")
@click.option("--threshold", "-t", type=float, default=80.0, help="Coverage threshold %")
def report(coverage_file, output, threshold):
    """Generate a coverage report from an existing profile file."""
    from .coverage_collector import CoverageCollector
    from .report_generator import ReportGenerator

    collector = CoverageCollector()
    collector_result = collector.parse_profile(coverage_file)
    collector_result.threshold = threshold

    summary = collector.summary(collector_result)
    console.print(Panel(summary, title="Coverage Summary", style="cyan"))

    if output:
        report_gen = ReportGenerator()
        md = report_gen.generate_markdown(
            coverage_report=collector_result,
            project_name=Path(coverage_file).stem,
        )
        saved = report_gen.save(md, output)
        console.print(f"[green]Report saved to:[/green] {saved}")


if __name__ == "__main__":
    main()
