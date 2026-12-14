"""Draw a compact in-game map selection preview from the prison floor plan."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
from chimera import X,Y,LOW,HIGH,ROOF,cell_floor


def preview():
    image=Image.new('RGB',(768,432),'#091626')
    pen=ImageDraw.Draw(image)
    line='#28475e'
    cream='#e8f3fa'
    mint='#83f4ba'
    red='#ff8067'
    blue='#5ebfff'
    def label(x,y,s,size,color,weight=750,anchor='lm'):
        path=Path(__file__).resolve().parents[1]/'port/assets/fonts'/('Overpass-%d.ttf'%weight)
        pen.text((x,y),s,font=ImageFont.truetype(str(path),size),fill=color,anchor=anchor)
    for i in range(0,769,24):
        pen.line((i,96,i,362),fill='#102538')
    for j in range(96,363,24):
        pen.line((0,j,767,j),fill='#102538')
    label(42,50,'CHIMERA',48,cream,900)
    label(722,49,'BLOCK  01    /    THE YARD',20,'#95c4de',anchor='rm')
    pen.line((42,85,725,85),fill=line,width=2)
    def pt(x,y):return round(384+29*(x-139)),round(342-22*y)
    def box(x,y,u,v,color):
        pen.rectangle([pt(x,v),pt(u,y)],fill=color)
    for x,u in zip(X,X[1:]):
        for y,v in zip(Y,Y[1:]):
            h,dx,dy=cell_floor(x,y)
            color=('#0a1927' if h==ROOF else '#477c99' if h==HIGH else
                   '#24506f' if abs(h-LOW)<.001 else '#34708c')
            if dx or dy:
                color='#7093a4'
            box(x,y,u,v,color)
    pen.rectangle([pt(128,9),pt(150,0)],outline='#acd6e5',width=3)
    for x,y,w,h,col in [(130.2,-.86,131.8,.22,red),(146.35,-.86,147.65,.22,blue),
                        (130.2,8.78,131.8,9.7,mint)]:
        box(x,y,w,h,col)
    for i in range(1,5):
        for x in (133,137):
            a,b=pt(x+.5*i,1.25)
            pen.line((a+4,b-10,a-3,b,a+4,b+10),fill=cream,width=2)
        a,b=pt(143.75,2.7+i*.96)
        pen.line((a-12,b+4,a,b-4,a+12,b+4),fill=cream,width=2)
    label(191,115,'CANYON',19,mint,900)
    label(155,391,'UPPER GATE',21,red,900,'mm')
    label(616,391,'LOWER GATE',21,blue,900,'mm')
    label(395,162,'GALLERY',17,cream,900,'mm')
    x,y=pt(139.5,4.5)
    pen.ellipse((x-27,y-27,x+27,y+27),outline='#ffda76',width=3)
    label(x,y+2,'K',30,'#ffda76',900,'mm')
    return image


if __name__=='__main__':
    preview().save(sys.argv[1])
