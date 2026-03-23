import cv2
import os
import pyttsx3
import threading
import speech_recognition as sr
import numpy as np
import datetime
import psutil
import queue
import customtkinter as ctk
from PIL import Image, ImageTk
import pythoncom
import time
import math

# --- COLORS ---
CYAN = "#00d4ff"
ORANGE = "#ff9d00"
DARK_BG = "#050510"
WHITE = "#ffffff"

# --- SISTEMA DE VOZ ---
speech_queue = queue.Queue()
is_jarvis_speaking = False

def speech_worker():
    while True:
        text = speech_queue.get()
        if text is None: break
        
        try:
            # Inicializar COM en cada mensaje para "despertar" el driver si el micrófono lo bloqueó
            pythoncom.CoInitialize()
            engine = pyttsx3.init()
            voices = engine.getProperty('voices')
            for voice in voices:
                if "spanish" in voice.name.lower():
                    engine.setProperty('voice', voice.id)
                    break
            engine.setProperty('volume', 1.0)
            engine.setProperty('rate', 170)
            
            global is_jarvis_speaking
            is_jarvis_speaking = True
            engine.say(text)
            engine.runAndWait()
            # Destruir motor para liberar el driver de audio de inmediato
            engine.stop()
            del engine
            is_jarvis_speaking = False
            pythoncom.CoUninitialize()
        except Exception as e:
            print(f"JARVIS AUDIO ERROR: {e}")
            is_jarvis_speaking = False
            
        speech_queue.task_done()

threading.Thread(target=speech_worker, daemon=True).start()

def speak(text):
    speech_queue.put(text)

# --- RECONOCIMIENTO FACIAL ---
dataPath = r'C:\Dev\Repositorios\Python-Recognition\6 RECONOCIMIENTO FACIAL\Data'
imagePaths = os.listdir(dataPath)
face_recognizer = cv2.face.LBPHFaceRecognizer_create()
face_recognizer.read('modeloLBPHFace.xml')
faceClassif = cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')

# --- APP PRINCIPAL MARK X ---
class JarvisMarkX(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("JARVIS INTELLIGENCE - MARK X")
        self.geometry("1000x650") # Más compacto
        self.configure(fg_color=DARK_BG)
        self.resizable(False, False)

        # Variables de Control
        self.spoken_names = set()
        self.last_recognition_time = 0
        self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        self.current_voice_msg = ""
        self.voice_msg_expiry = 0
        self.active_processes = []
        self.mic_active = False # Micrófono apagado por defecto
        
        self.setup_ui()
        self.start_threads()
        self.update_loop()

    def setup_ui(self):
        self.canvas = ctk.CTkCanvas(self, bg=DARK_BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Labels de HUD refinados
        self.clock_lbl = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=26, weight="bold"), text_color=ORANGE, bg_color=DARK_BG)
        self.date_lbl = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12), text_color=CYAN, bg_color=DARK_BG)
        self.voice_lbl = ctk.CTkLabel(self, text="MIC: DEACTIVATED", font=ctk.CTkFont(size=12, slant="italic"), text_color="#555555", bg_color=DARK_BG)
        self.voice_lbl.place(relx=0.5, rely=0.92, anchor="center")

        # Botón de Micrófono
        self.mic_btn = ctk.CTkButton(self, text="ENABLE MICROPHONE", command=self.toggle_mic, 
                                     fg_color="#1a1a3a", hover_color="#002244", 
                                     border_width=1, border_color=CYAN, text_color=CYAN,
                                     width=200, height=40, font=ctk.CTkFont(size=12, weight="bold"))
        self.mic_btn.place(relx=0.5, rely=0.85, anchor="center")

        # Cámara Táctica Minimalista (Top-Left)
        self.cam_frame = ctk.CTkFrame(self, width=150, height=115, fg_color=CYAN, border_width=1, border_color=CYAN)
        self.cam_frame.place(relx=0.02, rely=0.02, anchor="nw")
        self.cam_label = ctk.CTkLabel(self.cam_frame, text="")
        self.cam_label.pack(padx=1, pady=1)

    def start_threads(self):
        # Hilo de Voz
        threading.Thread(target=self.listen_thread, daemon=True).start()
        # Hilo de Procesos
        threading.Thread(target=self.process_monitor, daemon=True).start()

    def toggle_mic(self):
        self.mic_active = not self.mic_active
        if self.mic_active:
            self.mic_btn.configure(text="DISABLE MICROPHONE", fg_color=ORANGE, text_color=DARK_BG, border_color=ORANGE)
            self.voice_lbl.configure(text="MIC: ACTIVE - LISTENING...", text_color=CYAN)
            speak("Micrófono activado. Te escucho.")
        else:
            self.mic_btn.configure(text="ENABLE MICROPHONE", fg_color="#1a1a3a", text_color=CYAN, border_color=CYAN)
            self.voice_lbl.configure(text="MIC: DEACTIVATED", text_color="#555555")
            speak("Micrófono desactivado.")

    def listen_thread(self):
        r = sr.Recognizer()
        while True:
            if not self.mic_active:
                time.sleep(0.5)
                continue
                
            with sr.Microphone() as source:
                try:
                    r.adjust_for_ambient_noise(source, duration=0.5)
                    audio = r.listen(source, phrase_time_limit=5)
                    if not self.mic_active: continue # Doble check por si se apagó mientras escuchaba
                    
                    text = r.recognize_google(audio, language='es-ES')
                    self.current_voice_msg = text
                    self.voice_msg_expiry = time.time() + 5
                    self.voice_lbl.configure(text=f"JARVIS REPEATING: {text.upper()}")
                    speak(text)
                except: pass

    def process_monitor(self):
        while True:
            # Obtener top 8 procesos por memoria
            procs = []
            for proc in psutil.process_iter(['name']):
                try:
                    procs.append(proc.info['name'])
                    if len(procs) > 50: break
                except: pass
            
            # Apps únicas más comunes o simplemente las primeras 8 relevantes
            unique_procs = []
            seen = set()
            for p in procs:
                if p not in seen and p not in ["System Idle Process", "Registry", "System"]:
                    unique_procs.append(p)
                    seen.add(p)
                    if len(unique_procs) >= 10: break # Más procesos
            
            self.active_processes = unique_procs
            time.sleep(5)

    def draw_hud(self):
        self.canvas.delete("hud")
        w, h = 1000, 650
        cx, cy = w // 2, h // 2
        t = time.time()

        # Reactor Mark X Scaled down
        r_base = 80
        for i in range(2):
            r = r_base + i*12 + int(3 * math.sin(t * 3))
            rot = (t * 40 * (1 if i==0 else -1)) % 360
            self.canvas.create_arc(cx-r, cy-r, cx+r, cy+r, start=rot, extent=100, outline=CYAN, width=1, style="arc", tags="hud")
            self.canvas.create_arc(cx-r, cy-r, cx+r, cy+r, start=rot+180, extent=100, outline=CYAN, width=1, style="arc", tags="hud")

        # Digital Clock in Center
        self.clock_lbl.place(relx=0.5, rely=0.5, anchor="center")
        self.date_lbl.place(relx=0.5, rely=0.55, anchor="center")
        self.clock_lbl.configure(text=datetime.datetime.now().strftime("%H:%M:%S"))
        self.date_lbl.configure(text=datetime.datetime.now().strftime("%d %B %Y").upper())

        # Sub-panel de Procesos (Right)
        self.canvas.create_text(w-150, 40, text="PROCESS SCANNER", fill=ORANGE, font=("Fixedsys", 10, "bold"), tags="hud")
        for idx, proc in enumerate(self.active_processes):
            y_pos = 70 + idx * 22
            self.canvas.create_text(w-160, y_pos, text=f"{proc[:15].upper()}", fill=CYAN, font=("Fixedsys", 9), tags="hud", anchor="w")
            # Barra de carga falsa para estética
            p_val = int(30 + 15*math.sin(t*2+idx))
            self.canvas.create_line(w-170, y_pos+8, w-170+p_val, y_pos+8, fill=ORANGE, width=2, tags="hud")

        # System Metrics (Left)
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        self.canvas.create_text(50, h - 180, text="DIAGNOSTICS", fill=ORANGE, font=("Fixedsys", 10, "bold"), tags="hud", anchor="w")
        
        # CPU/RAM bars more techy
        self.canvas.create_text(50, h - 160, text=f"CPU_LOAD", fill=CYAN, font=("Fixedsys", 8), tags="hud", anchor="w")
        self.canvas.create_rectangle(50, h-155, 180, h-152, outline="#111133", tags="hud")
        self.canvas.create_rectangle(50, h-155, 50 + int(cpu*1.3), h-152, fill=ORANGE, tags="hud")
        
        self.canvas.create_text(50, h - 130, text=f"MEM_USED", fill=CYAN, font=("Fixedsys", 8), tags="hud", anchor="w")
        self.canvas.create_rectangle(50, h-125, 180, h-122, outline="#111133", tags="hud")
        self.canvas.create_rectangle(50, h-125, 50 + int(ram*1.3), h-122, fill=CYAN, tags="hud")

        # 4. Speaking Indicator
        if is_jarvis_speaking:
            glow = int(127 + 127 * math.sin(t * 15))
            color = "#%02x%02x%02x" % (0, glow, 255)
            self.canvas.create_text(cx, cy + 130, text="VOCALIZING...", fill=color, font=("Fixedsys", 12, "bold"), tags="hud")

    def update_loop(self):
        ret, frame = self.cap.read()
        if ret:
            # Reconocimiento Facial
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = faceClassif.detectMultiScale(gray, 1.3, 5)

            for (x, y, w, h) in faces:
                roi = gray[y:y+h, x:x+w]
                roi = cv2.resize(roi, (150, 150), interpolation=cv2.INTER_CUBIC)
                result = face_recognizer.predict(roi)

                label = "UNKNOWN"
                color = (0, 0, 255)
                if result[1] < 70:
                    name = imagePaths[result[0]]
                    label = f"ID: {name.upper()}"
                    color = (0, 255, 0)
                    
                    curr_t = time.time()
                    if name not in self.spoken_names or (time.time() - self.last_recognition_time > 120):
                        self.spoken_names.add(name)
                        self.last_recognition_time = time.time()
                        speak(f"Mauricio Detectado. Analizando procesos. Hola Señor.")

                cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                cv2.putText(frame, label, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

            # Update Tiny Cam Label
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img_pil = Image.fromarray(frame_rgb)
            ctk_img = ctk.CTkImage(light_image=img_pil, dark_image=img_pil, size=(148, 113))
            self.cam_label.configure(image=ctk_img)
            self.cam_label.image = ctk_img

        if time.time() > self.voice_msg_expiry:
            self.voice_lbl.configure(text="WAITING FOR AUDIO...")

        self.draw_hud()
        self.after(30, self.update_loop)

    def on_closing(self):
        self.cap.release()
        self.destroy()

if __name__ == "__main__":
    app = JarvisMarkX()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
