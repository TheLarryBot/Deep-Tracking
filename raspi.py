# ==============================================================
#  PROYECTO: DeepTracking
#  Sistema de vision artificial con Raspberry Pi, OLED y motor
#  Autor: Julian Martinez Blanco
#  Fecha: 2025
# ==============================================================

# ---------------------------- IMPORTACIONES ----------------------------
from picamera2 import Picamera2
import cv2
import numpy as np
import time
import os, json
import tkinter as tk
from tkinter import simpledialog, messagebox, Listbox
from gpiozero import OutputDevice, Buzzer, PWMOutputDevice
from luma.core.interface.serial import i2c
from luma.oled.device import ssd1306
from PIL import Image, ImageDraw, ImageFont
import threading

# ---------------------------- CONFIGURACION INICIAL ----------------------------
buzzer = Buzzer(26)

# --- OLED ---
serial = i2c(port=1, address=0x3C)
oled = ssd1306(serial)
font = ImageFont.load_default()

# --- MOTOR ---
IN1 = OutputDevice(17)
IN2 = OutputDevice(27)
ENA = PWMOutputDevice(22)
velocidad_normal = 0.95
velocidad_lenta = 0.50


# --- CALIBRACIï¿½N ---
DISTANCIA_REFERENCIA_CM = 16.0
ARCHIVO_CALIBRACION = 'calibracion.txt'
ARCHIVO_JSON = 'objetos.json'
RESOLUCION = (640, 480)
factor_ancho_cm = 0.025
factor_alto_cm = 0.024

# --- Cï¿½MARA ---
picam2 = Picamera2()
config = picam2.create_preview_configuration(
    main={"size": RESOLUCION},
    controls={
        "AfMode": 1, "AfTrigger": 0, "FrameRate": 25,
        "NoiseReductionMode": 1, "Brightness": 0.3,
        "Contrast": 1.8, "Sharpness": 1.5
    }
)
picam2.configure(config)
picam2.start()

# --- VARIABLES GLOBALES ---
kernel = np.ones((5,5), np.uint8)
umbral_deteccion = 205
area_minima = 500
mostrar_umbral = False

COLORES = {
    'rojo1': ([0, 100, 100], [10, 255, 255]),
    'rojo2': ([160, 100, 100], [180, 255, 255]),   # El rojo se parte en dos porque el H reinicia en 180
    'naranja': ([10, 100, 100], [25, 255, 255]),
    'amarillo': ([25, 100, 100], [35, 255, 255]),
    'verde_claro': ([35, 50, 50], [60, 255, 255]),
    'verde': ([60, 50, 50], [80, 255, 255]),
    'verde_oscuro': ([80, 50, 50], [90, 255, 255]),
    'cian': ([80, 50, 50], [100, 255, 255]),
    'celeste': ([90, 50, 50], [110, 255, 255]),
    'azul': ([100, 50, 50], [130, 255, 255]),
    'violeta': ([130, 50, 50], [145, 255, 255]),
    'morado': ([145, 50, 50], [160, 255, 255]),
    'rosa': ([160, 50, 100], [170, 255, 255]),
    'blanco': ([0, 0, 200], [180, 30, 255]),
    'gris': ([0, 0, 40], [180, 30, 200]),
    'negro': ([0, 0, 0], [180, 255, 30]),
    'marron': ([10, 100, 20], [20, 255, 200])
}

# ==============================================================
#                         MODOS DE OPERACION
# ==============================================================

modo_actual = 1
modo_activo = None  # guarda la referencia del hilo actual si hay

# --- MODO 1 ---
def modo_1():
    print("Modo 1")
    mostrar_oled_bicolor("MODO 1")

# --- MODO 2 ---
def modo_2():
    print("Modo 2")
    mostrar_oled_bicolor("MODO 2")

# --- MODO 3 ---
def modo_3():
    print("Modo 3")
    mostrar_oled_bicolor("MODO 3")
    # Ejemplo: detener_motor()

# --- CAMBIO DE MODO ---
def cambiar_modo(nuevo_modo):
    global modo_actual, modo_activo
    # Cambiar variable global
    modo_actual = nuevo_modo

    # Ejecutar el modo correspondiente
    if modo_actual == 1:
        modo_1()
    elif modo_actual == 2:
        modo_2()
    elif modo_actual == 3:
        modo_3()
    else:
        print("Modo invalido")


# ==============================================================
#                         FUNCIONES OLED
# ==============================================================

def animacion_inicio_oled():
    """Animacion visual de inicio con barra de carga, zoom y buzzer."""
    ancho = oled.width
    alto = oled.height
    image = Image.new("1", (ancho, alto))
    draw = ImageDraw.Draw(image)

    font_normal = ImageFont.load_default()
    try:
        font_titulo = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except:
        font_titulo = font_normal

    # --- FASE 1: Barra de carga ---
    for i in range(0, ancho + 1, 4):
        draw.rectangle((0, 0, ancho, alto), fill=0)
        draw.text((10, 5), "Iniciando...", font=font_normal, fill=255)
        draw.rectangle((1, alto - 12, i, alto - 5), outline=255, fill=255)
        oled.display(image)

        buzzer.on()
        time.sleep(0.02)
        buzzer.off()
        time.sleep(0.03)

    time.sleep(0.3)

    # --- FASE 2: Limpieza ---
    for _ in range(10):
        draw.rectangle((0, 0, ancho, alto), fill=0)
        oled.display(image)
        time.sleep(0.02)

    # --- FASE 3: Zoom del texto "DeepTracking" ---
    texto = "DeepTracking"
    for size in range(6, 14, 1):
        try:
            font_zoom = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
        except:
            font_zoom = font_normal

        image = Image.new("1", (ancho, alto))
        draw = ImageDraw.Draw(image)
        w, h = draw.textsize(texto, font=font_zoom)
        x = (ancho - w) // 2
        y = (alto - h) // 2
        draw.text((x, y), texto, font=font_zoom, fill=255)
        oled.display(image)

        buzzer.on()
        time.sleep(0.05)
        buzzer.off()
        time.sleep(0.03)

    buzzer.on()
    time.sleep(0.3)
    buzzer.off()
    time.sleep(1.2)

def mostrar_oled_bicolor(nombre="", dimensiones="", colores="", clase="", encontrado=False):
    image = Image.new("1", (oled.width, oled.height))
    draw = ImageDraw.Draw(image)

    font_titulo = ImageFont.load_default()
    font_texto = ImageFont.load_default()

    draw.text((2, 0), nombre if nombre else "SIN DETECCION", font=font_titulo, fill=255)

    y_base = 14
    if clase:
        draw.text((2, y_base), f"Clase: {clase}", font=font_texto, fill=255)
        y_base += 10
    if dimensiones:
        draw.text((2, y_base), f"{dimensiones}", font=font_texto, fill=255)
        y_base += 10
    if colores:
        draw.text((2, y_base), f"{colores}", font=font_texto, fill=255)
        y_base += 10

    estado = "REGISTRADO" if encontrado else "NO REGISTRADO"
    draw.text((2, y_base), estado, font=font_texto, fill=255)

    oled.display(image)


# ==============================================================
#                         FUNCIONES MOTOR
# ==============================================================

def mover_motor(velocidad_normal):
    IN1.on()
    IN2.off()
    ENA.value = velocidad_normal

def mover_motor_lento(velocidad_lenta):
    IN1.on()
    IN2.off()
    ENA.value = velocidad_lenta

def motor_atras(velocidad_normal):
    IN1.off()
    IN2.on()
    ENA.value = velocidad_normal

def detener_motor():
    IN1.off()
    IN2.off()
    ENA.value = 0

# ==============================================================
#                         CALIBRACION
# ==============================================================

def cargar_calibracion():
    global factor_ancho_cm, factor_alto_cm
    if os.path.exists(ARCHIVO_CALIBRACION):
        with open(ARCHIVO_CALIBRACION, 'r') as f:
            factor_ancho_cm, factor_alto_cm = float(f.readline()), float(f.readline())

def guardar_calibracion():
    with open(ARCHIVO_CALIBRACION, 'w') as f:
        f.write(f"{factor_ancho_cm}\n{factor_alto_cm}")

def calibrar_camara():
    detener_motor()
    global factor_ancho_cm, factor_alto_cm
    ancho_real, alto_real = 8.5, 5.4

    while True:
        frame = picam2.capture_array()
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            if cv2.contourArea(cnt) > 1000:
                x, y, w, h = cv2.boundingRect(cnt)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0,0,0), 2)

        cv2.imshow("Calibracion", frame)
        key = cv2.waitKey(1) & 0xFF

        if key == ord('t') and len(contours) > 0:
            cnt = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(cnt)
            factor_ancho_cm, factor_alto_cm = ancho_real / w, alto_real / h
            guardar_calibracion()
            break
        elif key == ord('q'):
            break

    cv2.destroyWindow("Calibracion")

# ==============================================================
#                         DETECCION DE COLORES
# ==============================================================

def detectar_colores(roi, mostrar=False):
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    colores_detectados = []
    total_pixeles = roi.shape[0] * roi.shape[1]
    mascara_total = np.zeros((roi.shape[0], roi.shape[1]), dtype=np.uint8)

    for color, (lower, upper) in COLORES.items():
        if color == 'rojo':
            mask1 = cv2.inRange(hsv, np.array(lower), np.array(upper))
            mask2 = cv2.inRange(hsv, np.array(COLORES['rojo2'][0]), np.array(COLORES['rojo2'][1]))
            mask = cv2.bitwise_or(mask1, mask2)
        else:
            mask = cv2.inRange(hsv, np.array(lower), np.array(upper))

        mascara_total = cv2.bitwise_or(mascara_total, mask)

        if cv2.countNonZero(mask) > total_pixeles * 0.10:
            colores_detectados.append(color)

    # Mostrar el umbral si esta activado
    if mostrar:
        cv2.imshow("Umbral", mascara_total)
    else:
        # Evita error si la ventana no existe
        try:
            cv2.destroyWindow("Umbral")
        except cv2.error:
            pass

    return colores_detectados


# ==============================================================
#                         FUNCIONES JSON
# ==============================================================

def guardar_objeto(nombre, ancho_cm, alto_cm, colores):
    datos = []
    if os.path.exists(ARCHIVO_JSON):
        with open(ARCHIVO_JSON, 'r') as f:
            try:
                datos = json.load(f)
            except json.JSONDecodeError:
                datos = []

    if any(d['nombre'] == nombre for d in datos):
        messagebox.showwarning("Duplicado", f"'{nombre}' ya existe.")
        return

    datos.append({
        "nombre": nombre,
        "ancho_cm": round(ancho_cm, 2),
        "alto_cm": round(alto_cm, 2),
        "colores": colores
    })

    with open(ARCHIVO_JSON, 'w') as f:
        json.dump(datos, f, indent=4)

    messagebox.showinfo("Guardado", f"'{nombre}' guardado correctamente.")

def guardar_objeto(nombre, ancho_cm, alto_cm, colores, clase):
    datos = []
    if os.path.exists(ARCHIVO_JSON):
        with open(ARCHIVO_JSON, 'r') as f:
            try:
                datos = json.load(f)
            except json.JSONDecodeError:
                datos = []

    if any(d['nombre'] == nombre for d in datos):
        messagebox.showwarning("Duplicado", f"'{nombre}' ya existe.")
        return

    datos.append({
        "nombre": nombre,
        "clase": clase,
        "ancho_cm": round(ancho_cm, 2),
        "alto_cm": round(alto_cm, 2),
        "colores": colores
    })

    with open(ARCHIVO_JSON, 'w') as f:
        json.dump(datos, f, indent=4)

    messagebox.showinfo("Guardado", f"'{nombre}' guardado en clase '{clase}' correctamente.")

def ventana_guardar(ancho_cm, alto_cm, colores):
    detener_motor()
    """Ventana para guardar el objeto y asignarle una clase."""
    root = tk.Tk()
    root.withdraw()

    nombre = simpledialog.askstring("Guardar objeto", "Ingrese nombre del objeto:")
    if not nombre:
        root.destroy()
        return

    # Leer clases existentes del JSON
    clases_existentes = set()
    if os.path.exists(ARCHIVO_JSON):
        with open(ARCHIVO_JSON, 'r') as f:
            try:
                datos = json.load(f)
                clases_existentes = {d.get("clase", "Sin clase") for d in datos if "clase" in d}
            except json.JSONDecodeError:
                pass

    # Crear ventana secundaria para seleccionar o crear clase
    root2 = tk.Toplevel()
    root2.title("Asignar clase")
    root2.geometry("320x250")

    tk.Label(root2, text="Seleccione o cree una clase:").pack(pady=5)

    lista_clases = tk.Listbox(root2, height=6)
    for c in sorted(clases_existentes):
        lista_clases.insert(tk.END, c)
    lista_clases.pack(pady=5, fill="both", expand=True)

    entrada_clase = tk.Entry(root2)
    entrada_clase.pack(pady=5)
    entrada_clase.insert(0, "Nueva clase...")

    def confirmar():
        seleccion = lista_clases.curselection()
        if seleccion:
            clase = lista_clases.get(seleccion)
        else:
            clase = entrada_clase.get().strip() or "Sin clase"
        guardar_objeto(nombre, ancho_cm, alto_cm, colores, clase)
        root2.destroy()
        root.destroy()

    tk.Button(root2, text="Guardar", command=confirmar).pack(pady=5)
    tk.Button(root2, text="Cancelar", command=root2.destroy).pack(pady=5)
    root2.mainloop()

def ventana_eliminar():
    detener_motor()
    root = tk.Tk()
    root.title("Eliminar objetos guardados")
    root.geometry("300x300")

    if not os.path.exists(ARCHIVO_JSON):
        tk.Label(root, text="No hay objetos guardados").pack()
        return

    with open(ARCHIVO_JSON, 'r') as f:
        try:
            datos = json.load(f)
        except json.JSONDecodeError:
            datos = []

    nombres = [d["nombre"] for d in datos]
    lista = Listbox(root)
    for n in nombres:
        lista.insert(tk.END, n)
    lista.pack(pady=10, fill="both", expand=True)

    entrada = tk.Entry(root)
    entrada.pack(pady=5)

    def eliminar():
        nombre = entrada.get()
        nuevos = [d for d in datos if d["nombre"] != nombre]
        if len(nuevos) == len(datos):
            messagebox.showerror("Error", f"'{nombre}' no encontrado.")
        else:
            with open(ARCHIVO_JSON, 'w') as f:
                json.dump(nuevos, f, indent=4)
            messagebox.showinfo("Eliminado", f"'{nombre}' eliminado.")
            root.destroy()

    tk.Button(root, text="Eliminar", command=eliminar).pack(pady=5)
    tk.Button(root, text="Cerrar", command=root.destroy).pack(pady=5)
    root.mainloop()

# ==============================================================
#                         BUSQUEDA DE OBJETO
# ==============================================================

def buscar_objeto(colores_detectados, ancho_cm, alto_cm, tolerancia=0.10, color_match_thresh=0.6):
    """Busca un objeto en el JSON por colores y dimensiones."""
    if not os.path.exists(ARCHIVO_JSON):
        return None

    try:
        with open(ARCHIVO_JSON, 'r') as f:
            datos = json.load(f)
    except json.JSONDecodeError:
        return None

    colores_det_set = set([c.lower() for c in colores_detectados])
    candidatos = []

    for obj in datos:
        stored_colors = set([c.lower() for c in obj.get("colores", [])])

        if len(colores_det_set) == 0:
            color_ratio = 0.0
        else:
            inter = stored_colors & colores_det_set
            color_ratio = len(inter) / max(1, len(colores_det_set))

        stored_ancho = obj.get("ancho_cm", None)
        stored_alto = obj.get("alto_cm", None)
        dim_ok = True
        dim_error = 1.0

        if stored_ancho and stored_alto:
            err_ancho = abs(stored_ancho - ancho_cm) / stored_ancho if stored_ancho != 0 else 1.0
            err_alto = abs(stored_alto - alto_cm) / stored_alto if stored_alto != 0 else 1.0
            dim_error = (err_ancho + err_alto) / 2.0
            dim_ok = (err_ancho <= tolerancia) and (err_alto <= tolerancia)

        if color_ratio >= color_match_thresh and dim_ok:
            score = color_ratio - dim_error
            candidatos.append((score, color_ratio, dim_error, obj))

    if not candidatos:
        return None

    candidatos.sort(key=lambda x: x[0], reverse=True)
    return candidatos[0][3]

# ==============================================================
#                         INICIO DEL SISTEMA
# ==============================================================

animacion_inicio_oled()
mostrar_oled_bicolor("Iniciando sistema...")
time.sleep(1)
detener_motor()

# ==============================================================
#                         LOOP PRINCIPAL
# ==============================================================

cargar_calibracion()
prev_time = time.time()
fps = 0
time.sleep(2)

try:
    while True:
        frame = picam2.capture_array()
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        h, w, _ = frame.shape
        x1, x2, y1, y2 = w//5, 4*w//5, h//6, 5*h//6
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0,255,0), 2)

        roi = frame[y1:y2, x1:x2]
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (7,7), 0)
        _, thresh = cv2.threshold(blurred, umbral_deteccion, 255, cv2.THRESH_BINARY_INV)
        cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)

        objeto_detectado = False
        colores_objeto = []
        ancho_cm = alto_cm = 0

        contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            if cv2.contourArea(cnt) > area_minima:
                objeto_detectado = True
                x, y, wc, hc = cv2.boundingRect(cnt)
                cv2.rectangle(roi, (x, y), (x+wc, y+hc), (0,0,0), 2)
                subroi = roi[y:y+hc, x:x+wc]
                colores_objeto = colores_objeto = detectar_colores(subroi, mostrar=mostrar_umbral)
                ancho_cm, alto_cm = wc * factor_ancho_cm, hc * factor_alto_cm
                cv2.putText(frame, f"{ancho_cm:.1f}x{alto_cm:.1f}cm",
                            (x1+x, y1+y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,0,0), 2)

        nombre_objeto = None
        objeto_match = None

# Mostrar modo actual en pantalla
        cv2.putText(frame, f"MODO {modo_actual}", (w - 150, 30),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)


#Deteccion de obejto(cambiar velocidades y funciones de deteccion)
        if objeto_detectado:
            mover_motor_lento(velocidad_lenta)
            objeto_match = buscar_objeto(colores_objeto, ancho_cm, alto_cm)
            if objeto_match:
                nombre_objeto = objeto_match.get("nombre")

        if objeto_detectado:
            if nombre_objeto:
                clase_objeto = objeto_match.get("clase", "Sin clase")  #Obtener clase
                texto_estado = f"Registrado: {nombre_objeto} ({clase_objeto})"
                color_text = (0,200,0)
                mostrar_oled_bicolor(nombre_objeto, f"{ancho_cm:.1f}x{alto_cm:.1f} cm",
                                    "Colores: " + (", ".join(colores_objeto) if colores_objeto else "N/A"),
                                    clase=clase_objeto, encontrado=True)  #Enviar clase al OLED
            else:
                texto_estado = "No registrado"
                color_text = (0,0,200)
                mostrar_oled_bicolor("No registrado", f"{ancho_cm:.1f}x{alto_cm:.1f} cm",
                                    "Colores: " + (", ".join(colores_objeto) if colores_objeto else "N/A"))

        else:
            mover_motor(velocidad_normal)
            texto_estado = "SIN OBJETO"
            color_text = (200,200,0)
            mostrar_oled_bicolor("Esperando...", "Sin objeto")

        cv2.putText(frame, texto_estado, (20,30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color_text, 2)
         # Mostrar colores detectados
        start_x = 20
        for color in colores_objeto:
            bgr = {
                'rojo1': (0, 0, 255),
                'rojo2': (0, 0, 200),
                'naranja': (0, 128, 255),
                'amarillo': (0, 255, 255),
                'verde_claro': (144, 238, 144),
                'verde': (0, 255, 0),
                'verde_oscuro': (0, 100, 0),
                'cian': (255, 255, 0),
                'celeste': (255, 200, 100),
                'azul': (255, 0, 0),
                'violeta': (238, 130, 238),
                'morado': (128, 0, 128),
                'rosa': (255, 0, 255),
                'blanco': (255, 255, 255),
                'gris': (128, 128, 128),
                'negro': (0, 0, 0),
                'marron': (42, 42, 165)
            }.get(color, (200, 200, 200))

            # Cuadro relleno
            cv2.rectangle(frame, (start_x, h - 40 - 5), (start_x + 40, h - 5), bgr, -1)
            # Borde negro alrededor
            cv2.rectangle(frame, (start_x, h - 40 - 5), (start_x + 40, h - 5), (0, 0, 0), 1)

            cv2.putText(frame, color, (start_x, h-50), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0,0,0), 1)
            start_x += 60

        current_time = time.time()
        fps = 1 / (current_time - prev_time) if (current_time - prev_time) > 0 else 0
        prev_time = current_time
        cv2.putText(frame, f"FPS: {fps:.1f}", (20,110), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0,255,0) if fps >= 12 else (0,0,255), 2)

        cv2.imshow("Deteccion de Objetos", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('+'):
            umbral_deteccion = min(255, umbral_deteccion + 5)
        elif key == ord('-'):
            umbral_deteccion = max(0, umbral_deteccion - 5)
        elif key == ord('c'):
            calibrar_camara()
        elif key == ord('g') and objeto_detectado:
            ventana_guardar(ancho_cm, alto_cm, colores_objeto)
        elif key == ord('e'):
            ventana_eliminar()
        elif key == ord('m'):
            nuevo_modo = modo_actual + 1
            if nuevo_modo > 3:
                nuevo_modo = 1
            cambiar_modo(nuevo_modo)
        elif key == ord('u'):
            mostrar_umbral = not mostrar_umbral
            print("Vista de umbral:", "Activada" if mostrar_umbral else "Desactivada")
        elif key == ord('q'):
            print("Finalizando...")
            break

finally:
    detener_motor()
    picam2.stop()
    oled.clear()
    cv2.destroyAllWindows()