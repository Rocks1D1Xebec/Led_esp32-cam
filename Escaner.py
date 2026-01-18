import cv2  # Importamos OpenCV, sirve para mostrar la imagen de la cámara, dibujar líneas, texto y trabajar con imágenes en general
import mediapipe as mp  # librería para detección de manos
import requests  # para pedir la imagen de la camara y enviarle datos al flash
import numpy as np  # para manejar imágenes como listas de números
import math  # mas funciones matematicas para calcular distancias

# link para pedir la imagen de la cámara y enviarle datos al flash
url_cam = "http://192.168.0.14/cam.jpg" # Dirección para traer la foto
url_flash = "http://192.168.0.14/control" # Dirección para mandar el brillo

# Creamos una sesión para que la conexión sea mucho más veloz y no se trabe el video
sesion = requests.Session()

mp_hands = mp.solutions.hands  # Aqui accedemos al modulo de deteccion de manos
mp_dibujo = mp.solutions.drawing_utils  # Esto nos permite dibujar los puntos y líneas de la mano en pantalla

# Creamos el detector de manos
manos = mp_hands.Hands(
    static_image_mode=False,  # False significa que es como un video, no solo una foto
    max_num_hands=1,  # Solo detecta una mano para evitar confusión
    min_detection_confidence=0.7,  # Qué tan seguro debe estar para decir “esto es una mano”
    min_tracking_confidence=0.7  # Qué tan seguro debe estar para seguir la mano mientras se mueve
)

# IDs de las puntas de los dedos (Índice, Medio, Anular y Meñique)
puntas_ids = [8, 12, 16, 20]

# Este while hace que el programa nunca se detenga
while True:
    try:
        # Pedimos una imagen a la ESP32-CAM usando la sesión rápida
        respuesta = sesion.get(url_cam, timeout=0.5)

        # la imagen llega en bytes y los convertimos en un array de numeros para que se pueda procesar
        img_array = np.array(bytearray(respuesta.content), dtype=np.uint8)

        # Convertimos esos números en una imagen real que OpenCV entienda
        frame = cv2.imdecode(img_array, -1)

        # Si la imagen llegó mal (por error de WiFi), volvemos a intentar
        if frame is None:
            continue

        # Volteamos la imagen para que se vea como espejo (así es más natural mover la mano)
        frame = cv2.flip(frame, 0)

        # alto = qué tan alta es la imagen, ancho = qué tan ancha es la imagen, _ = colores
        alto, ancho, _ = frame.shape

        # Convertimos la imagen de BGR a RGB porque MediaPipe solo entiende RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # MediaPipe analiza la imagen buscando una mano
        resultado = manos.process(frame_rgb)

        # Si MediaPipe encontró una mano
        if resultado.multi_hand_landmarks:
            for mano_puntos in resultado.multi_hand_landmarks:
                dedos_abiertos = [] # Aquí guardaremos cuáles dedos están estirados

                # --- LÓGICA DEL PULGAR (UNIVERSAL PARA AMBAS MANOS) ---
                p4 = mano_puntos.landmark[4]  # Punta del pulgar
                p17 = mano_puntos.landmark[17]  # Base del dedo meñique
                p5 = mano_puntos.landmark[5]  # Base del dedo índice
                
                # Calculamos distancia entre punta del pulgar y base del meñique
                dist_pulgar = math.hypot(p4.x - p17.x, p4.y - p17.y)
                # Calculamos el tamaño de la mano como referencia
                dist_ref = math.hypot(p5.x - p17.x, p5.y - p17.y)

                # Si el pulgar está lejos de la base del meñique, está extendido
                if dist_pulgar > dist_ref * 0.8:
                    dedos_abiertos.append(1) # Sumamos 1 dedo
                else:
                    dedos_abiertos.append(0) # Está guardado

                # --- LÓGICA DE LOS OTROS 4 DEDOS ---
                for id_punta in puntas_ids:
                    # Comparamos si la punta del dedo está más arriba que su articulación media
                    if mano_puntos.landmark[id_punta].y < mano_puntos.landmark[id_punta - 2].y:
                        dedos_abiertos.append(1) # Dedo estirado
                    else:
                        dedos_abiertos.append(0) # Dedo doblado

                # Contamos cuántos dedos quedaron como "1"
                conteo_dedos = dedos_abiertos.count(1)
                # Multiplicamos los dedos por 51 para llegar de 0 a 255 (intensidad del flash)
                brillo_final = conteo_dedos * 51

                try:
                    # Enviamos el nivel de brillo al ESP32 con un tiempo de espera muy cortito
                    sesion.get(f"{url_flash}?brillo={brillo_final}", timeout=0.05)
                except:
                    # Si el WiFi falla un segundo, el programa no se detiene ni se traba
                    pass

                # Dibujamos todos los puntos y líneas de la mano que MediaPipe encontró
                mp_dibujo.draw_landmarks(frame, mano_puntos, mp_hands.HAND_CONNECTIONS)
                
                # Ponemos el texto de cuántos dedos detecta directamente en el video
                cv2.putText(
                    frame, 
                    f"Dedos: {conteo_dedos}", # El texto a mostrar
                    (20, 50), # En qué posición de la pantalla (X, Y)
                    cv2.FONT_HERSHEY_SIMPLEX, # Estilo de letra
                    1.2, # Tamaño de la letra
                    (0, 255, 0), # Color verde neón
                    3 # Grosor de las letras
                )

        # Mostramos la imagen final en una ventana llamada "Control de Flash"
        cv2.imshow("Control de Flash", frame)

    except Exception as e:
        # Si ocurre un error o se desconecta la cámara, lo avisa en la consola
        print(f"Error en el sistema o buscando cámara: {e}")

    # Si se presiona la tecla "q", el bucle se rompe y el programa se cierra
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Cerramos todas las ventanas de video para limpiar la pantalla
cv2.destroyAllWindows()

# Liberamos el detector de manos para que la memoria descanse
manos.close()