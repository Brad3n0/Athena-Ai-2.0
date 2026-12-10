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
            d=Document(); d.add_heading(title,0)
            for section in spec.get('sections',[]):
                if section.get('heading'): d.add_heading(str(section['heading']),1)
                d.add_paragraph(str(section.get('text','')))
            d.save(tmp)
        elif target.suffix=='.pptx':
            from pptx import Presentation
            p=Presentation(); s=p.slides.add_slide(p.slide_layouts[0]); s.shapes.title.text=title
            for slide in spec.get('slides',[]):
                s=p.slides.add_slide(p.slide_layouts[1]); s.shapes.title.text=str(slide.get('title',''))
                tf=s.placeholders[1].text_frame; tf.clear()
                for i,line in enumerate(slide.get('points',[])):
                    (tf.paragraphs[0] if i==0 else tf.add_paragraph()).text=str(line)
            theme = spec.get("theme", "default")
            if theme in ("dark", "navy_gold"):
                from pptx.dml.color import RGBColor
                from pptx.util import Pt
                bg, fg, accent = ((18, 18, 18), (245, 245, 245), (245, 245, 245)) if theme == "dark" else ((12, 23, 42), (235, 240, 248), (218, 185, 111))
                for slide in p.slides:
                    fill = slide.background.fill
                    fill.solid()
                    fill.fore_color.rgb = RGBColor(*bg)
                    for shape in slide.shapes:
                        if not shape.has_text_frame:
                            continue
                        is_title = shape == slide.shapes.title or (shape.is_placeholder and shape.placeholder_format.idx == 0)
                        for paragraph in shape.text_frame.paragraphs:
                            paragraph.font.color.rgb = RGBColor(*(accent if is_title else fg))
                            paragraph.font.size = Pt(34 if is_title else 22)
                            for run in paragraph.runs:
                                run.font.color.rgb = RGBColor(*(accent if is_title else fg))
            p.save(tmp)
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
