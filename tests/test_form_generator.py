import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'/'services'))
import form_generator as form


def draft(country='Japan',passport=None,details=None):
    return form.prepare(passport if passport is not None else form.DEMO,country,'2027-03-15','2027-03-25',details)


class FormTests(unittest.TestCase):
    def test_countries(self):
        for country in ['Japan','Singapore','Thailand','UAE']:
            values,issues=draft(country)
            self.assertEqual(values['destination'],country)
            self.assertFalse(issues)
            with form.pdf.open(stream=form.render(values,issues,True),filetype='pdf') as doc:
                page=doc[0]
                self.assertEqual(len(list(page.widgets())),18)
                self.assertIn('DEMO DATA',page.get_text())

    def test_blanks(self):
        values,issues=draft(passport={'surname':'EXAMPLE'})
        self.assertTrue(issues)
        self.assertEqual(values['passport_number'],'')
        form.render(values,issues)

    def test_details(self):
        values,issues=draft(details={'email':'alex@example.org','phone':'+00 0000000'})
        self.assertEqual(values['email'],'alex@example.org')
        form.render(values,issues)

    def test_override(self):
        with self.assertRaises(ValueError): draft(details={'surname':'NEW'})

    def test_dates(self):
        with self.assertRaises(ValueError):
            form.prepare(form.DEMO,'Japan','2027-03-22','2027-03-21')

    def test_expiry(self):
        _,issues=draft(passport=dict(form.DEMO,date_of_expiry='2027-03-23'))
        self.assertIn('Expiry before trip ends',issues)

    def test_scope(self):
        with self.assertRaises(ValueError): draft('Unknown')

    def test_no_clipping(self):
        with self.assertRaises(ValueError): form.render(*draft(details={'email':'W'*150}))

    def test_unique_files(self):
        with tempfile.TemporaryDirectory() as folder:
            blob=form.render(*draft())
            a=form.save(blob,Path(folder))
            b=form.save(blob,Path(folder))
            self.assertNotEqual(a,b)
            self.assertEqual(a.read_bytes(),blob)
