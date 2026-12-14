from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
import os

def make_certificate(name: str, code: str, score: float, rank: int) -> BytesIO:
    buff = BytesIO()
    page = landscape(A4)
    c = canvas.Canvas(buff, pagesize=page)
    w, h = page
    c.setFillColor(HexColor("#102A43"))
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setStrokeColor(HexColor("#D6B25E"))
    c.setLineWidth(5)
    c.rect(24, 24, w-48, h-48, fill=0, stroke=1)
    c.setFillColor(HexColor("#F7E7B0"))
    c.setFont("Helvetica-Bold", 28)
    c.drawCentredString(w/2, h-105, "A+ PROJECT 2027")
    c.setFont("Helvetica", 16)
    c.drawCentredString(w/2, h-140, "15 KUNLIK KIMYO TA'LIM LOYIHASI")
    c.setFillColor(HexColor("#FFFFFF"))
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(w/2, h-220, "SERTIFIKAT")
    c.setFont("Helvetica", 16)
    c.drawCentredString(w/2, h-260, "Ushbu sertifikat quyidagi ishtirokchiga berildi:")
    c.setFillColor(HexColor("#F7E7B0"))
    c.setFont("Helvetica-Bold", 25)
    c.drawCentredString(w/2, h-305, name[:70])
    c.setFillColor(HexColor("#FFFFFF"))
    c.setFont("Helvetica", 14)
    c.drawCentredString(w/2, h-350, f"Yakuniy loyiha bali: {score:.2f} / 1000")
    c.drawCentredString(w/2, h-375, f"Reytingdagi o'rni: {rank}")
    c.setFont("Helvetica", 10)
    c.drawCentredString(w/2, 62, f"Sertifikat kodi: {code}  |  A+ PROJECT 2027")
    c.setFont("Helvetica-Oblique", 11)
    c.drawString(55, 62, "Junaydullayev To'ychi")
    c.drawRightString(w-55, 62, "Ishtixon")
    c.save()
    buff.seek(0)
    return buff
