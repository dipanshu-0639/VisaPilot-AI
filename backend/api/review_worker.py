"""Isolated venv312 document and photo checks. Never return extracted document text."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'services'))


def documents(folder, mode, params):
    from document_extractor import extract_text
    from document_classifier import classify, check_fields
    from document_verification import MAPPING
    from visa_rules_engine import rules_for

    rule = rules_for(params['destination']) if mode == 'verify' else None
    files, candidates = [], set()
    for index, path in enumerate(sorted(folder.iterdir()), 1):
        kind, flags = 'unreadable', []
        try:
            text = extract_text(path)
            kind = classify(text)
            if kind in ('unknown','ambiguous','passport'):
                flags.append('inspect_manually')
            elif rule:
                flags = check_fields(text, kind, {'given_name': params['full_name']},
                                     params['arrival'], params['departure'])
                item = MAPPING.get(kind)
                if item in rule['checklist'] and not flags:
                    candidates.add(item)
        except ImportError:
            flags = ['ocr_dependency_unavailable']
        except Exception:
            flags = ['read_failed']
        files.append(dict(index=index,type=kind,flags=flags))
    out = dict(files=files,requires_manual_review=True,
               status='check_flags' if any(f['flags'] for f in files) else 'manual_review')
    if rule:
        out.update(destination=params['destination'],rules_checked=rule['checked'],
                   candidate_documents=sorted(candidates),
                   remaining_checklist=[x for x in rule['checklist'] if x not in candidates],
                   notice='Compared with the supplied name and trip dates. Passport and photo are separate checks. Candidates need review.')
    else:
        out['notice']='English keyword matches only. Review original files.'
    return out


def main():
    mode, work = sys.argv[1], Path(sys.argv[2])
    params = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    if mode == 'photo':
        from photo_validation import validate_photo
        result = validate_photo(next((work/'files').iterdir()), params['destination'])
    else:
        result = documents(work/'files',mode,params)
    (work/'out.json').write_text(json.dumps(result,allow_nan=False),encoding='utf-8')


if __name__=='__main__':
    try:
        main()
    except ImportError:
        sys.exit(21)
    except ValueError:
        sys.exit(22)
    except Exception:
        sys.exit(23)
