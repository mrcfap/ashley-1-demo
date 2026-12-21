"""Generate genuine editable document and spreadsheet artifacts without executing model output."""
import io
import json

def table(text):
    text=text.strip()
    if text.startswith("```json") and text.endswith("```"): text=text[7:-3].strip()
    d=json.loads(text)
    h=d["headers"];r=d["rows"]
    if not isinstance(h,list) or not 1<=len(h)<=30 or not all(isinstance(x,str) and 0<len(x)<=200 for x in h):
        raise ValueError("Invalid headers")
    if not isinstance(r,list) or len(r)>500: raise ValueError("Invalid rows")
    for row in r:
        if not isinstance(row,list) or len(row)!=len(h) or any(not isinstance(x,(str,int,float,bool,type(None))) or len(str(x))>2000 for x in row):
            raise ValueError("Invalid cells")
    return h,r

def docx(job):
    from docx import Document
    d=Document();d.add_heading(job["goal"],0)
    for i,part in enumerate(job["parts"][1:-1],1):
        d.add_heading("Parte "+str(i),level=1)
        for line in part.splitlines():
            if line.strip(): d.add_paragraph(line)
    d.add_heading("Revisão e pendências",level=1)
    for line in job["parts"][-1].splitlines():
        if line.strip(): d.add_paragraph(line)
    output=io.BytesIO();d.save(output);return output.getvalue()

def xlsx(job):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill
    from openpyxl.utils import get_column_letter
    w=Workbook();w.remove(w.active)
    for i,part in enumerate(job["parts"][1:-1],1):
        h,rows=table(part);s=w.create_sheet("Parte "+str(i))
        for y,row in enumerate([h]+rows,1):
            for x,value in enumerate(row,1):
                c=s.cell(y,x,value)
                # Formula injection is prevented: all string values remain literal.
                if isinstance(value,str): c.data_type="s"
                if y==1:
                    c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="315EAA")
        s.freeze_panes="A2"
        s.auto_filter.ref=s.dimensions
        for x in range(1,len(h)+1):
            s.column_dimensions[get_column_letter(x)].width=min(45,max(14,len(h[x-1])+3))
    s=w.create_sheet("Revisão");s.column_dimensions["A"].width=100
    for i,line in enumerate(job["parts"][-1].splitlines(),1):
        c=s.cell(i,1,line);c.data_type="s"
    output=io.BytesIO();w.save(output);return output.getvalue()
