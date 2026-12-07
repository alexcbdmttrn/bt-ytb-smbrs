# -*- coding: utf-8 -*-
import asyncio, bisect, json, os, random, re, sys, time, traceback, unicodedata, ssl, socket
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import edge_tts, numpy as np, requests, urllib3
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from moviepy.editor import (AudioFileClip, CompositeAudioClip, VideoClip, VideoFileClip,
                            concatenate_audioclips)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
try: import json5
except ImportError: json5 = None
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ================= CONFIG =================
TZ = ZoneInfo("America/Mexico_City")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL   = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_URL     = "https://api.deepseek.com/v1/chat/completions"
PEXELS_API_KEY   = os.getenv("PEXELS_API_KEY")
YOUTUBE_USER_TOKEN = json.loads(os.getenv("YOUTUBE_USER_TOKEN") or "{}")
FACEBOOK_LINK   = "https://www.facebook.com/profile.php?id=61593237382982"
CANAL_LINK      = "https://www.youtube.com/@sombrasdemedianocheoficial"
EMAIL_CONTACTO  = os.getenv("EMAIL_CONTACTO", "sombras.contacto@gmail.com")

MUSICA_ESTADO_FILE   = "estado_musica.json"
TITULOS_LARGOS_FILE  = "titulos_largos_publicados.json"
TEMAS_SHORTS_FILE    = "temas_shorts.json"
PLAYLISTS_CACHE_FILE = "playlists_cache.json"

# --- COMPILACIÓN ---
NUM_HISTORIAS         = int(os.getenv("NUM_HISTORIAS", "5"))
PALABRAS_POR_HISTORIA = int(os.getenv("PALABRAS_POR_HISTORIA", "1100"))
DURACION_MINIMA_SEG   = 2400   # 40 min
DURACION_MAXIMA_SEG   = 3600   # 60 min
CICLO_DIAS            = int(os.getenv("CICLO_DIAS", "4"))
HORA_COMPILACION      = int(os.getenv("HORA_COMPILACION", "21"))
HORA_SHORT            = int(os.getenv("HORA_SHORT", "14"))
FORCE_PUBLISH         = os.getenv("FORCE_PUBLISH", "false").lower() == "true"

# --- RENDER ---
SEG_MAX_PALABRAS = 55
SEG_ESCENA       = 18.0
W, H, FPS        = 1920, 1080, 24
VOL_FONDO        = 0.10
USAR_VIDEOS      = os.getenv("USAR_VIDEOS", "true").lower() == "true"
GENERAR_SHORTS   = os.getenv("GENERAR_SHORTS", "true").lower() == "true"
ACTIVAR_DISCLOSURE_IA = True

# --- DESCRIPCIÓN DEL CANAL (corregida) ---
DESCRIPCION_CANAL = (
    "Compilaciones de historias de terror para dormir, cada 4 días.\n\n"
    "Terror mexicano narrado en primera persona: morgues, carreteras, "
    "nahuales, brujas, pueblos y leyendas de México. Cada compilación reúne "
    "5 historias nuevas para escuchar de noche en la cama o en la TV.\n\n"
    "🕯️ Nuevas compilaciones cada 4 días a las 9 PM (hora CDMX).\n"
    "📱 Facebook: " + FACEBOOK_LINK + "\n"
    "📧 Contacto: " + EMAIL_CONTACTO
)

# --- SEO MAESTRO ---
KEYWORDS_GENERALES = [
    "historias de terror", "historias de terror para dormir",
    "relatos de terror", "relatos de terror para dormir",
    "historias de miedo", "terror mexicano", "relatos paranormales",
    "historias reales de terror", "leyendas mexicanas de terror",
    "cuentos de terror", "historias para dormir", "terror en español",
    "relatos de miedo", "historias de terror reales", "miedo real",
]
KEYWORD_PRIMARIA = "historias de terror para dormir"
HASHTAGS_FIJOS   = "#HistoriasDeTerror #RelatosDeTerror #HistoriasParaDormir #TerrorMexicano #RelatosParanormales"

# --- IDENTIDAD VISUAL POR TEMA ---
COLORES_POR_CATEGORIA = {
    "brujeria_nahual":  (0, 120, 40),      # verde oscuro
    "muerte_panteon":   (255, 20, 20),     # rojo
    "trabajo_noche":    (255, 220, 0),     # amarillo
    "leyenda_mexicana": (0, 200, 200),     # cyan
    "casa_poseida":     (150, 50, 200),    # púrpura
    "ritual_oculto":    (200, 0, 100),     # magenta oscuro
    "cielo_extrano":    (50, 150, 255),    # azul
}
COLOR_DEFAULT = (255, 255, 255)

# --- CATEGORÍAS DE TEMAS (rotación de canal) ---
CATEGORIAS_TEMAS = {
    "brujeria_nahual":  ["nahual", "brujas", "brujos", "curandero", "santero", "aluxes"],
    "muerte_panteon":   ["morgue", "hospital", "cementerio", "hacienda", "mina_abandonada", "exorcismo"],
    "trabajo_noche":    ["velador", "taxista", "carretera", "hotel_embrujado", "bosque_maldito"],
    "leyenda_mexicana": ["llorona", "charro_negro", "leyenda_mexicana", "duendes", "chupacabras"],
    "casa_poseida":     ["fantasmas", "poltergeist", "casa_embrujada", "objeto_maldito",
                         "espejo_maldito", "muneca_poseida", "payaso_maldito"],
    "ritual_oculto":    ["ritual", "ouija", "pacto_demonio", "maldicion", "demonios", "posesion"],
    "cielo_extrano":    ["aliens", "abduccion", "encuentro_cercano", "implante_alien"],
}

FONT_URLS = [
    "https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf",
    "https://raw.githubusercontent.com/google/fonts/main/ofl/oswald/Oswald-Bold.ttf",
    "https://raw.githubusercontent.com/google/fonts/main/ofl/bebasneue/BebasNeue-Regular.ttf",
]

DISCLOSURE_TEXT = f"""

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📢 CONTENIDO CON ASISTENCIA DE IA

• Guion: generado con IA, revisado y editado por el equipo
• Narración: voz sintética neural
• Imágenes: material de archivo y recursos libres de regalías
• Edición: automatizada con supervisión humana

🎯 PROPÓSITO: Entretener y preservar el folclor de terror mexicano.
⚠️ Ficción narrativa con fines de entretenimiento.

📧 Contacto: {EMAIL_CONTACTO}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

VOCES_ROTACION = [
    {"voz": "es-MX-JorgeNeural",   "estilo": "narrativo_masculino"},
    {"voz": "es-MX-DaliaNeural",   "estilo": "narrativo_femenino"},
    {"voz": "es-ES-AlvaroNeural",  "estilo": "dramatico_es"},
    {"voz": "es-MX-ManuelNeural",  "estilo": "conversacional"},
    {"voz": "es-CO-GonzaloNeural", "estilo": "suspenso_colombiano"},
    {"voz": "es-AR-TomasNeural",   "estilo": "argentino_intenso"},
]
VOZ_CANAL = {"voz": "es-MX-JorgeNeural", "tono": "-4Hz", "rate": "+2%"}
RATE_ETAPA  = {"apertura": "+2%", "tension": "+2%", "destino": "+1%", "climax": "-2%", "resolucion": "0%"}
PAUSA_ETAPA = {"apertura": 0.6, "tension": 0.55, "destino": 0.6, "climax": 0.85, "resolucion": 0.7}
PROB_VIDEO  = {"apertura": 0.4, "tension": 0.5, "destino": 0.6, "climax": 0.4, "resolucion": 0.3}

FONDOS_DISPONIBLES = ["Ash and Marrow.mp3", "Black Maw.mp3", "Cold Hollow.mp3",
                      "Hollow Marrow.mp3", "Sunken Dread.mp3", "Sunless Vault.mp3", "The Deep Rot.mp3"]

ESTADOS_MEXICO = ["Aguascalientes", "Baja California", "Campeche", "Chiapas", "Chihuahua",
                  "Coahuila", "Colima", "Durango", "Estado de México", "Guanajuato", "Guerrero",
                  "Hidalgo", "Jalisco", "Michoacán", "Morelos", "Nayarit", "Nuevo León", "Oaxaca",
                  "Puebla", "Querétaro", "Quintana Roo", "San Luis Potosí", "Sinaloa", "Sonora",
                  "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán", "Zacatecas"]

OFICIOS = ["velador", "taxista", "trailero", "bombero", "enfermero", "militar",
           "albañil", "guardia de seguridad", "paramédico", "policía", "médico de guardia",
           "jornalero", "mecánico", "maestro rural", "fotógrafo", "forense", "panteonero"]

# ================= TEMAS (42) =================
TEMAS = [
    {"tema": "morgue", "seed": "trabajar en morgue historias terror", "angulo": "Turno nocturno en la morgue: algo te llama por tu nombre desde el cuarto frío.", "keywords": ["morgue", "cuarto frío", "turno noche"], "contextos": ["morgue de hospital", "morgue del IMSS", "funeraria de pueblo", "anfiteatro viejo"], "visuales": ["morgue dark", "cold room corpse drawers", "hospital basement night"], "hashtags": ["#Morgue", "#HospitalEmbrujado"], "prioridad": 1, "keyword_tema": "historias de la morgue", "titulo_tema": "en la Morgue"},
    {"tema": "nahual", "seed": "nahual historia real terror", "angulo": "Tu vecino del pueblo puede convertirse en animal; lo viste cambiar.", "keywords": ["nahual", "brujo", "animal"], "contextos": ["pueblo viejo", "cerro", "camino de tierra", "casa del brujo"], "visuales": ["mexican village night", "dirt road night fog", "coyote eyes dark"], "hashtags": ["#Nahual", "#TerrorMexicano"], "prioridad": 1, "keyword_tema": "historias de nahuales", "titulo_tema": "de Nahuales"},
    {"tema": "brujas", "seed": "brujas historia terror real", "angulo": "Una mujer del pueblo sabe demasiado; los que se le acercan desaparecen.", "keywords": ["brujas", "hechicería", "pueblo"], "contextos": ["casa al final del pueblo", "cerro", "mercado", "cueva"], "visuales": ["old mexican woman dark", "candles ritual night", "abandoned shack night"], "hashtags": ["#Brujas", "#MagiaNegra"], "prioridad": 1, "keyword_tema": "historias de brujas", "titulo_tema": "de Brujas"},
    {"tema": "llorona", "seed": "la llorona historia real", "angulo": "El llanto de una mujer en el río anuncia la muerte de alguien del pueblo.", "keywords": ["llorona", "río", "llanto"], "contextos": ["río del pueblo", "panteón", "puente viejo", "camino a la iglesia"], "visuales": ["mexican river night fog", "old bridge night", "woman silhouette river"], "hashtags": ["#LaLlorona", "#LeyendasMexicanas"], "prioridad": 1, "keyword_tema": "historias de la llorona", "titulo_tema": "de la Llorona"},
    {"tema": "velador", "seed": "trabajé de velador terror", "angulo": "Turno nocturno de vigilante; las cámaras muestran algo que no está en el pasillo real.", "keywords": ["velador", "turno de noche", "cámaras"], "contextos": ["fábrica abandonada", "bodega", "escuela vacía", "estacionamiento"], "visuales": ["security guard night", "empty factory night", "cctv camera"], "hashtags": ["#Velador", "#TurnoNocturno"], "prioridad": 1, "keyword_tema": "historias de veladores", "titulo_tema": "de Veladores Nocturnos"},
    {"tema": "taxista", "seed": "taxista pasajero fantasma", "angulo": "Un taxista recoge a una pasajera que ya estaba muerta.", "keywords": ["taxista", "pasajera", "pasajero fantasma"], "contextos": ["carretera federal", "gasolinera", "túnel", "desvío"], "visuales": ["taxi night city", "highway night fog", "passenger silhouette dark"], "hashtags": ["#Taxista", "#PasajeroFantasma"], "prioridad": 1, "keyword_tema": "historias de taxistas", "titulo_tema": "de Taxistas Nocturnos"},
    {"tema": "carretera", "seed": "carretera de noche terror", "angulo": "Un viaje nocturno con un pasajero que no recuerda haber subido.", "keywords": ["carretera", "viaje nocturno", "trailero"], "contextos": ["carretera federal", "gasolinera", "túnel", "desvío"], "visuales": ["highway night fog", "road tunnel dark", "gas station night"], "hashtags": ["#CarreteraMaldita", "#Traileros"], "prioridad": 1, "keyword_tema": "historias de terror en carretera", "titulo_tema": "en Carretera"},
    {"tema": "hospital", "seed": "hospital terror historia", "angulo": "En la guardia nocturna, un paciente que ya no debería existir sigue apareciendo.", "keywords": ["hospital", "paciente", "guardia"], "contextos": ["hospital viejo", "clínica cerrada", "ala clausurada", "urgencias"], "visuales": ["hospital corridor dark", "abandoned hospital", "hospital bed night"], "hashtags": ["#HospitalEmbrujado", "#Enfermeras"], "prioridad": 1, "keyword_tema": "historias de hospitales embrujados", "titulo_tema": "en Hospitales"},
    {"tema": "cementerio", "seed": "cementerio noche terror", "angulo": "Algo se mueve entre las tumbas; los que se quedan escuchan rezos que nadie reza.", "keywords": ["cementerio", "panteón", "tumba"], "contextos": ["panteón del pueblo", "cementerio antiguo", "cripta", "mausoleo"], "visuales": ["cemetery night fog", "old mexican pantheon", "crypt candles dark"], "hashtags": ["#Cementerio", "#Panteón"], "prioridad": 1, "keyword_tema": "historias de panteones", "titulo_tema": "en el Panteón"},
    {"tema": "duendes", "seed": "duendes historia real", "angulo": "Objetos que desaparecen, risas en la madrugada, un niño que habla con alguien que no está.", "keywords": ["duendes", "casa", "travesuras"], "contextos": ["casa del pueblo", "rancho", "bosque cercano", "milpa"], "visuales": ["old mexican house night", "dark forest small figure", "rustic mexican ranch"], "hashtags": ["#Duendes", "#TerrorMexicano"], "prioridad": 2, "keyword_tema": "historias de duendes", "titulo_tema": "de Duendes"},
    {"tema": "curandero", "seed": "curandero limpia terror", "angulo": "La limpia espiritual debía quitarle el mal; el mal se quedó, y algo más entró.", "keywords": ["curandero", "limpia", "energía"], "contextos": ["casa del curandero", "mercado", "pueblo", "temazcal"], "visuales": ["herbs hanging dark", "smoke ritual dark", "candles eggs limpia"], "hashtags": ["#Curanderos", "#Limpia"], "prioridad": 2, "keyword_tema": "historias de curanderos", "titulo_tema": "de Curanderos"},
    {"tema": "aluxes", "seed": "aluxes mayas terror", "angulo": "Los guardianes mayas de la milpa cobran venganza cuando alguien invade su territorio.", "keywords": ["aluxes", "mayas", "milpa"], "contextos": ["milpa yucateca", "ruinas mayas", "cenote", "selva"], "visuales": ["mayan ruins night", "jungle fog night", "cenote dark water"], "hashtags": ["#Aluxes", "#Mayas"], "prioridad": 2, "keyword_tema": "historias de aluxes", "titulo_tema": "de Aluxes Mayas"},
    {"tema": "chupacabras", "seed": "chupacabras avistamiento", "angulo": "Los animales aparecen sin sangre y el rancho entero escucha algo en el monte.", "keywords": ["chupacabras", "ganado", "rancho"], "contextos": ["rancho ganadero", "monte", "sierra", "desierto"], "visuales": ["mexican ranch night", "dead livestock field", "mountain silhouette creature"], "hashtags": ["#Chupacabras", "#Rancho"], "prioridad": 2, "keyword_tema": "historias del chupacabras", "titulo_tema": "del Chupacabras"},
    {"tema": "charro_negro", "seed": "charro negro leyenda", "angulo": "Un jinete vestido de negro ofrece dinero en el camino; pagar el precio es perder el alma.", "keywords": ["charro negro", "jinete", "diablo"], "contextos": ["camino de terracería", "carretera solitaria", "encrucijada"], "visuales": ["dark horseman silhouette", "dusty road night", "crossroads night mexico"], "hashtags": ["#CharroNegro", "#Diablo"], "prioridad": 2, "keyword_tema": "historias del charro negro", "titulo_tema": "del Charro Negro"},
    {"tema": "vampiro", "seed": "vampiro historia terror", "angulo": "Un vecino nunca sale de día; las noches del pueblo hay gente que amanece pálida.", "keywords": ["vampiro", "colmillos", "sangre"], "contextos": ["casa del pueblo", "hacienda vieja", "casona abandonada"], "visuales": ["castle night fog", "dark coffin candle", "bat silhouette moon"], "hashtags": ["#Vampiros"], "prioridad": 3, "keyword_tema": "historias de vampiros", "titulo_tema": "de Vampiros"},
    {"tema": "hombre_lobo", "seed": "hombre lobo historia real", "angulo": "En cada luna llena el cerro aúlla, el ganado aparece destrozado.", "keywords": ["hombre lobo", "luna llena", "cerro"], "contextos": ["rancho", "cerro", "bosque profundo", "sierra"], "visuales": ["full moon forest night", "wolf silhouette dark", "torn livestock field"], "hashtags": ["#HombreLobo"], "prioridad": 3, "keyword_tema": "historias de hombres lobo", "titulo_tema": "de Hombres Lobo"},
    {"tema": "fantasmas", "seed": "fantasmas casa historia", "angulo": "En la casa hay alguien más: mueve cosas, apaga luces, y a veces se deja ver.", "keywords": ["fantasmas", "aparecidos", "casa"], "contextos": ["casa antigua", "departamento", "casa heredada", "edificio viejo"], "visuales": ["dark hallway ghost shadow", "old house interior night", "door half open dark"], "hashtags": ["#Fantasmas"], "prioridad": 3, "keyword_tema": "historias de fantasmas", "titulo_tema": "de Fantasmas"},
    {"tema": "demonios", "seed": "demonios invocación historia", "angulo": "Algo responde cuando no debieron llamar; no es un espíritu, es algo peor.", "keywords": ["demonios", "invocación", "posesión"], "contextos": ["casa abandonada", "sótano", "iglesia abandonada", "cementerio"], "visuales": ["dark basement horror", "abandoned church night", "candles dark room"], "hashtags": ["#Demonios"], "prioridad": 3, "keyword_tema": "historias de demonios", "titulo_tema": "de Demonios"},
    {"tema": "brujos", "seed": "brujo trabajo magia negra", "angulo": "Le pidieron un trabajo de magia negra; ahora el cliente no puede escapar.", "keywords": ["brujos", "magia negra", "trabajo"], "contextos": ["casa del brujo", "mercado esotérico", "cementerio de noche"], "visuales": ["dark altar candles", "old esoteric shop night", "ritual circle dark"], "hashtags": ["#MagiaNegra"], "prioridad": 3, "keyword_tema": "historias de brujos", "titulo_tema": "de Brujos"},
    {"tema": "poltergeist", "seed": "poltergeist casa real", "angulo": "Los objetos se mueven solos, las puertas se azotan, la actividad aumenta cada noche.", "keywords": ["poltergeist", "objetos", "casa"], "contextos": ["casa familiar", "departamento", "casa de la infancia", "ático"], "visuales": ["objects flying room dark", "thrown furniture room night", "slammed door dark"], "hashtags": ["#Poltergeist"], "prioridad": 3, "keyword_tema": "historias de poltergeist", "titulo_tema": "de Poltergeist"},
    {"tema": "muneca_poseida", "seed": "muñeca poseída historia", "angulo": "La muñeca cambia de posición sola y aparece en los sueños de la familia.", "keywords": ["muñeca", "poseída", "maldita"], "contextos": ["casa antigua", "cuarto de niña", "ático", "tienda de antigüedades"], "visuales": ["creepy doll dark room", "old doll chair night", "doll face closeup dark"], "hashtags": ["#MuñecaMaldita"], "prioridad": 3, "keyword_tema": "historias de muñecas poseídas", "titulo_tema": "de Muñecas Malditas"},
    {"tema": "payaso_maldito", "seed": "payaso maldito historia", "angulo": "Un payaso aparece en el mismo lugar cada noche; nadie lo contrató.", "keywords": ["payaso", "maldito", "aparición"], "contextos": ["circo abandonado", "parque", "calle solitaria", "feria"], "visuales": ["creepy clown dark", "abandoned circus night", "clown silhouette fog"], "hashtags": ["#PayasoMaldito"], "prioridad": 3, "keyword_tema": "historias de payasos malditos", "titulo_tema": "de Payasos Malditos"},
    {"tema": "casa_embrujada", "seed": "casa embrujada historia real", "angulo": "La casa nueva tiene historia; los vecinos hablan de la familia anterior.", "keywords": ["casa embrujada", "aparición", "familia"], "contextos": ["casa antigua", "casa de campo", "casa heredada"], "visuales": ["abandoned mexican house night", "haunted house fog", "dark house interior hallway"], "hashtags": ["#CasaEmbrujada"], "prioridad": 3, "keyword_tema": "historias de casas embrujadas", "titulo_tema": "de Casas Embrujadas"},
    {"tema": "hotel_embrujado", "seed": "hotel embrujado historia", "angulo": "Habitaciones que no deberían estar en el mapa, un huésped que nunca se fue.", "keywords": ["hotel", "habitación", "huésped"], "contextos": ["hotel viejo", "motel de carretera", "hostal", "hotel de pueblo"], "visuales": ["hotel corridor dark", "old hotel room night", "motel neon night"], "hashtags": ["#HotelEmbrujado"], "prioridad": 3, "keyword_tema": "historias de hoteles embrujados", "titulo_tema": "en Hoteles"},
    {"tema": "bosque_maldito", "seed": "bosque maldito terror", "angulo": "Los que entran al bosque no salen iguales; algunos no salen.", "keywords": ["bosque", "maldito", "perdido"], "contextos": ["bosque profundo", "sierra", "montaña", "cabaña"], "visuales": ["dark forest fog night", "cabin in woods night", "tall trees silhouette"], "hashtags": ["#BosqueMaldito"], "prioridad": 3, "keyword_tema": "historias de bosques malditos", "titulo_tema": "en Bosques Malditos"},
    {"tema": "mina_abandonada", "seed": "mina abandonada terror", "angulo": "En la mina cerrada hubo un accidente; los que bajaron escucharon golpes desde dentro.", "keywords": ["mina", "abandonada", "túnel"], "contextos": ["mina abandonada", "túnel", "cerro", "pueblo minero"], "visuales": ["abandoned mine entrance", "mine tunnel dark", "mine shaft night"], "hashtags": ["#MinaAbandonada"], "prioridad": 3, "keyword_tema": "historias de minas abandonadas", "titulo_tema": "en Minas Abandonadas"},
    {"tema": "hacienda", "seed": "hacienda embrujada historia", "angulo": "La hacienda vieja guarda lo que pasó con los dueños anteriores.", "keywords": ["hacienda", "embrujada", "historia"], "contextos": ["hacienda vieja", "ex-hacienda", "rancho heredado", "casona"], "visuales": ["old hacienda night", "colonial house dark", "courtyard night dark"], "hashtags": ["#HaciendaEmbrujada"], "prioridad": 3, "keyword_tema": "historias de haciendas embrujadas", "titulo_tema": "en Haciendas"},
    {"tema": "zona_secreta", "seed": "zona secreta mexico", "angulo": "Hay una zona en el mapa donde el GPS falla, los locales no entran, quien lo hace regresa distinto.", "keywords": ["zona secreta", "desapariciones", "prohibida"], "contextos": ["zona militar abandonada", "cerro con antenas", "pueblo fantasma"], "visuales": ["restricted area sign night", "abandoned military base", "fence warning night"], "hashtags": ["#ZonaSecreta"], "prioridad": 3, "keyword_tema": "historias de zonas secretas", "titulo_tema": "de Zonas Secretas"},
    {"tema": "ritual", "seed": "ritual prohibido historia", "angulo": "Un ritual hecho por curiosidad abre algo que no se puede cerrar.", "keywords": ["ritual", "invocación", "ocultismo"], "contextos": ["cementerio antiguo", "casa abandonada", "cueva", "sótano"], "visuales": ["candles dark room", "old cemetery night", "cave darkness"], "hashtags": ["#Rituales"], "prioridad": 3, "keyword_tema": "historias de rituales", "titulo_tema": "de Rituales Ocultos"},
    {"tema": "ouija", "seed": "ouija historia terror", "angulo": "Algo respondió en la tabla; desde esa noche, no dejó de responder.", "keywords": ["ouija", "tabla", "espíritus"], "contextos": ["casa de amigo", "cuarto oscuro", "sótano", "habitación de hotel"], "visuales": ["ouija board candles", "dark room hands", "seance circle dark"], "hashtags": ["#Ouija"], "prioridad": 3, "keyword_tema": "historias de ouija", "titulo_tema": "de Ouija"},
    {"tema": "posesion", "seed": "posesión demoníaca historia", "angulo": "Alguien de la familia cambió; habla en otra lengua, no duerme, sabe cosas que no debería.", "keywords": ["posesión", "demonio", "familia"], "contextos": ["casa familiar", "habitación", "iglesia", "convento"], "visuales": ["dark bedroom horror", "candlelit church interior", "shadow figure bed"], "hashtags": ["#Posesión"], "prioridad": 3, "keyword_tema": "historias de posesiones", "titulo_tema": "de Posesiones"},
    {"tema": "exorcismo", "seed": "exorcismo real historia", "angulo": "El sacerdote accedió a hacer el exorcismo; lo que salió no era humano.", "keywords": ["exorcismo", "sacerdote", "demonio"], "contextos": ["iglesia vieja", "casa del pueblo", "convento abandonado", "capilla"], "visuales": ["candlelit church dark", "priest silhouette", "rosary candle dark"], "hashtags": ["#Exorcismo"], "prioridad": 3, "keyword_tema": "historias de exorcismos", "titulo_tema": "de Exorcismos"},
    {"tema": "pacto_demonio", "seed": "pacto con el diablo historia", "angulo": "Alguien hizo un pacto por dinero o poder; ahora el precio se está cobrando.", "keywords": ["pacto", "demonio", "trato"], "contextos": ["encrucijada", "casa abandonada", "camino solitario", "cementerio"], "visuales": ["crossroads night dark", "candles pentagram dark", "old contract candle"], "hashtags": ["#Pacto"], "prioridad": 3, "keyword_tema": "historias de pactos con el diablo", "titulo_tema": "de Pactos con el Diablo"},
    {"tema": "maldicion", "seed": "maldición familiar historia", "angulo": "La familia carga una maldición de generaciones; cada cierto tiempo, cobra una vida.", "keywords": ["maldición", "familia", "tragedia"], "contextos": ["casa familiar", "pueblo", "cementerio", "hacienda"], "visuales": ["old family photo dark", "abandoned house interior", "old diary pages"], "hashtags": ["#Maldición"], "prioridad": 3, "keyword_tema": "historias de maldiciones", "titulo_tema": "de Maldiciones"},
    {"tema": "objeto_maldito", "seed": "objeto maldito historia", "angulo": "Un objeto comprado barato trae reglas silenciosas y consecuencias cada noche.", "keywords": ["objeto maldito", "antigüedad", "tianguis"], "contextos": ["tienda de antigüedades", "mercado de pulgas", "casa heredada"], "visuales": ["antique shop", "old doll", "old mirror dark"], "hashtags": ["#ObjetoMaldito"], "prioridad": 3, "keyword_tema": "historias de objetos malditos", "titulo_tema": "de Objetos Malditos"},
    {"tema": "espejo_maldito", "seed": "espejo maldito historia", "angulo": "En el espejo hay alguien más; refleja cosas que no están en la habitación.", "keywords": ["espejo", "reflejo", "aparición"], "contextos": ["casa antigua", "baño", "recámara", "hotel"], "visuales": ["old mirror dark room", "cracked mirror dark", "bathroom mirror fog dark"], "hashtags": ["#EspejoMaldito"], "prioridad": 3, "keyword_tema": "historias de espejos malditos", "titulo_tema": "de Espejos Malditos"},
    {"tema": "santero", "seed": "santero trabajo espiritual", "angulo": "Le pidieron un trabajo espiritual; lo que llegó no era lo que esperaban.", "keywords": ["santero", "trabajo", "espiritual"], "contextos": ["casa del santero", "mercado esotérico", "cementerio", "altar"], "visuales": ["dark altar candles bones", "esoteric shop night", "skull candle dark"], "hashtags": ["#Santería"], "prioridad": 3, "keyword_tema": "historias de santería", "titulo_tema": "de Santería"},
    {"tema": "aliens", "seed": "avistamiento ovni historia", "angulo": "Lo que bajó del cielo no era un avión; la luz se movió como algo vivo.", "keywords": ["ovni", "extraterrestre", "luces"], "contextos": ["campo abierto", "carretera solitaria", "sierra", "rancho"], "visuales": ["ufo lights sky night", "strange light rural night", "silhouette hill ufo"], "hashtags": ["#Ovnis"], "prioridad": 3, "keyword_tema": "historias de ovnis", "titulo_tema": "de Ovnis"},
    {"tema": "abduccion", "seed": "abducción extraterrestre historia", "angulo": "Recuerdas fragmentos: luces, frialdad, voces; y una marca que no estaba antes.", "keywords": ["abducción", "extraterrestre", "marca"], "contextos": ["casa de campo", "carretera", "rancho", "montaña"], "visuales": ["bright light sky night", "car headlights ufo", "strange marks skin"], "hashtags": ["#Abducción"], "prioridad": 3, "keyword_tema": "historias de abducciones", "titulo_tema": "de Abducciones"},
    {"tema": "encuentro_cercano", "seed": "encuentro cercano extraterrestre", "angulo": "El ser que salió del objeto habló sin mover la boca.", "keywords": ["encuentro", "extraterrestre", "ser"], "contextos": ["camino rural", "campo", "sierra", "mina abandonada"], "visuales": ["ufo landed field night", "strange silhouette fog", "alien figure dark"], "hashtags": ["#EncuentroCercano"], "prioridad": 3, "keyword_tema": "historias de encuentros cercanos", "titulo_tema": "de Encuentros Cercanos"},
    {"tema": "implante_alien", "seed": "implante extraterrestre historia", "angulo": "Tienes una marca que no recuerdas y algo que se mueve dentro.", "keywords": ["implante", "extraterrestre", "marca"], "contextos": ["casa de campo", "rancho", "hospital rural", "habitación"], "visuales": ["strange scar skin dark", "medical xray strange", "glowing skin mark"], "hashtags": ["#ImplanteAlien"], "prioridad": 3, "keyword_tema": "historias de implantes alien", "titulo_tema": "de Implantes Alien"},
    {"tema": "leyenda_mexicana", "seed": "leyenda mexicana terror", "angulo": "Una leyenda del pueblo cobra vida en versión contemporánea.", "keywords": ["leyendas mexicanas", "pueblo"], "contextos": ["pueblo antiguo", "río de noche", "panteón del pueblo"], "visuales": ["old village night", "colonial church night", "dirt road night"], "hashtags": ["#LeyendasMexicanas"], "prioridad": 2, "keyword_tema": "leyendas mexicanas de terror", "titulo_tema": "en Leyendas de México"},
    {"tema": "creepypasta", "seed": "creepypasta relato", "angulo": "Una leyenda de internet resulta tener un origen físico y cercano.", "keywords": ["creepypasta", "leyenda urbana", "barrio"], "contextos": ["parque abandonado", "calle solitaria", "bosque nocturno"], "visuales": ["dark forest night", "abandoned playground", "empty street night"], "hashtags": ["#Creepypasta"], "prioridad": 3, "keyword_tema": "historias creepypasta", "titulo_tema": "de Creepypastas"},
]

ESCENAS_FALLBACK = {
    "apertura":   ["dark hallway night", "old house interior dark", "flickering light bulb", "lonely street night"],
    "tension":    ["foggy road night", "empty highway night", "car headlights fog", "dark forest path"],
    "destino":    ["abandoned building", "creepy old house", "dark forest fog", "abandoned corridor"],
    "climax":     ["shadow figure dark", "scary dark room", "flashlight darkness", "silhouette door light"],
    "resolucion": ["sunrise fog road", "dawn empty street", "morning mist forest", "walking away silhouette dawn"],
}

# ================= UTILIDADES =================
def _chunks(lst, n):
    for i in range(0, len(lst), n): yield lst[i:i + n]

def cargar_json(ruta, default):
    try:
        with open(ruta, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return default

def guardar_json(ruta, data):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, ruta)

def cargar_estado():
    e = cargar_json(MUSICA_ESTADO_FILE, {})
    e.setdefault("ultimos_fondos", [])
    e.setdefault("videos", [])
    e.setdefault("temas_recientes", [])
    e.setdefault("ultima_fecha_largo", None)
    e.setdefault("ultimo_video_id", None)
    e.setdefault("ultimo_plan", None)
    e.setdefault("historias_usadas", [])
    e.setdefault("ultimo_diagnostico", None)
    e.setdefault("reducir_historias", False)
    return e

def parsear_json(texto):
    if not texto: raise ValueError("respuesta vacía")
    t = re.sub(r"```(?:json)?", " ", texto, flags=re.I)
    i, j = t.find("{"), t.rfind("}")
    if i == -1 or j == -1: raise ValueError("sin JSON")
    t = re.sub(r",\s*([}\]])", r"\1", t[i:j + 1])
    if json5:
        try: return json5.loads(t)
        except Exception: pass
    return json.loads(t, strict=False)

def llm(prompt, temperature=0.8, max_tokens=1500, json_mode=False, system=None, intentos=3):
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    payload = {"model": DEEPSEEK_MODEL, "messages": msgs, "temperature": temperature, "max_tokens": max_tokens}
    if json_mode: payload["response_format"] = {"type": "json_object"}
    for i in range(intentos):
        try:
            r = requests.post(DEEPSEEK_URL, headers=headers, json=payload, timeout=180)
            r.raise_for_status(); return r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"⚠️ LLM intento {i+1}/{intentos}: {e}"); time.sleep(5 * (i + 1))
    return None

def descargar(url, ruta, max_bytes=20 * 1024 * 1024):
    try:
        with requests.get(url, stream=True, timeout=40) as r:
            r.raise_for_status()
            cl = int(r.headers.get("content-length", "0"))
            if cl and cl > max_bytes: raise ValueError(f"archivo muy grande ({cl} bytes)")
            total = 0
            with open(ruta, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    total += len(chunk)
                    if total > max_bytes: raise ValueError("excede tamaño durante stream")
                    f.write(chunk)
            return os.path.getsize(ruta) > 1000
    except Exception as e:
        print(f"⚠️ Descarga: {e}")
        if os.path.exists(ruta): os.remove(ruta)
        return False

def fmt_ts(seg):
    seg = int(seg); h, m, s = seg // 3600, seg % 3600 // 60, seg % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def slug_filename(texto):
    nfd = unicodedata.normalize('NFD', texto)
    sin_acentos = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
    slug = re.sub(r'[^a-z0-9]+', '-', sin_acentos.lower()).strip('-')
    return slug[:80] or "video"

def color_por_tema(tema_slug):
    for cat, slugs in CATEGORIAS_TEMAS.items():
        if tema_slug in slugs:
            return COLORES_POR_CATEGORIA.get(cat, COLOR_DEFAULT)
    return COLOR_DEFAULT

# ================= YOUTUBE / HISTORIAL =================
def titulo_largo_ya_publicado(titulo):
    data = cargar_json(TITULOS_LARGOS_FILE, {"titulos": []})
    n = titulo.lower().strip(); p1 = set(re.findall(r"\w+", n))
    for t in data["titulos"]:
        tn = t.lower().strip(); p2 = set(re.findall(r"\w+", tn))
        if n == tn or (len(p1) > 3 and len(p2) > 3 and len(p1 & p2) / min(len(p1), len(p2)) > 0.7): return True
    return False

def guardar_titulo_largo(titulo):
    data = cargar_json(TITULOS_LARGOS_FILE, {"titulos": []})
    if titulo not in data["titulos"]: data["titulos"].append(titulo)
    data["titulos"] = data["titulos"][-100:]; guardar_json(TITULOS_LARGOS_FILE, data)

def guardar_tema_historial(tema, estado):
    estado["temas_recientes"] = (estado.get("temas_recientes", []) + [tema])[-12:]

def crear_cliente_youtube():
    try: return build("youtube", "v3", credentials=Credentials.from_authorized_user_info(YOUTUBE_USER_TOKEN))
    except Exception as e: print(f"⚠️ YouTube cliente: {e}"); return None

def actualizar_descripcion_canal(youtube):
    """Reescribe la descripción del canal a la nueva (compilaciones cada 4 días)."""
    try:
        r = youtube.channels().list(part="snippet,brandingSettings", mine=True).execute()
        items = r.get("items", [])
        if not items: return
        snippet = items[0]["snippet"]
        if snippet.get("description", "").strip() == DESCRIPCION_CANAL.strip():
            print("ℹ️ Descripción del canal ya actualizada.")
            return
        snippet["description"] = DESCRIPCION_CANAL
        youtube.channels().update(part="snippet", body={"id": items[0]["id"], "snippet": snippet}).execute()
        print("✅ Descripción del canal actualizada.")
    except Exception as e:
        print(f"⚠️ No se pudo actualizar descripción del canal: {e}")

def crear_o_obtener_playlist(youtube, nombre_tema, descripcion=""):
    cache = cargar_json(PLAYLISTS_CACHE_FILE, {})
    key = nombre_tema.lower().strip()
    if key in cache:
        try:
            r = youtube.playlists().list(part="id", id=cache[key]).execute()
            if r.get("items"): return cache[key]
        except Exception: pass
    try:
        r = youtube.playlists().list(part="id,snippet", mine=True, maxResults=50).execute()
        for item in r.get("items", []):
            if item["snippet"]["title"].lower().strip() == key:
                cache[key] = item["id"]; guardar_json(PLAYLISTS_CACHE_FILE, cache); return item["id"]
    except Exception: pass
    try:
        r = youtube.playlists().insert(
            part="snippet,status",
            body={"snippet": {"title": nombre_tema,
                              "description": descripcion or DESCRIPCION_CANAL,
                              "defaultLanguage": "es"},
                  "status": {"privacyStatus": "public"}}
        ).execute()
        cache[key] = r["id"]; guardar_json(PLAYLISTS_CACHE_FILE, cache)
        print(f"✅ Playlist creada: {nombre_tema} ({r['id']})")
        return r["id"]
    except Exception as e:
        print(f"⚠️ Playlist {nombre_tema}: {e}"); return None

def analizar_retencion(youtube, video_id):
    """Analytics API. Requiere scope yt-analytics.readonly."""
    try:
        yta = build("youtubeAnalytics", "v2",
                    credentials=Credentials.from_authorized_user_info(YOUTUBE_USER_TOKEN))
        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=2)
        r = yta.reports().query(
            ids="channel==MINE",
            startDate=start.isoformat(), endDate=end.isoformat(),
            metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio",
            filters=f"video=={video_id}"
        ).execute()
        rows = r.get("rows", [])
        if not rows: return None
        peor = min(rows, key=lambda x: x[1] if x[1] is not None else 1)
        return (round(peor[0] * 100), round(peor[1] * 100, 1))
    except Exception as e:
        print(f"⚠️ Analytics no disponible: {e}"); return None

# ================= ELECCIÓN DE TEMA / PLAN =================
def _asegurar_campos_tema(t):
    if "keyword_tema" not in t:
        t["keyword_tema"] = f"historias de {t['tema'].replace('_', ' ')}"
    if "titulo_tema" not in t:
        t["titulo_tema"] = f"de {t['tema'].replace('_', ' ').title()}"
    return t

def elegir_tema_compilacion(estado):
    ultimos = estado.get("historias_usadas", [])[-5:]
    cats_ultimas = []
    for slug in estado.get("historias_usadas", [])[-2:]:
        for cat, slugs in CATEGORIAS_TEMAS.items():
            if slug in slugs: cats_ultimas.append(cat); break
    cats_disp = [c for c in CATEGORIAS_TEMAS if c not in cats_ultimas] or list(CATEGORIAS_TEMAS.keys())

    opciones = []
    for cat in cats_disp:
        for slug in CATEGORIAS_TEMAS[cat]:
            if slug not in ultimos: opciones.append(slug)
    if not opciones: opciones = [t["tema"] for t in TEMAS]

    pesos = []
    for slug in opciones:
        t = next((x for x in TEMAS if x["tema"] == slug), None)
        pesos.append(1.0 / (t.get("prioridad", 3) if t else 3))

    elegido_slug = random.choices(opciones, weights=pesos, k=1)[0]
    tema = next(x for x in TEMAS if x["tema"] == elegido_slug)
    return _asegurar_campos_tema(tema)

ESQUEMA_PLAN_COMPILACION = """{
 "titulo_compilacion": "N Historias de Terror [tema] | Relatos para Dormir (<=65 chars)",
 "keyword_principal": "historias de terror para dormir",
 "descripcion_gancho": "2 líneas con keyword y gancho",
 "palabras_portada": ["NO CONTESTES", "3:33 AM", "MORGUE"],
 "pregunta_comentario": "pregunta para comunidad",
 "tags_extra": ["15 tags SEO"],
 "historias": [
   {"n": 1, "tema": "slug", "lugar": "Estado MX", "protagonista": "oficio", "titulo_interno": "2-4 palabras", "elemento_imposible": "detalle", "resumen": "1-2 líneas"}
 ]
}"""

def generar_plan_compilacion(tema_elegido, estado):
    titulos_previos = cargar_json(TITULOS_LARGOS_FILE, {"titulos": []})["titulos"][-15:]
    prev = "\n".join(f"- {t}" for t in titulos_previos) or "Ninguno"

    prompt = f"""Eres showrunner de un canal de terror mexicano.
Produces una COMPILACIÓN de {NUM_HISTORIAS} historias NUEVAS, TODAS sobre el MISMO TEMA.

TEMA ÚNICO: {tema_elegido['tema']}
ÁNGULO GENERAL: {tema_elegido['angulo']}
KEYWORD DEL TEMA: {tema_elegido['keyword_tema']}
KEYWORD PRINCIPAL OBLIGATORIA: "historias de terror para dormir"

REGLA DE VARIACIÓN INTERNA (obligatoria, el bot validará):
- Cada una de las {NUM_HISTORIAS} historias debe tener LUGAR de México DISTINTO,
  PROTAGONISTA con OFICIO distinto, y ELEMENTO IMPOSIBLE distinto.
- Ejemplo tema "morgue": velador en Veracruz / enfermero en Puebla / forense en Jalisco /
  médico en Hidalgo / guardia en Sinaloa. 5 estados, 5 oficios, 5 elementos distintos.

TÍTULO (una sola opción, sin años, sin preguntas):
- Formato: "[{NUM_HISTORIAS}] Historias de Terror {tema_elegido['titulo_tema']} | Relatos para Dormir"
- Máximo 65 caracteres.
- NO repetir títulos ya publicados: {prev}

Devuelve SOLO JSON con este esquema:
{ESQUEMA_PLAN_COMPILACION}

El campo "historias" debe tener EXACTAMENTE {NUM_HISTORIAS} objetos, todos del mismo tema, con lugar/protagonista/elemento_imposible distintos entre sí.
"""

    for intento in range(4):
        try:
            txt = llm(prompt, temperature=0.9, max_tokens=2200, json_mode=True)
            plan = parsear_json(txt)
            if not isinstance(plan.get("historias"), list) or len(plan["historias"]) < NUM_HISTORIAS:
                raise ValueError("faltan historias")
            if not plan.get("titulo_compilacion") or titulo_largo_ya_publicado(plan["titulo_compilacion"]):
                raise ValueError("título inválido/repetido")

            hs = plan["historias"][:NUM_HISTORIAS]
            lugares = [h.get("lugar", "") for h in hs]
            protas  = [h.get("protagonista", "") for h in hs]
            elems   = [h.get("elemento_imposible", "") for h in hs]
            if len(set(lugares)) < NUM_HISTORIAS - 1:
                raise ValueError(f"lugares repetidos: {lugares}")
            if len(set(protas)) < max(2, NUM_HISTORIAS - 2):
                raise ValueError(f"protagonistas poco variados: {protas}")
            if len(set(elems)) < NUM_HISTORIAS - 1:
                raise ValueError(f"elementos repetidos: {elems}")
            return plan
        except Exception as e:
            print(f"⚠️ Plan intento {intento+1}/4: {e}"); time.sleep(4)
    raise RuntimeError("No se pudo generar plan de compilación")

def limpiar_texto_narracion(t):
    t = re.sub(r"[\U00010000-\U0010ffff]", " ", t)
    t = re.sub(r"(?im)^\s*(cap[ií]tulo|parte|historia)\s*\d+.*$", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"[*_#>`~]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def generar_historia(idx, hist_spec, usados_2014, usados_333, reducir=False):
    usar_2014 = idx % 3 == 0 and not usados_2014
    usar_333  = idx % 2 == 0 and not usados_333
    anio_hint = "Puedes mencionar 2014 UNA sola vez." if usar_2014 else "NO uses el año 2014."
    hora_hint = "Puedes mencionar '3:33 AM' UNA vez." if usar_333 else "NO uses '3:33 AM'."
    pal_objetivo = int(PALABRAS_POR_HISTORIA * (0.8 if reducir else 1.0))

    prompt = f"""HISTORIA {idx+1}/{NUM_HISTORIAS} — Compilación de terror mexicano para dormir.

TÍTULO INTERNO: {hist_spec.get('titulo_interno', 'Historia ' + str(idx+1))}
TEMA: {hist_spec.get('tema', '')}
LUGAR: {hist_spec.get('lugar', 'México')}, México
PROTAGONISTA: {hist_spec.get('protagonista', 'velador')}
ELEMENTO IMPOSIBLE: {hist_spec.get('elemento_imposible', 'detalle')}
ÁNGULO: {hist_spec.get('resumen', '')}

REGLAS ESTRICTAS:
- EXACTAMENTE {pal_objetivo} palabras (± 100). Español mexicano natural.
- Primera persona, narrador = {hist_spec.get('protagonista', 'velador')}.
- Terror CONCRETO, mostrando, no contando.
- Ambiente nocturno, para escuchar en la cama con audífonos o TV.
- Cierre con gancho: última frase debe dejar mal cuerpo.
- {anio_hint}
- {hora_hint}
- NO uses "de repente" ni frases de relleno.
- SOLO texto, sin títulos, sin marcas, sin markdown.
- REGLA DE ORO: 100% nueva. NO reutilices frases, personajes ni escenarios de videos anteriores.

Historia completa:"""

    for intento in range(3):
        t = llm(prompt, temperature=0.88, max_tokens=2200)
        if not t: continue
        t = limpiar_texto_narracion(t)
        if len(t.split()) >= pal_objetivo * 0.7:
            return {"texto": t, "usar_2014": usar_2014, "usar_333": usar_333}
    raise RuntimeError(f"Historia {idx+1} falló")

# ================= SEGMENTOS / AUDIO =================
def dividir_en_segmentos(texto, max_palabras=SEG_MAX_PALABRAS):
    oraciones = [o.strip() for o in re.split(r"(?<=[.!?…])\s+", texto) if o.strip()]
    if not oraciones: return [texto]
    segs, actual, cuenta = [], [], 0
    for o in oraciones:
        n = len(o.split())
        if cuenta + n > max_palabras and actual:
            segs.append(" ".join(actual)); actual, cuenta = [o], n
        else:
            actual.append(o); cuenta += n
    if actual: segs.append(" ".join(actual))
    if len(segs) > 1 and len(segs[-1].split()) < 12: segs[-2] += " " + segs.pop()
    return segs

def crear_segmentos(historias_texto):
    segs = []
    n_hist = len(historias_texto)
    for hi, txt in enumerate(historias_texto):
        partes = dividir_en_segmentos(txt)
        for k, p in enumerate(partes):
            pos_global = (hi + k / max(len(partes), 1)) / n_hist
            etapa = ("apertura" if pos_global < 0.10 else
                     "tension" if pos_global < 0.45 else
                     "destino" if pos_global < 0.70 else
                     "climax" if pos_global < 0.92 else "resolucion")
            segs.append({"historia": hi, "texto": p, "hist_ini": k == 0,
                         "cap_ini": k == 0, "etapa": etapa})
    return segs

def duracion_audio(ruta):
    a = AudioFileClip(ruta); d = a.duration; a.close(); return d

def generar_audio(texto, nombre, etapa):
    limpio = re.sub(r'[{}[\]"]', " ", texto); limpio = re.sub(r"\s+", " ", limpio).strip()
    if len(limpio) < 10: return None
    ruta = f"temp_audio_{nombre}.mp3"
    rate = RATE_ETAPA.get(etapa, "+2%"); pitch = VOZ_CANAL.get("tono", "-4Hz")
    voces = [VOZ_CANAL["voz"]] + [v for v in ["es-MX-JorgeNeural", "es-ES-AlvaroNeural", "es-CO-GonzaloNeural", "es-US-AlonsoNeural"] if v != VOZ_CANAL["voz"]]
    for voz in voces:
        for intento in range(2):
            async def _go():
                communicate = edge_tts.Communicate(limpio, voz, rate=rate, pitch=pitch)
                await communicate.save(ruta)
            try:
                asyncio.run(_go())
                if os.path.exists(ruta) and os.path.getsize(ruta) > 500: return ruta
            except Exception: time.sleep(2)
    try:
        from gtts import gTTS
        gTTS(text=limpio, lang="es", slow=False).save(ruta)
        if os.path.exists(ruta) and os.path.getsize(ruta) > 500: return ruta
    except Exception: pass
    return None

def sintetizar(segs):
    ok = []
    for i, s in enumerate(segs):
        ruta = generar_audio(s["texto"], s.get("id", i), s["etapa"])
        if not ruta:
            print(f"⚠️ Seg {i} sin audio"); continue
        s["audio"] = ruta
        s["dur_audio"] = duracion_audio(ruta)
        ok.append(s); time.sleep(0.2)
    if len(ok) < len(segs) * 0.9: raise RuntimeError("Faltan audios")
    return ok

def construir_timeline(segs):
    t = 0.0
    for s in segs:
        s["inicio"] = t
        s["dur"] = s["dur_audio"] + PAUSA_ETAPA.get(s["etapa"], 0.6)
        t += s["dur"]
    return t

# ================= PEXELS / RENDER =================
POOL, USADOS = [], set()

def pexels_get(url, params, intentos=3):
    for i in range(intentos):
        try:
            r = requests.get(url, headers={"Authorization": PEXELS_API_KEY}, params=params, timeout=25)
            if r.status_code == 200: time.sleep(0.5); return r.json()
            if r.status_code == 429: time.sleep(25 * (i + 1))
        except Exception: time.sleep(3)
    return None

def buscar_fotos(query, cantidad):
    for pagina in (random.randint(1, 2), 1):
        data = pexels_get("https://api.pexels.com/v1/search",
                          {"query": query, "orientation": "landscape", "size": "large",
                           "per_page": 15, "page": pagina})
        fotos = [f["src"]["large2x"] for f in (data or {}).get("photos", [])]
        random.shuffle(fotos); fotos = [u for u in fotos if u not in USADOS]
        if fotos: return fotos[:cantidad]
    return []

def buscar_video(query):
    data = pexels_get("https://api.pexels.com/videos/search",
                      {"query": query, "orientation": "landscape", "size": "medium", "per_page": 10})
    vids = (data or {}).get("videos", []); random.shuffle(vids)
    for v in vids:
        if v["id"] in USADOS or v.get("duration", 0) < 5: continue
        archivos = [f for f in v.get("video_files", [])
                    if f.get("file_type") == "video/mp4" and f.get("width") and 1280 <= f["width"] <= 1920]
        if archivos: return v["id"], min(archivos, key=lambda x: abs(x["width"] - 1920))["link"]
    return None

def video_valido(ruta):
    try: c = VideoFileClip(ruta, audio=False); ok = (c.duration or 0) > 2; c.close(); return ok
    except Exception: return False

def fallback_consultas(tema, etapa):
    visuales = tema.get("visuales", []) if isinstance(tema, dict) else []
    return ESCENAS_FALLBACK.get(etapa, ESCENAS_FALLBACK["tension"]) + visuales

def planificar_consultas(segs, tema):
    out = [None] * len(segs)
    for ini in range(0, len(segs), 15):
        lote = segs[ini:ini + 15]
        listado = "\n".join(f"{j+1}. {s['texto'][:230]}" for j, s in enumerate(lote))
        prompt = (f"Director de fotografía de terror. Devuelve 1 consulta corta EN INGLÉS "
                  f"(2-5 palabras) por fragmento. Tema: {tema.get('tema', 'terror mexicano')}. "
                  f"Fragmentos:\n{listado}\n"
                  f'SOLO JSON: {{"consultas": ["..."]}} con {len(lote)} elementos.')
        lista = []
        try: lista = parsear_json(llm(prompt, 0.4, 700, json_mode=True)).get("consultas", [])
        except Exception: pass
        for j, s in enumerate(lote):
            q = lista[j] if j < len(lista) and isinstance(lista[j], str) else ""
            q = " ".join(re.sub(r"[^a-zA-Z ]", " ", q).split()[:5])
            if len(q) < 6:
                fb = fallback_consultas(tema, s["etapa"]); q = random.choice(fb) if fb else "dark hallway night"
            out[ini + j] = q
    return out

def obtener_medios(idx, etapa, query, n, tema):
    medios = []
    if USAR_VIDEOS and random.random() < PROB_VIDEO.get(etapa, 0.5):
        r = buscar_video(query)
        if r:
            vid, url = r; ruta = f"temp_vid_{idx}.mp4"
            if descargar(url, ruta, 70 * 1024 * 1024) and video_valido(ruta):
                USADOS.add(vid); medios.append({"tipo": "video", "path": ruta})
    faltan = n - len(medios)
    if faltan > 0:
        urls = buscar_fotos(query, faltan)
        if len(urls) < faltan:
            for q in random.sample(fallback_consultas(tema, etapa), min(2, len(fallback_consultas(tema, etapa)))):
                urls += [u for u in buscar_fotos(q, faltan - len(urls)) if u not in urls]
        for k, u in enumerate(urls[:faltan]):
            ruta = f"temp_img_{idx}_{k}.jpg"
            if descargar(u, ruta, 15 * 1024 * 1024):
                USADOS.add(u); medios.append({"tipo": "img", "path": ruta})
    while len(medios) < n and POOL: medios.append(dict(random.choice(POOL)))
    for m in medios:
        if m not in POOL: POOL.append(m)
    if not medios: raise RuntimeError("Sin media")
    return medios

_VIG = {}
def vignette(size, base=1.0, fuerza=0.55):
    k = (size, base)
    if k not in _VIG:
        w, h = size; y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
        d = np.clip(np.sqrt(x ** 2 + y ** 2) / 1.414, 0, 1)
        _VIG[k] = ((1 - fuerza * d ** 2.2) * base).astype(np.float32)[..., None]
    return _VIG[k]

def grade(img, etapa):
    img = ImageEnhance.Color(img).enhance(0.82)
    img = ImageEnhance.Contrast(img).enhance({"climax": 1.3, "apertura": 1.1}.get(etapa, 1.15))
    img = ImageEnhance.Brightness(img).enhance({"apertura": 0.8, "climax": 0.95}.get(etapa, 0.88))
    return Image.blend(img, Image.new("RGB", img.size, (8, 24, 40)), 0.10)

class RenderEscenas:
    def __init__(self, escenas, size, total, textos_overlay=None):
        self.esc, self.size, self.total = escenas, size, total
        self.starts = [e["inicio"] for e in escenas]
        self._ikey = self._img = self._vpath = self._vid = None
        self.vig_vid = vignette(size, 0.85)
        # textos_overlay: dict {inicio: (texto, dur)}
        self.textos = textos_overlay or {}
        self._font = None
    def cerrar(self):
        if self._vid is not None:
            try: self._vid.close()
            except Exception: pass
    def _base(self, e):
        key = (e["path"], e["etapa"])
        if self._ikey != key:
            sz = (int(self.size[0] * 1.2), int(self.size[1] * 1.2))
            im = ImageOps.fit(Image.open(e["path"]).convert("RGB"), sz, Image.LANCZOS)
            arr = np.asarray(grade(im, e["etapa"]), dtype=np.float32) * vignette(sz, 1.0)
            self._img, self._ikey = Image.fromarray(arr.astype(np.uint8)), key
        return self._img
    def _frame_img(self, e, lt):
        base = self._base(e); bw, bh = base.size
        p = min(max(lt / e["dur"], 0), 1) if e["dur"] > 0 else 0
        if not e["zin"]: p = 1 - p
        cw = bw / (1 + 0.2 * p); ch = cw * bh / bw
        mx, my = bw - cw, bh - ch
        x0 = min(max(mx / 2 + e["ax"] * mx / 2 * 0.8, 0), mx)
        y0 = min(max(my / 2 + e["ay"] * my / 2 * 0.8, 0), my)
        return np.asarray(base.resize(self.size, Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)))
    def _frame_video(self, e, lt):
        if self._vpath != e["path"]:
            self.cerrar(); self._vid, self._vpath = VideoFileClip(e["path"], audio=False), e["path"]
        v = self._vid; d = v.duration or 1
        off = e["off"] * max(0, d - e["dur"])
        tt = max(0, min((off + lt) % d, d - 0.05))
        im = ImageOps.fit(Image.fromarray(v.get_frame(tt)), self.size, Image.BILINEAR)
        return (np.asarray(im, dtype=np.float32) * self.vig_vid).astype(np.uint8)
    def _get_font(self, size_px):
        try:
            return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size_px)
        except Exception:
            return ImageFont.load_default()
    def _dibujar_texto(self, frame_arr, texto):
        """Dibuja texto grande centrado abajo con stroke negro."""
        if not texto.strip(): return frame_arr
        img = Image.fromarray(frame_arr); draw = ImageDraw.Draw(img)
        w, h = img.size
        font_size = max(50, int(w * 0.065))
        font = self._get_font(font_size)
        # dividir en líneas
        palabras = texto.upper().split()
        lineas, actual = [], ""
        for p in palabras:
            prueba = (actual + " " + p).strip()
            bb = font.getbbox(prueba)
            if bb[2] - bb[0] > w * 0.85 and actual:
                lineas.append(actual); actual = p
            else:
                actual = prueba
        if actual: lineas.append(actual)
        lineas = lineas[:4]
        alto_bloque = len(lineas) * (font_size + 16)
        y = h - alto_bloque - int(h * 0.10)
        for l in lineas:
            bb = font.getbbox(l); tw = bb[2] - bb[0]
            x = (w - tw) // 2
            # stroke grueso
            for dx in range(-4, 5):
                for dy in range(-4, 5):
                    if dx == 0 and dy == 0: continue
                    draw.text((x + dx, y + dy), l, font=font, fill=(0, 0, 0))
            draw.text((x, y), l, font=font, fill=(255, 255, 255))
            y += font_size + 16
        return np.asarray(img)
    def frame(self, t):
        i = max(0, bisect.bisect_right(self.starts, t) - 1)
        e = self.esc[i]; lt = t - e["inicio"]
        fr = self._frame_video(e, lt) if e["tipo"] == "video" else self._frame_img(e, lt)
        # textos overlay (para shorts con texto quemado)
        if self.textos:
            for start, (txt, dur) in self.textos.items():
                if start <= t < start + dur:
                    fr = self._dibujar_texto(fr, txt); break
        f = 1.0
        if e.get("fade") and lt < 0.6: f = lt / 0.6
        if t > self.total - 1.5: f = min(f, max(0.0, (self.total - t) / 1.5))
        if f < 1.0: fr = (fr.astype(np.float32) * f).astype(np.uint8)
        return fr

def construir_escenas(segs):
    esc = []
    for s in segs:
        m = s["medios"]; d = s["dur"] / len(m)
        for k, med in enumerate(m):
            esc.append({"tipo": med["tipo"], "path": med["path"],
                        "inicio": s["inicio"] + k * d, "dur": d, "etapa": s["etapa"],
                        "fade": bool(k == 0 and s.get("cap_ini")),
                        "off": random.random(), "zin": random.random() < 0.6,
                        "ax": random.uniform(-1, 1), "ay": random.uniform(-1, 1)})
    return esc

def mezclar_audio(segs, total, fondo, extras=()):
    clips = [AudioFileClip(s["audio"]).set_start(s["inicio"]) for s in segs] + list(extras)
    narr = CompositeAudioClip(clips); capas = [narr]
    if fondo and os.path.exists(fondo):
        try:
            bg = AudioFileClip(fondo)
            if bg.duration < total:
                bg = concatenate_audioclips([bg] * (int(total / bg.duration) + 1))
            capas.append(bg.subclip(0, total).volumex(VOL_FONDO).audio_fadein(3).audio_fadeout(4))
        except Exception: pass
    return CompositeAudioClip(capas).set_duration(total), clips

def generar_overlay_disclosure(size=(W, H)):
    img = Image.new("RGBA", size, (0, 0, 0, 0)); draw = ImageDraw.Draw(img)
    texto = "CONTENIDO CON ASISTENCIA DE IA"
    try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except Exception: font = ImageFont.load_default()
    bb = draw.textbbox((0, 0), texto, font=font); ancho = bb[2] - bb[0]
    x = (size[0] - ancho) // 2; y = size[1] - 100
    draw.rectangle([x - 20, y - 10, x + ancho + 20, y + 45], fill=(0, 0, 0, 180))
    draw.text((x, y), texto, font=font, fill=(255, 220, 0, 255))
    ruta = "temp_overlay_ia.png"; img.save(ruta); return ruta

def renderizar(escenas, total, audio, size, salida, sufijo="", textos_overlay=None):
    if sufijo and salida.endswith(".mp4"):
        salida = salida[:-4] + sufijo + ".mp4"
    overlay_ia = generar_overlay_disclosure(size=(size[0], size[1]))
    if overlay_ia and os.path.exists(overlay_ia) and escenas and escenas[0]["tipo"] == "img":
        try:
            base = Image.open(escenas[0]["path"]).convert("RGBA")
            ovl = Image.open(overlay_ia).resize((size[0], size[1]))
            base.alpha_composite(ovl, (0, 0))
            ruta_ovl = escenas[0]["path"].replace(".jpg", "_ia.jpg")
            base.convert("RGB").save(ruta_ovl, "JPEG", quality=92)
            escenas[0]["path"] = ruta_ovl
        except Exception: pass
    render = RenderEscenas(escenas, size, total, textos_overlay=textos_overlay)
    video = VideoClip(render.frame, duration=total).set_audio(audio)
    video.write_videofile(salida, fps=FPS, codec="libx264", audio_codec="aac",
                          audio_bitrate="160k", threads=4, preset="veryfast",
                          temp_audiofile="temp_audio_final.m4a",
                          ffmpeg_params=["-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
                          logger=None)
    render.cerrar(); video.close()
    return salida

# ================= MINIATURAS =================
def obtener_fuente(size, font_idx=0):
    os.makedirs("fonts", exist_ok=True)
    url = FONT_URLS[font_idx % len(FONT_URLS)]
    ruta = f"fonts/font_{font_idx}.ttf"
    if not os.path.exists(ruta):
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200 and len(r.content) > 20000:
                with open(ruta, "wb") as f: f.write(r.content)
        except Exception: pass
    for p in [ruta, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        try: return ImageFont.truetype(p, size)
        except Exception: continue
    return ImageFont.load_default()

def buscar_rostro_terror_pexels(query_base=""):
    if not PEXELS_API_KEY: return None
    queries = ["terrified man face dark", "scared woman portrait dark", "horrified man face closeup", "shocked face dark horror"]
    if query_base: queries = [query_base + " scared face dark"] + queries
    random.shuffle(queries)
    for q in queries[:4]:
        try:
            data = pexels_get("https://api.pexels.com/v1/search",
                              {"query": q, "orientation": "portrait", "size": "large", "per_page": 8, "page": 1})
            fotos = (data or {}).get("photos", [])
            if not fotos: continue
            candidatas = [f for f in fotos if f["src"]["large2x"] not in USADOS and f.get("width", 0) > 1000]
            if not candidatas: continue
            foto = random.choice(candidatas[:4]); url = foto["src"]["large2x"]
            ruta = f"temp_thumb_rostro_{random.randint(1000, 9999)}.jpg"
            if descargar(url, ruta, 15 * 1024 * 1024): USADOS.add(url); return ruta
        except Exception: pass
    return None

def buscar_escena_terror_pexels(query_base=""):
    if not PEXELS_API_KEY: return None
    queries = ["abandoned house dark night", "creepy hallway dark", "dark forest fog", "cemetery night fog"]
    if query_base: queries = [query_base + " dark night", "creepy house dark"] + queries
    random.shuffle(queries)
    for q in queries[:4]:
        try:
            data = pexels_get("https://api.pexels.com/v1/search",
                              {"query": q, "orientation": "landscape", "size": "large", "per_page": 8, "page": 1})
            fotos = (data or {}).get("photos", [])
            if not fotos: continue
            candidatas = [f for f in fotos if f["src"]["large2x"] not in USADOS]
            if not candidatas: continue
            foto = random.choice(candidatas[:4]); url = foto["src"]["large2x"]
            ruta = f"temp_thumb_escena_{random.randint(1000, 9999)}.jpg"
            if descargar(url, ruta, 15 * 1024 * 1024): USADOS.add(url); return ruta
        except Exception: pass
    return None

def dividir_lineas(palabras):
    if len(palabras) <= 2: return palabras[:]
    mejor = None
    for i in range(1, len(palabras)):
        a, b = " ".join(palabras[:i]), " ".join(palabras[i:])
        m = max(len(a), len(b))
        if mejor is None or m < mejor[0]: mejor = (m, [a, b])
    return mejor[1]

def crear_miniatura(img_rostro_path, texto, salida, tema_slug, forzar_layout=None):
    """Miniatura con color por tema (regla élite v11)."""
    TW, TH = 1280, 720
    layout = forzar_layout if forzar_layout else random.choice([1, 2])
    font_idx = 0  # MISMA fuente siempre (regla élite)
    color_acento = color_por_tema(tema_slug)
    try:
        if img_rostro_path and os.path.exists(img_rostro_path):
            img = Image.open(img_rostro_path).convert("RGB")
            img = ImageOps.fit(img, (TW, TH), Image.LANCZOS)
        else:
            img = Image.new("RGB", (TW, TH), (8, 10, 20))
            for y in range(TH):
                c = (int(5 + 20 * y / TH), int(10 + 25 * y / TH), int(20 + 35 * y / TH))
                ImageDraw.Draw(img).line([(0, y), (TW, y)], fill=c)
        img = ImageEnhance.Contrast(img).enhance(1.35)
        img = ImageEnhance.Color(img).enhance(1.25)
        img = ImageEnhance.Sharpness(img).enhance(2.3)
        img = ImageEnhance.Brightness(img).enhance(1.15)

        grad = Image.new("L", (TW, TH), 0); gd = ImageDraw.Draw(grad)
        if layout == 1:
            for x in range(TW): gd.line([(x, 0), (x, TH)], fill=int(200 * max(0, min(1, (x / TW - 0.40) / 0.60))))
        else:
            for x in range(TW): gd.line([(x, 0), (x, TH)], fill=int(200 * max(0, min(1, ((TW - x) / TW - 0.40) / 0.60))))
        img = Image.composite(Image.new("RGB", (TW, TH), (0, 0, 0)), img, grad)
        arr = np.asarray(img, dtype=np.float32) * vignette((TW, TH), 1.0, 0.25)
        img = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")

        palabras = texto.upper().split()[:3]
        lineas = dividir_lineas(palabras)
        if layout == 1: x_inicio, max_w = int(TW * 0.55), TW - int(TW * 0.55) - 40
        else: x_inicio, max_w = 40, int(TW * 0.45) - 40

        size_final = 80
        for size in range(180, 70, -8):
            font = obtener_fuente(size, font_idx)
            cajas = [font.getbbox(l) for l in lineas]
            ancho_max = max(b[2] - b[0] for b in cajas)
            alto_total = sum(b[3] - b[1] for b in cajas) + 22 * (len(lineas) - 1)
            if ancho_max <= max_w and alto_total <= int(TH * 0.75): size_final = size; break

        font = obtener_fuente(size_final, font_idx)
        cajas = [font.getbbox(l) for l in lineas]
        alto_total = sum(b[3] - b[1] for b in cajas) + 22 * (len(lineas) - 1)
        y = (TH - alto_total) // 2
        pos_lineas = []
        for l, b in zip(lineas, cajas):
            ancho_l = b[2] - b[0]; x = x_inicio + (max_w - ancho_l) // 2
            pos_lineas.append((l, x, y - b[1])); y += (b[3] - b[1]) + 22

        overlay_bg = Image.new("RGBA", (TW, TH), (0, 0, 0, 0)); bg_draw = ImageDraw.Draw(overlay_bg)
        for l, x, yy in pos_lineas:
            bb = font.getbbox(l)
            bg_draw.rectangle([x - 15, yy - 10, x + (bb[2] - bb[0]) + 15, yy + (bb[3] - bb[1]) + 10], fill=(0, 0, 0, 160))
        img = Image.alpha_composite(img, overlay_bg)

        glow = Image.new("RGBA", (TW, TH), (0, 0, 0, 0)); gdraw = ImageDraw.Draw(glow)
        for l, x, yy in pos_lineas:
            gdraw.text((x, yy), l, font=font, fill=color_acento + (255,), stroke_width=14, stroke_fill=color_acento + (255,))
        img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(24)))

        draw = ImageDraw.Draw(img); borde = max(8, size_final // 14)
        for i, (l, x, yy) in enumerate(pos_lineas):
            fill = color_acento if i == len(pos_lineas) - 1 else (255, 255, 255)
            draw.text((x, yy), l, font=font, fill=fill + (255,), stroke_width=borde, stroke_fill=(0, 0, 0, 255))

        rgb = img.convert("RGB")
        for q in (92, 87, 82, 76, 70):
            rgb.save(salida, "JPEG", quality=q, optimize=True)
            if os.path.getsize(salida) < 1_900_000: break
        print(f"✅ Miniatura [tema {tema_slug}] [color {color_acento}]")
        return True
    except Exception as e:
        print(f"❌ Error miniatura: {e}"); return False

# ================= SEO / TAGS / DESCRIPCIÓN =================
def _ascii_tag_yt(t):
    nfd = unicodedata.normalize('NFD', str(t))
    sin_acentos = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
    limpio = re.sub(r'[^a-z0-9 ]', '', sin_acentos.lower())
    return re.sub(r'\s+', ' ', limpio).strip()

def _sanitizar_tags(tags, max_tags=45, max_chars_tag=50, max_words=6):
    limpios, vistos = [], set()
    for t in tags or []:
        if not isinstance(t, str): continue
        t = _ascii_tag_yt(t)
        if not t or t in vistos or len(t) < 3: continue
        if len(t.split()) > max_words: t = " ".join(t.split()[:max_words])
        vistos.add(t); limpios.append(t)
        if len(limpios) >= max_tags: break
    random.shuffle(limpios); return limpios

def construir_tags(plan, tema):
    tags = list(KEYWORDS_GENERALES)
    nombre = _ascii_tag_yt(tema["tema"].replace("_", " "))
    tags.append(tema["keyword_tema"])
    tags.append(f"{tema['keyword_tema']} para dormir")
    tags.extend(tema.get("keywords", []))
    tags += [f"historias de terror {nombre}",
             f"relatos de {nombre} para dormir",
             f"testimonios de {nombre}"]
    tags.extend(plan.get("tags_extra", [])[:15])
    return _sanitizar_tags(tags, max_tags=45, max_chars_tag=50, max_words=6)

def construir_descripcion(plan, tema, caps_ts):
    kw_principal = KEYWORD_PRIMARIA
    kw_tema = tema["keyword_tema"]
    gancho = plan.get("descripcion_gancho", "").strip() or f"{NUM_HISTORIAS} historias nuevas de {kw_tema}."
    primeras = f"{kw_principal.capitalize()} | {kw_tema.capitalize()}\n{gancho}"
    capitulos = "\n".join(f"{ts} {t}" for ts, t in caps_ts)
    partes = [
        primeras,
        f"🔔 Suscríbete para más historias de terror: {CANAL_LINK}?sub_confirmation=1",
        f"⏰ CAPÍTULOS\n{capitulos}",
        f"📖 Tema de esta compilación: {kw_tema}",
        "🌙 Ideal para escuchar antes de dormir, en la cama o en la TV.",
        f"📱 Facebook: {FACEBOOK_LINK}",
        "🔎 Búsquedas relacionadas: " + ", ".join([kw_tema, kw_principal] + KEYWORDS_GENERALES[:6]),
    ]
    if ACTIVAR_DISCLOSURE_IA: partes.append(DISCLOSURE_TEXT.strip())
    partes.append(HASHTAGS_FIJOS)
    return "\n\n".join(p for p in partes if p and p.strip())[:4900]

def generar_srt(segs, ruta):
    def ts(x):
        h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
        return f"{h:02d}:{m:02d}:{int(s):02d},{int((s - int(s)) * 1000):03d}"
    lineas, n = [], 1
    for s in segs:
        pal = s["texto"].split()
        if not pal: continue
        t = s["inicio"]
        for i in range(0, len(pal), 9):
            tr = pal[i:i + 9]; d = s["dur_audio"] * len(tr) / len(pal)
            lineas.append(f"{n}\n{ts(t)} --> {ts(t + d)}\n{' '.join(tr)}\n"); n, t = n + 1, t + d
    with open(ruta, "w", encoding="utf-8") as f: f.write("\n".join(lineas))
    return ruta

def generar_pregunta_comunidad(plan, n_hist):
    if plan.get("pregunta_comentario"): return plan["pregunta_comentario"]
    return random.choice([
        f"¿Cuál historia te dio más miedo, la 1 o la {n_hist}?",
        f"¿Cuál te dejó pensando, la 2 o la 4?",
        "¿Qué historia te costó más dormir después de escucharla?",
        "¿Cuál te gustaría que apareciera en la próxima compilación?",
    ])

# ================= SHORTS =================
def generar_short_script(historia_texto, titulo_interno, indice):
    prompt = f"""De esta historia de terror mexicano, escribe UN guion para un Short de 30-45 segundos.

HISTORIA:
\"\"\"
{historia_texto[:1500]}
\"\"\"

REGLAS:
- 80-100 palabras. Vertical.
- Gancho en los primeros 3 segundos.
- Corta ANTES del desenlace: deja al espectador con la duda.
- Al final, transición: "La historia completa está en el video."
- Título máx 55 caracteres con keyword.
- 4 hashtags relevantes.

SOLO JSON: {{"titulo": "...", "guion": "...", "hashtags": "#tag1 #tag2 #tag3 #tag4"}}"""

    for intento in range(3):
        try:
            txt = llm(prompt, temperature=0.9, max_tokens=800, json_mode=True)
            data = parsear_json(txt)
            if not data.get("guion") or len(data["guion"].split()) < 50: continue
            return data
        except Exception as e:
            print(f"⚠️ Short {indice} intento {intento+1}: {e}"); time.sleep(3)
    return None

def crear_textos_short(segs):
    """Texto quemado por segmento. Público mayor sin audio (regla élite)."""
    textos = {}
    for s in segs:
        if s["texto"].strip():
            # Recortar a ~8 palabras para que se lea
            pal = s["texto"].split()
            breve = " ".join(pal[:8]) + ("…" if len(pal) > 8 else "")
            textos[s["inicio"]] = (breve, max(1.0, s["dur"] - 0.1))
    return textos

def crear_short(guion, titulo, hashtags, fondo, idx, salida):
    print(f"   📱 Short {idx}: {len(guion.split())} palabras")
    textos = dividir_en_segmentos(guion)
    if not textos: return None

    segs = [{"texto": txt, "historia": 0,
             "etapa": "apertura" if i == 0 else ("resolucion" if i == len(textos) - 1 else "tension"),
             "id": f"sh{idx}_{i}", "cap_ini": i == 0}
            for i, txt in enumerate(textos)]
    segs = sintetizar(segs)
    if not segs: return None
    total = construir_timeline(segs)
    consultas = planificar_consultas(segs, {"tema": "short", "visuales": ["dark hallway", "shadow figure"]})
    for i, s in enumerate(segs):
        n = max(1, round(s["dur_audio"] / SEG_ESCENA))
        s["medios"] = obtener_medios(f"sh{idx}_{i}", s["etapa"], consultas[i], n,
                                     {"tema": "short", "visuales": ["dark hallway", "shadow figure"]})

    # CTA final hablado + texto
    cta_texto = "La historia completa en el video."
    cta_ruta = generar_audio(cta_texto, f"cta_{idx}", "resolucion")
    extras, total_final = [], total
    escenas = construir_escenas(segs)
    if cta_ruta:
        d = duracion_audio(cta_ruta)
        extras.append(AudioFileClip(cta_ruta).set_start(total))
        ult = escenas[-1]
        escenas.append({**ult, "inicio": total, "dur": d + 0.5, "fade": False})
        total_final = total + d + 0.5

    audio, _ = mezclar_audio(segs, total_final, fondo, extras)

    # Texto quemado grande en el video (regla élite v11)
    textos_overlay = crear_textos_short(segs)
    # Añadir CTA final como texto
    textos_overlay[total] = ("LA HISTORIA COMPLETA EN EL VIDEO", total_final - total)

    renderizar(escenas, total_final, audio, (1080, 1920), salida, textos_overlay=textos_overlay)
    return salida

# ================= PUBLICACIÓN =================
def proximo_slot(hora_cdmx):
    ahora = datetime.now(TZ)
    slot = ahora.replace(hour=hora_cdmx, minute=0, second=0, microsecond=0)
    if slot - ahora < timedelta(minutes=15): slot += timedelta(days=1)
    return slot

def utc_iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

def subir_video(youtube, ruta, titulo, descripcion, tags, publish_at=None):
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if publish_at: status.update({"privacyStatus": "private", "publishAt": publish_at})
    tags = _sanitizar_tags(tags, max_tags=45, max_chars_tag=50, max_words=6)
    body = {"snippet": {"title": titulo[:100], "description": descripcion[:5000],
                        "tags": tags, "categoryId": "24",
                        "defaultLanguage": "es", "defaultAudioLanguage": "es"},
            "status": status}
    media = MediaFileUpload(ruta, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp, reintentos = None, 0
    while resp is None:
        try:
            st, resp = req.next_chunk()
            if st: print(f"   ⬆️ {int(st.progress() * 100)}%")
        except (HttpError, ssl.SSLEOFError, ConnectionError, socket.timeout, OSError) as e:
            if isinstance(e, HttpError) and e.resp.status == 400 and "invalidTags" in str(e):
                print("⚠️ invalidTags. Reintentando con tags seguros...")
                body["snippet"]["tags"] = _sanitizar_tags(tags, max_tags=15, max_chars_tag=20, max_words=3)
                req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
                continue
            es_reintento = (isinstance(e, HttpError) and e.resp.status in (429, 500, 502, 503, 504)) or \
                           isinstance(e, (ssl.SSLEOFError, ConnectionError, socket.timeout, OSError))
            if es_reintento and reintentos < 8:
                reintentos += 1; time.sleep(2 ** reintentos); continue
            raise
    print(f"✅ Subido: https://youtu.be/{resp['id']}" + (f" (programado {publish_at})" if publish_at else ""))
    return resp["id"]

def extras_post_subida(youtube, vid, miniatura, srt, comentario, playlist_id=None, pin_comment=True):
    if miniatura and os.path.exists(miniatura):
        try:
            youtube.thumbnails().set(videoId=vid, media_body=MediaFileUpload(miniatura, mimetype="image/jpeg")).execute()
            print("✅ Miniatura subida")
        except Exception as e: print(f"⚠️ Miniatura: {e}")
    if srt and os.path.exists(srt):
        try:
            youtube.captions().insert(part="snippet",
                body={"snippet": {"videoId": vid, "language": "es", "name": "Español", "isDraft": False}},
                media_body=MediaFileUpload(srt, mimetype="application/octet-stream")).execute()
            print("✅ Subtítulos subidos")
        except Exception as e: print(f"⚠️ Subtítulos: {e}")
    if playlist_id:
        try:
            youtube.playlistItems().insert(part="snippet",
                body={"snippet": {"playlistId": playlist_id,
                                  "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            print(f"✅ Añadido a playlist {playlist_id}")
        except Exception as e: print(f"⚠️ Playlist: {e}")
    if comentario:
        try:
            r = youtube.commentThreads().insert(part="snippet",
                body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": comentario}}}}).execute()
            if pin_comment:
                comment_id = r["snippet"]["topLevelComment"]["id"]
                # Fijar comentario (requiere scope de moderación; si falla, no rompe)
                try:
                    youtube.comments().setModerationStatus(
                        id=comment_id, moderationStatus="published", banAuthor=False).execute()
                except Exception: pass
            print("✅ Comentario publicado")
        except Exception as e: print(f"⚠️ Comentario: {e}")

# ================= MAIN =================
def buscar_archivo(nombre):
    for root, _, files in os.walk("."):
        if "/." in root or "\\." in root: continue
        if nombre in files: return os.path.join(root, nombre)
    return None

def seleccionar_fondo(estado):
    ultimos = estado["ultimos_fondos"]
    disp = [f for f in FONDOS_DISPONIBLES if f not in ultimos[-3:]] or FONDOS_DISPONIBLES[:]
    random.shuffle(disp)
    for f in disp + FONDOS_DISPONIBLES:
        ruta = buscar_archivo(f)
        if ruta:
            estado["ultimos_fondos"] = (ultimos + [f])[-10:]
            print(f"🎵 Fondo: {ruta}"); return ruta
    return None

def limpiar_temporales():
    for f in os.listdir("."):
        if f.startswith("temp_") or f in ("video_final.mp4", "miniatura.jpg", "subtitulos.srt"):
            try: os.remove(f)
            except OSError: pass

def verificar_envs():
    faltan = [v for v in ("DEEPSEEK_API_KEY", "PEXELS_API_KEY", "YOUTUBE_USER_TOKEN") if not os.getenv(v)]
    if faltan: print(f"❌ Faltan variables: {', '.join(faltan)}"); sys.exit(1)
    yt = crear_cliente_youtube()
    if yt is None: sys.exit(1)
    return yt

def generar_comentario(plan, tema):
    preg = generar_pregunta_comunidad(plan, NUM_HISTORIAS)
    return (f"📖 Compilación de terror mexicano para dormir.\n\n"
            f"{preg}\n\n"
            f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1\n\n"
            f"— El equipo de Sombras 🌙")

def revisar_retencion_48h(youtube, estado):
    """Si el último video tiene 2+ días, consulta Analytics y avisa."""
    ultimo_id = estado.get("ultimo_video_id")
    ultima_fecha = estado.get("ultima_fecha_largo")
    if not ultimo_id or not ultima_fecha: return
    try:
        dias = (datetime.now(TZ) - datetime.fromisoformat(ultima_fecha)).days
    except Exception: return
    if dias < 2: return
    print(f"📊 Analizando retención del video anterior ({dias} días)...")
    r = analizar_retencion(youtube, ultimo_id)
    if not r:
        print("ℹ️ No hay datos de Analytics (scope yt-analytics.readonly requerido)."); return
    peor_min, peor_ret = r
    print(f"   Peor punto: {peor_min}% del video con retención {peor_ret}%")
    estado["ultimo_diagnostico"] = {"peor_min_pct": peor_min, "peor_ret_pct": peor_ret,
                                     "fecha": datetime.now(TZ).isoformat(),
                                     "video_id": ultimo_id}
    if peor_ret < 30:
        estado["reducir_historias"] = True
        print("⚠️ Retención < 30%: próxima compilación acortará historias.")
    else:
        estado["reducir_historias"] = False

def ejecutar_compilacion(youtube, estado):
    global VOZ_CANAL

    print("=" * 70)
    print(f"👻 SOMBRAS v11 — COMPILACIÓN DE {NUM_HISTORIAS} HISTORIAS")
    print(f"📅 {datetime.now(TZ):%Y-%m-%d %H:%M} | 📺 Para dormir | 🔄 Ciclo {CICLO_DIAS} días")
    print("=" * 70)

    # Actualizar descripción del canal (una vez)
    actualizar_descripcion_canal(youtube)

    # Revisar retención 48h antes
    revisar_retencion_48h(youtube, estado)

    VOZ_CANAL = random.choice(VOCES_ROTACION)
    VOZ_CANAL = {"voz": VOZ_CANAL["voz"], "tono": f"{random.randint(-5, 2)}Hz", "rate": "+2%"}

    # TEMA ÚNICO
    tema_elegido = elegir_tema_compilacion(estado)
    print(f"🎭 Tema: {tema_elegido['tema']} | keyword: {tema_elegido['keyword_tema']}")

    plan = generar_plan_compilacion(tema_elegido, estado)
    print(f"📌 Título: {plan['titulo_compilacion']}")

    reducir = estado.get("reducir_historias", False)
    if reducir: print("⚠️ Modo reducción activo (retención baja en video anterior)")

    historias_data = []
    usados_2014, usados_333 = False, False
    for i, hist in enumerate(plan["historias"][:NUM_HISTORIAS]):
        print(f"   ✍️ Historia {i+1}/{NUM_HISTORIAS}: {hist.get('titulo_interno', '')}")
        d = generar_historia(i, hist, usados_2014, usados_333, reducir=reducir)
        usados_2014 = usados_2014 or d["usar_2014"]
        usados_333 = usados_333 or d["usar_333"]
        historias_data.append(d["texto"]); time.sleep(1)

    total_pal = sum(len(h.split()) for h in historias_data)
    print(f"🧩 {total_pal} palabras totales")

    segs = crear_segmentos(historias_data)
    print("🎙️ Sintetizando audio...")
    segs = sintetizar(segs)
    total = construir_timeline(segs)
    print(f"⏱️ Duración: {total / 60:.1f} min")

    intentos = 0
    while total < DURACION_MINIMA_SEG and intentos < 2:
        intentos += 1
        print(f"⚠️ {total/60:.1f} min < mínimo. Expansión {intentos}/2...")
        base = historias_data[-1]
        prompt_exp = f"Añade 400 palabras a esta historia de terror, mismo tono y narrador, con giro perturbador final. SOLO texto nuevo:\n\n{base[-800:]}"
        extra = llm(prompt_exp, temperature=0.85, max_tokens=1200)
        if extra:
            extra = limpiar_texto_narracion(extra)
            idx_n = len(historias_data); historias_data.append(extra)
            nuevos = crear_segmentos([extra])
            for s in nuevos:
                s["historia"] = idx_n; s["id"] = f"exp_{idx_n}_{random.randint(0,9999)}"
            segs += sintetizar(nuevos); total = construir_timeline(segs)
            print(f"   ✅ {total/60:.1f} min")

    outro_texto = random.choice([
        "Y hasta aquí esta compilación. Si te mantuvo despierto, suscríbete. Cuéntame en comentarios cuál te dio más miedo.",
        "Esa fue la compilación de hoy. Si llegaste hasta el final, déjame un like y suscríbete. Te leo en comentarios."
    ])
    outro = [{"historia": NUM_HISTORIAS, "texto": outro_texto, "hist_ini": True, "cap_ini": True,
              "etapa": "resolucion", "id": "outro"}]
    segs += sintetizar(outro); total = construir_timeline(segs)
    print(f"⏱️ Duración final: {total/60:.1f} min")

    print("🖼️  Planificando y descargando media...")
    consultas = planificar_consultas(segs, tema_elegido)
    for i, s in enumerate(segs):
        n = max(1, round(s["dur"] / SEG_ESCENA))
        s["medios"] = obtener_medios(i, s["etapa"], consultas[i], n, tema_elegido)

    # Capítulos con keyword + lugar (regla élite v11)
    caps_ts = []
    for hi in range(len(historias_data)):
        primero = next((s for s in segs if s["historia"] == hi and s["hist_ini"]), None)
        if primero and hi < len(plan["historias"]):
            hist_spec = plan["historias"][hi]
            titulo_int = hist_spec.get("titulo_interno", f"Historia {hi+1}")
            lugar = hist_spec.get("lugar", "")
            nombre_cap = f"Historia {hi+1}: {titulo_int} | {tema_elegido['titulo_tema'].strip('de en ')} {lugar}".strip()
            caps_ts.append((fmt_ts(primero["inicio"]), nombre_cap[:80]))
    if caps_ts: caps_ts[0] = ("00:00", caps_ts[0][1])

    # SEO
    tags = construir_tags(plan, tema_elegido)
    descripcion = construir_descripcion(plan, tema_elegido, caps_ts)
    srt = generar_srt(segs, "subtitulos.srt")
    print(f"🏷️  {len(tags)} tags | descripción: {len(descripcion)} chars")

    # Miniatura con color por tema
    print("🖼️  Miniatura...")
    portada = random.choice(plan.get("palabras_portada", ["NO CONTESTES"]))[:40]
    img_thumb = buscar_rostro_terror_pexels(tema_elegido["tema"] + " scared face") or \
                buscar_escena_terror_pexels(tema_elegido["contextos"][0])
    miniatura_ok = crear_miniatura(img_thumb, portada, "miniatura.jpg", tema_elegido["tema"]) if img_thumb else \
                   crear_miniatura(None, portada, "miniatura.jpg", tema_elegido["tema"])
    miniatura = "miniatura.jpg" if miniatura_ok else None

    # Render con filename keyword
    slug = slug_filename(plan["titulo_compilacion"])
    filename = f"{slug}.mp4"
    print(f"🎬 Renderizando {filename}...")
    escenas = construir_escenas(segs)
    audio, _ = mezclar_audio(segs, total, seleccionar_fondo(estado))
    renderizar(escenas, total, audio, (W, H), filename)

    # Playlist por tema
    nombre_pl = tema_elegido["titulo_tema"].strip("de en ").title()
    playlist_id = crear_o_obtener_playlist(youtube, f"Historias de Terror {tema_elegido['titulo_tema']}")

    # Subir compilación
    slot_comp = proximo_slot(HORA_COMPILACION) if not FORCE_PUBLISH else None
    vid = subir_video(youtube, filename, plan["titulo_compilacion"], descripcion, tags,
                      utc_iso(slot_comp) if slot_comp else None)
    comentario = generar_comentario(plan, tema_elegido)
    extras_post_subida(youtube, vid, miniatura, srt, comentario, playlist_id=playlist_id)

    # Guardar estado
    estado["ultima_fecha_largo"] = datetime.now(TZ).isoformat()
    estado["ultimo_video_id"] = vid
    estado["ultimo_plan"] = plan
    estado["historias_usadas"] = (estado.get("historias_usadas", []) + [tema_elegido["tema"]])[-20:]
    guardar_tema_historial(tema_elegido["tema"], estado)
    guardar_titulo_largo(plan["titulo_compilacion"])
    estado["videos"].append({
        "id": vid, "titulo": plan["titulo_compilacion"],
        "tema": tema_elegido["tema"], "duracion_min": round(total / 60, 1),
        "fecha": datetime.now(TZ).isoformat()
    })
    estado["videos"] = estado["videos"][-60:]
    guardar_json(MUSICA_ESTADO_FILE, estado)

    # Generar 3 Shorts (uno por historia 2, 4, 1)
    if GENERAR_SHORTS:
        print("📱 Generando 3 Shorts...")
        targets = [1, 3, 0]
        targets = [t for t in targets if t < len(historias_data)][:3]
        for i, idx in enumerate(targets):
            try:
                sd = generar_short_script(historias_data[idx], plan["historias"][idx].get("titulo_interno", ""), i + 1)
                if not sd: continue
                salida_short = f"short_{i+1}.mp4"
                resultado = crear_short(sd["guion"], sd["titulo"], sd.get("hashtags", ""),
                                       seleccionar_fondo(estado), i + 1, salida_short)
                if not resultado: continue

                dia_offset = i + 1
                fecha_short = datetime.now(TZ) + timedelta(days=dia_offset)
                fecha_short = fecha_short.replace(hour=HORA_SHORT, minute=0, second=0, microsecond=0)
                if fecha_short <= datetime.now(TZ): fecha_short += timedelta(days=1)

                tags_short = _sanitizar_tags([t.strip().lstrip("#") for t in sd.get("hashtags", "").split() if t.startswith("#")] + ["shorts"])
                desc_short = (f"{sd['titulo']}\n\n"
                              f"📺 Compilación completa 👉 https://youtu.be/{vid}\n\n"
                              f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1\n\n"
                              f"{sd.get('hashtags', '')} #Shorts")
                vid_short = subir_video(youtube, salida_short,
                                        (sd["titulo"][:88] + " #Shorts"),
                                        desc_short, tags_short, utc_iso(fecha_short))
                # Comentario fijado con link a la compilación
                try:
                    youtube.commentThreads().insert(part="snippet",
                        body={"snippet": {"videoId": vid_short,
                                          "topLevelComment": {"snippet": {
                                              "textOriginal": f"📖 Compilación completa aquí: https://youtu.be/{vid}"}}}}).execute()
                    print(f"✅ Short {i+1} → comentario con link")
                except Exception as e:
                    print(f"⚠️ Comentario short {i+1}: {e}")
            except Exception as e:
                print(f"⚠️ Error short {i+1}: {e}"); traceback.print_exc()

    limpiar_temporales()
    print("🎉 Ciclo de compilación completo.")

def main():
    youtube = verificar_envs()
    limpiar_temporales()
    estado = cargar_estado()

    if FORCE_PUBLISH:
        print("⚡ FORCE_PUBLISH activo")
        ejecutar_compilacion(youtube, estado)
        return

    ultima = estado.get("ultima_fecha_largo")
    if ultima:
        dias = (datetime.now(TZ) - datetime.fromisoformat(ultima)).days
        if dias < CICLO_DIAS:
            print(f"⏸️  Días desde última: {dias}. Toca en {CICLO_DIAS - dias} días.")
            # Si hoy toca revisión de retención (2+ días), hacerla
            revisar_retencion_48h(youtube, estado)
            guardar_json(MUSICA_ESTADO_FILE, estado)
            return
    ejecutar_compilacion(youtube, estado)

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as e:
        print(f"❌ Error fatal: {e}"); traceback.print_exc(); sys.exit(1)
