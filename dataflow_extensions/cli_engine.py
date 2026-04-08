"""
DataFlow Engine CLI - 运行 YAML 配置的 Pipeline

支持从 YAML 配置文件动态构建并执行 dataflow pipeline。

用法：
    dataflow-engine --config configs/my_pipeline.yaml
    dataflow-engine --config configs/my_pipeline.yaml --partitions 100 --max-parallelism 4
"""

import os
import sys
from pathlib import Path
from typing import Optional

try:
    import typer
    from colorama import Fore, Style
except ImportError as e:
    print(f"Missing dependencies: {e}")
    print("Please install: pip install typer colorama")
    sys.exit(1)

# 导入 dataflow-extensions 的配置加载器
try:
    from dataflow_extensions.config_loader import PipelineConfigLoader
except ImportError:
    PipelineConfigLoader = None


app = typer.Typer(
    help="DataFlow Engine CLI (dataflow-engine) - Run pipelines from YAML config files.",
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _echo(msg: str, color: str = None):
    if color:
        print(f"{color}{msg}{Style.RESET_ALL}")
    else:
        print(msg)


def run_pipeline(
    config_path: str,
    partitions: Optional[int] = None,
    max_parallelism: Optional[int] = None,
    dry_run: bool = False,
) -> bool:
    if PipelineConfigLoader is None:
        _echo("Error: PipelineConfigLoader not found.", Fore.RED)
        return False

    config_path = Path(config_path)
    if not config_path.exists():
        _echo(f"Config file not found: {config_path}", Fore.RED)
        return False

    try:
        os.environ.setdefault("DF_API_KEY", "EMPTY")
        _echo(f"Loading config from: {config_path}", Fore.CYAN)
        loader = PipelineConfigLoader(str(config_path))

        _echo("\n" + "=" * 60, Fore.BLUE)
        _echo("Pipeline Configuration", Fore.YELLOW)
        _echo("=" * 60, Fore.BLUE)

        metadata = loader.config.metadata
        if metadata:
            _echo(f"Name: {metadata.get('name', 'Unknown')}", Fore.GREEN)
            _echo(f"Description: {metadata.get('description', 'N/A')}", Fore.GREEN)

        _echo(f"\nPipeline Type: {loader.config.pipeline_type}", Fore.GREEN)
        _echo(f"Steps: {' -> '.join(loader.config.steps)}", Fore.GREEN)

        _echo(f"\nDataSource: {loader.config.data_source.type}", Fore.GREEN)
        for key, value in loader.config.data_source.params.items():
            if key in ["ak", "sk"]:
                _echo(f"  {key}: {'*' * len(value)}", Fore.WHITE)
            else:
                _echo(f"  {key}: {value}", Fore.WHITE)

        _echo(f"\nStorage: {loader.config.storage.type}", Fore.GREEN)
        for key, value in loader.config.storage.params.items():
            if key in ["ak", "sk"]:
                _echo(f"  {key}: {'*' * len(value)}", Fore.WHITE)
            elif key in ["data_source"]:
                continue  # 跳过，已在 DataSource 部分展示
            else:
                _echo(f"  {key}: {value}", Fore.WHITE)

        if loader.config.media_storage:
            _echo(f"\nMediaStorage: {loader.config.media_storage.type}", Fore.GREEN)
            for key, value in loader.config.media_storage.params.items():
                if key in ["ak", "sk"]:
                    _echo(f"  {key}: {'*' * len(value)}", Fore.WHITE)
                else:
                    _echo(f"  {key}: {value}", Fore.WHITE)

        if loader.config.serving:
            _echo("\nServing:", Fore.GREEN)
            for name, cfg in loader.config.serving.items():
                _echo(f"  - {name}: {cfg.type}", Fore.WHITE)
                for key, value in cfg.params.items():
                    if key in ["ak", "sk", "api_key"]:
                        _echo(f"      {key}: {'*' * len(value)}", Fore.WHITE)
                    else:
                        _echo(f"      {key}: {value}", Fore.WHITE)

        if loader.config.operators:
            _echo("\nOperators:", Fore.GREEN)
            for name, cfg in loader.config.operators.items():
                _echo(f"  - {name}: {cfg.type}", Fore.WHITE)
                _echo(f"      Input: {cfg.keys.input}", Fore.WHITE)
                _echo(f"      Output: {cfg.keys.output}", Fore.WHITE)

        exec_config = loader.config.execution
        final_partitions = partitions or exec_config.partitions
        final_parallelism = max_parallelism or exec_config.max_parallelism

        _echo(f"\nExecution:", Fore.GREEN)
        _echo(f"  Configured Partitions: {exec_config.partitions}", Fore.WHITE)
        _echo(
            f"  Configured Max Parallelism: {exec_config.max_parallelism}", Fore.WHITE
        )
        _echo(f"  Final Partitions: {final_partitions}", Fore.YELLOW)
        _echo(f"  Final Max Parallelism: {final_parallelism}", Fore.YELLOW)

        _echo("=" * 60, Fore.BLUE + "\n")

        if dry_run:
            _echo("Dry run mode. Skipping execution.", Fore.YELLOW)
            return True

        _echo("Building pipeline...", Fore.CYAN)
        pipeline = loader.build()

        _echo("Compiling pipeline...", Fore.CYAN)
        pipeline.compile()

        _echo(
            f"\nStarting execution (partitions={final_partitions}, max_parallelism={final_parallelism})...",
            Fore.CYAN,
        )
        _echo("-" * 60, Fore.BLUE)

        pipeline.forward(max_parallelism=final_parallelism)

        _echo("-" * 60, Fore.BLUE)
        _echo("Pipeline completed successfully!", Fore.GREEN)

        return True

    except Exception as e:
        _echo(f"\nError: {e}", Fore.RED)
        import traceback

        traceback.print_exc()
        return False


@app.command()
def run(
    config: str = typer.Option(
        None, "--config", "-c", help="YAML config file path", show_default=False
    ),
    partitions: Optional[int] = typer.Option(
        None, "--partitions", "-p", help="Number of partitions"
    ),
    max_parallelism: Optional[int] = typer.Option(
        None, "--max-parallelism", "-m", help="Max parallelism"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show config without executing"
    ),
):
    if config is None:
        _echo("Error: --config is required", Fore.RED)
        raise typer.Exit(code=1)

    ok = run_pipeline(config, partitions, max_parallelism, dry_run)
    if not ok:
        raise typer.Exit(code=1)


@app.command()
def info(
    config: str = typer.Option(
        None, "--config", "-c", help="YAML config file path", show_default=False
    ),
):
    if config is None:
        _echo("Error: --config is required", Fore.RED)
        raise typer.Exit(code=1)

    ok = run_pipeline(config, dry_run=True)
    if not ok:
        raise typer.Exit(code=1)


def main():
    app()


if __name__ == "__main__":
    main()
