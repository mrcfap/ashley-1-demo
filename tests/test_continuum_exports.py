import io
import unittest
from docx import Document
from openpyxl import load_workbook
from app.continuum.exports import docx,xlsx,table

class Exports(unittest.TestCase):
    def test_docx(self):
        job={"goal":"Projeto","parts":["Plano","Texto","Revisão"]}
        doc=Document(io.BytesIO(docx(job)))
        self.assertIn("Texto",[x.text for x in doc.paragraphs])
    def test_xlsx(self):
        job={"parts":["Plano",'{"headers":["Item","Valor"],"rows":[["=2+2",5]]}',"Revisão"]}
        wb=load_workbook(io.BytesIO(xlsx(job)))
        self.assertEqual(wb["Parte 1"]["A2"].data_type,"s")
        self.assertEqual(wb["Parte 1"]["B2"].value,5)
    def test_invalid(self):
        with self.assertRaises(ValueError): table('{"headers":["Item"],"rows":[[1,2]]}')
