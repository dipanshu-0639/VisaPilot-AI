"""Offline Singapore Form 14A tourism draft for VisaPilot Phase 8A."""
import argparse
from datetime import date
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pymupdf as pdf

if __package__:
    from . import form_generator as base
else:
    import form_generator as base

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT/'data/templates/singapore/form14a.pdf'
# https://www.ica.gov.sg/docs/ica/ica/forms/form14a.pdf
DIGEST = 'd4207cde308724417aa36bc05f305280b1fd7bda8f700cee21f695c713eab625'
DATES = {
    'date_of_birth': (0,'Date of Birth','M','Y'),
    'date_of_issue': (0,'Travel Document','M M','Y_2'),
    'date_of_expiry': (0,'Expiry Date','M M_2','Y_3'),
    'arrival': (1,'Expected Date of Arrival in Singapore','M M_3','Y_4')
}
FIELDS = {
    'passport_number':(0,'Travel Document No'),
    'nationality':(0,'NationalityCitizenship'),
    'place_of_issue':(0,'CountryPlace of Issue'),
    'birth_country':(0,'CountryPlace of Birth'),
    'birth_state':(0,'StateProvince of Birth'),
    'residence_country':(1,'CountryPlace of Origin'),
    'residence_state':(1,'DivisionStateProvince'),
    'district':(1,'CountyDistrict of Origin'),
    'current_address':(1,'Address'),
    'email':(1,'undefined_11'),
    'phone':(1,'Contact Number'),
    'occupation':(1,'undefined_12'),
    'purpose':(1,'undefined_14'),
    'sg_block':(2,'BlockHouse No'), 'sg_floor':(2,'Floor No'),
    'sg_unit':(2,'Unit No'), 'sg_postal':(2,'Postal Code'),
    'sg_street':(2,'Street Name'), 'sg_phone':(2,'Contact No'),
    'sg_building':(2,'Building Name'),
    'contact_relationship':(3,'Local ContactCompany'),
    'contact_phone':(3,'Contact No_2'), 'contact_email':(3,'Email Address')
}
EXTRAS = (set(FIELDS)-{'passport_number','nationality','purpose','place_of_issue'}) | {'contact_name','full_name'}
SAMPLE = dict(birth_country='INDIA', birth_state='SAMPLE STATE', residence_country='INDIA',
              current_address='12 SAMPLE ROAD, EXAMPLE CITY', email='alex@example.org',
              occupation='STUDENT',sg_street='EXAMPLE STREET',sg_building='DEMO LODGE',
              contact_name='DEMO LODGE',contact_relationship='HOTEL',contact_email='desk@example.org')


def text(v):
    if v is None:
        return ''
    if not isinstance(v,str) or (v and (not v.isascii() or not v.isprintable())):
        raise ValueError('Use printable single-line text with passport Latin spellings.')
    return v.strip()


def worksheet(path):
    with pdf.open(path) as doc:
        if len(doc)!=1:
            raise ValueError('Expected a single Phase 8A worksheet.')
        p=doc[0]
        title=p.get_text()
        pairs=[(w.field_name,w.field_value or '') for w in p.widgets()]
        data=dict(pairs)
        if ('TRAVEL WORKSHEET' not in title or 'DEMO DATA' in title or
                len(data)!=len(pairs) or set(data)!={k for row in base.ROWS for k,_ in row}
                or data['destination']!='Singapore' or data['purpose']!='Tourism'):
            raise ValueError('Use a reviewed, editable Phase 8A Singapore tourism worksheet. For sample data use --demo.')
        return data


def prepare(src,extra):
    if not isinstance(src,dict) or not isinstance(extra,dict) or set(extra)-EXTRAS:
        raise ValueError('Check the input objects and details keys against examples/singapore_details.json.')
    other={k:text(v) for k,v in extra.items() if text(v)}
    dates={k:date.fromisoformat(text(src.get(k))) for k in (*DATES,'departure')}
    if not (dates['date_of_birth']<dates['date_of_issue']<=dates['arrival']
            <=dates['departure']<=dates['date_of_expiry'] and dates['date_of_issue']<dates['date_of_expiry']):
        raise ValueError('Check birth, passport issue, arrival, departure and expiry dates.')
    name=' '.join(filter(None,[text(src.get('given_name')),text(src.get('surname'))]))
    if not name or not text(src.get('passport_number')):
        raise ValueError('Missing name or passport number.')
    if other.get('sg_postal') and not (len(other['sg_postal'])==6 and other['sg_postal'].isdigit()):
        raise ValueError('Check Singapore postal code. Use six digits, preserving leading zeros.')
    data={k:text(src.get(k)) for k in ('passport_number','nationality','place_of_issue','phone','email')}
    data.update(other,purpose='Tourism')
    result={field:data[k] for k,field in FIELDS.items() if data.get(k)}
    for k,(page,dd,mm,yyyy) in DATES.items():
        for field,v in zip((dd,mm,yyyy),dates[k].isoformat().split('-')[::-1]):
            result[page,field]=v
    for key,value,page,a,b in [('full_name',other.get('full_name',name),0,'undefined','undefined_2'),
                               ('contact_name',other.get('contact_name',''),3,'Name of Local Contact','CompanyHotel')]:
        if len(value)>50:
            raise ValueError(key+' exceeds 50 boxes. Complete it manually on the blank form.')
        if value:
            result[page,a]=value[:25]
            if len(value)>25:
                result[page,b]=value[25:]
    return result


def render(blob,values,demo=False):
    if sha256(blob).hexdigest()!=DIGEST:
        raise ValueError('Unexpected template. Restore the original Form 14A from the Phase 8C ZIP.')
    with pdf.open(stream=blob,filetype='pdf') as doc:
        for page in doc:
            for w in page.widgets():
                key=(page.number,w.field_name)
                if key not in values:
                    continue
                value=values[key]
                size=min(10,(w.rect.width-5)/pdf.get_text_length(value,fontsize=1))
                if w.field_type!=pdf.PDF_WIDGET_TYPE_TEXT or size<7 or (w.text_maxlen and len(value)>w.text_maxlen):
                    raise ValueError('Entry exceeds PDF capacity for '+w.field_name+'. No value was truncated.')
                w.text_font='Helv'
                w.text_fontsize=size
                w.text_color=(0,0,0)
                w.field_value=value
                w.update()
            if demo:
                page.insert_text((29,16),'DEMO ONLY     /     FICTIONAL DATA     /     DO NOT SUBMIT',
                                 fontsize=9,fontname='hebo',color=(.75,0,0))
        out=doc.tobytes(garbage=3,deflate=True)
    with pdf.open(stream=out,filetype='pdf') as saved:
        actual={(p.number,w.field_name):w.field_value for p in saved for w in p.widgets()
                if w.field_value not in ('',None,'Off') or (p.number,w.field_name) in values}
        if len(saved)!=4 or actual!=values:
            raise ValueError('PDF field verification failed.')
    return out


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument('--demo',action='store_true')
    for flag in ('worksheet','image','passport'):
        group.add_argument('--'+flag,type=Path)
    cli.add_argument('--arrival')
    cli.add_argument('--departure')
    cli.add_argument('--details',type=Path)
    cli.add_argument('--reviewed',action='store_true')
    a=cli.parse_args()
    try:
        if (a.demo or a.worksheet) and (a.arrival or a.departure):
            cli.error('Dates are provided by the demo or worksheet.')
        if a.demo:
            if a.details: cli.error('Use demo mode without private details.')
            src=dict(base.DEMO,arrival='2027-03-15',departure='2027-03-25')
            extra=SAMPLE
        else:
            if not a.reviewed:
                cli.error('Check the original data, name order and dates, then add --reviewed.')
            extra=base.read_json(a.details) if a.details else {}
            if a.worksheet:
                src=worksheet(a.worksheet)
            else:
                if not a.arrival or not a.departure: cli.error('Supply --arrival and --departure as YYYY-MM-DD.')
                raw=base.read_json(a.passport) if a.passport else base.rules.from_image(a.image)
                if (not isinstance(raw,dict) or raw.get('mrz_valid') is not True or
                        raw.get('requires_manual_review') is not False or raw.get('conflicting_fields')):
                    cli.error('Review OCR flags and use a corrected Singapore Phase 8A worksheet.')
                src=dict(raw,arrival=a.arrival,departure=a.departure)
        values=prepare(src,extra)
        out=render(TEMPLATE.read_bytes(),values,a.demo)
        folder=ROOT/'generated_forms'
        if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
            cli.error('Use a local generated_forms directory.')
        folder.mkdir(mode=0o700,exist_ok=True)
        path=folder/(('demo_' if a.demo else 'draft_')+'singapore_'+uuid4().hex[:12]+'.pdf')
        with path.open('xb') as f: f.write(out)
        print('Saved',path)
        print('Filled',len(values),'PDF fields, counting day, month and year separately.')
        print('Blank mapped fields:',', '.join(k for k,v in FIELDS.items() if v not in values) or 'none')
        if (3,'Name of Local Contact') not in values: print('Local contact name left blank.')
        print('Review all pages, name order, issue place, addresses, all checkboxes, history, declaration, photo, date and signature.')
    except (ValueError,OSError,RuntimeError,ImportError) as e:
        cli.error(str(e))


if __name__=='__main__':
    main()
