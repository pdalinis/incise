"""Copy frozen bytes into a normally writable disposable benchmark project."""
import shutil


def copy_fixture(source, destination):
    shutil.copytree(source, destination)
    destination.chmod(0o755)
    for path in destination.rglob('*'):
        if not path.is_symlink():
            path.chmod(0o755 if path.is_dir() or path.stat().st_mode & 0o111 else 0o644)
