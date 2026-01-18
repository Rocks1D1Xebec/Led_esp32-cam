//--- LIBRERÍAS ---
#include <WebServer.h>   // Esta librería permite que la ESP32 funcione como una página web
#include <WiFi.h>        // Esta sirve para que la placa se conecte a tu internet (WiFi)
#include <esp32cam.h>    // Es el "cerebro" que controla específicamente la cámara

//--- DATOS DE CONEXIÓN ---
const char* Nombre = "Nyls";       // El nombre de tu red WiFi
const char* Contraseña = "sombras199"; // La clave de tu WiFi

//--- CONFIGURACIÓN DEL FLASH ---
const int pinFlash = 4;    // El LED potente de la ESP32-CAM está conectado internamente al pin 4
const int resolucion = 8;  // Usamos 8 bits, lo que nos da un rango de 0 a 255 para el brillo

WebServer server(80); // Creamos el servidor en el puerto 80 (el estándar para internet)

// Configuramos que la imagen sea de 320x240 para que se envíe rápido por el WiFi
static auto fixedRes = esp32cam::Resolution::find(320, 240);

// Esta función se encarga de sacar la foto y mandarla a tu computadora
void serveJpg() {
  auto frame = esp32cam::capture(); // Captura una foto en este instante
  if (frame == nullptr) {           // Si la cámara falla y no hay foto...
    Serial.println("Error al capturar imagen"); // Avisa por el monitor serial
    server.send(503, "", "");       // Envía un error al navegador
    return;
  }
  // Si la foto está bien, le decimos al navegador cuánto mide y qué tipo de imagen es
  server.setContentLength(frame->size());
  server.send(200, "image/jpeg");
  WiFiClient client = server.client(); // Prepara el envío de datos
  frame->writeTo(client);              // Envía la foto bit por bit a la computadora
}

// Esta función recibe el dato "brillo" que mandas desde Python según tus dedos
void manejarControlFlash() {
  if (server.hasArg("brillo")) {          // ¿Python mandó la palabra "brillo"?
    String valorTexto = server.arg("brillo"); // Guarda el valor que llegó (ejemplo: "153")
    int nivelBrillo = valorTexto.toInt(); // Convierte ese texto en un número real
    
    // El comando constrain asegura que el número nunca sea menor a 0 ni mayor a 255
    nivelBrillo = constrain(nivelBrillo, 0, 255);
    
    // ledcWrite aplica físicamente el voltaje al LED para que brille más o menos
    ledcWrite(pinFlash, nivelBrillo); 
    
    // Respondemos a Python que ya hicimos el cambio para que no se quede esperando
    server.send(200, "text/plain", "Nivel de brillo actualizado");
    
    Serial.print("Brillo cambiado a: "); // Imprime en el monitor de Arduino para que veas
    Serial.println(nivelBrillo);
  }
}

void setup() {
  Serial.begin(115200); // Iniciamos la comunicación con la computadora
  Serial.println();

  //--- CONFIGURACIÓN DE CÁMARA ---
  {
    using namespace esp32cam; 
    Config cfg; 
    cfg.setPins(pins::AiThinker); // Le dice a la placa que es el modelo AI-Thinker
    cfg.setResolution(fixedRes);  // Aplica el tamaño de imagen 320x240
    cfg.setBufferCount(2);        // Crea dos espacios de memoria para que el video sea fluido
    cfg.setJpeg(80);              // Calidad de la imagen (80 de 100)
    bool ok = Camera.begin(cfg);  // Intenta encender la cámara
    Serial.println(ok ? "Cámara lista" : "Error al iniciar cámara");
  }

  //--- CONFIGURACIÓN DEL LED (PWM) ---
  // Configuramos el pin del Flash con una frecuencia de 5000Hz (para que no parpadee)
  ledcAttach(pinFlash, 5000, resolucion);

  //--- CONEXIÓN WIFI ---
  WiFi.persistent(false); // No guarda la red para no gastar la memoria interna
  WiFi.mode(WIFI_STA);    // Modo "Estación": la placa se conecta a un router
  WiFi.begin(Nombre, Contraseña); // Inicia el intento de conexión
  
  // Mientras no esté conectado, imprime un puntito cada medio segundo
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  // Cuando se conecta, nos da la dirección IP para ponerla en el código de Python
  Serial.println("\nWiFi Conectado con éxito");
  Serial.print("Dirección IP: ");
  Serial.println(WiFi.localIP());
  
  //--- RUTAS DEL SERVIDOR ---
  server.on("/cam.jpg", serveJpg);           // Si entras a /cam.jpg, ejecuta la función de la foto
  server.on("/control", manejarControlFlash); // Si entras a /control, ejecuta la función del brillo
  server.begin();                            // Enciende el servidor finalmente
}

void loop() {
  server.handleClient(); // Revisa todo el tiempo si Python le está mandando algo
}