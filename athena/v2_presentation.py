"""Editable, offline 16:9 presentation layouts. No external image or AI calls."""
import re
import textwrap
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.util import Inches, Pt

# Background, ink, accent, panel, muted, cover background, cover ink.
PALETTES = {
    'navy_gold': ('0C172A','EBF0F8','DAB96F','17283E','AABBD1','0C172A','EBF0F8'),
    'dark': ('121212','F5F5F5','D9D9D9','262626','B7B7B7','121212','F5F5F5'),
    'blue': ('EAF1F8','172E46','21649C','FFFFFF','405B72','143452','FFFFFF'),
    'heritage': ('F4EFE6','292B32','9D4838','FFFDF8','685A52','24354B','FFF7E8'),
    'green': ('EAF3EF','193A32','27765C','FFFFFF','46695D','174E42','FFFFFF'),
    'purple': ('F2EDF8','33244B','7852A1','FFFFFF','655579','38265B','FFFFFF'),
    'red': ('FAEEEE','40292C','B5474D','FFFFFF','79565B','692F36','FFFFFF'),
}

def choose_palette(title, theme):
    if theme in PALETTES:return PALETTES[theme]
    t=title.casefold()
    if re.search(r'\b(history|historical|revolution|war|colonial|ancient|empire|century)\b',t):return PALETTES['heritage']
    if re.search(r'\b(biology|nature|environment|ecology|plants|climate|health)\b',t):return PALETTES['green']
    if re.search(r'\b(art|design|music|literature|culture|psychology)\b',t):return PALETTES['purple']
    return PALETTES['blue']

def rgb(hex_color):return RGBColor.from_string(hex_color)

def rect(slide,x,y,w,h,color,rounded=False):
    shape=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid();shape.fill.fore_color.rgb=rgb(color);shape.line.fill.background()
    if rounded:shape.adjustments[0]=0.08
    return shape

def bg(slide,color):
    fill=slide.background.fill;fill.solid();fill.fore_color.rgb=rgb(color)

def write(shape, text, size, color, bold=False):
    frame=shape.text_frame;frame.clear();frame.word_wrap=True;frame.auto_size=MSO_AUTO_SIZE.NONE
    frame.margin_left=frame.margin_right=frame.margin_top=frame.margin_bottom=0
    frame.vertical_anchor=MSO_ANCHOR.MIDDLE
    p=frame.paragraphs[0];p.text=text;p.font.name='Arial';p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=rgb(color)
    p.space_before=p.space_after=Pt(0)
    return shape

def box(slide,text,x,y,w,h,size,color,bold=False):
    return write(slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)),text,size,color,bold)

def title_shape(slide,text,x,y,w,h,size,color):
    s=slide.shapes.title;s.left=Inches(x);s.top=Inches(y);s.width=Inches(w);s.height=Inches(h)
    return write(s,text,size,color,True)

def clean(text):
    return re.sub(r'\*\*|__|\x60','',str(text)).strip()

def fitsize(text,w,h,upper=24,lower=10):
    # Estimate wrapped lines with a conservative average character width; all text stays editable.
    for size in range(upper,lower-1,-1):
        chars=max(8,int(w*72/(size*0.58)))
        lines=sum(max(1,len(textwrap.wrap(line,chars))) for line in text.split('\n'))
        if lines*size*1.25<=h*72:return size
    return lower

def apply_transition(slide, kind):
    """Native OOXML slide transition, not an embedded animation or image."""
    if kind not in ("fade","push"):
        return
    from pptx.oxml.xmlchemy import OxmlElement
    transition=OxmlElement("p:transition");transition.set("spd","med")
    child=OxmlElement("p:"+kind)
    if kind=="push":child.set("dir","l")
    transition.append(child)
    slide._element.insert_element_before(transition,"p:timing","p:extLst")

def create_presentation(path,spec):
    title=clean(spec.get('title','Presentation')) or 'Presentation'
    colors=choose_palette(title,spec.get('theme','default'))
    base,ink,accent,panel,muted,cover,cover_ink=colors
    deck=Presentation();deck.slide_width=Inches(13.333);deck.slide_height=Inches(7.5)
    slide=deck.slides.add_slide(deck.slide_layouts[5]);bg(slide,cover)
    rect(slide,0,0,0.16,7.5,accent)
    rect(slide,9.9,0,3.433,7.5,base)
    rect(slide,10.35,0.7,2.55,0.12,accent)
    rect(slide,10.35,1.0,1.8,0.12,accent)
    rect(slide,0.85,1.25,0.85,0.1,accent)
    title_shape(slide,title,0.85,1.65,8.5,3.55,fitsize(title,8.5,3.55,48,22),cover_ink)
    rect(slide,0.85,6.55,8.2,0.025,cover_ink)
    slides=spec.get('slides',[])
    for index,item in enumerate(slides,1):
        heading=clean(item.get('title','')) or 'Overview'
        points=[clean(v) for v in item.get('points',[]) if clean(v)][:8]
        slide=deck.slides.add_slide(deck.slide_layouts[5]);bg(slide,base)
        apply_transition(slide,item.get("transition"))
        if item.get("notes"):
            frame=slide.notes_slide.notes_text_frame
            if frame is not None:frame.text=str(item["notes"])[:2000]
        rect(slide,0,0,13.333,0.13,accent)
        title_shape(slide,heading,0.7,0.43,11.9,1.07,fitsize(heading,11.9,1.07,34,18),ink)
        rect(slide,0.72,1.56,1.0,0.07,accent)
        rect(slide,0.72,6.98,11.9,0.025,muted)
        box(slide,title,0.72,7.04,10.8,0.28,fitsize(title,10.8,0.28,10,8),muted)
        box(slide,str(index+1),12.05,7.04,0.55,0.28,10,muted)
        n=len(points)
        if not n:continue
        if item.get("layout")=="process" and 2<=n<=4:
            gap=.42; w=(11.8-gap*(n-1))/n
            for i,point in enumerate(points):
                x=.75+i*(w+gap)
                rect(slide,x,2.18,w,3.85,panel,True)
                rect(slide,x+.18,2.42,.58,.58,accent,True)
                box(slide,str(i+1),x+.29,2.44,.35,.53,19,cover_ink if accent==cover else base,True)
                box(slide,point,x+.2,3.20,w-.4,2.5,fitsize(point,w-.4,2.5,23,12),ink)
                if i<n-1:
                    arrow=slide.shapes.add_shape(MSO_SHAPE.CHEVRON,Inches(x+w+.08),Inches(3.76),Inches(.26),Inches(.42))
                    arrow.fill.solid();arrow.fill.fore_color.rgb=rgb(accent);arrow.line.fill.background()
        elif item.get("layout")=="comparison" and n==2:
            for i,point in enumerate(points):
                x=.75+i*6.02
                label,sep,body=point.partition(":")
                if not sep:label,body=("Option "+str(i+1),point)
                rect(slide,x,2.02,5.78,4.42,panel,True)
                rect(slide,x+.22,2.31,5.34,.07,accent)
                box(slide,label,x+.24,2.58,5.3,.82,fitsize(label,5.3,.82,27,15),accent,True)
                box(slide,body.strip(),x+.24,3.54,5.3,2.58,fitsize(body,5.3,2.58,24,13),ink)
        elif n==1:
            rect(slide,0.75,2.0,11.8,4.25,panel,True)
            rect(slide,1.0,2.4,0.09,3.45,accent)
            box(slide,points[0],1.35,2.35,10.65,3.6,fitsize(points[0],10.65,3.6,32,16),ink)
        elif n<=4 and max(map(len,points))<=145:
            # Two-column cards or three-step sequence when all three entries start with a year.
            timeline=n==3 and all(re.match(r'\s*(?:\d{4})\b',p) for p in points)
            if timeline:
                rect(slide,1.2,2.47,10.8,0.06,accent)
                for i,point in enumerate(points):
                    x=0.75+i*4.04
                    rect(slide,x,2.7,3.75,3.6,panel,True)
                    box(slide,point[:4],x+0.25,2.98,3.25,0.6,28,accent,True)
                    rest=point[4:].lstrip(' :–—-')
                    box(slide,rest,x+0.25,3.75,3.25,2.2,fitsize(rest,3.25,2.2,21,13),ink)
            else:
                rows=(n+1)//2;h=(4.72-(rows-1)*0.23)/rows
                for i,point in enumerate(points):
                    x=0.75+(i%2)*6.02;y=1.91+(i//2)*(h+0.23)
                    w=11.8 if i==n-1 and n%2 else 5.78
                    rect(slide,x,y,w,h,panel,True)
                    rect(slide,x+0.18,y+0.22,0.065,h-0.44,accent)
                    box(slide,point,x+0.42,y+0.22,w-0.66,h-0.44,fitsize(point,w-0.66,h-0.44,25,13),ink)
        else:
            cols=1 if n<=4 else 2;rows=(n+cols-1)//cols;w=11.8 if cols==1 else 5.78
            h=(4.78-(rows-1)*0.12)/rows
            for i,point in enumerate(points):
                x=0.75+(i//rows)*6.02;y=1.88+(i%rows)*(h+0.12)
                rect(slide,x,y,w,h,panel,True)
                rect(slide,x+0.15,y+0.14,0.065,h-0.28,accent)
                box(slide,point,x+0.34,y+0.1,w-0.54,h-0.2,fitsize(point,w-0.54,h-0.2,23,11),ink)
    deck.save(path)
