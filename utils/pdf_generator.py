from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, KeepTogether, PageBreak
from reportlab.lib.utils import ImageReader
from pathlib import Path
import re


def _safe_color(value, fallback="#283b4d"):
    return value if re.fullmatch(r"#[0-9a-fA-F]{6}", value or "") else fallback


def create_pdf(path, data, template_id, settings, upload_dir):
    accent = colors.HexColor(_safe_color(settings.get("accent"), "#334b5c"))
    heading_color = colors.HexColor(_safe_color(settings.get("heading_color"), "#202b31"))
    text_color = colors.HexColor(_safe_color(settings.get("text_color"), "#303638"))
    font_size = max(8, min(12, int(settings.get("font_size", 10))))
    heading_size = max(13, min(24, int(settings.get("heading_size", 16))))
    doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm, title=(data.get("personal", {}).get("name") or "Resume"))
    base = getSampleStyleSheet()
    font_regular, font_bold = ("Times-Roman", "Times-Bold") if settings.get("font") in ("Georgia", "Times New Roman") else ("Helvetica", "Helvetica-Bold")
    body = ParagraphStyle("Body", parent=base["BodyText"], fontName=font_regular, fontSize=font_size, leading=font_size*1.4, textColor=text_color, spaceAfter=2)
    heading = ParagraphStyle("Section", parent=base["Heading2"], fontName=font_bold, fontSize=heading_size, leading=heading_size*1.2, textColor=heading_color, spaceBefore=10, spaceAfter=5)
    small = ParagraphStyle("Small", parent=body, fontSize=max(8, font_size-1), textColor=colors.HexColor("#596267"))
    centered = template_id in ("classic", "corporate_executive")
    name_text = (data.get("personal", {}).get("name") or "Your Name")
    name_style = ParagraphStyle("Name", parent=base["Title"], fontName=font_bold, fontSize=26 if template_id in ("modern", "fresher_modern") else 23, leading=28, textColor=heading_color, alignment=TA_CENTER if centered else TA_LEFT, spaceAfter=3)
    story = []
    def section_heading(label):
        title = label.title() if template_id == "fresher_academic" else label.upper()
        para = Paragraph(_esc(title), heading)
        if template_id == "classic": return para
        table = Table([[para]], colWidths=[doc.width])
        commands = [("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),0),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]
        if template_id == "modern": commands.append(("LINEBELOW",(0,0),(-1,-1),.7,accent))
        elif template_id == "fresher_academic": commands.append(("LINEBEFORE",(0,0),(0,0),2,accent))
        elif template_id == "fresher_modern": commands.extend([("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#f1f3ef")),("LINEBELOW",(0,0),(-1,-1),.5,accent)])
        elif template_id == "corporate_executive": commands.extend([("LINEABOVE",(0,0),(-1,-1),.8,accent),("LINEBELOW",(0,0),(-1,-1),.8,accent)])
        elif template_id == "professional_experience": commands.append(("LINEBEFORE",(0,0),(0,0),2,accent))
        table.setStyle(TableStyle(commands))
        return table
    p = data.get("personal", {})
    photo_added = False
    if settings.get("photo_visible", True) and p.get("photo"):
        photo_path = Path(upload_dir) / p["photo"]
        if photo_path.exists():
            photo_size = max(44, min(100, int(settings.get("photo_size", 100)))) * .24 * mm
            photo = Image(str(photo_path), width=photo_size, height=photo_size, kind="proportional")
            photo.hAlign = "RIGHT"
            if settings.get("photo_position") == "left":
                story.append(Table([[photo, Paragraph(_esc(name_text), name_style)]], colWidths=[photo_size+4*mm, 170*mm-photo_size], style=TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),8)])))
            else:
                story.append(Table([[Paragraph(_esc(name_text), name_style), photo]], colWidths=[170*mm-photo_size,photo_size+4*mm], style=TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0)])))
            photo_added = True
    if not photo_added:
        story.append(Paragraph(_esc(name_text), name_style))
    if p.get("title"):
        story.append(Paragraph(_esc(p["title"]), ParagraphStyle("Role", parent=body, fontSize=12, textColor=accent, spaceAfter=5, alignment=TA_CENTER if centered else TA_LEFT)))
    contacts = [v for v in [p.get("email"), p.get("phone"), p.get("location"), p.get("linkedin"), p.get("website")] if v]
    if contacts: story.append(Paragraph(" &nbsp; · &nbsp; ".join(_esc(x) for x in contacts), ParagraphStyle("Contacts", parent=small, alignment=TA_CENTER if centered else TA_LEFT)))
    story.append(Spacer(1, 5*mm))
    sections = ["summary", "experience", "education", "skills", "projects", "certifications", "achievements", "languages", "interests", "volunteer", "publications", "custom"]
    labels = {"summary":"Profile", "experience":"Experience", "education":"Education", "skills":"Skills", "projects":"Projects", "certifications":"Certifications", "achievements":"Achievements", "languages":"Languages", "interests":"Interests", "volunteer":"Volunteer Experience", "publications":"Publications", "custom":"Additional Information"}
    order = settings.get("section_order", sections)
    if isinstance(order, str): order = [item for item in order.split(",") if item]
    if "section_order" not in settings:
        if template_id == "fresher_academic": order = ["education", "summary", "projects", "skills", "experience"] + sections[5:]
        elif template_id == "professional_experience": order = ["experience", "summary", "skills", "projects", "education"] + sections[5:]
        elif template_id == "corporate_executive": order = ["summary", "experience", "achievements", "education", "skills"] + sections[5:]
    for section in order:
        if section not in sections or section not in settings.get("visible_sections", sections): continue
        items = data.get(section)
        if section == "summary":
            if items and items.strip(): story.extend([section_heading(labels[section]), Paragraph(_esc(items), body)])
            continue
        if section == "skills": items = [{"name": x} for x in data.get("skills", [])]
        if not items: continue
        story.append(section_heading(labels.get(section, section.title())))
        if section == "skills":
            story.append(Paragraph(" &nbsp; · &nbsp; ".join(_esc(x.get("name", "")) for x in items if x.get("name")), body)); continue
        if section in ("achievements", "languages", "interests"):
            for item in items:
                value = item.get("text", "") or item.get("name", "")
                if value: story.append(Paragraph("• &nbsp;" + _esc(value), body))
            continue
        if section == "custom":
            for item in items:
                story.append(Paragraph("<b>"+_esc(item.get("title", ""))+"</b>", body))
                if item.get("text"): story.append(Paragraph(_esc(item["text"]), body))
            continue
        for item in items:
            title = item.get("title") or item.get("degree") or item.get("name") or item.get("certification", "")
            sub = item.get("company") or item.get("institution") or item.get("organization", "")
            dates = item.get("duration") or " – ".join(filter(None,[item.get("start"), item.get("end")])) or item.get("date", "")
            chunk = []
            if title: chunk.append(Paragraph("<b>"+_esc(title)+"</b>" + (" <font color='#697276'>| "+_esc(sub)+"</font>" if sub else ""), body))
            if dates: chunk.append(Paragraph(_esc(dates), small))
            extra = item.get("responsibilities") or item.get("description") or item.get("details") or ""
            if item.get("achievements"): extra += "\n"+item["achievements"]
            if extra: chunk.append(Paragraph(_esc(extra).replace("\n", "<br/>"), body))
            if item.get("technologies"): chunk.append(Paragraph("<i>"+_esc(item["technologies"])+"</i>", small))
            story.append(KeepTogether(chunk + [Spacer(1, 2*mm)]))
    def footer(canvas, doc):
        canvas.saveState(); canvas.setStrokeColor(colors.HexColor("#e3e1da")); canvas.line(18*mm, 12*mm, A4[0]-18*mm, 12*mm); canvas.setFont("Helvetica", 8); canvas.setFillColor(colors.HexColor("#777")); canvas.drawRightString(A4[0]-18*mm, 7*mm, f"{doc.page}"); canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def _esc(value):
    from xml.sax.saxutils import escape
    return escape(str(value or "")).replace("\n", "<br/>")
