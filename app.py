from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from PIL import Image, ImageFilter, ImageOps
import pytesseract
from deep_translator import GoogleTranslator
from reportlab.pdfgen import canvas
from pdf2docx import Converter
import uuid
import shutil
import os
import json

app = FastAPI()

# Folders
UPLOAD_FOLDER = "uploads/"
OUTPUT_FOLDER = "output/"
LEARNING_FOLDER = "learning/"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
os.makedirs(LEARNING_FOLDER, exist_ok=True)

templates = Jinja2Templates(directory="templates")

# Load users from JSON file
USERS_FILE = "users.json"
if not os.path.exists(USERS_FILE):
    # Create default admin user
    with open(USERS_FILE, "w") as f:
        json.dump({"admin": "password123"}, f)

with open(USERS_FILE, "r") as f:
    USERS = json.load(f)

# --- Routes ---

@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    if username in USERS and USERS[username] == password:
        return RedirectResponse(url="/main", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request, "error": "Invalid credentials"})

@app.get("/main", response_class=HTMLResponse)
async def main_page(request: Request):
    return templates.TemplateResponse("main.html", {"request": request})

# --- PDF/Word/Translation Functions ---

def pdf_to_word(pdf_path, word_filename):
    word_path = OUTPUT_FOLDER + word_filename + ".docx"
    cv = Converter(pdf_path)
    cv.convert(word_path, start=0, end=None)
    cv.close()
    return word_path

def extract_text_from_pdf(pdf_path):
    from pdf2image import convert_from_path
    text = ""
    images = convert_from_path(pdf_path)
    for img in images:
        img = ImageOps.grayscale(img)
        img = img.filter(ImageFilter.SHARPEN)
        img = ImageOps.autocontrast(img)
        page_text = pytesseract.image_to_string(img, lang="spa")
        text += page_text + "\n"
    return "\n".join([line.strip() for line in text.splitlines() if line.strip()])

def translate_text(text):
    return GoogleTranslator(source='spanish', target='english').translate(text)

def create_pdf(text, filename):
    pdf_path = OUTPUT_FOLDER + filename + ".pdf"
    c = canvas.Canvas(pdf_path)
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line)
        y -= 20
        if y < 50:
            c.showPage()
            y = 800
    c.save()
    return pdf_path

# --- Endpoints ---

@app.post("/translate/")
async def translate_pdf(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    file_path = UPLOAD_FOLDER + file_id + ".pdf"

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    spanish_text = extract_text_from_pdf(file_path)
    english_text = translate_text(spanish_text)

    pdf_file = create_pdf(english_text, file_id)
    word_file = pdf_to_word(pdf_file, file_id)

    return {"pdf": pdf_file, "word": word_file}

@app.post("/learn/")
async def upload_corrected(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    file_path = LEARNING_FOLDER + file_id + ".pdf"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"message": "Corrected file uploaded successfully."}