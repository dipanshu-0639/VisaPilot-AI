from pathlib import Path
import tempfile
import unittest
from backend.services import travel_prep as t


def plan(country='Thailand',end='2027-03-25',details=None,**changes):
    return t.plan(country,dict(t.base.DEMO,**changes),'2027-03-15',end,details or {})


class TravelPrepTests(unittest.TestCase):
    def test_pdf(self):
        for country in t.PROFILES:
            with t.pdf.open(stream=t.render(plan(country),True),filetype='pdf') as d:
                self.assertEqual(len(d),2)
                self.assertEqual(len(list(d[0].widgets())),18)
                self.assertEqual(len(list(d[1].widgets())),10)
                self.assertTrue(all('DEMO DATA' in p.get_text() for p in d))
                self.assertEqual([a['uri'] for a in d[1].get_links()],[url for _,url in t.PROFILES[country]['links']])

    def test_boundaries(self):
        self.assertEqual(plan(end='2027-04-13')[3],30)
        self.assertIn('Over 30',plan(end='2027-04-14')[4])
        self.assertIn('60-day',plan('UAE','2027-04-14')[4])
        self.assertIn('Over 60',plan('UAE','2027-05-14')[4])

    def test_short_validity(self):
        self.assertIn('six months',plan('UAE',date_of_expiry='2027-08-31')[4])
        self.assertNotIn('six months',plan('UAE',date_of_expiry='2027-09-15')[4])

    def test_expired(self):
        with self.assertRaises(ValueError): plan(date_of_expiry='2027-03-20')

    def test_reversed(self):
        with self.assertRaises(ValueError): plan(end='2027-03-10')

    def test_profiles(self):
        with self.assertRaises(ValueError): plan('UAE',details={'province':'Bangkok'})
        with self.assertRaises(ValueError): plan(details={'sponsor':'Example'})

    def test_scope(self):
        with self.assertRaises(ValueError): plan(nationality='UNKNOWN')

    def test_flags(self):
        self.assertIn('MRZ unverified',plan(mrz_valid=False)[1])

    def test_details(self):
        p=plan('UAE',details={'phone':'123','sponsor':'Sample'})
        self.assertEqual(p[0]['phone'],'123')
        self.assertEqual(p[2]['sponsor'],'Sample')
        with self.assertRaises(ValueError): plan(details={'surname':'Another'})

    def test_length(self):
        with self.assertRaises(ValueError): t.render(plan(details={'province':'W'*120}))

    def test_worksheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            v,issues=plan()[:2]
            f=t.base.save(t.base.render(v,issues),Path(tmp))
            src=t.read_sheet(f,'Thailand')
            self.assertEqual(src['arrival'],'2027-03-15')
            with self.assertRaises(ValueError): t.read_sheet(f,'UAE')
            t.render(t.plan('Thailand',src,src['arrival'],src['departure'],{}))

    def test_blank_contact(self):
        self.assertEqual(plan(details={'email':''},email='sample@example.org')[0]['email'],'sample@example.org')
