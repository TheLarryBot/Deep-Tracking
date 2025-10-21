# ==============================================================
#  PROYECTO: DeepTracking (Versión Windows)
#  Sistema de visión artificial (simulado sin hardware físico)
#  Autor: Julian Martinez Blanco
#  Adaptado para Windows por ChatGPT (2025)
# ==============================================================

# ---------------------------- IMPORTACIONES ----------------------------
import cv2
import numpy as np
import time
import os, json
import tkinter as tk
from tkinter import simpledialog, messagebox, Listbox
from PIL import ImageFont

# ---------------------------- CONFIGURACIÓN ----------------------------

# --- ARCHIVOS Y VARIABLES ---
ARCHIVO_CALIBRACION = 'calibracion.txt'
ARCHIVO_JSON = 'objetos.json'
RESOLUCION = (640, 480)

factor_ancho_cm = 0.025
factor_alto_cm = 0.024
umbral_deteccion = 205
area_minima = 500
mostrar_umbral = False

kernel = np.ones((5, 5), np.uint8)

COLORES = {
    'rojo1': ([0, 100, 100], [10, 255, 255]),
    'rojo2': ([160, 100, 100], [180, 255, 255]),
    'naranja': ([10, 100, 100], [25, 255, 255]),
    'amarillo': ([25, 100, 100], [35, 255, 255]),
    'verde': ([35, 50, 50], [80, 255, 255]),
    'cian': ([80, 50, 50], [100, 255, 255]),
    'azul': ([100, 50, 50], [130, 255, 255]),
    'violeta': ([130, 50, 50], [145, 255, 255]),
    'morado': ([145, 50, 50], [160, 255, 255]),
    'rosa': ([160, 50, 100], [170, 255, 255]),
    'blanco': ([0, 0, 200], [180, 30, 255]),
    'gris': ([0, 0, 40], [180, 30, 200]),
    'negro': ([0, 0, 0], [180, 255, 30]),
    'marron': ([10, 100, 20], [20, 255, 200])
}

# ---------------------------- FUNCIONES OLED SIMULADAS ----------------------------

def mostrar_oled_bicolor(nombre="", dimensiones="", colores="", clase="", encontrado=False):
    """Simula el OLED imprimiendo la información en consola."""
    print("=" * 50)
    print(f"📺 OLED SIMULADO")
    print(f"Objeto: {nombre if nombre else 'SIN DETECCIÓN'}")
    if clase:
        print(f"Clase: {clase}")
    if dimensiones:
        print(f"Dimensiones: {dimensiones}")
    if colores:
        print(f"Colores: {colores}")
    print(f"Estado: {'REGISTRADO ✅' if encontrado else 'NO REGISTRADO ❌'}")
    print("=" * 50)

def animacion_inicio_oled():
    print("🔵 Iniciando DeepTracking (versión Windows)...")
    for i in range(0, 11):
        print(f"Cargando: {i*10}%")
        time.sleep(0.1)
    print("✅ Sistema iniciado correctamente.\n")

# ---------------------------- FUNCIONES DE CALIBRACIÓN ----------------------------

def cargar_calibracion():
    global factor_ancho_cm, factor_alto_cm
    if os.path.exists(ARCHIVO_CALIBRACION):
        with open(ARCHIVO_CALIBRACION, 'r') as f:
            factor_ancho_cm, factor_alto_cm = float(f.readline()), float(f.readline())

def guardar_calibracion():
    with open(ARCHIVO_CALIBRACION, 'w') as f:
        f.write(f"{factor_ancho_cm}\n{factor_alto_cm}")

def calibrar_camara(camara):
    global factor_ancho_cm, factor_alto_cm
    ancho_real, alto_real = 8.5, 5.4

    print("\nModo calibración (presiona 't' para tomar muestra o 'q' para salir)\n")
    while True:
        ret, frame = camara.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for cnt in contours:
            if cv2.contourArea(cnt) > 1000:
                x, y, w, h = cv2.boundingRect(cnt)
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 0), 2)

        cv2.imshow("Calibracion", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord('t') and len(contours) > 0:
            cnt = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(cnt)
            factor_ancho_cm, factor_alto_cm = ancho_real / w, alto_real / h
            guardar_calibracion()
            print(f"✅ Calibración guardada: ancho={factor_ancho_cm:.4f}, alto={factor_alto_cm:.4f}")
            break
        elif key == ord('q'):
            break

    cv2.destroyWindow("Calibracion")

# ---------------------------- DETECCIÓN DE COLORES ----------------------------

def detectar_colores(roi, mostrar=False):
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    colores_detectados = []
    total_pixeles = roi.shape[0] * roi.shape[1]
    mascara_total = np.zeros((roi.shape[0], roi.shape[1]), dtype=np.uint8)

    for color, (lower, upper) in COLORES.items():
        mask = cv2.inRange(hsv, np.array(lower), np.array(upper))
        mascara_total = cv2.bitwise_or(mascara_total, mask)
        if cv2.countNonZero(mask) > total_pixeles * 0.10:
            colores_detectados.append(color)

    if mostrar:
        cv2.imshow("Umbral", mascara_total)
    else:
            try:
                cv2.destroyWindow("Umbral")
            except cv2.error:
                pass


    return colores_detectados

# ---------------------------- FUNCIONES JSON ----------------------------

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

    messagebox.showinfo("Guardado", f"'{nombre}' guardado correctamente.")

def ventana_guardar(ancho_cm, alto_cm, colores):
    root = tk.Tk()
    root.withdraw()

    nombre = simpledialog.askstring("Guardar objeto", "Ingrese nombre del objeto:")
    if not nombre:
        root.destroy()
        return

    clases_existentes = set()
    if os.path.exists(ARCHIVO_JSON):
        with open(ARCHIVO_JSON, 'r') as f:
            try:
                datos = json.load(f)
                clases_existentes = {d.get("clase", "Sin clase") for d in datos if "clase" in d}
            except json.JSONDecodeError:
                pass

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

# ---------------------------- BÚSQUEDA ----------------------------

def buscar_objeto(colores_detectados, ancho_cm, alto_cm, tolerancia=0.10, color_match_thresh=0.6):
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
        inter = stored_colors & colores_det_set
        color_ratio = len(inter) / max(1, len(colores_det_set))

        stored_ancho = obj.get("ancho_cm", None)
        stored_alto = obj.get("alto_cm", None)
        err_ancho = abs(stored_ancho - ancho_cm) / stored_ancho if stored_ancho else 1.0
        err_alto = abs(stored_alto - alto_cm) / stored_alto if stored_alto else 1.0
        dim_error = (err_ancho + err_alto) / 2.0
        dim_ok = (err_ancho <= tolerancia) and (err_alto <= tolerancia)

        if color_ratio >= color_match_thresh and dim_ok:
            score = color_ratio - dim_error
            candidatos.append((score, obj))

    if not candidatos:
        return None

    candidatos.sort(key=lambda x: x[0], reverse=True)
    return candidatos[0][1]

# ---------------------------- LOOP PRINCIPAL ----------------------------

animacion_inicio_oled()
cargar_calibracion()

cam = cv2.VideoCapture(1)
if not cam.isOpened():
    print("❌ No se pudo acceder a la cámara.")
    exit()

print("Presiona 'q' para salir, 'g' para guardar, 'c' para calibrar.\n")

prev_time = time.time()

try:
    while True:
        ret, frame = cam.read()
        if not ret:
            break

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
                colores_objeto = detectar_colores(subroi, mostrar=mostrar_umbral)
                ancho_cm, alto_cm = wc * factor_ancho_cm, hc * factor_alto_cm
                cv2.putText(frame, f"{ancho_cm:.1f}x{alto_cm:.1f}cm", (x1+x, y1+y-10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,0,0), 2)

        nombre_objeto = None
        objeto_match = None

        if objeto_detectado:
            objeto_match = buscar_objeto(colores_objeto, ancho_cm, alto_cm)
            if objeto_match:
                nombre_objeto = objeto_match.get("nombre")
                clase_objeto = objeto_match.get("clase", "Sin clase")
                mostrar_oled_bicolor(nombre_objeto, f"{ancho_cm:.1f}x{alto_cm:.1f} cm",
                                     ", ".join(colores_objeto), clase_objeto, True)
            else:
                mostrar_oled_bicolor("No registrado", f"{ancho_cm:.1f}x{alto_cm:.1f} cm",
                                     ", ".join(colores_objeto))
        else:
            mostrar_oled_bicolor("Esperando...", "Sin objeto")

        cv2.imshow("DeepTracking (Windows)", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('+'):
            umbral_deteccion = min(255, umbral_deteccion + 5)
        elif key == ord('-'):
            umbral_deteccion = max(0, umbral_deteccion - 5)
        elif key == ord('c'):
            calibrar_camara(cam)
        elif key == ord('g') and objeto_detectado:
            ventana_guardar(ancho_cm, alto_cm, colores_objeto)
        elif key == ord('u'):
            mostrar_umbral = not mostrar_umbral
            print("Vista de umbral:", "Activada" if mostrar_umbral else "Desactivada")
        elif key == ord('q'):
            print("Finalizando...")
            break

finally:
    cam.release()
    cv2.destroyAllWindows()
    print("✅ DeepTracking finalizado correctamente.")
