#!/usr/bin/env python3
"""Universal runner for lol-opgg scripts with venv management."""

import os
import sys
import subprocess
import venv
from pathlib import Path


def get_venv_path():
    """Get virtual environment path."""
    return Path(__file__).parent.parent / 'venv'


def ensure_venv():
    """Ensure virtual environment exists."""
    venv_path = get_venv_path()

    if not venv_path.exists():
        print(f"Creating virtual environment at {venv_path}...")
        venv.create(venv_path, with_pip=True)
        print("Virtual environment created")

    return venv_path


def get_python_executable(venv_path):
    """Get Python executable path based on OS."""
    if sys.platform == 'win32':
        return venv_path / 'Scripts' / 'python.exe'
    return venv_path / 'bin' / 'python'


def install_requirements(venv_path):
    """Install requirements if needed."""
    requirements_file = Path(__file__).parent.parent / 'requirements.txt'

    if not requirements_file.exists():
        print("No requirements.txt found")
        return

    python_exec = get_python_executable(venv_path)

    # Check if requirements are already installed
    result = subprocess.run(
        [str(python_exec), '-m', 'pip', 'list'],
        capture_output=True,
        text=True
    )

    installed = result.stdout.lower()

    with open(requirements_file) as f:
        needs_install = any(req.split('==')[0].lower() not in installed
                           for req in f.read().splitlines()
                           if req.strip() and not req.startswith('#'))

    if needs_install:
        print("Installing dependencies...")
        subprocess.check_call([
            str(python_exec), '-m', 'pip', 'install', '-r', str(requirements_file)
        ])
        print("Dependencies installed")


def run_script(script_name, *args):
    """Run a Python script from the scripts directory."""
    # Ensure venv
    venv_path = ensure_venv()

    # Install requirements if needed
    install_requirements(venv_path)

    # Get python executable
    python_exec = get_python_executable(venv_path)

    # Get script path
    script_dir = Path(__file__).parent
    script_path = script_dir / script_name

    if not script_path.exists():
        print(f"Error: Script not found: {script_path}")
        sys.exit(1)

    # Build command
    cmd = [str(python_exec), str(script_path)] + list(args)

    # Run script
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
    except KeyboardInterrupt:
        print("\nInterrupted")
        sys.exit(130)


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Universal runner for lol-opgg scripts",
        add_help=False
    )
    parser.add_argument('script', help="Script to run (e.g., champion_mapper.py)")
    parser.add_argument('args', nargs=argparse.REMAINDER, help="Arguments to pass to script")
    parser.add_argument('-h', '--help', action='store_true', help="Show help")

    args = parser.parse_args()

    if args.help or not args.script:
        parser.print_help()
        print("\nAvailable scripts:")
        script_dir = Path(__file__).parent
        for script in sorted(script_dir.glob('*.py')):
            if script.name != 'run.py':
                print(f"  - {script.name}")
        return

    # Run the script
    run_script(args.script, *args.args)


if __name__ == "__main__":
    main()
