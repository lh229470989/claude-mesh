"""Build script to create Windows .exe using PyInstaller."""

import shutil
import subprocess
import sys
from pathlib import Path


def sync_web_dist() -> bool:
    """Sync web-dashboard build output to the Python package directory."""
    project_root = Path(__file__).parent.resolve()
    source = project_root / "web-dashboard" / "out"
    dest = project_root / "src" / "team_bus_mcp" / "web" / "dist"

    if not source.exists():
        print("ERROR: web-dashboard/out/ not found.")
        print("Please run 'npm run build' in web-dashboard/ first.")
        return False

    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)
    print(f"Synced web dashboard: {source} -> {dest}")
    return True


def main() -> None:
    """Build the team-bus executable."""
    if not sync_web_dist():
        sys.exit(1)

    # Check if PyInstaller is installed
    try:
        import PyInstaller
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # Build using the spec file
    print("Building team-bus .exe (this may take a few minutes)...")
    result = subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", "team-bus.spec"],
        capture_output=False,
    )

    if result.returncode == 0:
        output_dir = Path("dist/team-bus")
        exe_path = output_dir / "team-bus.exe"
        print(f"\nBuild successful!")
        print(f"Executable: {exe_path.absolute()}")
        print(f"Output directory: {output_dir.absolute()}")
    else:
        print("Build failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
