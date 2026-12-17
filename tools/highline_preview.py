"""Draw the Highline lobby preview from the actual quarry grid."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
from chimera_highline import BLOCKS, GATES, X, Y, grade


def preview():
    out=Image.new('RGB',(768,432),'#081728')
    d=ImageDraw.Draw(out)
    ice='#ecf7f9'
    accent='#9dbacf'
    colors=('#ff7963','#ffc667','#5bcfff')

    def text(x,y,label,size,color=ice,anchor='lm',weight=750):
        font=Path(__file__).resolve().parents[1]/'port/assets/fonts'/f'Overpass-{weight}.ttf'
        d.text((x,y),label,font=ImageFont.truetype(str(font),size),fill=color,anchor=anchor)

    def pt(x,y):
        return round(42+7.6*(x-89)),round(333-6.65*(y-34))

    text(40,50,'CHIMERA',47,weight=900)
    text(725,38,'HIGHLINE',25,ice,'rm',900)
    text(725,66,'OPEN QUARRY   /   03',15,accent,'rm')
    d.line((42,89,726,89),'#28516b',2)
    for x,u in zip(X,X[1:]):
        for y,v in zip(Y,Y[1:]):
            h,a,b=grade(x,y)
            fill={2:'#203e55',6:'#29536a',9.25:'#39718b',4.25:'#192f42'}.get(h,'#29536a')
            if a or b:
                fill='#507b90'
            if (x,y) in BLOCKS and not (a or b):
                fill='#0d2032'
            d.rectangle((pt(x,v),pt(u,y)),fill)
            if a or b:
                left,top=pt(x,v)
                right,bottom=pt(u,y)
                for k in range(4,(bottom-top if b else right-left),6):
                    xy=(left+1,top+k,right-1,top+k) if b else (left+k,top+1,left+k,bottom-1)
                    d.line(xy,fill='#81a9b9',width=2)
    d.rectangle((pt(89,67),pt(179,34)),outline='#79a9bc',width=2)
    for i,(x,u,*_) in enumerate(GATES):
        l,y=pt(x,34)
        r,_=pt(u,34)
        d.rectangle((l,y-5,r,y+22),fill=colors[i])
        text((l+r)//2,378,['WEST','CENTER','EAST'][i],18,colors[i],'mm',900)
    x,y=pt(133.5,48)
    d.ellipse((x-20,y-20,x+20,y+20),outline=colors[1],width=3)
    text(x,y+1,'H',23,colors[1],'mm',900)
    text(384,101,'UPPER RIDGE',15,accent,'mm')
    text(384,411,'THREE PASSES FROM THE CANYON',14,accent,'mm')
    return out


if __name__=='__main__':
    preview().save(sys.argv[1])
