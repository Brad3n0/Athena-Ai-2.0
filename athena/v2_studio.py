"""Small deterministic Office/PDF renderer. Call only with approved structured content."""
from pathlib import Path
import re
import tempfile
import os
from xml.sax.saxutils import escape

def create_artifact(root, name, spec):
    root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,100}\.(docx|pptx|xlsx|pdf)',name):
        raise ValueError('Use a plain supported filename')
    target=root/name
    title=str(spec.get('title','Untitled'))
    fd,tmp=tempfile.mkstemp(dir=root,suffix=target.suffix); os.close(fd)
    try:
        if target.suffix=='.docx':
            from docx import Document
            from docx.shared import Inches, Pt, RGBColor
            d=Document()
            for page in d.sections:
                page.top_margin=page.bottom_margin=Inches(.8)
                page.left_margin=page.right_margin=Inches(.85)
            normal=d.styles["Normal"]
            normal.font.name="Calibri"; normal.font.size=Pt(11)
            normal.paragraph_format.space_after=Pt(7)
            normal.paragraph_format.line_spacing=1.15
            for name in ("Title","Heading 1","Heading 2"):
                style=d.styles[name]
                style.font.name="Calibri"
                style.font.color.rgb=RGBColor.from_string("243E63")
            d.add_heading(title,0)
            for section in spec.get('sections',[]):
                if section.get('heading'): d.add_heading(str(section['heading']),1)
                for line in str(section.get('text','')).splitlines():
                    if re.match(r"^[-*•]\s+",line):
                        d.add_paragraph(re.sub(r"^[-*•]\s+","",line),style="List Bullet")
                    elif re.match(r"^\d+[.)]\s+",line):
                        d.add_paragraph(re.sub(r"^\d+[.)]\s+","",line),style="List Number")
                    elif line.strip():
                        d.add_paragraph(line)
            d.save(tmp)
        elif target.suffix=='.pptx':
            from .v2_presentation import create_presentation
            create_presentation(tmp,spec)
        elif target.suffix=='.xlsx':
            from openpyxl import Workbook
            w=Workbook(); s=w.active; s.title='Data'
            for row in spec.get('rows',[]):
                for value in row:
                    if not isinstance(value,(str,int,float,bool,type(None))): raise ValueError('Invalid cell')
                s.append(row)
                # Input strings stay strings, not executable spreadsheet formulas.
                for cell in s[s.max_row]:
                    if isinstance(cell.value,str): cell.data_type='s'
            w.save(tmp)
        else:
            from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            styles=getSampleStyleSheet(); parts=[Paragraph(escape(title),styles['Title'])]
            for section in spec.get('sections',[]):
                if section.get('heading'): parts.append(Paragraph(escape(str(section['heading'])),styles['Heading1']))
                parts.extend([Paragraph(escape(str(section.get('text',''))).replace('\n','<br/>'),styles['BodyText']),Spacer(1,10)])
            SimpleDocTemplate(tmp).build(parts)
        # Atomic no-overwrite publication in the selected directory.
        os.link(tmp,target)
        return target
    finally:
        Path(tmp).unlink(missing_ok=True)

def valid_artifact(path, fmt):
    """Reject mislabeled plain text and incomplete Office containers."""
    import zipfile
    try:
        p=Path(path)
        if fmt=="pdf":
            with p.open("rb") as stream:return stream.read(5)==b"%PDF-"
        required={"docx":"word/document.xml","pptx":"ppt/presentation.xml","xlsx":"xl/workbook.xml"}.get(fmt)
        if not required:return False
        with zipfile.ZipFile(p) as z:
            return {"[Content_Types].xml",required}.issubset(z.namelist())
    except (OSError,ValueError,zipfile.BadZipFile):
        return False
