"""Fill a private, editable VisaPilot review sheet from local passport data."""
import argparse
import json
import os
from datetime import date
from pathlib import Path
from uuid import uuid4
import pymupdf as pdf

if __package__:
    from . import visa_rules_engine as rules
else:
    import visa_rules_engine as rules

DEMO = dict(surname="EXAMPLE", given_name="ALEX", passport_number="DEMO00000",
            nationality="INDIAN", date_of_birth="2001-04-16", gender="X",
            place_of_birth="SAMPLE CITY", place_of_issue="SAMPLE CITY",
            date_of_issue="2024-04-15", date_of_expiry="2034-04-14",
            address="12 EXAMPLE ROAD, SAMPLE CITY, INDIA", mrz_valid=True,
            requires_manual_review=False)
ROWS = [
    [('surname','Surname'),('given_name','Given names')],
    [('passport_number','Passport number'),('nationality','Nationality')],
    [('date_of_birth','Date of birth'),('gender','Sex as printed')],
    [('place_of_birth','Place of birth'),('place_of_issue','Place of issue')],
    [('date_of_issue','Issued'),('date_of_expiry','Expires')],
    [('address','Address on passport')],
    [('destination','Destination'),('purpose','Purpose of travel')],
    [('arrival','Arrival'),('departure','Departure')],
    [('accommodation','Accommodation and contact details')],
    [('email','Contact email'),('phone','Phone including country code')]]
EXTRAS = {'accommodation','email','phone'}


def prepare(passport, destination, arrival, departure, details=None):
    if not isinstance(passport,dict) or not passport.get('passport_number') and not passport.get('surname'):
        raise ValueError('Supply a parsed passport with a surname or passport number.')
    country=destination.strip().title()
    if country.upper()=='UAE': country='UAE'
    if country not in ('Japan','Singapore','Thailand','UAE'):
        raise ValueError('Use Japan, Singapore, Thailand or UAE.')
    rules.rules_for(country)
    start,end=date.fromisoformat(arrival),date.fromisoformat(departure)
    if end < start: raise ValueError('Departure precedes arrival.')
    if details is None: details={}
    if not isinstance(details,dict) or set(details)-EXTRAS:
        raise ValueError('Details may only contain accommodation, email and phone.')
    values={k:passport.get(k) for row in ROWS[:6] for k,_ in row}
    values.update(destination=country,purpose='Tourism',arrival=start.isoformat(),
                  departure=end.isoformat(),**details)
    issues=[]
    if passport.get('mrz_valid') is not True: issues.append('MRZ unverified')
    if (passport.get('requires_manual_review') is not False or passport.get('conflicting_fields')
            or passport.get('missing_fields')): issues.append('Check parser flags')
    for row in ROWS:
        for key,_ in row:
            v=values.get(key)
            if v is None: v=''
            if not isinstance(v,str): raise ValueError('Expected text for '+key)
            v=' '.join(v.split())
            if not v.isascii():
                raise ValueError('Unsupported characters in '+key+'. Check the passport Latin spelling. No PDF saved.')
            values[key]=v
            if v and key.startswith('date_of_'):
                try: d=date.fromisoformat(v)
                except ValueError: raise ValueError('Invalid '+key+' in passport data.') from None
                values[key]=d.isoformat()
                if key=='date_of_expiry' and d<end: issues.append('Expiry before trip ends')
    return values,issues


def render(values,issues,demo=False):
    navy=(.055,.14,.23)
    teal=(.01,.39,.37)
    white=(1,1,1)
    with pdf.open() as doc:
        p=doc.new_page(width=595,height=842)
        def label(x,y,t,size=10,color=navy,bold=False):
            p.insert_text((x,y),t,fontsize=size,fontname='hebo' if bold else 'helv',color=color)
        p.draw_rect((0,0,595,99),color=None,fill=navy)
        label(32,26,'VISAPILOT     /     TRAVEL WORKSHEET',10,(.48,.89,.83),True)
        label(32,60,'Application details',24,white,True)
        label(32,83,'Private draft for review only. This is not an official visa application.',10,white)
        label(455,57,'DEMO DATA' if demo else 'DRAFT',13,(.48,.89,.83),True)
        label(32,121,'Check against the originals. Complete yellow fields and use YYYY-MM-DD for dates.',10)
        label(32,141,'   /   '.join(issues) or 'Review every entry before copying it to an official form.',10,(.65,.23,.09),True)
        for i,row in enumerate(ROWS):
            y=188+i*54+(31 if i>=6 else 0)
            if i in (0,6):
                label(32,y-17,'01    PASSPORT' if i==0 else '02    TRIP AND CONTACT',11,teal,True)
                p.draw_line((210,y-21),(563,y-21),color=(.64,.8,.79))
            for j,(k,title) in enumerate(row):
                x=32+272*j
                width=531 if len(row)==1 else 259
                v=values[k]
                label(x,y,title,10,navy,True)
                size=min(11,(width-16)/max(.01,pdf.get_text_length(v,fontsize=1)))
                if size<8: raise ValueError('Text too wide for '+k+'. No text was truncated.')
                w=pdf.Widget()
                w.field_type=pdf.PDF_WIDGET_TYPE_TEXT
                w.field_name=k
                w.field_label=title
                w.rect=pdf.Rect(x,y+6,x+width,y+35)
                w.fill_color=(.93,.96,.98) if v else (1,.95,.78)
                w.text_color=navy
                w.text_font='Helv'
                w.text_fontsize=size
                w.field_value=v
                w.field_flags=pdf.PDF_FIELD_IS_READ_ONLY if k in ('destination','purpose','arrival','departure') else 0
                p.add_widget(w)
        label(32,773,'After editing, save a local copy. Regenerate this draft to change the trip dates or destination.',9)
        p.draw_line((32,791),(563,791),color=(.64,.8,.79))
        label(32,812,'PRIVATE    /    Contains personal data. Store securely and delete when finished.',9,teal,True)
        label(530,812,'1 / 1',9)
        blob=doc.tobytes(deflate=True)
    with pdf.open(stream=blob,filetype='pdf') as check:
        page=check[0]
        if {w.field_name:w.field_value or '' for w in page.widgets()}!=values:
            raise ValueError('PDF verification failed.')
    return blob


def save(blob,folder):
    if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
        raise ValueError('Use a local generated_forms directory.')
    folder.mkdir(mode=0o700,exist_ok=True)
    dest=folder/('review_'+uuid4().hex[:12]+'.pdf')
    with os.fdopen(os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,'O_BINARY',0),0o600),'wb') as out:
        out.write(blob)
    return dest


def read_json(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('destination')
    ap.add_argument('arrival')
    ap.add_argument('departure')
    src=ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--demo',action='store_true')
    src.add_argument('--image',type=Path)
    src.add_argument('--passport',type=Path)
    ap.add_argument('--details',type=Path)
    a=ap.parse_args()
    try:
        passport=DEMO if a.demo else read_json(a.passport) if a.passport else rules.from_image(a.image)
        values,issues=prepare(passport,a.destination,a.arrival,a.departure,read_json(a.details) if a.details else None)
        blob=render(values,issues,a.demo)
        dest=save(blob,rules.ROOT/'generated_forms')
        print('Review draft saved:',dest)
        print('Blank fields:',', '.join(k for k,v in values.items() if not v) or 'none')
        for issue in issues: print('Review:',issue)
    except (OSError,ValueError,ImportError,RuntimeError) as exc:
        ap.error(str(exc))


if __name__=='__main__':
    main()
