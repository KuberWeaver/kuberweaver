"""Create the Compose-only PostgreSQL credentials once, never on a restart."""
import fcntl
import os
import secrets
import tempfile
from pathlib import Path

FILES = {'postgres-password', 'app-password', 'database-url'}


def initialize(root: Path, app_uid: int) -> Path:
    bundle = root / 'credentials'
    with (root / '.bootstrap.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if bundle.exists() or bundle.is_symlink():
            if (bundle.is_symlink() or not bundle.is_dir()
                    or {p.name for p in bundle.iterdir()} != FILES
                    or any(p.is_symlink() or not p.is_file() or p.stat().st_size == 0 for p in bundle.iterdir())):
                raise RuntimeError('PostgreSQL credential bundle is incomplete; restore it rather than regenerating passwords.')
            return bundle
        with tempfile.TemporaryDirectory(dir=root, prefix='.bootstrap-') as scratch:
            staged = Path(scratch) / 'credentials'
            staged.mkdir(mode=0o700)
            password = secrets.token_urlsafe(36)
            values = {
                'postgres-password': (secrets.token_urlsafe(36), 0o400, os.getuid()),
                # The init script runs as the postgres OS account. This file
                # is only inside a dedicated volume mounted by the stack.
                'app-password': (password, 0o444, os.getuid()),
                'database-url': (f'host=db dbname=kuberweaver user=kuberweaver password={password}', 0o600, app_uid),
            }
            for name, (value, mode, owner) in values.items():
                path = staged / name
                path.write_text(value + '\n')
                path.chmod(mode)
                if owner != os.getuid():
                    os.chown(path, owner, -1)
            staged.chmod(0o755)
            staged.rename(bundle)
        return bundle


if __name__ == '__main__':
    os.umask(0o077)
    initialize(Path('/run/kuberweaver'), 10001)
