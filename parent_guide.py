from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from xml.sax.saxutils import escape
import renderer

def render(data,out):
    renderer.fonts();st={
      'eyebrow':ParagraphStyle('eyebrow',fontName=renderer.BOLD,fontSize=9,leading=13,textColor=colors.HexColor('#946039'),spaceAfter=10),
      'title':ParagraphStyle('title',fontName=renderer.BOLD,fontSize=23,leading=28,textColor=colors.HexColor('#234f46'),spaceAfter=14),
      'h':ParagraphStyle('h',fontName=renderer.BOLD,fontSize=13,leading=18,textColor=colors.HexColor('#234f46'),spaceBefore=14,spaceAfter=5),
      'p':ParagraphStyle('p',fontName=renderer.FONT,fontSize=10.5,leading=15.5,textColor=colors.HexColor('#293d38'),spaceAfter=6),
      'small':ParagraphStyle('small',fontName=renderer.FONT,fontSize=9,leading=12.5,textColor=colors.HexColor('#52665e'),spaceAfter=5)}
    story=[]
    def add(text,key='p'):story.append(Paragraph(escape(text),st[key]))
    add('MY STORY AI  /  ТУРШИЛТЫН ХУВИЛБАР','eyebrow');add('Эцэг эхийн уншлагын гарын авлага','title');add(data['title']);add('ХЯНАЛТ ХҮЛЭЭГДЭЖ БУЙ · NOT_REVIEWED','eyebrow');add('Зорилго','h');add(data['objective']);add('Хамтдаа уншихдаа','h')
    for i,line in enumerate(data['guidance'],1):add(f'{i}. {line}')
    add('Нотолгооны хязгаарлалт','h');add(data['limitations']);add('Энэ нь ерөнхий уншлагын дасгал. Хүүхдийн аюулгүй байдал, эрүүл мэндэд санаа зовж байвал зохих мэргэжилтэнд хандана уу.','small');add('Эх сурвалж','h')
    for s in data['sources']:
        story.append(Paragraph(f'<link href="{escape(s["url"])}" color="#255b51">{escape(s["authors"])} ({s["year"]}). {escape(s["title"])}</link>',st['small']))
    add(f'Сангийн хувилбар: {data["kb_version"]} · Арилжааны хэрэглээний хяналт хүлээгдэж буй.','small')
    SimpleDocTemplate(str(out),pagesize=A4,leftMargin=44,rightMargin=44,topMargin=40,bottomMargin=40,title='MY STORY AI Parent Guide - NOT REVIEWED').build(story)
