"""Local tourism preparation sheets for ordinary Indian passport holders."""
import argparse
from datetime import date
from pathlib import Path
import pymupdf as pdf

if __package__:
    from . import form_generator as base
else:
    import form_generator as base

PROFILES = {
    'Thailand':dict(title='Thailand travel preparation',
        fields=[('boarding_country','Country of boarding'),('arrival_port','Arrival airport or checkpoint'),
                ('transport','Transport mode and flight or vehicle'),('province','Province of stay'),
                ('occupation','Occupation'),('return_transport','Onward or return transport')],
        checklist=['Check passport validity and current visa or exemption conditions.',
                   'Check the Thai Digital Arrival Card (TDAC) window and save confirmation.',
                   'Review proof of funds and onward travel with the mission.',
                   'Confirm the accommodation address and arrival transport details.'],
        links=[('Royal Thai Embassy, New Delhi  /  Entry guidance','https://newdelhi.thaiembassy.org/en/page/visa'),
               ('Thai Immigration  /  Digital Arrival Card','https://tdac.immigration.go.th/arrival-card/'),
               ('Ministry of Foreign Affairs  /  Thai e-Visa','https://www.thaievisa.go.th/')],
        note='An arrival card is separate from a visa. Check both before travel.'),
    'UAE':dict(title='Dubai travel preparation',
        fields=[('sponsor','Tourism sponsor or provider'),('sponsor_contact','Sponsor contact'),
                ('arrival_port','Arrival airport or checkpoint'),('transport','Arrival flight or transport'),
                ('insurance','Insurance provider'),('return_transport','Onward or return transport')],
        checklist=['Review passport validity, passport copy and a recent photo.',
                   'Confirm the tourism sponsor and requested stay with the provider.',
                   'Check travel ticket and health insurance evidence with the sponsor.',
                   'Verify the issued permit details and accommodation before travel.'],
        links=[('GDRFA Dubai  /  Single-entry tourist visa','https://www.gdrfad.gov.ae/en/services/f9e586fe-0642-11ec-0320-0050569629e8'),
               ('ICP  /  Other UAE immigration routes','https://icp.gov.ae/en/faq/'),
               ('UAE Embassy, New Delhi  /  Contact','https://www.mofa.gov.ae/en/Missions/New-Delhi/contact-form')],
        note='Dubai sponsored single-entry route only. Confirm alternatives separately.')
}


def read_sheet(path, country):
    with pdf.open(path) as doc:
        if len(doc)!=1:
            raise ValueError('Expected one editable Phase 8A worksheet.')
        page=doc[0]
        fields=[(w.field_name,w.field_value or '') for w in page.widgets()]
        src=dict(fields)
        title=page.get_text()
        if ('TRAVEL WORKSHEET' not in title or 'DEMO DATA' in title
                or len(fields)!=len(src) or set(src)!={k for row in base.ROWS for k,_ in row}
                or src['destination']!=country or src['purpose']!='Tourism'):
            raise ValueError('Use an editable Phase 8A tourism worksheet for the selected destination.')
        return src


def plan(country,src,arrival,departure,details):
    profile=PROFILES[country]
    allowed={k for k,_ in profile['fields']} | base.EXTRAS
    if not isinstance(details,dict) or set(details)-allowed:
        raise ValueError('Use only keys from the matching details example.')
    if not isinstance(src,dict):
        raise ValueError('Expected one passport object.')
    clean={}
    for k,v in details.items():
        if not isinstance(v,str) or (v and (not v.isascii() or not v.isprintable())):
            raise ValueError('Use single-line ASCII strings for '+k)
        if v.strip():
            clean[k]=v.strip()
    contacts={k:clean.get(k,src.get(k,'')) for k in base.EXTRAS}
    values,issues=base.prepare(src,country,arrival,departure,contacts)
    if values['nationality'].upper() not in ('INDIAN','IND','INDIA'):
        raise ValueError('This profile covers Indian nationals only. Check nationality.')
    start,end=date.fromisoformat(values['arrival']),date.fromisoformat(values['departure'])
    if not values['passport_number'] or not (values['given_name'] or values['surname']):
        raise ValueError('Review missing passport number or name.')
    if not values['date_of_expiry'] or date.fromisoformat(values['date_of_expiry'])<end:
        raise ValueError('Check passport expiry against the trip end.')
    if values['date_of_issue']:
        issued=date.fromisoformat(values['date_of_issue'])
        if issued>start or (values['date_of_birth'] and date.fromisoformat(values['date_of_birth'])>=issued):
            raise ValueError('Check birth, issue and arrival date order.')
    days=(end-start).days+1
    flag='Confirm the applicable entry route and permitted stay.'
    if country=='Thailand':
        if days>30: flag='Over 30 days. Check the visa route with the embassy before relying on an exemption.'
    else:
        if days>60: flag='Over 60 days. Check another route with the sponsor.'
        elif days>30: flag='Over 30 days. Confirm the 60-day option with the sponsor.'
        if date.fromisoformat(values['date_of_expiry'])<base.rules.add_months(start,6):
            flag='Passport has under six months from arrival. Check validity with the sponsor.'
            if days>60: flag+=' Review stay length too.'
    return values,issues,{k:clean.get(k,'') for k,_ in profile['fields']},days,flag


def render(result,demo=False):
    values,issues,extra,days,flag=result
    profile=PROFILES[values['destination']]
    navy=(.055,.14,.23)
    teal=(.01,.39,.37)
    mint=(.48,.89,.83)
    with pdf.open(stream=base.render(values,issues,demo),filetype='pdf') as doc:
        first=doc[0]
        first.add_redact_annot((519,798,561,821))
        first.apply_redactions()
        first.insert_text((530,812),'1 / 2',fontsize=9,color=navy)
        p=doc.new_page(width=595,height=842)
        def label(x,y,s,size=10,color=navy,bold=False):
            font='hebo' if bold else 'helv'
            if pdf.get_text_length(s,fontname=font,fontsize=size)>565-x:
                raise ValueError('Label too wide. Review details.')
            p.insert_text((x,y),s,fontsize=size,fontname=font,color=color)
        p.draw_rect((0,0,595,99),color=None,fill=navy)
        label(32,26,'VISAPILOT     /     TOURISM FROM INDIA',10,mint,True)
        label(32,60,profile['title'],23,(1,1,1),True)
        label(32,82,f"{values['arrival']}   to   {values['departure']}      /      {days} calendar days including arrival",10,(1,1,1))
        label(455,57,'DEMO DATA' if demo else 'DRAFT',13,mint,True)
        label(32,122,profile['note'],10,navy,True)
        label(32,142,flag,9,(.65,.23,.09))
        label(32,175,'03    JOURNEY DETAILS',11,teal,True)
        for i,(key,title) in enumerate(profile['fields']):
            x,y=32+272*(i%2),201+54*(i//2)
            label(x,y,title,10,navy,True)
            v=extra[key]
            size=min(11,242/max(.01,pdf.get_text_length(v,fontsize=1)))
            if size<8: raise ValueError('Text too long for '+key+'. Nothing was truncated.')
            w=pdf.Widget()
            w.field_type=pdf.PDF_WIDGET_TYPE_TEXT
            w.field_name=key
            w.field_label=title
            w.rect=pdf.Rect(x,y+6,x+259,y+35)
            w.fill_color=(.93,.96,.98) if v else (1,.95,.78)
            w.text_font='Helv'
            w.text_fontsize=size
            w.text_color=navy
            w.field_value=v
            p.add_widget(w)
        label(32,383,'04    DOCUMENT REVIEW',11,teal,True)
        label(32,404,'Tick each item after checking it yourself. These marks are for your own records.')
        for i,line in enumerate(profile['checklist']):
            y=433+i*32
            w=pdf.Widget()
            w.field_name='check_'+str(i)
            w.field_type=pdf.PDF_WIDGET_TYPE_CHECKBOX
            w.field_label=line
            w.rect=pdf.Rect(33,y-11,47,y+3)
            w.border_width=1
            w.border_color=teal
            p.add_widget(w)
            label(59,y,line)
        label(32,581,'05    OFFICIAL LINKS',11,teal,True)
        for i,(name,url) in enumerate(profile['links']):
            y=611+37*i
            label(32,y,name,10,teal,True)
            label(32,y+13,url,8)
            p.insert_link({"kind":pdf.LINK_URI,"from":pdf.Rect(32,y-11,563,y+17),"uri":url})
        label(32,743,'Guidance snapshot   /   21 Dec 2026     Check current rules and the correct application channel.',9)
        label(32,765,'No application or arrival card has been submitted. This worksheet does not establish eligibility.',9)
        p.draw_line((32,791),(563,791),color=(.64,.8,.79))
        label(32,812,'PRIVATE    /    Contains personal data. Store securely and delete when finished.',9,teal,True)
        label(530,812,'2 / 2',9)
        out=doc.tobytes(garbage=3,deflate=True)
    with pdf.open(stream=out,filetype='pdf') as check:
        actual={w.field_name:w.field_value or '' for page in check for w in page.widgets()
                if w.field_type==pdf.PDF_WIDGET_TYPE_TEXT}
        if actual!={**values,**extra} or len(check[1].get_links())!=3:
            raise ValueError('PDF field or link verification failed.')
    return out


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('country',choices=PROFILES)
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument('--demo',action='store_true')
    for key in ('image','passport','worksheet'):
        group.add_argument('--'+key,type=Path)
    cli.add_argument('--arrival')
    cli.add_argument('--departure')
    cli.add_argument('--details',type=Path)
    cli.add_argument('--reviewed',action='store_true')
    a=cli.parse_args()
    try:
        if a.demo and a.details: cli.error('Keep demo and personal details separate.')
        if not a.demo and not a.reviewed: cli.error('Review passport and trip data first, then add --reviewed.')
        details=base.read_json(a.details) if a.details else {}
        if a.worksheet:
            if a.arrival or a.departure: cli.error('Dates come from the worksheet.')
            src=read_sheet(a.worksheet,a.country)
            arrival,departure=src['arrival'],src['departure']
        else:
            arrival,departure=a.arrival,a.departure
            if a.demo:
                src=base.DEMO
                if not arrival and not departure: arrival,departure='2027-03-15','2027-03-25'
                details=dict(accommodation='Example Hotel',email='alex@example.org',transport='Demo flight',return_transport='Demo return flight')
                if a.country=='Thailand': details.update(boarding_country='India',province='Bangkok',occupation='Student')
                else: details.update(sponsor='Example Travel',arrival_port='Dubai',insurance='Example Insurance')
            if not arrival or not departure: cli.error('Supply --arrival and --departure in YYYY-MM-DD.')
            if not a.demo:
                src=base.read_json(a.passport) if a.passport else base.rules.from_image(a.image)
        result=plan(a.country,src,arrival,departure,details)
        dest=base.save(render(result,a.demo),base.rules.ROOT/'generated_forms')
        print('Saved',dest)
        print(result[-1])
        for issue in result[1]: print('Review:',issue)
        print('Blank fields:',', '.join(k for k,v in {**result[0],**result[2]}.items() if not v) or 'none')
    except (OSError,ValueError,ImportError,RuntimeError) as e:
        cli.error(str(e))


if __name__=='__main__':
    main()
