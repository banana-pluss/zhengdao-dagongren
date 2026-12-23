"""Only include reviewed application files, never local credentials or test data."""
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parents[1]
out = root.parent / 'release'
out.mkdir(exist_ok=True)

def pack(name, patterns):
    with tarfile.open(out / name, 'w:gz') as archive:
        for pattern in patterns:
            for src in sorted(root.glob(pattern)):
                if src.is_file() and not src.is_symlink() and not src.name.startswith('.'):
                    archive.add(src, arcname=src.relative_to(root).as_posix(), recursive=False)

assert (root / 'web/dist/index.html').is_file()
common = ['server/*.py', 'server/requirements*.txt', 'db/*.sql', 'deploy/*.service',
          'deploy/*.timer', 'deploy/*.sh']
pack('zhengdao-ubuntu.tar.gz', common + ['web/dist/index.html', 'web/dist/assets/*.js', 'web/dist/assets/*.css'])
pack('zhengdao-source.tar.gz', common + ['README.md', 'web/index.html', 'web/package*.json', 'web/vite.config.js',
     'web/src/**/*.vue', 'web/src/**/*.js', 'web/src/**/*.css','deploy/package.py'])
