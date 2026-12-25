"""VisaPilot Japan tourist application draft. All applicant processing stays local."""
import argparse
from datetime import date
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4

import pymupdf as pdf

if __package__:
    from . import form_generator as base
else:
    import form_generator as base

ROOT = Path(__file__).resolve().parents[2]
URL = 'https://www.mofa.go.jp/files/000124525.pdf'
DIGEST = '0217f06c20d597a3602673f0c85fbf01fcf27f38e7acdf3ffc43ad4c1eb8591e'
TEMPLATE = ROOT / 'data/templates/japan/000124525.pdf'
FIELDS = {
    'surname':'T2[0]', 'given_name':'T7[0]', 'passport_number':'T49[0]',
    'date_of_birth':'T14[0]', 'place_of_birth':'T16[0]', 'place_of_issue':'T57[1]',
    'date_of_issue':'T53[0]', 'date_of_expiry':'T59[0]', 'purpose':'T68[2]',
    'arrival':'T66[0]', 'stay':'T68[3]', 'email':'T3[1]',
    'issuing_authority':'T57[0]', 'port':'T68[0]', 'airline':'T68[1]',
    'hotel_name':'emp_name[1]', 'hotel_phone':'emp_tel[1]', 'hotel_address':'emp_adr[1]',
    'previous_stays':'T64[0]', 'current_address':'T0[1]', 'telephone':'T97[0]',
    'mobile':'T3[0]', 'occupation':'T5[0]', 'employer_name':'emp_name[0]',
    'employer_phone':'emp_tel[0]', 'employer_address':'emp_adr[0]'
}
CORE = ('surname','given_name','passport_number','date_of_birth','place_of_birth',
        'place_of_issue','date_of_issue','date_of_expiry','arrival','departure','email')
EXTRA = (set(FIELDS) - set(CORE) - {'purpose','stay'}) | {'birth_country','email'}
DATES = ('date_of_birth','date_of_issue','date_of_expiry','arrival','departure')


def checked(blob):
    if hashlib.sha256(blob).hexdigest() != DIGEST:
        raise ValueError('Unexpected MOFA template version. Stop and review the field map.')
    return blob


def install(local=None):
    if TEMPLATE.exists():
        checked(TEMPLATE.read_bytes())
    else:
        if local:
            data = checked(local.read_bytes())
        else:
            try:
                with urlopen(Request(URL, headers={'User-Agent':'VisaPilot/1.0 (Japan PDF template installer)'}), timeout=40) as response:
                    data = checked(response.read(12_000_000))
            except OSError as error:
                raise ValueError(f'Download failed ({error}). Save {URL} and run --setup-file PATH_TO_PDF.') from error
        TEMPLATE.parent.mkdir(parents=True, exist_ok=True)
        with TEMPLATE.open('xb') as target:
            target.write(data)
    print('Verified template', TEMPLATE)


def read_sheet(path):
    with pdf.open(path) as doc:
        if len(doc) != 1:
            raise ValueError('Expected one Phase 8A worksheet.')
        page = doc[0]
        text = page.get_text()
        items = [(w.field_name,w.field_value or '') for w in page.widgets()]
        values = dict(items)
        names = {k for row in base.ROWS for k,_ in row}
        if (len(items)!=len(names) or set(values)!=names or 'TRAVEL WORKSHEET' not in text
                or values['destination']!='Japan' or values['purpose']!='Tourism'):
            raise ValueError('Select an editable Phase 8A Japan tourism worksheet.')
        if 'DEMO DATA' in text:
            raise ValueError('Use --demo for synthetic examples.')
        return values


def prepare(src, extra):
    if not isinstance(extra,dict) or set(extra)-EXTRA:
        raise ValueError('Check details keys against examples/japan_details.json.')
    def clean(v):
        if v is None:
            return ''
        if not isinstance(v,str) or (v and (not v.isascii() or not v.isprintable())):
            raise ValueError('Use single-line printable ASCII. Check official passport spelling.')
        return v.strip()
    raw = {k:clean(src.get(k)) for k in CORE}
    raw.update({k:clean(v) for k,v in extra.items() if v})
    if not raw['passport_number'] or not (raw['surname'] or raw['given_name']):
        raise ValueError('Check passport number and name before export.')
    dates = {k:date.fromisoformat(raw[k]) for k in DATES if raw[k]}
    if not {'arrival','departure'} <= dates.keys() or dates['departure'] < dates['arrival']:
        raise ValueError('Check trip dates.')
    if 'date_of_expiry' in dates and dates['date_of_expiry'] < dates['departure']:
        raise ValueError('Passport expires before the trip ends. Review passport dates.')
    for a,b in zip(DATES[:2],DATES[1:3]):
        if a in dates and b in dates and dates[a] >= dates[b]:
            raise ValueError('Check passport date order.')
    for key,value in dates.items():
        raw[key] = value.strftime('%d/%m/%Y')
    raw['stay'] = str((dates['departure']-dates['arrival']).days+1)+' days'
    raw['purpose'] = 'Tourism'
    country = raw.get('birth_country')
    if country and raw['place_of_birth'] and not raw['place_of_birth'].upper().endswith(country.upper()):
        raw['place_of_birth'] += ', '+country
    return {k:raw[k] for k in FIELDS if raw.get(k)}


def widgets(page):
    return {w.field_name.split('.')[-1]:w for w in page.widgets()
            if w.field_type == pdf.PDF_WIDGET_TYPE_TEXT}


def render(template, values, demo=False):
    with pdf.open(stream=checked(template),filetype='pdf') as doc:
        # Keep the native editable AcroForm fields. Avoid a stale blank XFA layer.
        ref = int(doc.xref_get_key(doc.pdf_catalog(),'AcroForm')[1].split()[0])
        doc.xref_set_key(ref,'XFA','null')
        doc.xref_set_key(ref,'NeedsRendering','false')
        page = doc[0]
        fields = widgets(page)
        for key,value in values.items():
            w = fields[FIELDS[key]]
            size = min(9.5,(w.rect.width-6)/pdf.get_text_length(value,fontsize=1))
            if size < 7 or (w.text_maxlen and len(value)>w.text_maxlen):
                raise ValueError(key+' exceeds the field capacity. Review it manually. No PDF saved.')
            w.text_font = 'Helv'
            w.text_fontsize = size
            w.text_color = (0,0,0)
            w.field_value = value
            w.update()
        if demo:
            for p in doc:
                p.insert_text((65,26),'DEMO ONLY  /  FICTIONAL DATA  /  DO NOT SUBMIT',
                              fontname='hebo',fontsize=11,color=(.75,.1,.1))
        blob = doc.tobytes(garbage=3,deflate=True)
    with pdf.open(stream=blob,filetype='pdf') as doc:
        page = doc[0]
        fields = widgets(page)
        if len(doc)!=2 or any(fields[FIELDS[k]].field_value!=v for k,v in values.items()):
            raise ValueError('Saved field verification failed.')
        second = doc[1]
        if any(w.field_value not in ('Off','',None) for w in second.widgets()):
            raise ValueError('Unexpected data on page two.')
    return blob


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument('--setup',action='store_true')
    source.add_argument('--setup-file',type=Path)
    source.add_argument('--demo',action='store_true')
    source.add_argument('--worksheet',type=Path)
    source.add_argument('--image',type=Path)
    source.add_argument('--passport',type=Path)
    cli.add_argument('--arrival')
    cli.add_argument('--departure')
    cli.add_argument('--details',type=Path)
    cli.add_argument('--reviewed',action='store_true')
    a=cli.parse_args()
    try:
        if a.setup or a.setup_file:
            install(a.setup_file)
            return
        if not TEMPLATE.is_file():
            cli.error('Run with --setup first.')
        template=checked(TEMPLATE.read_bytes())
        if (a.worksheet or a.demo) and (a.arrival or a.departure):
            cli.error('Dates come from the worksheet or demo. Use --image or --passport for custom dates.')
        if a.demo:
            if a.details: cli.error('Keep personal details separate from demo mode.')
            data=dict(base.DEMO,arrival='2027-03-15',departure='2027-03-25')
            extra=dict(hotel_name='Example Hotel',hotel_address='Sample Address, Tokyo',
                       port='Narita',occupation='Student',email='alex@example.org',
                       employer_name='Example College',current_address='12 Example Road, Sample City')
        else:
            extra=base.read_json(a.details) if a.details else {}
            if a.worksheet:
                data=read_sheet(a.worksheet)
                print('Check original passport and all Phase 8A warnings. Combined accommodation and phone entries need manual mapping.')
            else:
                if not (a.arrival and a.departure): cli.error('Supply --arrival and --departure in YYYY-MM-DD.')
                passport=base.read_json(a.passport) if a.passport else base.rules.from_image(a.image)
                if not isinstance(passport,dict): cli.error('Expected a passport JSON object.')
                if passport.get('mrz_valid') is not True or passport.get('requires_manual_review') is not False or passport.get('conflicting_fields'):
                    cli.error('Review the OCR and use a corrected Phase 8A worksheet.')
                data=dict(passport,arrival=a.arrival,departure=a.departure)
        values=prepare(data,extra)
        if not a.demo and not a.reviewed:
            cli.error('Review the source data and dates first. Add --reviewed to create an editable draft.')
        blob=render(template,values,a.demo)
        folder=ROOT/'generated_forms'
        if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
            cli.error('Use a local generated_forms folder.')
        folder.mkdir(mode=0o700,exist_ok=True)
        path=folder/(('demo_' if a.demo else 'draft_')+'japan_'+uuid4().hex[:12]+'.pdf')
        with path.open('xb') as out: out.write(blob)
        print('Saved',path)
        print('Filled',len(values),'fields. Review inclusive trip length and all entries.')
        print('Unfilled mapped fields:',', '.join(sorted(set(FIELDS)-values.keys())) or 'none')
        print('Manually review nationality, sex, passport type, marital status, birth country, photo, all remaining questions, page 2, date and signature.')
    except (ValueError,OSError,RuntimeError,ImportError) as exc:
        cli.error(str(exc))


if __name__=='__main__':
    main()
