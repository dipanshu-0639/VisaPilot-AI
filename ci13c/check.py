"""Read-only local check. Reports counts for private paths, never their contents."""
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parents[1]
def git(*args):
    return subprocess.run(['git','-C',str(root),*args],capture_output=True)
def sensitive(path):
    parts=path.lower().split('/')
    name=parts[-1]
    return (any(p in {'uploads','generated_forms','private','venv312','.venv-api','.venv-rag','node_modules','__pycache__'} for p in parts)
            or (name.startswith('.env') and name not in {'.env.example','.env.sample'})
            or name.endswith(('.pem','.key','.pfx','.p12','.sql','.dump','.log','.sqlite','.sqlite3','.zip'))
            or name in {'build-log.txt','compose.backend.before-lite.yaml','ocr.generated.txt','passport_ocr_lite.py'})
def main():
    bad=False
    required="""frontend/package-lock.json frontend/package.json frontend/index.html frontend/src/main.tsx
frontend/tsconfig.json frontend/vite.config.ts frontend/VisaPilot.Dockerfile frontend/preview.visapilot.mjs
frontend/VisaPilot.Dockerfile.dockerignore requirements-api.txt requirements-langchain.txt requirements.txt
backend/api/main.py backend/services/passport_ocr.py backend/database/connection.py alembic.ini
deploy13b/Dockerfile deploy13b/Dockerfile.dockerignore deploy13b/db_image.py
.github/workflows/visapilot-ci.yml ci13c/ocr-pins.txt""".split()
    required += [f'examples/phase4/0{i}.pdf' for i in range(1,5)]
    for p in ['api_tests/test*.py','backend/**/*.py','data/visa_rules/*.json','data/visa_guides/*.json','data/photo_rules/*.json','frontend/src/**/*.tsx','frontend/src/**/*.ts','frontend/src/**/*.css','frontend/src/**/*.jpg']:
        group=[f.relative_to(root).as_posix() for f in root.glob(p) if f.is_file()]
        if not group and p.startswith(('api_tests','data/')): required.append(p)
        required.extend(group)
    required=set(required)
    missing=sorted(p for p in required if not (root/p).is_file())
    if missing:
        print('Missing local inputs:',*missing[:10],sep='\n  ')
        bad=True
    else: print('Local CI inputs found.')
    for file,needle in [('deploy13b/Dockerfile','numpy==2.3.5'),('frontend/VisaPilot.Dockerfile','.vite-temp')]:
        if (root/file).exists() and needle not in (root/file).read_text(encoding='utf-8-sig'):
            print('Check Phase 13 fixes in',file)
            bad=True
    generated=root/'deploy13b/ocr.generated.txt'
    if generated.exists() and (generated.read_text(encoding='utf-8-sig').split()!=
                              (root/'ci13c/ocr-pins.txt').read_text().split()):
        print('Review OCR pin differences before publishing.')
        bad=True
    try: repo=git('rev-parse','--show-toplevel')
    except FileNotFoundError: sys.exit('Git is unavailable. Git checks skipped.')
    if repo.returncode: sys.exit('No Git repository here. Git checks skipped.')
    if Path(repo.stdout.decode().strip()).resolve()!=root: sys.exit('Check the Git root before staging.')
    index=git('ls-files','-z')
    if index.returncode: sys.exit('Could not check the Git index.')
    tracked=set(index.stdout.decode('utf-8','replace').split('\0'))-{''}
    count=sum(sensitive(p) for p in tracked)
    if count:
        print('STOP. Review potentially private or generated paths in the Git index. Count:',count)
        bad=True
    absent=sorted(required-tracked)
    if absent:
        print('Inputs outside Git index:',len(absent),'- review before staging. First 10:',*absent[:10],sep='\n  ')
        bad=True
    print('Path checks only. Review file contents and Git history separately.')
    if bad: sys.exit(1)
    print('Local path checks passed.')
if __name__=='__main__': main()
