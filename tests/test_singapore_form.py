import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'/'services'))
import singapore_form as sg

SRC=dict(sg.base.DEMO,arrival='2027-03-15',departure='2027-03-25')


class SingaporeTests(unittest.TestCase):
    def test_dates(self):
        v=sg.prepare(SRC,{})
        self.assertEqual([v[1,k] for k in sg.DATES['arrival'][1:]],['15','03','2027'])

    def test_demo(self):
        v=sg.prepare(SRC,sg.SAMPLE)
        data=sg.render(sg.TEMPLATE.read_bytes(),v,True)
        with sg.pdf.open(stream=data,filetype='pdf') as d:
            self.assertEqual(len(d),4)
            for p in d:
                self.assertIn('DEMO ONLY',p.get_text())
                for w in p.widgets():
                    if (p.number,w.field_name) in v:
                        self.assertFalse(w.field_flags & 1)
                    elif p.number==3 and w.rect.y0>210:
                        self.assertIn(w.field_value,('Off','',None))

    def test_names(self):
        name='ABCD EXAMPLE FIFTH LONG FAMILY NAME'
        v=sg.prepare(SRC,dict(full_name=name))
        self.assertEqual(v[0,'undefined']+v[0,'undefined_2'],name)
        sg.render(sg.TEMPLATE.read_bytes(),v)

    def test_capacity(self):
        with self.assertRaises(ValueError): sg.prepare(SRC,dict(full_name='X'*51))
        with self.assertRaises(ValueError):
            sg.render(sg.TEMPLATE.read_bytes(),sg.prepare(SRC,dict(email='X'*26)))

    def test_worksheet(self):
        with tempfile.TemporaryDirectory() as folder:
            for dest in ['Japan','Singapore']:
                v,issues=sg.base.prepare(SRC,dest,SRC['arrival'],SRC['departure'])
                path=sg.base.save(sg.base.render(v,issues),Path(folder))
                if dest=='Japan':
                    with self.assertRaises(ValueError): sg.worksheet(path)
                else:
                    fields=sg.prepare(sg.worksheet(path),{})
                    sg.render(sg.TEMPLATE.read_bytes(),fields)

    def test_expired(self):
        with self.assertRaises(ValueError): sg.prepare(dict(SRC,date_of_expiry='2027-03-20'),{})

    def test_reversed(self):
        with self.assertRaises(ValueError): sg.prepare(dict(SRC,departure='2027-03-14'),{})

    def test_separate_contacts(self):
        v=sg.prepare(SRC,sg.SAMPLE)
        self.assertNotEqual(v[1,'undefined_11'],v[3,'Email Address'])
        self.assertNotIn((1,'Address'),sg.prepare(SRC,{}))

    def test_no_declaration(self):
        with self.assertRaises(ValueError): sg.prepare(SRC,dict(signature='name'))

    def test_template(self):
        with self.assertRaises(ValueError): sg.render(b'changed',{})

    def test_postal(self):
        self.assertEqual(sg.prepare(SRC,dict(sg_postal='012345'))[2,'Postal Code'],'012345')
        with self.assertRaises(ValueError): sg.prepare(SRC,dict(sg_postal='123'))

    def test_all(self):
        details=dict.fromkeys(sg.EXTRAS,'AB')
        details['sg_postal']='123456'
        v=sg.prepare(SRC,details)
        self.assertTrue(set(sg.FIELDS.values())<=set(v))
        sg.render(sg.TEMPLATE.read_bytes(),v)
