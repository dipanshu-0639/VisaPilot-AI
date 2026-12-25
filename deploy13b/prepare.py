"""Use the existing OCR interpreter. No installs or database changes."""
from importlib import metadata
from pathlib import Path
import re
import sys
from db_image import adapt

folder = Path(__file__).resolve().parent
root = folder.parent
if Path(sys.prefix).resolve() != (root / 'venv312').resolve():
    sys.exit(r"Run .\venv312\Scripts\python.exe .\deploy13b\prepare.py from your project root.")
for key in ['backend/api/main.py','backend/database/connection.py','backend/services/passport_ocr.py',
            'requirements.txt','requirements-api.txt','requirements-langchain.txt','.env','data/visa_guides',
            'data/visa_rules','examples/phase4']:
    if not (root/key).exists():
        sys.exit('Missing project path: '+key)
adapt((root/'backend/database/connection.py').read_text(encoding='utf-8-sig'))
for key in ['data/templates/japan/000124525.pdf','data/templates/singapore/form14a.pdf']:
    if not (root/key).is_file():
        print('Optional form template missing:', key)
pins=[]
for pkg in ('paddleocr','paddlepaddle','paddlex'):
    try:
        version=metadata.version(pkg)
    except metadata.PackageNotFoundError:
        if pkg=='paddlex':
            continue
        sys.exit('Missing '+pkg+' in venv312. Stop here and share this package name. No packages were changed.')
    if not re.fullmatch(r'[a-zA-Z0-9.]+',version):
        sys.exit('Check local version for '+pkg)
    pins.append(pkg+'=='+version)
out=folder/'ocr.generated.txt'
if out.is_symlink():
    sys.exit('Unexpected linked output')
out.write_text('\n'.join(pins)+'\n',encoding='ascii')
print(*pins,sep='\n')
print('Prepared for Docker. Local backend and database unchanged.')
