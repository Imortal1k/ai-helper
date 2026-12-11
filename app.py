import os
import uuid
import requests
import base64
from flask import Flask, render_template_string, request, redirect, url_for, send_from_directory, session, make_response, Response
from werkzeug.utils import secure_filename
from database import (init_db, add_note, get_all_notes, get_notes_by_subject, delete_note_by_id,
    get_all_subjects, create_chat, get_user_chats, delete_chat, rename_chat,
    add_message, get_chat_history, get_all_user_history,
    add_image, get_images, delete_image)
from ocr import extract_text
from xhtml2pdf import pisa
from io import BytesIO

app = Flask(__name__)
app.secret_key = "super_secret_key_123"

AVAILABLE_PINS = [
    "01-P7K2", "02-M9X4", "03-Q3L8", "04-V6N1", "05-B4R7",
    "06-T8W2", "07-H5C9", "08-J1F6", "09-Z7Y3", "10-D2S8",
    "11-G4M5", "12-K9V1", "13-L6P3", "14-N2B7", "15-R8T4",
    "16-S5Q9", "17-W1H6", "18-X7J3", "19-C4Z8", "20-F9D2",
    "21-Y6L5", "22-A1K7", "23-B8M4", "24-E3N9", "25-G5P2",
    "26-H7R6", "27-J4S1", "28-K9T8", "29-L2V5", "30-M6W3",
    "31-N1X7", "32-P8Y4", "33-Q5Z9", "34-R3A2", "35-S7B6",
    "36-T4C1", "37-V9D8", "38-W2E5", "39-X6F3", "40-Y1G7",
    "41-Z8H4", "42-A5J9", "43-B3K2", "44-C7L6", "45-D4M1",
    "46-E9N8", "47-F2P5", "48-G6Q3", "49-H1R7", "50-J8S4"
]

PIN_FILE = "used_pins.txt"
DEVICE_FILE = "device_pins.txt"

init_db()
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

API_URL = "http://localhost:11434/api/chat"
MODEL = "llava"
TEXT_MODEL = "llama3"

def get_used_pins():
    return open(PIN_FILE).read().splitlines() if os.path.exists(PIN_FILE) else []

def mark_pin_as_used(pin, device_id):
    with open(PIN_FILE, "a") as f: f.write(pin + "\n")
    with open(DEVICE_FILE, "a") as f: f.write(f"{pin}:{device_id}\n")

def is_pin_valid_for_device(pin, device_id):
    if not os.path.exists(DEVICE_FILE): return False
    with open(DEVICE_FILE, "r") as f:
        for line in f:
            s_pin, s_dev = line.strip().split(":")
            if s_pin == pin and s_dev == device_id: return True
    return False

def get_subjects(device_id):
    return ["Все предметы"] + get_all_subjects(device_id)

def ask_ai(messages_payload, model_name):
    headers = {"Content-Type": "application/json"}
    payload = {"model": model_name, "messages": messages_payload, "stream": False, "options": {"temperature": 0.2}}
    try:
        res = requests.post(API_URL, headers=headers, json=payload, timeout=300).json()
        return res["message"]["content"] if "message" in res else "Ошибка ИИ."
    except Exception as e:
        return f"Ошибка соединения с Ollama: {e}."

HEADER = """
<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <meta name="theme-color" content="#2563eb">
  <link rel="manifest" href="/manifest.json">
  <title>PATRICK AI GEN 1</title>
  <script src="https://polyfill.io/v3/polyfill.min.js?features=es6"></script>
  <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
  <style>
    :root { 
      --bg-color: #ffffff; 
      --text-color: #000000; 
      --card-bg: #ffffff; 
      --border-color: #000000; 
      --msg-bot-bg: #f5f5f5; 
      --msg-bot-text: #000000; 
      --topbar-bg: #000000; 
      --nav-bg: #ffffff; 
      --nav-text: #000000; 
      --input-bg: #ffffff; 
      --sidebar-bg: #f0f0f0; 
    }
    [data-theme="dark"] { 
      --bg-color: #000000; 
      --text-color: #ffffff; 
      --card-bg: #111111; 
      --border-color: #ffffff; 
      --msg-bot-bg: #222222; 
      --msg-bot-text: #ffffff; 
      --topbar-bg: #ffffff; 
      --nav-bg: #000000; 
      --nav-text: #ffffff; 
      --input-bg: #000000; 
      --sidebar-bg: #111111; 
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Arial, sans-serif; }
    body { background: var(--bg-color); color: var(--text-color); display: flex; height: 100vh; transition: background 0.3s, color 0.3s; }
    .sidebar { width: 260px; background: var(--sidebar-bg); border-right: 2px solid var(--border-color); display: flex; flex-direction: column; transition: 0.3s; }
    .sidebar-header { padding: 15px; border-bottom: 2px solid var(--border-color); display: flex; justify-content: space-between; align-items: center;}
    .sidebar-header h2 { font-size: 16px; color: var(--text-color);}
    .notes-link { color: var(--text-color); text-decoration: none; font-weight: bold; font-size: 14px; border: 2px solid var(--border-color); padding: 5px 10px; border-radius: 8px; background: transparent;}
    .notes-link:hover { background: var(--text-color); color: var(--bg-color); }
    .new-chat-btn { background: var(--text-color); color: var(--bg-color); text-decoration: none; padding: 8px 12px; border-radius: 8px; font-size: 14px; font-weight: bold; text-align: center; display: block; margin: 15px; border: 2px solid var(--border-color);}
    .chat-list { flex: 1; overflow-y: auto; padding: 10px; }
    .chat-item { display: flex; justify-content: space-between; align-items: center; padding: 10px; border-radius: 8px; margin-bottom: 5px; cursor: pointer; text-decoration: none; color: var(--text-color); font-size: 14px; transition: 0.2s; border: 1px solid transparent;}
    .chat-item:hover, .chat-item.active { background: transparent; border: 1px solid var(--border-color); font-weight: bold;}
    .delete-chat-btn { color: var(--text-color); text-decoration: none; font-size: 16px; padding: 0 5px; }
    .main-content { flex: 1; display: flex; flex-direction: column; height: 100vh; }
    .topbar { background: var(--topbar-bg); color: var(--bg-color); padding: 15px; text-align: center; font-weight: bold; font-size: 18px; display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid var(--border-color);}
    .theme-btn { background: transparent; border: 2px solid var(--bg-color); color: var(--bg-color); border-radius: 8px; padding: 5px 10px; cursor: pointer; font-size: 18px; margin: 0;}
    .nav { display: flex; background: var(--nav-bg); overflow-x: auto; border-bottom: 2px solid var(--border-color); }
    .nav a { flex: 1; text-align: center; padding: 12px; text-decoration: none; color: var(--nav-text); font-weight: bold; font-size: 14px; white-space: nowrap; border-right: 1px solid var(--border-color);}
    .nav a:last-child { border-right: none; }
    .nav a.active { background: var(--text-color); color: var(--bg-color); }
    main { flex: 1; padding: 15px; overflow-y: auto; }
    .chat-box { display: flex; flex-direction: column; gap: 10px; }
    .msg-container { display: flex; flex-direction: column; max-width: 85%; }
    .msg-container.user { align-self: flex-end; align-items: flex-end; }
    .msg-container.bot { align-self: flex-start; align-items: flex-start; }
    .msg { padding: 12px; border-radius: 12px; line-height: 1.4; word-wrap: break-word; border: 2px solid var(--border-color); }
    .msg.user { background: var(--text-color); color: var(--bg-color); border-bottom-right-radius: 2px; }
    .msg.bot { background: var(--msg-bot-bg); color: var(--msg-bot-text); border-bottom-left-radius: 2px; }
    .msg table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 14px;}
    .msg th, .msg td { border: 1px solid var(--border-color); padding: 8px; text-align: left; }
    .msg th { background: transparent; font-weight: bold; }
    .tools { display: flex; gap: 10px; margin-top: 4px; margin-left: 5px;}
    .copy-btn, .speak-btn { font-size: 12px; color: var(--text-color); cursor: pointer; background: none; border: none; padding: 0; font-weight: bold;}
    .copy-btn:hover, .speak-btn:hover { text-decoration: underline; }
    .input-area { display: flex; padding: 10px; background: var(--input-bg); border-top: 2px solid var(--border-color); flex-direction: column; gap: 10px;}
    .input-row { display: flex; align-items: center;}
    input[type="text"], input[type="password"], select { flex: 1; padding: 12px; border: 2px solid var(--border-color); border-radius: 8px; outline: none; font-size: 16px; background: var(--bg-color); color: var(--text-color); font-weight: bold;}
    button { background: var(--text-color); color: var(--bg-color); border: 2px solid var(--border-color); border-radius: 8px; padding: 0 20px; margin-left: 10px; font-weight: bold; cursor: pointer; height: 45px;}
    button:active { opacity: 0.8; }
    .subject-filter { padding: 8px; border-radius: 8px; border: 2px solid var(--border-color); background: var(--bg-color); color: var(--text-color); font-size: 14px; margin-bottom: 5px; width: 100%; font-weight: bold;}
    .note-card { background: var(--card-bg); padding: 15px; border-radius: 12px; margin-bottom: 15px; border: 2px solid var(--border-color); display: flex; justify-content: space-between; align-items: flex-start; gap: 10px;}
    .note-content { flex: 1; }
    .delete-btn { background: transparent; color: var(--text-color); border: 2px solid var(--border-color); border-radius: 8px; padding: 8px 12px; cursor: pointer; font-size: 14px; height: auto; margin: 0; font-weight: bold;}
    .delete-btn:hover { background: var(--text-color); color: var(--bg-color); }
    textarea { width: 100%; padding: 10px; border: 2px solid var(--border-color); border-radius: 8px; margin-bottom: 10px; font-family: inherit; background: var(--bg-color); color: var(--text-color); font-weight: bold;}
    .form-input { width: 100%; padding: 10px; border: 2px solid var(--border-color); border-radius: 8px; margin-bottom: 10px; font-size: 15px; background: var(--bg-color); color: var(--text-color); font-weight: bold;}
    .folder-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 15px; margin-bottom: 20px; }
    .folder-card { background: var(--card-bg); padding: 20px; border-radius: 12px; text-decoration: none; color: var(--text-color); transition: 0.2s; border: 2px solid var(--border-color); display: flex; align-items: center; gap: 15px;}
    .folder-card:hover { background: var(--text-color); color: var(--bg-color); }
    .folder-icon { font-size: 30px; }
    .folder-name { font-weight: bold; font-size: 16px; }
    .folder-count { font-size: 13px; opacity: 0.7; }
    @media (max-width: 768px) { body { flex-direction: column; } .sidebar { width: 100%; height: auto; max-height: 200px; border-right: none; border-bottom: 2px solid var(--border-color); } .chat-list { display: flex; overflow-x: auto; } .chat-item { margin-right: 10px; white-space: nowrap; } .new-chat-btn { margin: 10px; } }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="sidebar-header">
      <h2>Мои диалоги</h2>
      <a href="/notes" class="notes-link">📚 База знаний</a>
    </div>
    <a href="/new_chat" class="new-chat-btn">+ Новый диалог</a>
    <div class="chat-list">
      {% for chat in user_chats %}
        <a href="/chat/{{ chat['id'] }}" class="chat-item {% if chat['id'] == current_chat_id %}active{% endif %}">
          <span>{{ chat['title'][:20] }}{% if chat['title']|length > 20 %}...{% endif %}</span>
          <a href="/delete_chat/{{ chat['id'] }}" class="delete-chat-btn" onclick="return confirm('Удалить диалог?')">×</a>
        </a>
      {% endfor %}
    </div>
  </aside>
  <div class="main-content">
    <div class="topbar">
      <div>PATRICK AI GEN 1</div>
      <button class="theme-btn" onclick="toggleTheme()">🌙/☀️</button>
    </div>
    <div class="nav">
      <a href="/gallery" style="background: #10b981; color: white;">🖼 Галерея</a>
      <a href="/export_pdf" target="_blank" style="background: #8b5cf6; color: white;">Скачать PDF</a>
      <a href="/logout" style="background: #ef4444; color: white;">Выйти</a>
    </div>
"""

FOOTER = """
<script>
  function toggleTheme() {
    const body = document.body;
    if (body.getAttribute('data-theme') === 'dark') { body.removeAttribute('data-theme'); localStorage.setItem('theme', 'light'); }
    else { body.setAttribute('data-theme', 'dark'); localStorage.setItem('theme', 'dark'); }
  }
  if (localStorage.getItem('theme') === 'dark') { document.body.setAttribute('data-theme', 'dark'); }
  if (window.MathJax) { MathJax.typesetPromise(); }
</script>
</div>
</body>
</html>
"""

LOGIN_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Вход в PATRICK AI GEN 1</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Arial, sans-serif; }
    body { background: #ffffff; display: flex; justify-content: center; align-items: center; height: 100vh; color: #000000; }
    .card { background: #ffffff; padding: 30px; border-radius: 16px; border: 2px solid #000000; width: 100%; max-width: 400px; text-align: center; }
    h1 { color: #000000; margin-bottom: 20px; }
    input { width: 100%; padding: 12px; border: 2px solid #000000; border-radius: 8px; margin-bottom: 15px; font-size: 16px; text-align: center; letter-spacing: 2px; font-weight: bold;}
    button { width: 100%; padding: 12px; background: #000000; color: #ffffff; border: 2px solid #000000; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer;}
    button:hover { background: #ffffff; color: #000000; }
    .error { color: #ef4444; margin-top: 10px; font-weight: bold; }
  </style>
</head>
<body>
  <div class="card">
    <h1>🔒 Вход в PATRICK AI GEN 1</h1>
    <p style="margin-bottom: 20px; font-weight: bold;">Введите ваш персональный ПИН-код</p>
    <form method="post">
      <input type="text" name="password" placeholder="XXXX-XXXX" required autocomplete="off">
      <button type="submit">Войти</button>
    </form>
    {% if error %}<div class="error">{{ error }}</div>{% endif %}
  </div>
</body>
</html>
"""

CHAT_PAGE = HEADER + """
<main>
  <div class="chat-box" id="chat-box">
    <div class="msg-container bot">
      <div class="msg bot">Привет! Я PATRICK AI GEN 1. Выбери предмет и задай вопрос — я найду ответ в твоих конспектах! Или прикрепи фото, и я посмотрю, что на нем.</div>
    </div>
    {% for msg in messages %}
      <div class="msg-container {{ msg['role'] }}">
        <div class="msg {{ msg['role'] }}">{{ msg['text'] | safe }}</div>
        {% if msg['role'] == 'bot' %}
          <div class="tools">
            <button class="copy-btn" onclick="copyText(this)">Скопировать</button>
            <button class="speak-btn" onclick="speakText(this)">🔊 Озвучить</button>
            <button class="speak-btn" onclick="explainSimply(this)">🧠 Объясни просто</button>
            <button class="speak-btn" onclick="makeFlashcards(this)">🃏 Карточки</button>
          </div>
        {% endif %}
      </div>
    {% endfor %}
  </div>
</main>
<form class="input-area" method="post" id="main-form" enctype="multipart/form-data">
  <div class="input-row">
    <select name="subject" class="subject-filter">
      {% for subj in subjects %}
        <option value="{{ subj }}" {% if subj == current_subject %}selected{% endif %}>{{ subj }}</option>
      {% endfor %}
    </select>
  </div>
  <div class="input-row">
    <input type="text" name="question" id="question-input" placeholder="Напиши вопрос..." autocomplete="off">
    <label for="image-upload" style="cursor: pointer; font-size: 20px; margin-left: 10px;">📎</label>
    <input type="file" name="chat_image" id="image-upload" accept="image/*" style="display: none;" onchange="document.getElementById('main-form').submit()">
    <button type="submit">➤</button>
  </div>
</form>
<script>
  document.getElementById('main-form').addEventListener('submit', function() {
    var chatBox = document.getElementById('chat-box');
    var loadingMsg = document.createElement('div');
    loadingMsg.className = 'msg-container bot';
    loadingMsg.innerHTML = '<div class="msg bot" style="font-style: italic;">⏳ ИИ думает...</div>';
    chatBox.appendChild(loadingMsg);
    chatBox.scrollTop = chatBox.scrollHeight;
  });
  var chatBox = document.getElementById("chat-box");
  chatBox.scrollTop = chatBox.scrollHeight;
  function copyText(btn) { let text = btn.parentElement.parentElement.querySelector('.msg').innerText; navigator.clipboard.writeText(text).then(() => { btn.innerText = "Скопировано!"; setTimeout(() => { btn.innerText = "Скопировать"; }, 2000); }); }
  function speakText(btn) { let text = btn.parentElement.parentElement.querySelector('.msg').innerText; let utterance = new SpeechSynthesisUtterance(text); utterance.lang = 'ru-RU'; window.speechSynthesis.speak(utterance); }
  function explainSimply(btn) {
    let text = btn.parentElement.parentElement.querySelector('.msg').innerText;
    let inputField = document.getElementById('question-input');
    inputField.value = "Объясни простыми словами и с бытовым примером вот это: " + text;
    document.getElementById('main-form').submit();
  }
  function makeFlashcards(btn) {
    let text = btn.parentElement.parentElement.querySelector('.msg').innerText;
    let inputField = document.getElementById('question-input');
    inputField.value = "Сделай 5 флеш-карточек (вопрос-ответ) по этой теме: " + text;
    document.getElementById('main-form').submit();
  }
</script>
""" + FOOTER

NOTES_PAGE = HEADER + """
<main>
  <a href="/export_notes" style="display: inline-block; padding: 10px 20px; background: #2563eb; color: white; text-decoration: none; border-radius: 8px; margin-bottom: 15px; font-weight: bold;">📥 Скачать все конспекты</a>
  <h2 style="margin-bottom: 10px;">Добавить новый конспект</h2>
  <form method="post" action="/add_note" class="note-card" style="display: block; flex-direction: column; align-items: stretch;">
    <label style="font-weight: bold; margin-bottom: 5px;">Предмет:</label>
    <input type="text" name="subject" class="form-input" placeholder="Например: Русский язык" required>
    <label style="font-weight: bold; margin-bottom: 5px;">Тема:</label>
    <input type="text" name="title" class="form-input" placeholder="Например: Спряжение глаголов" required>
    <label style="font-weight: bold; margin-bottom: 5px;">Фото (OCR) и Текст конспекта:</label>
    <div style="background: #ffffff; border: 2px dashed #000000; padding: 15px; border-radius: 8px; margin-bottom: 10px; text-align: center;">
      <p style="font-weight: bold; margin-bottom: 5px;">📋 Вставьте фото (Ctrl+V) или нажмите кнопку:</p>
      <input type="file" name="image" accept="image/*" id="image-input" style="margin-bottom: 10px;" onchange="uploadPhoto()">
      <p id="paste-status" style="font-weight: bold; font-size: 14px;">Сюда автоматически вставится распознанный текст</p>
    </div>
    <textarea name="content" id="content-area" rows="6" placeholder="Здесь появится текст с фото. Вы можете отредактировать его..." required></textarea>
    <button type="submit" style="width: 100%; padding: 12px; border-radius: 8px; margin-top: 10px;">Сохранить единый конспект</button>
  </form>

  <h2 style="margin-top: 20px; margin-bottom: 15px;">Мои предметы (Папки)</h2>
  <div class="folder-grid">
    {% for subj in unique_subjects %}
      <a href="/notes?subject={{ subj }}" class="folder-card">
        <div class="folder-icon">📁</div>
        <div>
          <div class="folder-name">{{ subj }}</div>
          <div class="folder-count">{{ subject_counts[subj] }} конспектов</div>
        </div>
      </a>
    {% endfor %}
  </div>

  {% if current_subject %}
    <h2 style="margin-top: 20px; margin-bottom: 15px;">📄 Конспекты по предмету: {{ current_subject }}</h2>
    <div style="margin-bottom: 10px;"><a href="/notes" style="color: #000000; font-weight: bold; text-decoration: none;">← Назад ко всем папкам</a></div>
  {% else %}
    <h2 style="margin-top: 20px; margin-bottom: 15px;">Все конспекты</h2>
  {% endif %}

  {% for note in notes %}
  <div class="note-card">
    <div class="note-content">
      <h3 style="margin-bottom: 5px;">{{ note.title }}</h3>
      <p><b>Предмет:</b> {{ note.subject }}</p>
      <p style="font-size: 14px; margin-top: 8px;">{{ note.content[:150] }}...</p>
    </div>
    <form action="/delete_note/{{ note.id }}" method="post" onsubmit="return confirm('Удалить этот конспект?');">
      <button type="submit" class="delete-btn">🗑 Удалить</button>
    </form>
  </div>
  {% endfor %}
</main>
<script>
  document.addEventListener('paste', function(e) {
    let items = e.clipboardData.items;
    for (let i = 0; i < items.length; i++) {
      if (items[i].type.indexOf('image') !== -1) {
        let blob = items[i].getAsFile();
        uploadImage(blob);
        break;
      }
    }
  });
  function uploadPhoto() {
    let file = document.getElementById('image-input').files[0];
    if (file) uploadImage(file);
  }
  function uploadImage(file) {
    let status = document.getElementById('paste-status');
    status.innerText = "⏳ Распознавание текста...";
    let formData = new FormData();
    formData.append('image', file, 'clipboard_image.png');
    fetch('/ocr', { method: 'POST', body: formData })
      .then(response => response.text())
      .then(text => {
        document.getElementById('content-area').value += (document.getElementById('content-area').value ? "\n\n" : "") + text;
        status.innerText = "✅ Текст распознан и вставлен ниже!";
      })
      .catch(error => { alert('Ошибка: ' + error); status.innerText = "Ошибка распознавания"; });
  }
</script>
""" + FOOTER

GALLERY_PAGE = HEADER + """
<main>
  <h2 style="margin-bottom: 15px;">🖼 Галерея изображений</h2>
  <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 15px;">
    {% for img in images %}
      <div style="background: #ffffff; border-radius: 12px; overflow: hidden; border: 2px solid #000000; text-align: center;">
        <img src="/uploads/{{ img.filename }}" style="width: 100%; height: 150px; object-fit: cover;">
        <div style="padding: 10px;">
          <form action="/delete_image/{{ img.id }}" method="post" onsubmit="return confirm('Удалить картинку?');">
            <button type="submit" style="background: #000000; color: #ffffff; width: 100%; height: 35px;">🗑 Удалить</button>
          </form>
        </div>
      </div>
    {% else %}
      <p>Вы еще не загружали картинки.</p>
    {% endfor %}
  </div>
</main>
""" + FOOTER

@app.before_request
def check_device():
    if "device_id" not in request.cookies:
        response = make_response(redirect(request.path))
        response.set_cookie("device_id", str(uuid.uuid4()), max_age=31536000)
        return response
    if request.endpoint in ['login', 'static', 'manifest', 'uploaded_file']: return
    if not session.get("logged_in"): return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    device_id = request.cookies.get("device_id")
    if request.method == "POST":
        pwd = request.form.get("password", "").strip().upper()
        if pwd in [p.upper() for p in AVAILABLE_PINS] and pwd not in get_used_pins():
            session["logged_in"] = True
            mark_pin_as_used(pwd, device_id)
            return redirect(url_for("new_chat_redirect"))
        elif is_pin_valid_for_device(pwd, device_id):
            session["logged_in"] = True
            return redirect(url_for("new_chat_redirect"))
        else: error = "Неверный или занятый код."
    return render_template_string(LOGIN_PAGE, error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
def index_redirect(): return redirect(url_for("new_chat_redirect"))

@app.route("/new_chat")
def new_chat_redirect():
    device_id = request.cookies.get("device_id")
    return redirect(url_for("chat", chat_id=create_chat(device_id, "Новый диалог")))

@app.route("/delete_chat/<int:chat_id>")
def delete_chat_route(chat_id):
    delete_chat(chat_id, request.cookies.get("device_id"))
    return redirect(url_for("index_redirect"))

@app.route("/chat/<int:chat_id>", methods=["GET", "POST"])
def chat(chat_id):
    device_id = request.cookies.get("device_id")
    user_chats = get_user_chats(device_id)
    current_chat = next((c for c in user_chats if c['id'] == chat_id), None)
    if not current_chat: return redirect(url_for("new_chat_redirect"))

    if request.method == "POST":
        question = request.form.get("question", "")
        image_file = request.files.get("chat_image")
        
        if not question and not image_file:
            return redirect(url_for("chat", chat_id=chat_id))

        add_message(chat_id, device_id, "user", question if question else "Что на этой картинке?")
        
        if current_chat['title'] == "Новый диалог":
            new_title = (question[:25] if question else "Анализ фото")
            rename_chat(chat_id, new_title)
        
        notes = get_notes_by_subject(device_id, request.form.get("subject", "Все предметы"))
        context = "\n\n".join([f"Тема: {n['title']}\n{n['content']}" for n in notes]) or "Нет конспектов."
        
        history = get_chat_history(chat_id)
        recent_history = history[-5:-1] if len(history) > 5 else history[:-1]
        global_history = get_all_user_history(device_id, limit=6)
        
        messages_payload = []
        if global_history:
            messages_payload.append({"role": "system", "content": f"Контекст: {[m['text'] for m in global_history]}"})
        for msg in recent_history:
            messages_payload.append({"role": msg['role'], "content": msg['text']})
        
        if image_file and image_file.filename != '':
            filename = secure_filename(image_file.filename)
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            image_file.save(filepath)
            add_image(device_id, filename)
            
            with open(filepath, "rb") as img_file:
                base64_image = base64.b64encode(img_file.read()).decode('utf-8')
            
            prompt = f"Посмотри на картинку и ответь на вопрос. Контекст: {context}"
            messages_payload.insert(0, {"role": "system", "content": prompt})
            
            user_content = [
                {"type": "text", "text": question if question else "Что на этой картинке?"},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
            ]
            messages_payload.append({"role": "user", "content": user_content})
            
            answer = ask_ai(messages_payload, MODEL)
        else:
            prompt = f"Ты — лучший репетитор. Отвечай на вопросы СТРОГО по конспектам. ОТВЕЧАЙ ТОЛЬКО НА РУССКОМ ЯЗЫКЕ. Если ответа нет в конспектах, так и скажи. Конспекты: {context}"
            messages_payload.insert(0, {"role": "system", "content": prompt})
            messages_payload.append({"role": "user", "content": question})
            answer = ask_ai(messages_payload, TEXT_MODEL)
        
        add_message(chat_id, device_id, "bot", answer)
        return redirect(url_for("chat", chat_id=chat_id))
        
    return render_template_string(CHAT_PAGE, messages=get_chat_history(chat_id), subjects=get_subjects(device_id), user_chats=user_chats, current_chat_id=chat_id)

@app.route("/gallery")
def gallery_view():
    device_id = request.cookies.get("device_id")
    images = get_images(device_id)
    return render_template_string(GALLERY_PAGE, images=images, user_chats=get_user_chats(device_id), current_chat_id=None)

@app.route("/delete_image/<int:image_id>", methods=["POST"])
def delete_image_view(image_id):
    delete_image(image_id)
    return redirect(url_for("gallery_view"))

@app.route("/export_pdf")
def export_pdf():
    messages = get_chat_history(request.cookies.get("device_id"))
    html = "<html><body>" + "".join([f"<p><b>{m['role']}:</b> {m['text']}</p>" for m in messages]) + "</body></html>"
    result = BytesIO()
    pisa.CreatePDF(BytesIO(html.encode("utf-8")), dest=result)
    result.seek(0)
    return Response(result, mimetype='application/pdf', headers={'Content-Disposition': 'attachment; filename=dialog.pdf'})

@app.route("/export_notes")
def export_notes():
    device_id = request.cookies.get("device_id")
    notes = get_all_notes(device_id)
    text = "МОИ КОНСПЕКТЫ\n\n"
    for n in notes:
        text += f"Предмет: {n['subject']}\nТема: {n['title']}\n{n['content']}\n\n{'-'*40}\n\n"
    return Response(text, mimetype='text/plain', headers={'Content-Disposition': 'attachment; filename=my_notes.txt'})

@app.route("/notes", methods=["GET", "POST"])
def notes_view():
    device_id = request.cookies.get("device_id")
    subj = request.args.get("subject")
    notes = get_notes_by_subject(device_id, subj) if subj else get_all_notes(device_id)
    subjects = get_all_subjects(device_id)
    return render_template_string(NOTES_PAGE, notes=notes, user_chats=get_user_chats(device_id), current_chat_id=None, unique_subjects=subjects, subject_counts={s: len(get_notes_by_subject(device_id, s)) for s in subjects}, current_subject=subj)

@app.route("/ocr", methods=["POST"])
def ocr_view():
    if "image" in request.files:
        file = request.files["image"]
        if file.filename != '':
            filepath = os.path.join(UPLOAD_FOLDER, secure_filename(file.filename))
            file.save(filepath)
            text = extract_text(filepath)
            return text
    return "Ошибка распознавания"

@app.route("/add_note", methods=["POST"])
def add_note_view():
    device_id = request.cookies.get("device_id")
    add_note(device_id, request.form["subject"], request.form["title"], request.form["content"])
    return redirect(url_for("notes_view"))

@app.route("/delete_note/<int:note_id>", methods=["POST"])
def delete_note(note_id):
    delete_note_by_id(note_id)
    return redirect(url_for("notes_view"))

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route('/manifest.json')
def manifest(): return send_from_directory('.', 'manifest.json')

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)