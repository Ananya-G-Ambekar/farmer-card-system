"""
Farmer Card Management System — Flask Backend
"""

import os, io, tempfile, datetime, qrcode
from flask import (Flask, render_template, request, redirect, url_for,
                   flash, send_file, jsonify, abort)
from flask_sqlalchemy import SQLAlchemy
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas as rl_canvas
from werkzeug.utils import secure_filename



BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
IMG_DIR    = os.path.join(BASE_DIR, "static", "images")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED = {"jpg", "jpeg", "png", "gif", "webp"}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "fruit-card-secret-2024")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "database.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB

db = SQLAlchemy(app)


# ─────────────────────────────────────────────
# MODEL
# ─────────────────────────────────────────────
class Farmer(db.Model):
    __tablename__ = "farmers"
    id            = db.Column(db.Integer,   primary_key=True)
    fruit_id      = db.Column(db.String(50),  unique=True, nullable=False)
    name          = db.Column(db.String(120), nullable=False)
    contact       = db.Column(db.String(15),  nullable=False)
    aadhaar       = db.Column(db.String(12))
    survey_number = db.Column(db.String(50))
    caste         = db.Column(db.String(80))
    village       = db.Column(db.String(120))
    photo         = db.Column(db.String(200))
    created_at    = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def to_dict(self):
        return {
            "id":            self.id,
            "fruit_id":      self.fruit_id,
            "name":          self.name,
            "contact":       self.contact,
            "aadhaar":       self.aadhaar or "",
            "survey_number": self.survey_number or "",
            "caste":         self.caste,
            "village":       self.village,
            "photo":         self.photo,
            "created_at":    self.created_at.strftime("%d-%m-%Y"),
        }


with app.app_context():
    db.create_all()
    # Migrate: add new columns to databases created before this version
    import sqlite3 as _sq
    _db_path = os.path.join(BASE_DIR, "database.db")
    _cx = _sq.connect(_db_path)
    _existing_cols = {r[1] for r in _cx.execute("PRAGMA table_info(farmers)")}
    for _c, _t in [("aadhaar", "VARCHAR(12)"), ("survey_number", "VARCHAR(50)")]:
        if _c not in _existing_cols:
            _cx.execute(f"ALTER TABLE farmers ADD COLUMN {_c} {_t}")
    _cx.commit(); _cx.close()


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED


def save_photo(file_obj):
    if not file_obj or file_obj.filename == "":
        return None
    if not allowed_file(file_obj.filename):
        return None
    fname = secure_filename(file_obj.filename)
    # prefix with timestamp to avoid collisions
    fname = f"{int(datetime.datetime.utcnow().timestamp())}_{fname}"
    path  = os.path.join(UPLOAD_DIR, fname)
    file_obj.save(path)
    return fname




def _pil_font(size, bold=False):
    windows_fonts = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]

    linux_fonts = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]

    for font_path in windows_fonts + linux_fonts:
        if os.path.exists(font_path):
            return ImageFont.truetype(font_path, size)

    return ImageFont.load_default()


def _round_mask(W, H, r=28):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W-1, H-1], radius=r, fill=255)
    return m


# ─────────────────────────────────────────────
# CARD RENDERING (Pillow)
# ─────────────────────────────────────────────
DPI    = 220
CARD_W = int(85.6 / 25.4 * DPI)
CARD_H = int(54.0  / 25.4 * DPI)

GREEN_DARK  = (13,  71,  29)
GREEN_MID   = (27,  94,  32)
GREEN_LIGHT = (56, 142,  60)
GOLD        = (249, 168,  37)
GOLD_DARK   = (200, 130,  10)
WHITE       = (255, 255, 255)
CREAM       = (245, 255, 245)
DARK_TEXT   = ( 12,  12,  12)
STRIPE      = (165, 214, 167)
BACK_BG     = (228, 245, 228)


def render_front(farmer: dict) -> Image.Image:
    W, H = CARD_W, CARD_H
    card = Image.new("RGBA", (W, H), (*CREAM, 255))

    # watermark — lightened to 18% so text stays very readable
    bg_path = os.path.join(IMG_DIR, "farm_bg.jpg")
    if os.path.isfile(bg_path):
        try:
            bg = Image.open(bg_path).convert("RGBA").resize((W, H), Image.LANCZOS)
            r, g, b, a = bg.split()
            a = ImageEnhance.Brightness(a).enhance(0.18)
            bg.putalpha(a)
            card.paste(bg, (0, 0), bg)
        except: pass

    draw = ImageDraw.Draw(card)

    # header — 32px bold
    HH = 66
    draw.rectangle([0, 0, W, HH], fill=(*GREEN_MID, 252))
    draw.rectangle([0, HH-5, W, HH], fill=(*GOLD, 230))
    draw.text((W//2, 10), "FRUIT CARD",
              font=_pil_font(32, bold=True), fill=(*GOLD, 255), anchor="mt")
    draw.rectangle([0, HH, W, HH+2], fill=(*GOLD_DARK, 180))

    # photo panel — 26% width (+20% vs old 22%)
    PW = int(W * 0.26)
    PH = int((H - HH - 28) * 0.90)
    PX = W - PW - 14
    PY = HH + 12
    draw.rounded_rectangle([PX-4, PY-4, PX+PW+4, PY+PH+4], radius=10, fill=(*GOLD, 220))
    draw.rounded_rectangle([PX-1, PY-1, PX+PW+1, PY+PH+1], radius=8,  fill=(*WHITE, 240))

    photo_file = farmer.get("photo")
    photo_path = os.path.join(UPLOAD_DIR, photo_file) if photo_file else None
    if photo_path and os.path.isfile(photo_path):
        try:
            ph = Image.open(photo_path).convert("RGBA").resize((PW, PH), Image.LANCZOS)
            ph_mask = Image.new("L", (PW, PH), 0)
            ImageDraw.Draw(ph_mask).rounded_rectangle([0,0,PW-1,PH-1], radius=7, fill=255)
            card.paste(ph, (PX, PY), ph_mask)
        except:
            _photo_ph(draw, PX, PY, PW, PH)
    else:
        _photo_ph(draw, PX, PY, PW, PH)

    draw.text((PX+PW//2, PY+PH+5), "PHOTO",
              font=_pil_font(14, bold=True), fill=(*GOLD_DARK, 200), anchor="mt")

    # info fields
    # label: 12px bold dark-green  |  value: 18-22px bold
    IX, IY = 14, HH + 10
    # row height depends on label(12) + gap(2) + value(up to 22) + spacing(6) ≈ 42
    ROW = 50

    def fld(label, val, y, vsize=22, vcol=DARK_TEXT):
        draw.text((IX, y), f"{label}  :",
                  font=_pil_font(20, bold=True), fill=(*GREEN_DARK, 255))
        draw.text((IX +175, y ), str(val) if val else "—",
                  font=_pil_font(vsize, bold=True), fill=(*vcol, 255))

    # Field order: FRUIT ID, AADHAAR, SURVEY NO, NAME, CONTACT, CASTE, VILLAGE
    fld("FRUIT ID",       farmer.get("fruit_id",""),      IY + ROW*0, 30, GREEN_DARK)
    fld("AADHAAR NO",     farmer.get("aadhaar",""),        IY + ROW*1, 30, GREEN_DARK)
    fld("SURVEY NO",      farmer.get("survey_number",""),  IY + ROW*2, 30, GREEN_DARK)
    fld("NAME",           farmer.get("name",""),            IY + ROW*3, 30)
    fld("CONTACT",        farmer.get("contact",""),         IY + ROW*4, 28)
    fld("CASTE",          farmer.get("caste",""),           IY + ROW*5, 28)
    fld("VILLAGE",        farmer.get("village",""),         IY + ROW*6, 28)

    # vertical separator between info and photo
    draw.rectangle([PX-10, HH+8, PX-8, H-26], fill=(*GOLD, 80))

    # bottom strip
    draw.rectangle([0, H-26, W, H], fill=(*GREEN_MID, 230))
    draw.text((12, H-17), "FRUIT — Farmer Registry & Unified Identity Token",
              font=_pil_font(8), fill=(*STRIPE, 200))
    draw.text((W-12, H-17), datetime.date.today().strftime("%d-%m-%Y"),
              font=_pil_font(8), fill=(*GOLD, 210), anchor="rt")

    card.putalpha(_round_mask(W, H))
    return card


def _photo_ph(draw, PX, PY, PW, PH):
    draw.rounded_rectangle([PX, PY, PX+PW, PY+PH], radius=7,
                            fill=(185, 210, 185, 180))
    draw.text((PX+PW//2, PY+PH//2), "PHOTO",
              font=_pil_font(12, bold=True), fill=(70,100,70,200), anchor="mm")


def render_back(farmer: dict) -> Image.Image:
    W, H = CARD_W, CARD_H
    card = Image.new("RGBA", (W, H), (*BACK_BG, 255))
    draw = ImageDraw.Draw(card)

    for i in range(0, W+H, 14):
        draw.line([(i, 0), (0, i)], fill=(190,225,190,35), width=1)

    HH = 60
    draw.rectangle([0, 0, W, HH], fill=(*GREEN_MID, 252))
    draw.rectangle([0, HH-4, W, HH], fill=(*GOLD, 220))
    draw.text((W//2, 6),  "ARUN PHOTO AND XEROX",
              font=_pil_font(20, bold=True), fill=(*GOLD, 255), anchor="mt")
    draw.text((W//2, 32), "9945534506",
              font=_pil_font(13, bold=True), fill=(*STRIPE, 240), anchor="mt")

    # QR code (medium ~48% height)
    QR_SIZE = int(H * 0.48)
    QRX = (W - QR_SIZE) // 2
    QRY = HH + (H - HH - QR_SIZE) // 2 - 10

    qr_path = os.path.join(IMG_DIR, "qr_code.png")
    if os.path.isfile(qr_path):
        try:
            qr = Image.open(qr_path).convert("RGBA").resize((QR_SIZE, QR_SIZE), Image.LANCZOS)
            pad = Image.new("RGBA", (QR_SIZE+8, QR_SIZE+8), (*WHITE, 245))
            pad.paste(qr, (4, 4), qr)
            card.paste(pad, (QRX-4, QRY-4), pad)
            draw.rounded_rectangle([QRX-8, QRY-8, QRX+QR_SIZE+8, QRY+QR_SIZE+8],
                                    radius=8, outline=(*GOLD, 230), width=3)
        except: pass

    draw.text((W//2, QRY+QR_SIZE+12), "Scan to Join WhatsApp Group",
              font=_pil_font(9, bold=True), fill=(*GREEN_DARK, 230), anchor="mt")

    card.putalpha(_round_mask(W, H))
    return card


def cards_to_png_bytes(farmer: dict):
    front = render_front(farmer).convert("RGB")
    back  = render_back(farmer).convert("RGB")
    buf_f, buf_b = io.BytesIO(), io.BytesIO()
    front.save(buf_f, "PNG", dpi=(DPI, DPI))
    back.save(buf_b,  "PNG", dpi=(DPI, DPI))
    buf_f.seek(0); buf_b.seek(0)
    return buf_f, buf_b


# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────
@app.route("/")
def index():
    farmers = Farmer.query.order_by(Farmer.created_at.desc()).all()
    return render_template("index.html", farmers=farmers)


@app.route("/farmer/add", methods=["GET", "POST"])
def add_farmer():
    if request.method == "POST":
        fid    = request.form.get("fruit_id", "").strip()
        name   = request.form.get("name", "").strip()
        cont   = request.form.get("contact", "").strip()
        aadh   = request.form.get("aadhaar", "").strip()
        surv   = request.form.get("survey_number", "").strip()
        cast   = request.form.get("caste", "").strip()
        vill   = request.form.get("village", "").strip()

        # validation
        if not fid:
            flash("Fruit ID is required.", "danger"); return redirect(url_for("add_farmer"))
        if not name:
            flash("Name is required.", "danger"); return redirect(url_for("add_farmer"))
        if not cont or not cont.isdigit() or len(cont) != 10:
            flash("Contact must be exactly 10 digits.", "danger"); return redirect(url_for("add_farmer"))
        if aadh and (not aadh.isdigit() or len(aadh) != 12):
            flash("Aadhaar Number must be exactly 12 digits.", "danger"); return redirect(url_for("add_farmer"))
        if Farmer.query.filter_by(fruit_id=fid).first():
            flash(f"Fruit ID '{fid}' already exists.", "warning"); return redirect(url_for("add_farmer"))

        photo_name = save_photo(request.files.get("photo"))
        farmer = Farmer(fruit_id=fid, name=name, contact=cont,
                        aadhaar=aadh or None, survey_number=surv or None,
                        caste=cast, village=vill, photo=photo_name)
        db.session.add(farmer)
        db.session.commit()
        flash(f"Farmer '{name}' added successfully.", "success")
        return redirect(url_for("view_farmer", farmer_id=farmer.id))

    return render_template("card.html", farmer=None, mode="add")


@app.route("/farmer/<int:farmer_id>")
def view_farmer(farmer_id):
    farmer = Farmer.query.get_or_404(farmer_id)
    return render_template("card.html", farmer=farmer, mode="view")


@app.route("/farmer/<int:farmer_id>/edit", methods=["GET", "POST"])
def edit_farmer(farmer_id):
    farmer = Farmer.query.get_or_404(farmer_id)
    if request.method == "POST":
        fid  = request.form.get("fruit_id", "").strip()
        name = request.form.get("name", "").strip()
        cont = request.form.get("contact", "").strip()
        aadh = request.form.get("aadhaar", "").strip()
        surv = request.form.get("survey_number", "").strip()

        if not fid:
            flash("Fruit ID is required.", "danger"); return redirect(request.url)
        if not name:
            flash("Name is required.", "danger"); return redirect(request.url)
        if not cont or not cont.isdigit() or len(cont) != 10:
            flash("Contact must be exactly 10 digits.", "danger"); return redirect(request.url)
        if aadh and (not aadh.isdigit() or len(aadh) != 12):
            flash("Aadhaar Number must be exactly 12 digits.", "danger"); return redirect(request.url)

        dup = Farmer.query.filter(Farmer.fruit_id == fid, Farmer.id != farmer_id).first()
        if dup:
            flash(f"Fruit ID '{fid}' already used.", "warning"); return redirect(request.url)

        farmer.fruit_id      = fid
        farmer.name          = name
        farmer.contact       = cont
        farmer.aadhaar       = aadh or None
        farmer.survey_number = surv or None
        farmer.caste         = request.form.get("caste", "").strip()
        farmer.village       = request.form.get("village", "").strip()

        new_photo = save_photo(request.files.get("photo"))
        if new_photo:
            # delete old photo
            if farmer.photo:
                old = os.path.join(UPLOAD_DIR, farmer.photo)
                if os.path.isfile(old): os.remove(old)
            farmer.photo = new_photo

        db.session.commit()
        flash("Farmer updated successfully.", "success")
        return redirect(url_for("view_farmer", farmer_id=farmer_id))

    return render_template("card.html", farmer=farmer, mode="edit")


@app.route("/farmer/<int:farmer_id>/delete", methods=["POST"])
def delete_farmer(farmer_id):
    farmer = Farmer.query.get_or_404(farmer_id)
    if farmer.photo:
        p = os.path.join(UPLOAD_DIR, farmer.photo)
        if os.path.isfile(p): os.remove(p)
    db.session.delete(farmer)
    db.session.commit()
    flash("Farmer deleted.", "info")
    return redirect(url_for("index"))


@app.route("/farmer/<int:farmer_id>/print")
def print_card(farmer_id):
    farmer = Farmer.query.get_or_404(farmer_id)
    return render_template("print.html", farmer=farmer)


@app.route("/farmer/<int:farmer_id>/pdf")
def download_pdf(farmer_id):
    farmer = Farmer.query.get_or_404(farmer_id)
    d = farmer.to_dict()

    # Render cards to in-memory PNG bytes
    front_img = render_front(d).convert("RGB")
    back_img  = render_back(d).convert("RGB")

    # Write temp files and CLOSE them before ReportLab reads them
    # (closing is required on Windows to release the file lock)
    fd_f, front_path = tempfile.mkstemp(suffix=".png")
    fd_b, back_path  = tempfile.mkstemp(suffix=".png")
    try:
        with os.fdopen(fd_f, "wb") as fh:
            front_img.save(fh, "PNG", dpi=(DPI, DPI))
        with os.fdopen(fd_b, "wb") as fh:
            back_img.save(fh,  "PNG", dpi=(DPI, DPI))

        pdf_buf = io.BytesIO()
        pw, ph = landscape(A4)
        c = rl_canvas.Canvas(pdf_buf, pagesize=(pw, ph))

        CW = pw * 0.46
        CH = CW * (CARD_H / CARD_W)
        cy = (ph - CH) / 2

        c.drawImage(front_path, pw*0.015, cy, width=CW, height=CH,
                    preserveAspectRatio=True, mask="auto")
        c.drawImage(back_path,  pw*0.525, cy, width=CW, height=CH,
                    preserveAspectRatio=True, mask="auto")

        c.setFont("Helvetica-Bold", 9)
        c.setFillColorRGB(0.1, 0.37, 0.13)
        c.drawCentredString(pw*0.015+CW/2, cy-16, "FRONT SIDE")
        c.drawCentredString(pw*0.525+CW/2, cy-16, "BACK SIDE")

        c.showPage(); c.save()
        pdf_buf.seek(0)
    finally:
        # Safe deletion — files are already closed at this point
        for p in (front_path, back_path):
            try: os.unlink(p)
            except OSError: pass

    fname = f"FruitCard_{d['name'].replace(' ','_')}.pdf"
    return send_file(pdf_buf, mimetype="application/pdf",
                     as_attachment=True, download_name=fname)


@app.route("/api/card-image/<int:farmer_id>/<side>")
def card_image(farmer_id, side):
    farmer = Farmer.query.get_or_404(farmer_id)
    d = farmer.to_dict()
    img = render_front(d) if side == "front" else render_back(d)
    img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    results = []
    if q:
        like = f"%{q}%"
        results = Farmer.query.filter(
            (Farmer.fruit_id.ilike(like)) |
            (Farmer.name.ilike(like))     |
            (Farmer.contact.ilike(like))
        ).all()
    return render_template("index.html",
                           farmers=results if q else Farmer.query.order_by(Farmer.created_at.desc()).all(),
                           search_query=q)


@app.route("/api/farmers")
def api_farmers():
    farmers = Farmer.query.order_by(Farmer.created_at.desc()).all()
    return jsonify([f.to_dict() for f in farmers])


if __name__ == "__main__":
    app.run(debug=True, port=5000)
