import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'/'services'))
import japan_form as jp

SRC = dict(jp.base.DEMO,arrival='2027-03-15',departure='2027-03-25')


class JapanTests(unittest.TestCase):
    def test_dates(self):
        v=jp.prepare(SRC,{})
        self.assertEqual(v['stay'],'11 days')
        self.assertEqual(v['arrival'],'15/03/2027')

    def test_no_address_guess(self):
        self.assertNotIn('current_address',jp.prepare(SRC,{}))

    def test_extra(self):
        self.assertEqual(jp.prepare(SRC,{'birth_country':'INDIA'})['place_of_birth'],'SAMPLE CITY, INDIA')

    def test_no_signature_or_identity_override(self):
        for key in ('signature','surname','declaration'):
            with self.assertRaises(ValueError): jp.prepare(SRC,{key:'yes'})

    def test_template_change(self):
        with self.assertRaises(ValueError): jp.checked(b'unknown')

    def test_expired(self):
        with self.assertRaises(ValueError): jp.prepare(dict(SRC,date_of_expiry='2027-03-20'),{})

    def test_reversed(self):
        with self.assertRaises(ValueError): jp.prepare(dict(SRC,departure='2027-03-14'),{})

    def test_worksheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            for dest in ('Singapore','Japan'):
                v,issues=jp.base.prepare(SRC,dest,SRC['arrival'],SRC['departure'])
                path=jp.base.save(jp.base.render(v,issues),Path(tmp))
                if dest=='Japan':
                    self.assertEqual(jp.read_sheet(path)['given_name'],SRC['given_name'])
                else:
                    with self.assertRaises(ValueError): jp.read_sheet(path)


@unittest.skipUnless(jp.TEMPLATE.exists(),'Run japan_form.py --setup first')
class JapanPDFTests(unittest.TestCase):
    def test_overflow(self):
        with self.assertRaises(ValueError):
            jp.render(jp.TEMPLATE.read_bytes(),{'passport_number':'ABCDEFGHIJKLM'})

    def test_all_fields(self):
        v=jp.prepare(SRC,{k:'Example' for k in jp.EXTRA})
        self.assertEqual(set(v),set(jp.FIELDS))
        v.update(hotel_name='Hotel A',employer_name='Employer B')
        blob=jp.render(jp.TEMPLATE.read_bytes(),v)
        with jp.pdf.open(stream=blob,filetype='pdf') as d:
            p=d[0]
            fields=jp.widgets(p)
            self.assertLess(fields['emp_name[1]'].rect.y0,fields['emp_name[0]'].rect.y0)
            self.assertEqual(fields['emp_name[1]'].field_value,'Hotel A')
            self.assertFalse(fields['emp_name[1]'].field_flags & 1)
            p=d[1]
            self.assertTrue(all(w.field_value in ('Off','',None) for w in p.widgets()))
