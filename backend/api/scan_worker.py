"""One isolated OCR request. Stage markers contain no image or passport data."""
import json
from pathlib import Path
import sys


def main():
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'services'))
    source,output=map(Path,sys.argv[1:3])
    stage=output.with_suffix('.stage')

    def mark(label):
        with stage.open('a',encoding='ascii') as log:
            log.write(label+'\n')

    def watch(module, name, label):
        fn=getattr(module,name)
        def wrapped(*args,**kwargs):
            mark(label)
            return fn(*args,**kwargs)
        setattr(module,name,wrapped)

    try:
        mark('imports')
        from visa_rules_engine import from_image
        mark('ocr_import')
        import passport_ocr
        mark('parser_import')
        import passport_parser, mrz_parser
        watch(passport_ocr,'extract_passport_text','page_ocr')
        watch(passport_ocr,'extract_mrz_region','mrz_crop')
        watch(mrz_parser,'parse_mrz','mrz_check')
        watch(passport_parser,'parse_passport','parse')
        passport=from_image(source)
        if not isinstance(passport,dict): return 22
        mark('save')
        tmp=output.with_suffix('.partial')
        tmp.write_text(json.dumps(passport,default=str),encoding='utf-8')
        tmp.replace(output)
        mark('result_ready')
    except ImportError:
        return 21
    except Exception:
        return 22
    return 0


if __name__=='__main__':
    sys.exit(main())
