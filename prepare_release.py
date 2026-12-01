"""Build a public ZIP from an explicit allowlist, without repository history."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parent
PUBLIC = [
    '.gitattributes', '.gitignore', '.env.example', 'README.md',
    'GITHUB_DESCRIPTION.md', 'PRIVACY_AUDIT.md', 'app_paths.py', 'interface.py', 'skello_money.py',
    'manual_shifts.py', 'session_store.py', 'prepare_release.py', 'build.ps1',
    'requirements.txt', 'requirements-build.txt', 'test_calculation.py', 'test_manual_shifts.py',
    'Launch Skello Money.bat', 'assets/logo.png', 'assets/logo.ico', 'assets/README.md',
    'dist/SkelloMoney.exe',
]

def check_text(name, data):
    text = data.decode('utf-8-sig')
    patterns = [r'https?://api\.skello\.io/users/\d+/feeds/[^\s"\']+',
                r'[A-Za-z]:[\\/]Users[\\/][^\s"\']+',
                r'(?im)^SKELLO_URL\s*=\s*["\']?https?://',
                r'(?i)(?:ghp_|github_pat_|sk-proj-)[A-Za-z0-9_\-]{15,}']
    if any(re.search(pattern, text) for pattern in patterns):
        raise ValueError('Potential private data in ' + name)

def main():
    manifest = []
    output = ROOT / 'dist' / 'SkelloMoney-GitHub.zip'
    pending = output.with_suffix('.zip.tmp')
    with zipfile.ZipFile(pending, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in PUBLIC:
            data = (ROOT / name).read_bytes()
            if Path(name).suffix not in ('.exe', '.png', '.ico'):
                check_text(name, data)
            archive.writestr(name, data)
            manifest.append({'file': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        archive.writestr('PUBLIC_MANIFEST.json', json.dumps(manifest, indent=2))
    pending.replace(output)
    print(f'Archive publique : {len(manifest)} fichiers + manifeste, sans historique Git.')

if __name__ == '__main__':
    main()
