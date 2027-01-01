# -*- coding: utf-8 -*-
import asyncio, bisect, hashlib, json, os, random, re, sys, time, traceback, unicodedata, ssl, socket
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
BOT_VERSION = "v16.5.2-audit"

TZ = ZoneInfo("America/Mexico_City")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL   = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
DEEPSEEK_URL     = "https://api.deepseek.com/v1/chat/completions"
PEXELS_API_KEY   = os.getenv("PEXELS_API_KEY")
try:
    YOUTUBE_USER_TOKEN = json.loads(os.getenv("YOUTUBE_USER_TOKEN") or "{}")
except json.JSONDecodeError:
    YOUTUBE_USER_TOKEN = {}  # verificar_envs() lo reporta sin tumbar el import
FACEBOOK_LINK   = "https://www.facebook.com/profile.php?id=61596659294032"
CANAL_LINK      = "https://www.youtube.com/@sombrasdemedianocheoficial"
EMAIL_CONTACTO  = os.getenv("EMAIL_CONTACTO", "sombras.contacto@gmail.com")

MUSICA_ESTADO_FILE   = "estado_musica.json"
TITULOS_LARGOS_FILE  = "titulos_largos_publicados.json"
PLAYLISTS_CACHE_FILE = "playlists_cache.json"
PENDIENTES_FILE      = "pendientes.md"
RESUMEN_FILE         = "resumen.md"

DRY_RUN            = os.getenv("DRY_RUN", "false").lower() == "true"
FORCE_PUBLISH      = os.getenv("FORCE_PUBLISH", "false").lower() == "true"
CICLO_DIAS         = int(os.getenv("CICLO_DIAS", "4"))
HORA_COMPILACION   = int(os.getenv("HORA_COMPILACION", "19"))
MINUTO_COMPILACION = int(os.getenv("MINUTO_COMPILACION", "30"))
HORA_SHORT         = int(os.getenv("HORA_SHORT", "12"))
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME", "ugnhhdmi")
CLOUDINARY_API_KEY    = os.getenv("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET", "")
MAKE_WEBHOOK_URL      = os.getenv("MAKE_WEBHOOK_URL", "")

DIAS_ANTICIPACION_LARGO = 3
DIAS_ANTICIPACION_SHORT = 4

NUM_HISTORIAS             = 5
DURACION_HISTORIA_MIN_SEG = 540  # 9:00
DURACION_HISTORIA_MAX_SEG = 660  # 11:00
DURACION_COMPILACION_MIN  = 2400 # 40:00
DURACION_COMPILACION_MAX  = 3300 # 55:00
DURACION_SHORT_MAX_SEG    = 40.0 # v16.5 hard max

SEG_MAX_PALABRAS = 55
SEG_ESCENA       = 18.0
W, H, FPS        = 1920, 1080, 24
VOL_FONDO        = 0.10
USAR_VIDEOS      = os.getenv("USAR_VIDEOS", "true").lower() == "true"
GENERAR_SHORTS   = os.getenv("GENERAR_SHORTS", "true").lower() == "true"
ACTIVAR_DISCLOSURE_IA = True

DESCRIPCION_CANAL = (
    "Compilaciones de historias de terror para dormir, cada 4 días.\n\n"
    "Terror mexicano narrado: morgues, carreteras, nahuales, brujas, pueblos y leyendas "
    "de México. Cada compilación reúne relatos compartidos por la comunidad, recreados con "
    "voz y formato editorial que cambia entre una y otra.\n\n"
    "🕯️ Nuevas compilaciones cada 4 días a las 9 PM (hora CDMX).\n"
    "📱 Facebook: " + FACEBOOK_LINK + "\n"
    "📧 Contacto: " + EMAIL_CONTACTO
)

KEYWORDS_GENERALES = [
    "historias de terror", "historias de terror para dormir",
    "relatos de terror", "relatos de terror para dormir",
    "historias de miedo", "terror mexicano", "relatos paranormales",
    "historias reales de terror", "leyendas mexicanas de terror",
    "cuentos de terror", "historias para dormir", "terror en español",
]
KEYWORD_PRIMARIA = "historias de terror para dormir"
HASHTAGS_FIJOS   = "#HistoriasDeTerror #RelatosDeTerror #HistoriasParaDormir #TerrorMexicano #RelatosParanormales"

TAGS_FUERTES_NICHO = [
    "historias de terror",
    "historias de terror para dormir",
    "relatos de terror",
    "relatos de terror para dormir",
    "historias de miedo",
    "terror mexicano",
    "relatos paranormales",
    "historias reales de terror",
]

COLORES_POR_CATEGORIA = {
    "brujeria_nahual":  (0, 120, 40),
    "muerte_panteon":   (255, 20, 20),
    "trabajo_noche":    (255, 220, 0),
    "leyenda_mexicana": (0, 200, 200),
    "casa_poseida":     (150, 50, 200),
    "ritual_oculto":    (200, 0, 100),
}
COLOR_DEFAULT = (255, 255, 255)

CATEGORIAS_TEMAS = {
    "brujeria_nahual":  ["nahual", "brujas", "brujos", "curandero", "santero", "aluxes"],
    "muerte_panteon":   ["morgue", "hospital", "cementerio", "hacienda", "mina_abandonada", "exorcismo", "sanatorio", "forense"],
    "trabajo_noche":    ["velador", "taxista", "carretera", "hotel_embrujado", "bosque_maldito", "guardia", "bombero", "enfermero"],
    "leyenda_mexicana": ["llorona", "charro_negro", "leyenda_mexicana", "duendes", "chupacabras"],
    "casa_poseida":     ["fantasmas", "poltergeist", "casa_embrujada", "objeto_maldito",
                         "espejo_maldito", "muneca_poseida", "payaso_maldito"],
    "ritual_oculto":    ["ritual", "ouija", "pacto_demonio", "maldicion", "demonios", "posesion"],
}

PRIORIDAD_NICHO_2026 = {
    "morgue": 10, "hospital": 10, "sanatorio": 9, "forense": 9, "enfermero": 9,
    "cementerio": 10,
    "nahual": 14, "brujas": 14, "brujos": 7, "curandero": 7,
    "taxista": 9, "carretera": 9, "trailero": 8,
    "duendes": 6, "hacienda": 6, "casa_embrujada": 6,
    "velador": 10, "guardia": 8, "bombero": 6,
    "llorona": 5, "leyenda_mexicana": 5, "charro_negro": 5,
    "fantasmas": 4, "poltergeist": 4, "muneca_poseida": 4, "payaso_maldito": 4,
    "hotel_embrujado": 4, "bosque_maldito": 4, "mina_abandonada": 4,
    "demonios": 3, "posesion": 3, "exorcismo": 3, "pacto_demonio": 3,
    "maldicion": 3, "objeto_maldito": 3, "espejo_maldito": 3,
    "ritual": 3, "ouija": 3, "santero": 3, "aluxes": 3, "chupacabras": 3,
    "vampiro": 2, "hombre_lobo": 2, "zona_secreta": 2, "creepypasta": 2,
}

NARRATIVE_STRUCTURES = [
    {"name": "testimonio",   "instruccion": "Primera persona directa. El narrador es el protagonista. Empieza con una acción o frase del momento."},
    {"name": "carta",        "instruccion": "Formato de carta o mensaje encontrado. El narrador reproduce lo que leyó o recibió."},
    {"name": "diario",       "instruccion": "Formato de diario con fechas. Introduce 3-4 entradas con progresión temporal."},
    {"name": "testigo",      "instruccion": "Tercera persona a través de un testigo. Alguien cuenta lo que le pasó a un conocido."},
    {"name": "transcripcion","instruccion": "Transcripción de audio o video encontrado. El narrador describe el hallazgo y reproduce el contenido."},
    {"name": "reporte",      "instruccion": "Reporte policial o forense reconstruido. Intercala lenguaje técnico con lo extraoficial."},
]

APERTURAS = [
    {"name": "sensorial",   "instruccion": "Empieza con un detalle sensorial: olor, sonido, textura, temperatura."},
    {"name": "afirmacion",  "instruccion": "Empieza con una afirmación seca y factual con oficio + lugar + evento."},
    {"name": "media_res",   "instruccion": "Empieza en medio de la acción, sin contexto previo."},
    {"name": "dialogo",     "instruccion": "Empieza con una línea de diálogo entre comillas."},
]

MINIATURA_SUJETOS = ["escena", "objeto", "manos"]  # compilacion: escena general, no rostro generico
SUJETOS_POR_CATEGORIA = {
    "muerte_panteon":   ["escena", "objeto"],
    "trabajo_noche":    ["escena", "manos"],
    "brujeria_nahual":  ["escena", "objeto"],
    "leyenda_mexicana": ["escena", "manos"],
    "casa_poseida":     ["objeto", "manos"],
    "ritual_oculto":    ["escena", "objeto"],
}

TEXTO_TIPOS = {
    "advertencia": ["NO CONTESTES", "NO MIRES ATRÁS", "NO ENTRES"],
    "fecha":       ["3:33 AM", "MADRUGADA", "2:14 AM"],
    "lugar":       ["VERACRUZ", "MORGUE", "CARRETERA 57"],
    "objeto":      ["LA CAMILLA", "EL ESPEJO", "LA PUERTA"],
}

PALABRAS_PORTADA_GENERICAS = {
    "NO MIRES", "CUIDADO", "ALERTA", "PELIGRO", "NO ENTRES",
    "NO CONTESTES", "PROHIBIDO", "EL SECRETO", "OCULTAN", "NO SUBAS",
    "NO MIRES ATRÁS",
}

SPOILER_TERMS = [
    "descubre que", "revela que", "al final", "resulta que",
    "termina con", "muere al", "mata al", "se da cuenta",
    "encuentra que", "entiende que", "confirma que",
]

EDITORIAL_CONTEXTS = [
    "Esta compilación reúne relatos que llegaron al correo del canal durante el último mes. Los nombres y algunos lugares se cambiaron a petición de quienes los enviaron.",
    "Los relatos fueron investigados a partir de leyendas que se cuentan en distintos estados de México.",
    "Esta semana varias personas nos escribieron para contar historias parecidas. Reunimos las que más nos helaron la sangre.",
    "Estas historias vienen de notas de periódicos locales y de testimonios que llegaron al canal. Los datos verificables se conservaron.",
    "Cada relato lo contó alguien que lo vivió. Nosotros solo lo ordenamos y lo compartimos respetando su versión.",
    "Algunos relatos vienen de personas que nos pidieron mantener el anonimato. Otros son leyendas que se repiten en el mismo pueblo.",
]

FONT_URLS = [
    "https://raw.githubusercontent.com/google/fonts/main/ofl/anton/Anton-Regular.ttf",
    "https://raw.githubusercontent.com/google/fonts/main/ofl/oswald/Oswald-Bold.ttf",
    "https://raw.githubusercontent.com/google/fonts/main/ofl/bebasneue/BebasNeue-Regular.ttf",
]

def get_disclosure_text():
    contacto = f"\n📧 Contacto: {EMAIL_CONTACTO}\n" if EMAIL_CONTACTO and EMAIL_CONTACTO.strip() else "\n"
    return f"""

📢 CONTENIDO CON ASISTENCIA DE IA

• Guion: relatos reales compartidos por la comunidad, recreados y mejorados con IA
• Narración: voz sintética neural
• Imágenes: material de archivo y recursos libres de regalías
• Edición: automatizada con supervisión humana

🎯 PROPÓSITO: Preservar y difundir el folclor de terror mexicano a partir de relatos compartidos por la comunidad.
⚠️ Los relatos fueron recreados con asistencia de IA a partir de testimonios y leyendas compartidas. Algunos nombres y lugares se cambiaron para proteger la identidad de quienes los compartieron.
{contacto}"""

DISCLOSURE_TEXT = get_disclosure_text()

# SOLO voces masculinas mexicanas
VOCES_HISTORIAS_POOL = ["es-MX-JorgeNeural", "es-MX-ManuelNeural", "es-MX-PelayoNeural", "es-MX-LibertoNeural"]
VOCES_BLOQUEADAS = {
    "es-MX-DaliaNeural", "es-MX-CandelaNeural", "es-MX-LarissaNeural",
    "es-MX-BeatrizNeural", "es-MX-NuriaNeural",
    "es-ES-ElviraNeural", "es-ES-AlvaroNeural", "es-AR-TomasNeural",
    "es-CL-LorenzoNeural", "es-US-AlonsoNeural", "es-CO-GonzaloNeural",
    "es-CO-SalomeNeural", "es-PE-CamilaNeural", "es-VE-PaolaNeural",
}
BUMPER_VOICES = ["es-MX-ManuelNeural", "es-MX-PelayoNeural", "es-MX-LibertoNeural", "es-MX-JorgeNeural"]
VOZ_CANAL = {"voz": "es-MX-JorgeNeural", "tono": "-4Hz", "rate": "+2%"}
RATE_ETAPA  = {"apertura": "+2%", "tension": "+2%", "destino": "+1%", "climax": "-2%", "resolucion": "0%"}
PAUSA_ETAPA = {"apertura": 0.6, "tension": 0.55, "destino": 0.6, "climax": 0.85, "resolucion": 0.7}
PAUSA_SHORT = {"apertura": 0.1, "tension": 0.1, "destino": 0.1, "climax": 0.1, "resolucion": 0.1}
PROB_VIDEO  = {"apertura": 0.4, "tension": 0.5, "destino": 0.6, "climax": 0.4, "resolucion": 0.3}

BLACKLIST_VISUAL = ["beach", "sunset", "sunrise", "daylight", "fishermen", "fishing",
                    "day sky", "blue sky", "tourists", "children playing", "park sunny"]

FONDOS_DISPONIBLES = ["Ash and Marrow.mp3", "Black Maw.mp3", "Cold Hollow.mp3",
                      "Hollow Marrow.mp3", "Sunken Dread.mp3", "Sunless Vault.mp3", "The Deep Rot.mp3"]

ESTADOS_MEXICO = ["Aguascalientes", "Baja California", "Campeche", "Chiapas", "Chihuahua",
                  "Coahuila", "Colima", "Durango", "Estado de México", "Guanajuato", "Guerrero",
                  "Hidalgo", "Jalisco", "Michoacán", "Morelos", "Nayarit", "Nuevo León", "Oaxaca",
                  "Puebla", "Querétaro", "Quintana Roo", "San Luis Potosí", "Sinaloa", "Sonora",
                  "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán", "Zacatecas"]

OFICIOS = ["velador", "taxista", "trailero", "bombero", "enfermero", "militar",
           "albañil", "guardia de seguridad", "paramédico", "policía", "médico de guardia",
           "jornalero", "mecánico", "maestro rural", "fotógrafo", "forense", "panteonero",
           "capataz", "abuelo", "padre de familia", "tío", "hermano mayor", "vecino"]

TEMAS = [
    {"tema":"morgue","angulo":"Turno nocturno en la morgue: algo te llama por tu nombre desde el cuarto frío.","keywords":["morgue","cuarto frío","turno noche"],"contextos":["morgue de hospital","morgue del IMSS","funeraria de pueblo","anfiteatro viejo"],"visuales":["morgue dark","cold room corpse drawers","hospital basement night"],"prioridad":1,"keyword_tema":"historias de la morgue","titulo_tema":"en la Morgue"},
    {"tema":"nahual","angulo":"Tu vecino del pueblo puede convertirse en animal; lo viste cambiar.","keywords":["nahual","brujo","animal"],"contextos":["pueblo viejo","cerro","camino de tierra"],"visuales":["mexican village night","dirt road night fog","coyote eyes dark"],"prioridad":1,"keyword_tema":"historias de nahuales","titulo_tema":"de Nahuales"},
    {"tema":"brujas","angulo":"Una mujer del pueblo sabe demasiado; los que se le acercan desaparecen.","keywords":["brujas","hechicería","pueblo"],"contextos":["casa al final del pueblo","cerro","mercado","cueva"],"visuales":["old mexican woman dark","candles ritual night","abandoned shack night"],"prioridad":1,"keyword_tema":"historias de brujas","titulo_tema":"de Brujas"},
    {"tema":"llorona","angulo":"El llanto de una mujer en el río anuncia la muerte de alguien del pueblo.","keywords":["llorona","río","llanto"],"contextos":["río del pueblo","panteón","puente viejo"],"visuales":["mexican river night fog","old bridge night","woman silhouette river"],"prioridad":1,"keyword_tema":"historias de la llorona","titulo_tema":"de la Llorona"},
    {"tema":"velador","angulo":"Turno nocturno de vigilante; las cámaras muestran algo que no está en el pasillo real.","keywords":["velador","turno de noche","cámaras"],"contextos":["fábrica abandonada","bodega","escuela vacía","estacionamiento"],"visuales":["security guard night","empty factory night","cctv camera"],"prioridad":1,"keyword_tema":"historias de veladores","titulo_tema":"de Veladores Nocturnos"},
    {"tema":"taxista","angulo":"Un taxista recoge a una pasajera que ya estaba muerta.","keywords":["taxista","pasajera","pasajero fantasma"],"contextos":["carretera federal","gasolinera","túnel","desvío"],"visuales":["taxi night city","highway night fog","passenger silhouette dark"],"prioridad":1,"keyword_tema":"historias de taxistas","titulo_tema":"de Taxistas Nocturnos"},
    {"tema":"carretera","angulo":"Un viaje nocturno con un pasajero que no recuerda haber subido.","keywords":["carretera","viaje nocturno","trailero"],"contextos":["carretera federal","gasolinera","túnel","desvío"],"visuales":["highway night fog","road tunnel dark","gas station night"],"prioridad":1,"keyword_tema":"historias de terror en carretera","titulo_tema":"en Carretera"},
    {"tema":"hospital","angulo":"En la guardia nocturna, un paciente que ya no debería existir sigue apareciendo.","keywords":["hospital","paciente","guardia"],"contextos":["hospital viejo","clínica cerrada","ala clausurada","urgencias"],"visuales":["hospital corridor dark","abandoned hospital","hospital bed night"],"prioridad":1,"keyword_tema":"historias de hospitales embrujados","titulo_tema":"en Hospitales"},
    {"tema":"cementerio","angulo":"Algo se mueve entre las tumbas; los que se quedan escuchan rezos que nadie reza.","keywords":["cementerio","panteón","tumba"],"contextos":["panteón del pueblo","cementerio antiguo","cripta","mausoleo"],"visuales":["cemetery night fog","old mexican pantheon","crypt candles dark"],"prioridad":1,"keyword_tema":"historias de panteones","titulo_tema":"en el Panteón"},
    {"tema":"duendes","angulo":"Objetos que desaparecen, risas en la madrugada, un niño que habla con alguien que no está.","keywords":["duendes","casa","travesuras"],"contextos":["casa del pueblo","rancho","bosque cercano","milpa"],"visuales":["old mexican house night","dark forest small figure","rustic mexican ranch"],"prioridad":2,"keyword_tema":"historias de duendes","titulo_tema":"de Duendes"},
    {"tema":"curandero","angulo":"La limpia espiritual debía quitarle el mal; el mal se quedó, y algo más entró.","keywords":["curandero","limpia","energía"],"contextos":["casa del curandero","mercado","pueblo","temazcal"],"visuales":["herbs hanging dark","smoke ritual dark","candles eggs limpia"],"prioridad":2,"keyword_tema":"historias de curanderos","titulo_tema":"de Curanderos"},
    {"tema":"aluxes","angulo":"Los guardianes mayas de la milpa cobran venganza cuando alguien invade su territorio.","keywords":["aluxes","mayas","milpa"],"contextos":["milpa yucateca","ruinas mayas","cenote","selva"],"visuales":["mayan ruins night","jungle fog night","cenote dark water"],"prioridad":2,"keyword_tema":"historias de aluxes","titulo_tema":"de Aluxes Mayas"},
    {"tema":"chupacabras","angulo":"Los animales aparecen sin sangre y el rancho entero escucha algo en el monte.","keywords":["chupacabras","ganado","rancho"],"contextos":["rancho ganadero","monte","sierra","desierto"],"visuales":["mexican ranch night","dead livestock field","mountain silhouette creature"],"prioridad":2,"keyword_tema":"historias del chupacabras","titulo_tema":"del Chupacabras"},
    {"tema":"charro_negro","angulo":"Un jinete vestido de negro ofrece dinero en el camino; pagar el precio es perder el alma.","keywords":["charro negro","jinete","diablo"],"contextos":["camino de terracería","carretera solitaria","encrucijada"],"visuales":["dark horseman silhouette","dusty road night","crossroads night mexico"],"prioridad":2,"keyword_tema":"historias del charro negro","titulo_tema":"del Charro Negro"},
    {"tema":"fantasmas","angulo":"En la casa hay alguien más: mueve cosas, apaga luces, y a veces se deja ver.","keywords":["fantasmas","aparecidos","casa"],"contextos":["casa antigua","departamento","casa heredada","edificio viejo"],"visuales":["dark hallway ghost shadow","old house interior night","door half open dark"],"prioridad":3,"keyword_tema":"historias de fantasmas","titulo_tema":"de Fantasmas"},
    {"tema":"demonios","angulo":"Algo responde cuando no debieron llamar; no es un espíritu, es algo peor.","keywords":["demonios","invocación","posesión"],"contextos":["casa abandonada","sótano","iglesia abandonada","cementerio"],"visuales":["dark basement horror","abandoned church night","candles dark room"],"prioridad":3,"keyword_tema":"historias de demonios","titulo_tema":"de Demonios"},
    {"tema":"poltergeist","angulo":"Los objetos se mueven solos, las puertas se azotan, la actividad aumenta cada noche.","keywords":["poltergeist","objetos","casa"],"contextos":["casa familiar","departamento","ático"],"visuales":["objects flying room dark","thrown furniture room night","slammed door dark"],"prioridad":3,"keyword_tema":"historias de poltergeist","titulo_tema":"de Poltergeist"},
    {"tema":"muneca_poseida","angulo":"La muñeca cambia de posición sola y aparece en los sueños de la familia.","keywords":["muñeca","poseída","maldita"],"contextos":["casa antigua","cuarto de niña","ático"],"visuales":["creepy doll dark room","old doll chair night","doll face closeup dark"],"prioridad":3,"keyword_tema":"historias de muñecas poseídas","titulo_tema":"de Muñecas Malditas"},
    {"tema":"payaso_maldito","angulo":"Un payaso aparece en el mismo lugar cada noche; nadie lo contrató.","keywords":["payaso","maldito","aparición"],"contextos":["circo abandonado","parque","calle solitaria"],"visuales":["creepy clown dark","abandoned circus night","clown silhouette fog"],"prioridad":3,"keyword_tema":"historias de payasos malditos","titulo_tema":"de Payasos Malditos"},
    {"tema":"casa_embrujada","angulo":"La casa nueva tiene historia; los vecinos hablan de la familia anterior.","keywords":["casa embrujada","aparición","familia"],"contextos":["casa antigua","casa de campo","casa heredada"],"visuales":["abandoned mexican house night","haunted house fog","dark house interior hallway"],"prioridad":3,"keyword_tema":"historias de casas embrujadas","titulo_tema":"de Casas Embrujadas"},
    {"tema":"hotel_embrujado","angulo":"Habitaciones que no deberían estar en el mapa, un huésped que nunca se fue.","keywords":["hotel","habitación","huésped"],"contextos":["hotel viejo","motel de carretera","hostal"],"visuales":["hotel corridor dark","old hotel room night","motel neon night"],"prioridad":3,"keyword_tema":"historias de hoteles embrujados","titulo_tema":"en Hoteles"},
    {"tema":"bosque_maldito","angulo":"Los que entran al bosque no salen iguales; algunos no salen.","keywords":["bosque","maldito","perdido"],"contextos":["bosque profundo","sierra","montaña","cabaña"],"visuales":["dark forest fog night","cabin in woods night","tall trees silhouette"],"prioridad":3,"keyword_tema":"historias de bosques malditos","titulo_tema":"en Bosques Malditos"},
    {"tema":"mina_abandonada","angulo":"En la mina cerrada hubo un accidente; los que bajaron escucharon golpes desde dentro.","keywords":["mina","abandonada","túnel"],"contextos":["mina abandonada","túnel","cerro","pueblo minero"],"visuales":["abandoned mine entrance","mine tunnel dark","mine shaft night"],"prioridad":3,"keyword_tema":"historias de minas abandonadas","titulo_tema":"en Minas Abandonadas"},
    {"tema":"hacienda","angulo":"La hacienda vieja guarda lo que pasó con los dueños anteriores.","keywords":["hacienda","embrujada","historia"],"contextos":["hacienda vieja","ex-hacienda","rancho heredado"],"visuales":["old hacienda night","colonial house dark","courtyard night dark"],"prioridad":3,"keyword_tema":"historias de haciendas embrujadas","titulo_tema":"en Haciendas"},
    {"tema":"ritual","angulo":"Un ritual hecho por curiosidad abre algo que no se puede cerrar.","keywords":["ritual","invocación","ocultismo"],"contextos":["cementerio antiguo","casa abandonada","cueva","sótano"],"visuales":["candles dark room","old cemetery night","cave darkness"],"prioridad":3,"keyword_tema":"historias de rituales","titulo_tema":"de Rituales Ocultos"},
    {"tema":"ouija","angulo":"Algo respondió en la tabla; desde esa noche, no dejó de responder.","keywords":["ouija","tabla","espíritus"],"contextos":["casa de amigo","cuarto oscuro","sótano"],"visuales":["ouija board candles","dark room hands","seance circle dark"],"prioridad":3,"keyword_tema":"historias de ouija","titulo_tema":"de Ouija"},
    {"tema":"posesion","angulo":"Alguien de la familia cambió; habla en otra lengua, no duerme, sabe cosas que no debería.","keywords":["posesión","demonio","familia"],"contextos":["casa familiar","habitación","iglesia","convento"],"visuales":["dark bedroom horror","candlelit church interior","shadow figure bed"],"prioridad":3,"keyword_tema":"historias de posesiones","titulo_tema":"de Posesiones"},
    {"tema":"exorcismo","angulo":"El sacerdote accedió a hacer el exorcismo; lo que salió no era humano.","keywords":["exorcismo","sacerdote","demonio"],"contextos":["iglesia vieja","casa del pueblo","convento abandonado"],"visuales":["candlelit church dark","priest silhouette","rosary candle dark"],"prioridad":3,"keyword_tema":"historias de exorcismos","titulo_tema":"de Exorcismos"},
    {"tema":"pacto_demonio","angulo":"Alguien hizo un pacto por dinero o poder; ahora el precio se está cobrando.","keywords":["pacto","demonio","trato"],"contextos":["encrucijada","casa abandonada","camino solitario"],"visuales":["crossroads night dark","candles pentagram dark","old contract candle"],"prioridad":3,"keyword_tema":"historias de pactos con el diablo","titulo_tema":"de Pactos con el Diablo"},
    {"tema":"maldicion","angulo":"La familia carga una maldición de generaciones; cada cierto tiempo, cobra una vida.","keywords":["maldición","familia","tragedia"],"contextos":["casa familiar","pueblo","cementerio"],"visuales":["old family photo dark","abandoned house interior","old diary pages"],"prioridad":3,"keyword_tema":"historias de maldiciones","titulo_tema":"de Maldiciones"},
    {"tema":"objeto_maldito","angulo":"Un objeto comprado barato trae reglas silenciosas y consecuencias cada noche.","keywords":["objeto maldito","antigüedad","tianguis"],"contextos":["tienda de antigüedades","mercado de pulgas","casa heredada"],"visuales":["antique shop","old doll","old mirror dark"],"prioridad":3,"keyword_tema":"historias de objetos malditos","titulo_tema":"de Objetos Malditos"},
    {"tema":"espejo_maldito","angulo":"En el espejo hay alguien más; refleja cosas que no están en la habitación.","keywords":["espejo","reflejo","aparición"],"contextos":["casa antigua","baño","recámara","hotel"],"visuales":["old mirror dark room","cracked mirror dark","bathroom mirror fog dark"],"prioridad":3,"keyword_tema":"historias de espejos malditos","titulo_tema":"de Espejos Malditos"},
    {"tema":"santero","angulo":"Le pidieron un trabajo espiritual; lo que llegó no era lo que esperaban.","keywords":["santero","trabajo","espiritual"],"contextos":["casa del santero","mercado esotérico","cementerio","altar"],"visuales":["dark altar candles bones","esoteric shop night","skull candle dark"],"prioridad":3,"keyword_tema":"historias de santería","titulo_tema":"de Santería"},
    {"tema":"leyenda_mexicana","angulo":"Una leyenda del pueblo cobra vida en versión contemporánea.","keywords":["leyendas mexicanas","pueblo"],"contextos":["pueblo antiguo","río de noche","panteón del pueblo"],"visuales":["old village night","colonial church night","dirt road night"],"prioridad":2,"keyword_tema":"leyendas mexicanas de terror","titulo_tema":"en Leyendas de México"},
    {"tema":"sanatorio","angulo":"Un sanatorio abandonado con un ala que nunca cerró.","keywords":["sanatorio","abandonado","pacientes"],"contextos":["sanatorio abandonado","hospital psiquiátrico","clínica cerrada"],"visuales":["abandoned asylum night","dark hospital ward","wheelchair dark corridor"],"prioridad":1,"keyword_tema":"historias de sanatorios","titulo_tema":"en Sanatorios Abandonados"},
    {"tema":"forense","angulo":"El forense que firma los reportes sabe lo que nadie quiere oír.","keywords":["forense","reportes","autopsia"],"contextos":["anfiteatro","morgue del IMSS","servicio médico"],"visuales":["forensic lab night","autopsy room dark","medical examiner night"],"prioridad":1,"keyword_tema":"historias de forenses","titulo_tema":"de Forenses"},
    {"tema":"guardia","angulo":"Guardia de seguridad nocturno; las cámaras muestran algo que no está en el pasillo real.","keywords":["guardia","seguridad","cámaras"],"contextos":["plaza comercial","oficinas","bodega","estacionamiento"],"visuales":["security guard night","cctv dark corridor","empty mall night"],"prioridad":1,"keyword_tema":"historias de guardias de seguridad","titulo_tema":"de Guardias Nocturnos"},
    {"tema":"bombero","angulo":"El bombero que entró al incendio escuchó a alguien que no estaba en la lista.","keywords":["bombero","incendio","rescate"],"contextos":["estación de bomberos","casa en llamas","bodega"],"visuales":["firefighter night fire","burned building dark","fire truck night"],"prioridad":2,"keyword_tema":"historias de bomberos","titulo_tema":"de Bomberos"},
    {"tema":"enfermero","angulo":"La enfermera del turno nocturno conoce al paciente que no debería estar en la cama 12.","keywords":["enfermero","turno noche","paciente"],"contextos":["hospital viejo","urgencias","ala clausurada"],"visuales":["nurse night hospital","dark hospital ward","hospital bed night"],"prioridad":1,"keyword_tema":"historias de enfermeros","titulo_tema":"de Enfermeros Nocturnos"},
    {"tema":"creepypasta","angulo":"Una leyenda de internet resulta tener un origen físico y cercano.","keywords":["creepypasta","leyenda urbana","barrio"],"contextos":["parque abandonado","calle solitaria","bosque nocturno"],"visuales":["dark forest night","abandoned playground","empty street night"],"prioridad":3,"keyword_tema":"historias creepypasta","titulo_tema":"de Creepypastas"},
    {"tema":"zona_secreta","angulo":"Hay una zona en el mapa donde el GPS falla, los locales no entran, quien lo hace regresa distinto.","keywords":["zona secreta","desapariciones","prohibida"],"contextos":["zona militar abandonada","cerro con antenas","pueblo fantasma"],"visuales":["restricted area sign night","abandoned military base","fence warning night"],"prioridad":3,"keyword_tema":"historias de zonas secretas","titulo_tema":"de Zonas Secretas"},
    {"tema":"vampiro","angulo":"Un vecino nunca sale de día; las noches del pueblo hay gente que amanece pálida.","keywords":["vampiro","colmillos","sangre"],"contextos":["casa del pueblo","hacienda vieja","casona abandonada"],"visuales":["castle night fog","dark coffin candle","bat silhouette moon"],"prioridad":3,"keyword_tema":"historias de vampiros","titulo_tema":"de Vampiros"},
    {"tema":"hombre_lobo","angulo":"En cada luna llena el cerro aúlla, el ganado aparece destrozado.","keywords":["hombre lobo","luna llena","cerro"],"contextos":["rancho","cerro","bosque profundo"],"visuales":["full moon forest night","wolf silhouette dark","torn livestock field"],"prioridad":3,"keyword_tema":"historias de hombres lobo","titulo_tema":"de Hombres Lobo"},
    {"tema":"brujos","angulo":"Le pidieron un trabajo de magia negra; ahora el cliente no puede escapar.","keywords":["brujos","magia negra","trabajo"],"contextos":["casa del brujo","mercado esotérico","cementerio de noche"],"visuales":["dark altar candles","old esoteric shop night","ritual circle dark"],"prioridad":3,"keyword_tema":"historias de brujos","titulo_tema":"de Brujos"},
]

ESCENAS_FALLBACK = {
    "apertura":   ["dark hallway night", "old house interior dark", "flickering light bulb", "lonely street night"],
    "tension":    ["foggy road night", "empty highway night", "car headlights fog", "dark forest path"],
    "destino":    ["abandoned building", "creepy old house", "dark forest fog", "abandoned corridor"],
    "climax":     ["shadow figure dark", "scary dark room", "flashlight darkness", "silhouette door light"],
    "resolucion": ["sunrise fog road", "dawn empty street", "morning mist forest", "walking away silhouette dawn"],
}

_TEMA_A_EN = {
    "morgue": "morgue", "hospital": "hospital", "sanatorio": "abandoned asylum",
    "cementerio": "cemetery", "hacienda": "colonial hacienda", "nahual": "shapeshifter wolf",
    "brujas": "witch", "llorona": "woman river ghost", "velador": "night guard",
    "taxista": "taxi driver night", "carretera": "highway night", "hotel_embrujado": "haunted hotel",
    "casa_embrujada": "haunted house", "bosque_maldito": "dark forest", "mina_abandonada": "abandoned mine",
    "enfermero": "nurse night", "forense": "forensic lab", "bombero": "firefighter night",
    "guardia": "security guard night", "exorcismo": "exorcism dark", "ouija": "ouija board dark",
}

# ================= UTILIDADES =================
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
    e.setdefault("ultima_fecha_largo", None)
    e.setdefault("ultima_preparacion", None)
    e.setdefault("ultimo_video_id", None)
    e.setdefault("historias_usadas", [])
    e.setdefault("layouts_miniatura", [])
    e.setdefault("sujetos_miniatura_usados", [])
    e.setdefault("tipos_texto_usados", [])
    e.setdefault("estructuras_narrativas_usadas", [])
    e.setdefault("metricas_48h", [])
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

def llm(prompt, temperature=0.8, max_tokens=1500, json_mode=False, intentos=3):
    headers = {"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
    payload = {"model": DEEPSEEK_MODEL, "messages": [{"role": "user", "content": prompt}],
               "temperature": temperature, "max_tokens": max_tokens}
    if json_mode: payload["response_format"] = {"type": "json_object"}
    for i in range(intentos):
        try:
            r = requests.post(DEEPSEEK_URL, headers=headers, json=payload, timeout=180)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"⚠️ LLM {i+1}/{intentos}: {e}"); time.sleep(5 * (i + 1))
    return None

def descargar(url, ruta, max_bytes=20 * 1024 * 1024):
    try:
        with requests.get(url, stream=True, timeout=40) as r:
            r.raise_for_status()
            cl = int(r.headers.get("content-length", "0"))
            if cl and cl > max_bytes: raise ValueError("muy grande")
            total = 0
            with open(ruta, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    total += len(chunk)
                    if total > max_bytes: raise ValueError("excede")
                    f.write(chunk)
            return os.path.getsize(ruta) > 1000
    except Exception:
        if os.path.exists(ruta): os.remove(ruta)
        return False

def fmt_ts(seg):
    seg = int(seg); h, m, s = seg // 3600, seg % 3600 // 60, seg % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def slug_filename(texto):
    nfd = unicodedata.normalize('NFD', texto)
    sin = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
    return (re.sub(r'[^a-z0-9]+', '-', sin.lower()).strip('-')[:80]) or "video"

def color_por_tema(tema_slug):
    for cat, slugs in CATEGORIAS_TEMAS.items():
        if tema_slug in slugs: return COLORES_POR_CATEGORIA.get(cat, COLOR_DEFAULT)
    return COLOR_DEFAULT

def limpiar_texto_narracion(t):
    t = re.sub(r"[\U00010000-\U0010ffff]", " ", t)
    t = re.sub(r"(?im)^\s*(cap[ií]tulo|parte|historia)\s*\d+.*$", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"[*_#>`~]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()

# ================= ROTACIONES =================
def elegir_layout_miniatura(estado):
    layouts = ["sujeto_der", "sujeto_izq", "texto_abajo", "texto_arriba"]
    usados = estado.get("layouts_miniatura", [])[-2:]
    disp = [x for x in layouts if x not in usados] or layouts
    return random.choice(disp)

def elegir_sujeto_miniatura(estado, tema_cat):
    opciones = SUJETOS_POR_CATEGORIA.get(tema_cat, MINIATURA_SUJETOS)
    usados = estado.get("sujetos_miniatura_usados", [])[-2:]
    disponibles = [s for s in opciones if s not in usados] or opciones
    pesos_base = {"escena": 5, "objeto": 3, "manos": 2}
    pesos = [pesos_base.get(s, 1) for s in disponibles]
    return random.choices(disponibles, weights=pesos, k=1)[0]

def elegir_tipo_texto(estado):
    usados = estado.get("tipos_texto_usados", [])[-2:]
    disp = [t for t in TEXTO_TIPOS.keys() if t not in usados] or list(TEXTO_TIPOS.keys())
    return random.choice(disp)

def elegir_estructuras_narrativas(n, estado):
    usadas = estado.get("estructuras_narrativas_usadas", [])[-3:]
    pool = [e for e in NARRATIVE_STRUCTURES if e["name"] not in usadas] or NARRATIVE_STRUCTURES
    pool = pool.copy(); random.shuffle(pool)
    while len(pool) < n: pool.append(random.choice(NARRATIVE_STRUCTURES))
    return pool[:n]

def elegir_aperturas(n):
    pool = APERTURAS.copy(); random.shuffle(pool)
    while len(pool) < n: pool.append(random.choice(APERTURAS))
    return pool[:n]

def asignar_voces_por_historia(n):
    pool = [v for v in VOCES_HISTORIAS_POOL if v not in VOCES_BLOQUEADAS]
    if not pool: pool = ["es-MX-JorgeNeural"]
    out, usadas = [], []
    for i in range(n):
        disponibles = [v for v in pool if v not in usadas] or pool
        random.shuffle(disponibles)
        elegida = disponibles[0]; usadas.append(elegida)
        out.append({"voz": elegida, "tono": f"{random.randint(-6, 2)}Hz",
                    "rate": f"+{random.randint(0, 12)}%"})
    return out

def generar_bumpers(plan, n_hist):
    bumpers = []
    for i in range(1, n_hist):
        if i >= len(plan["historias"]): break
        h = plan["historias"][i]
        texto = f"Historia {i+1}. {h.get('titulo_interno', '')}."
        if h.get('lugar'): texto += f" En {h['lugar']}."
        bumpers.append({"texto": texto,
                        "voz_config": {"voz": random.choice(BUMPER_VOICES), "tono": "+2Hz", "rate": "+15%"}})
    return bumpers

# ================= YOUTUBE =================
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

def crear_cliente_youtube():
    try: return build("youtube", "v3", credentials=Credentials.from_authorized_user_info(YOUTUBE_USER_TOKEN))
    except Exception as e: print(f"⚠️ YouTube: {e}"); return None

def crear_o_obtener_playlist(youtube, nombre):
    cache = cargar_json(PLAYLISTS_CACHE_FILE, {})
    key = nombre.lower().strip()
    if key in cache:
        try:
            r = youtube.playlists().list(part="id", id=cache[key]).execute()
            if r.get("items"): return cache[key], False
        except Exception: pass
    try:
        r = youtube.playlists().list(part="id,snippet", mine=True, maxResults=50).execute()
        for item in r.get("items", []):
            if item["snippet"]["title"].lower().strip() == key:
                cache[key] = item["id"]; guardar_json(PLAYLISTS_CACHE_FILE, cache); return item["id"], False
    except Exception: pass
    try:
        r = youtube.playlists().insert(part="snippet,status",
            body={"snippet": {"title": nombre, "description": DESCRIPCION_CANAL, "defaultLanguage": "es"},
                  "status": {"privacyStatus": "public"}}).execute()
        cache[key] = r["id"]; guardar_json(PLAYLISTS_CACHE_FILE, cache)
        print(f"✅ Playlist: {nombre}"); return r["id"], False
    except HttpError as e:
        if e.resp.status == 403:
            print(f"⚠️ Playlist '{nombre}' MANUAL (403 insufficient scopes)")
            return None, True
        print(f"⚠️ Playlist {nombre}: {e}"); return None, True
    except Exception as e:
        print(f"⚠️ Playlist {nombre}: {e}"); return None, True

def analizar_metrics_24h(youtube, video_id):
    try:
        yta = build("youtubeAnalytics", "v2",
                    credentials=Credentials.from_authorized_user_info(YOUTUBE_USER_TOKEN))
        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=1)
        r = yta.reports().query(
            ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat(),
            metrics="views,averageViewDuration,averageViewPercentage,estimatedMinutesWatched",
            filters=f"video=={video_id}").execute()
        rows = r.get("rows", [])
        if not rows: return None
        views, avg_dur, avg_pct, minutes = rows[0]
        return {"views_24h": int(views), "duracion_prom_24h_seg": int(avg_dur),
                "retencion_24h_pct": round(avg_pct * 100, 1), "minutos_vistos_24h": int(minutes)}
    except Exception as e:
        print(f"⚠️ Analytics 24h: {e}"); return None


def subir_short_cloudinary(ruta, public_id):
    """Sube el MP4 del Short a Cloudinary y devuelve URL directa publica."""
    if not (CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET):
        print("   ⚠️ Cloudinary sin configurar (faltan secrets), se omite TikTok/Facebook")
        return None
    ts = str(int(time.time()))
    folder = "sombras-shorts"
    firma_base = f"folder={folder}&public_id={public_id}&timestamp={ts}{CLOUDINARY_API_SECRET}"
    firma = hashlib.sha1(firma_base.encode()).hexdigest()
    url = f"https://api.cloudinary.com/v1_1/{CLOUDINARY_CLOUD_NAME}/video/upload"
    with open(ruta, "rb") as f:
        r = requests.post(url, files={"file": f}, data={
            "api_key": CLOUDINARY_API_KEY, "timestamp": ts,
            "folder": folder, "public_id": public_id, "signature": firma,
        }, timeout=180)
    r.raise_for_status()
    return r.json().get("secure_url")

def avisar_make(payload):
    """Manda el Short a Make (router TikTok + Facebook)."""
    if not MAKE_WEBHOOK_URL:
        print("   ⚠️ MAKE_WEBHOOK_URL sin configurar, se omite aviso a Make")
        return False
    r = requests.post(MAKE_WEBHOOK_URL, json=payload, timeout=30)
    r.raise_for_status()
    return True

# ================= ELECCIÓN DE TEMA =================
def elegir_tema_compilacion(estado):
    # Prueba ene 2027: nahuales/brujas pegando por sugeridos; forzar un ciclo nahual
    if not estado.get("ciclo_nahual_2027"):
        estado["ciclo_nahual_2027"] = True
        return next(x for x in TEMAS if x["tema"] == "nahual")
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
    pesos = [PRIORIDAD_NICHO_2026.get(slug, 3) for slug in opciones]
    elegido = random.choices(opciones, weights=pesos, k=1)[0]
    return next(x for x in TEMAS if x["tema"] == elegido)

# ================= TÍTULOS =================
def _es_frase_verbal(evento):
    if not evento or not evento.strip(): return False
    if any(x in f" {evento} " for x in [" del ", " de la ", " de los ", " de las "]): return False
    palabras = evento.split()
    if len(palabras) < 2: return False
    primera = palabras[0].lower()
    if primera in ("el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "en", "con", "por"): return False
    sufijos_verbales = ("ó", "aron", "ieron", "aba", "ían", "ando", "iendo")
    if not any(primera.endswith(suf) for suf in sufijos_verbales): return False
    return True

def _tiene_numero_serie(titulo):
    pattern = r"\b(pasillo|cuarto|piso|puerta|habitaci[oó]n|ala|sala|nivel|edificio|ventana|celda)\s+\d+\b"
    return bool(re.search(pattern, titulo.lower()))

def _generar_titulos_candidatos(plan, tema, n_hist):
    candidatos = []
    for t in plan.get("titulos_candidatos", [])[:3]:
        if isinstance(t, str) and t.strip():
            candidatos.append({"titulo": t.strip(), "fuente": "llm"})
    if plan.get("titulo_compilacion"):
        candidatos.append({"titulo": plan["titulo_compilacion"], "fuente": "llm"})
    if plan.get("historias"):
        h0 = plan["historias"][0]
        titulo_int = h0.get("titulo_interno", "").strip()
        oficio = h0.get("protagonista", "").strip()
        lugar = h0.get("lugar", "").strip()
        if titulo_int:
            candidatos.append({"titulo": f"{titulo_int} | Historias de Terror para Dormir", "fuente": "curiosidad"})
        if titulo_int and n_hist >= 3:
            evento = re.sub(r"^(el|la|los|las|un|una|unos|unas)\s+", "", titulo_int.lower())
            if _es_frase_verbal(evento):
                candidatos.append({"titulo": f"{n_hist} personas que {evento}: Historias de Terror", "fuente": "N_personas"})
        if oficio and n_hist >= 3:
            oficio_plural = _plural_oficio(oficio) if "_plural_oficio" in globals() else oficio
            candidatos.append({"titulo": f"{n_hist} {oficio_plural} que vivieron algo imposible | Terror", "fuente": "N_oficio"})
        if oficio and lugar:
            candidatos.append({"titulo": f"Lo que un {oficio} de {lugar} Escuchó | Historias de Terror", "fuente": "curiosidad"})
        if plan.get("palabras_portada"):
            portada = plan["palabras_portada"][0]
            candidatos.append({"titulo": f"{portada} | Historias de Terror para Dormir", "fuente": "curiosidad"})
    candidatos.append({"titulo": f"{n_hist} Historias de Terror {tema['titulo_tema']} | Relatos para Dormir", "fuente": "keyword"})
    return candidatos

def _puntuar_titulo(titulo, fuente):
    s = 0
    tl = titulo.lower(); n = len(titulo)
    if fuente == "N_personas": s += 8
    elif fuente == "N_oficio": s += 7
    elif fuente == "curiosidad": s += 6
    elif fuente == "llm":
        if titulo and titulo[0].isdigit(): s += 3
        else: s += 4
    elif fuente == "keyword": s += 2
    if any(k in tl for k in ["historias de terror", "relatos de terror", "para dormir"]): s += 3
    else: s -= 5
    if 55 <= n <= 70: s += 3
    elif n < 40 or n > 80: s -= 4
    if re.search(r"\b(19|20)\d{2}\b", titulo): s -= 10
    if titulo.count("?") > 1: s -= 3
    if re.match(r"^\d+\s+personas\s+que", tl): s += 5
    if re.match(r"^\d+\s+\w+\s+que", tl): s += 3
    if re.search(r"\d", titulo): s += 2
    if _tiene_numero_serie(titulo): s -= 8
    if re.match(r"^(no|nunca|jam[aá]s)\s+\w+", tl): s -= 3
    return s

def elegir_titulo_final(plan, tema, n_hist):
    cands = _generar_titulos_candidatos(plan, tema, n_hist)
    cands = [c for c in cands if c["titulo"] and not titulo_largo_ya_publicado(c["titulo"])]
    if not cands: raise RuntimeError("Sin títulos válidos")
    for c in cands: c["score"] = _puntuar_titulo(c["titulo"], c["fuente"])
    cands.sort(key=lambda c: c["score"], reverse=True)

    print(f"╔══════════════════════════════════════════════════════════════╗")
    print(f"║  🏆 5 VARIANTES DE TÍTULO PARA QUE TÚ PUNTÚES                ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")
    for i, c in enumerate(cands[:5], 1):
        print(f"   {i}. {c['score']:+5.1f}  [{c['fuente']:12s}]  {c['titulo']}")
    print(f"   → Bot elige: #1 (mayor score)")

    top5 = [{"rank": i+1, "titulo": c["titulo"], "score": c["score"], "fuente": c["fuente"]}
            for i, c in enumerate(cands[:5])]
    return cands[0]["titulo"], top5

# ================= PLAN =================
ESQUEMA_PLAN = """{
 "titulos_candidatos": ["8 títulos de 45-70 chars. PATRONES: (1) 'N personas que [evento verbal]'; (2) curiosidad específica; (3) 'Lo que [oficio] de [lugar]...'; (4) keyword al inicio. PROHIBIDO: años, 'PARADOJA', 'TIERRA', 'UNIVERSO', imperativos (NO MIRES), números serie (PASILLO 3)."],
 "descripcion_gancho": "2 líneas SIN SPOILER",
 "palabras_portada": ["3 opciones MAYÚSCULAS, MAX 2 PALABRAS"],
 "pregunta_comentario": "pregunta específica",
 "tags_extra": ["2-4 tags SEO"],
 "historias": [
   {"n": 1, "lugar": "Estado MX", "protagonista": "oficio masculino",
    "titulo_interno": "2-4 palabras (sustantivo)",
    "elemento_imposible": "detalle", "resumen": "1-2 líneas", "keyword_historia": "keyword SEO"}
 ]
}"""

def generar_plan_compilacion(tema_elegido, tipo_texto, estado):
    titulos_previos = cargar_json(TITULOS_LARGOS_FILE, {"titulos": []})["titulos"][-15:]
    prev = "\n".join(f"- {t}" for t in titulos_previos) or "Ninguno"
    tipo_ejemplos = " | ".join(TEXTO_TIPOS[tipo_texto])

    prompt = f"""Eres showrunner de un canal de terror mexicano.
Produces una COMPILACIÓN de {NUM_HISTORIAS} relatos NUEVOS, TODOS sobre el MISMO TEMA.

TEMA ÚNICO: {tema_elegido['tema']}
ÁNGULO: {tema_elegido['angulo']}
KEYWORD DEL TEMA: {tema_elegido['keyword_tema']}

REGLA DE VARIACIÓN INTERNA:
- Cada relato con LUGAR de México DISTINTO y ELEMENTO IMPOSIBLE distinto.
- Si el TEMA es un oficio (taxista, velador, forense, enfermero, guardia, bombero), los 5 protagonistas son ESE oficio, variando edad, ruta y lugar. PROHIBIDO mezclar otros oficios.
- Si el tema no es oficio, protagonistas masculinos variados: velador, taxista, forense, enfermero, abuelo, padre, tío, vecino.
- PROTAGONISTA SIEMPRE HOMBRE. NUNCA uses 'enfermera', 'maestra', 'abuela' ni femeninos.

TÍTULOS — PATRONES OBLIGATORIOS:
1. "N personas que [evento verbal conjugado]"
2. Curiosidad específica (número, hora, lugar)
3. "Lo que [oficio] de [lugar]..."
4. Keyword al inicio
- PROHIBIDO: años (2014), "PARADOJA", "TIERRA", "UNIVERSO", imperativos (NO MIRES, NO CRUCES), números serie (PASILLO 3).
- NO repetir: {prev}

HISTORIAS — "titulo_interno" debe ser SUSTANTIVO (2-4 palabras):
- BIEN: "El ala clausurada", "La camilla 9", "El último turno"
- MAL: "NO CRUCES EL PASILLO", "El enfermero que escuchó voces"

DESCRIPCIÓN GANCHO (sin spoiler): NO debe revelar cómo termina.

TIPO DE TEXTO DE PORTADA: {tipo_texto}
- Ejemplos: {tipo_ejemplos}

SOLO JSON:
{ESQUEMA_PLAN}

"historias" debe tener EXACTAMENTE {NUM_HISTORIAS} objetos."""

    for intento in range(5):
        try:
            plan = parsear_json(llm(prompt, 0.9, 2800, json_mode=True))
            if not isinstance(plan.get("historias"), list) or len(plan["historias"]) < NUM_HISTORIAS:
                raise ValueError("faltan historias")
            hs = plan["historias"][:NUM_HISTORIAS]
            if len(set(h.get("lugar","").strip().lower() for h in hs)) != NUM_HISTORIAS: raise ValueError("lugares repetidos")
            _oficios_tema = {"taxista","velador","forense","enfermero","guardia","bombero","trailero","panteonero"}
            if tema_elegido["tema"] in _oficios_tema:
                if any(tema_elegido["tema"] not in h.get("protagonista","").strip().lower() for h in hs):
                    raise ValueError("protagonista fuera del oficio del tema")
            elif len(set(h.get("protagonista","").strip().lower() for h in hs)) != NUM_HISTORIAS:
                raise ValueError("protagonistas repetidos")
            if len(set(h.get("elemento_imposible","").strip().lower() for h in hs)) != NUM_HISTORIAS: raise ValueError("elementos repetidos")
            if any(any(f in h.get("protagonista","").lower() for f in ("enfermera","maestra","abuela","señora","mujer","chica")) for h in hs):
                raise ValueError("protagonista femenino en plan")
            return plan
        except Exception as e:
            print(f"⚠️ Plan {intento+1}/5: {e}"); time.sleep(4)
    raise RuntimeError("Plan falló")

# ================= HISTORIAS =================
def generar_historia(idx, hist_spec, estructura, apertura, palabra_objetivo, es_fuerte, usados_2014, usados_333, reducir):
    usar_2014 = idx % 3 == 0 and not usados_2014
    usar_333  = idx % 2 == 0 and not usados_333
    anio_hint = "Puedes mencionar 2014 UNA vez." if usar_2014 else "NO uses el año 2014."
    hora_hint = "Puedes mencionar '3:33 AM' UNA vez." if usar_333 else "NO uses '3:33 AM'."
    pal_obj = int(palabra_objetivo * (0.9 if reducir else 1.0))

    oficio = hist_spec.get('protagonista', 'velador')
    lugar = hist_spec.get('lugar', 'México')

    prompt = f"""HISTORIA {idx+1} — Compilación de terror mexicano para dormir.
{"Esta es la HISTORIA MÁS FUERTE. Debe impresionar en los primeros 15 segundos." if es_fuerte else ""}

TÍTULO INTERNO: {hist_spec.get('titulo_interno', 'Historia ' + str(idx+1))}
LUGAR: {lugar}, México
OFICIO: {oficio}
ELEMENTO IMPOSIBLE: {hist_spec.get('elemento_imposible', 'detalle')}
ÁNGULO: {hist_spec.get('resumen', '')}

ESTRUCTURA ({estructura['name']}): {estructura['instruccion']}
APERTURA ({apertura['name']}): {apertura['instruccion']}

═══════════ APERTURA CRÍTICA (PRIMEROS 15 SEGUNDOS) ═══════════
- Las PRIMERAS 2 FRASES: SUSTO ESPECÍFICO con oficio + lugar + evento concreto.
- PROHIBIDO: "¿Alguna vez...?", "Bienvenidos a...", "Te voy a contar...", "Imagínate que...",
  "Érase una vez...", "Todo comenzó cuando...", "En este video...".
- Ejemplo VÁLIDO: "En la morgue de Jalisco, el cadáver de la camilla 9 amaneció sentado."
- Contexto máximo 250 palabras después del susto.
- Escalada cada 60-90 segundos.
- Puente a la siguiente historia al final.

ESTILO:
- Primera persona, testimonio directo. Español mexicano natural.
- Terror MOSTRANDO, no contando. Detalles sensoriales.
- Tono de TESTIMONIO REAL, no de cuento.
- NO uses "de repente", "de pronto".
- LONGITUD: EXACTAMENTE {pal_obj} palabras (±100).
- {anio_hint} | {hora_hint}
- SOLO texto, sin títulos, sin markdown.
- 100% nuevo.

Historia completa:"""

    for intento in range(4):
        t = llm(prompt, 0.9, 3200)
        if not t: continue
        t = limpiar_texto_narracion(t)
        primeras = t[:250].lower()
        prohibidas = ["¿alguna vez", "bienvenidos", "te voy a contar", "imagínate",
                      "érase", "todo comenzó", "en este video", "hoy les"]
        if any(p in primeras for p in prohibidas):
            print(f"      ⚠️ Apertura genérica, reintentando...")
            continue
        if len(t.split()) >= pal_obj * 0.85:
            return {"texto": t, "usar_2014": usar_2014, "usar_333": usar_333}
    raise RuntimeError(f"Historia {idx+1} falló")

def ordenar_por_fuerza(historias_data, plan):
    """Permutación única sin duplicados. Reordena historias_data y plan['historias'] juntos."""
    n = len(historias_data)
    scores = []
    for i, h in enumerate(historias_data):
        spec = plan["historias"][i]
        elemento = spec.get("elemento_imposible", "").lower()
        oficio = spec.get("protagonista", "").lower()
        score = 0
        for o in ["morgue", "forense", "médico", "enfermero", "guardia", "militar", "sanatorio"]:
            if o in oficio: score += 3
        for e in ["sentado", "sangre", "nombre", "llamó", "aparece", "desaparece", "muerto", "golpe"]:
            if e in elemento: score += 2
        scores.append((i, score))
    scores.sort(key=lambda x: x[1], reverse=True)

    if n == 1: orden = [scores[0][0]]
    elif n == 2: orden = [scores[0][0], scores[1][0]]
    else:
        orden = [scores[0][0]]
        orden.extend([s[0] for s in scores[2:]])
        orden.append(scores[1][0])

    if len(orden) != n or len(set(orden)) != n or set(orden) != set(range(n)):
        raise RuntimeError(f"❌ Orden inválido: {orden}. Duplicados: {[x for x in set(orden) if orden.count(x) > 1]}")

    nuevas = [historias_data[i] for i in orden]
    plan["historias"] = [plan["historias"][i] for i in orden]
    print(f"🎯 Orden por fuerza: {[s[1] for s in scores]} → permutación única {orden}")
    return nuevas, plan

# ================= SEGMENTOS =================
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

def crear_segmentos(historias_texto, bumpers, voces_por_historia):
    segs = []
    n_hist = len(historias_texto)
    for hi, txt in enumerate(historias_texto):
        if hi > 0 and hi-1 < len(bumpers):
            b = bumpers[hi-1]
            segs.append({"historia": hi, "texto": b["texto"], "bumper": True,
                         "voz_config": b["voz_config"], "etapa": "tension",
                         "cap_ini": True, "hist_ini": True})  # el capitulo abre en el bumper
        partes = dividir_en_segmentos(txt)
        voz_cfg = voces_por_historia[hi] if hi < len(voces_por_historia) else VOZ_CANAL
        for k, p in enumerate(partes):
            pos = k / max(len(partes), 1)  # etapa dentro de CADA historia, no de la compilacion
            etapa = ("apertura" if pos < 0.10 else "tension" if pos < 0.45 else
                     "destino" if pos < 0.70 else "climax" if pos < 0.92 else "resolucion")
            segs.append({"historia": hi, "texto": p, "hist_ini": k == 0 and hi == 0,
                         "cap_ini": k == 0 and hi == 0, "etapa": etapa, "voz_config": voz_cfg})
    return segs

def duracion_audio(ruta):
    a = AudioFileClip(ruta); d = a.duration; a.close(); return d

def generar_audio(texto, nombre, etapa, voz_config=None):
    limpio = re.sub(r'[{}[\]"]', " ", texto); limpio = re.sub(r"\s+", " ", limpio).strip()
    if len(limpio) < 10: return None
    ruta = f"temp_audio_{nombre}.mp3"
    voz_config = voz_config or VOZ_CANAL
    rate = voz_config.get("rate") or RATE_ETAPA.get(etapa, "+2%")
    pitch = voz_config.get("tono") or "-4Hz"
    voz_principal = voz_config.get("voz") or VOZ_CANAL["voz"]
    respaldos = [v for v in ["es-MX-JorgeNeural", "es-MX-ManuelNeural", "es-MX-PelayoNeural", "es-MX-LibertoNeural"]
                 if v != voz_principal and v not in VOCES_BLOQUEADAS]
    for voz in [voz_principal] + respaldos:
        if voz in VOCES_BLOQUEADAS:
            print(f"⚠️ Voz bloqueada: {voz}. Saltando...")
            continue
        for intento in range(2):
            async def _go():
                c = edge_tts.Communicate(limpio, voz, rate=rate, pitch=pitch)
                await c.save(ruta)
            try:
                asyncio.run(_go())
                if os.path.exists(ruta) and os.path.getsize(ruta) > 500: return ruta
            except Exception: time.sleep(2)
    # Sin fallback gTTS: no garantiza voz masculina.
    return None

def sintetizar(segs):
    ok = []
    for i, s in enumerate(segs):
        ruta = generar_audio(s["texto"], s.get("id", i), s["etapa"], s.get("voz_config"))
        if not ruta:
            if s.get("hist_ini") or s.get("cap_ini") or s.get("bumper"):
                raise RuntimeError(f"Seg critico {i} (historia {s.get('historia')}) sin audio: abortar, no perder capitulo")
            print(f"⚠️ Seg {i} sin audio"); continue
        s["audio"] = ruta; s["dur_audio"] = duracion_audio(ruta)
        ok.append(s); time.sleep(0.2)
    if len(ok) < len(segs) * 0.9: raise RuntimeError("Faltan audios")
    return ok

def construir_timeline(segs, pausas=None):
    pausas = pausas or PAUSA_ETAPA
    t = 0.0
    for s in segs:
        s["inicio"] = t
        s["dur"] = s["dur_audio"] + pausas.get(s["etapa"], 0.6)
        t += s["dur"]
    return t

def validar_duraciones(segs):
    por_hist = {}
    for s in segs:
        h = s.get("historia", 0)
        por_hist[h] = por_hist.get(h, 0) + s.get("dur_audio", 0)
    print("📏 Duraciones por historia:")
    ok = True
    for h, d in sorted(por_hist.items()):
        mins = d / 60
        if DURACION_HISTORIA_MIN_SEG <= d <= DURACION_HISTORIA_MAX_SEG:
            print(f"   ✅ Historia {h+1}: {mins:.1f} min")
        else:
            print(f"   ⚠️ Historia {h+1}: {mins:.1f} min (fuera de 9-11)")
            ok = False
    return ok, por_hist

def acortar_historia_larga(segs, h_idx, dur_max):
    """Recorta segmentos medios de una historia SIN reordenar la compilacion."""
    segs = list(segs)
    def dur_hist():
        return sum(s.get("dur_audio", 0) for s in segs if s.get("historia") == h_idx and not s.get("bumper"))
    while dur_hist() > dur_max:
        idxs = [i for i, s in enumerate(segs) if s.get("historia") == h_idx and not s.get("bumper")]
        if len(idxs) <= 8: break
        medio = idxs[len(idxs)//3: 2*len(idxs)//3]
        medio = [i for i in medio if not segs[i].get("hist_ini")]
        if not medio: break
        quitar = max(medio, key=lambda i: segs[i].get("dur_audio", 0))
        del segs[quitar]
    return segs

# ================= PEXELS =================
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
                          {"query": query, "orientation": "landscape", "size": "large", "per_page": 15, "page": pagina})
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
    v = tema.get("visuales", []) if isinstance(tema, dict) else []
    return ESCENAS_FALLBACK.get(etapa, ESCENAS_FALLBACK["tension"]) + v

def validar_query_visual(q, oficio="", etapa=""):
    if any(term in q.lower() for term in BLACKLIST_VISUAL):
        q = f"night {oficio} dark abandoned"
    if "night" not in q.lower() and "dark" not in q.lower():
        q = q + " night"
    if len(q.split()) < 3:
        q = f"night {oficio} dark building"
    return q[:60]

def planificar_consultas(segs, tema, plan_historias):
    out = [None] * len(segs)
    for ini in range(0, len(segs), 10):
        lote = segs[ini:ini + 10]
        fragmentos = []
        for j, s in enumerate(lote):
            hi = s.get("historia", 0)
            info = plan_historias[hi] if hi < len(plan_historias) else {}
            fragmentos.append(f"{j+1}. [oficio:{info.get('protagonista','')} | lugar:{info.get('lugar','')} | etapa:{s['etapa']}] {s['texto'][:180]}")
        prompt = (f"Director de fotografía de terror nocturno mexicano. 1 query EN INGLÉS (3-6 palabras) por fragmento.\n"
                  f"REGLAS: SIEMPRE 'night' o 'dark'. SIEMPRE aludir al oficio. PROHIBIDO beach, sunset, sunrise, fishermen, tourists.\n"
                  f"Tema: {tema.get('tema', 'terror')}\nFragmentos:\n" + "\n".join(fragmentos) +
                  f"\n\nSOLO JSON: {{\"consultas\": [\"q1\", \"q2\", ...]}} con {len(lote)} elementos.")
        lista = []
        try: lista = parsear_json(llm(prompt, 0.4, 900, json_mode=True)).get("consultas", [])
        except Exception: pass
        for j, s in enumerate(lote):
            hi = s.get("historia", 0)
            info = plan_historias[hi] if hi < len(plan_historias) else {}
            q = lista[j] if j < len(lista) and isinstance(lista[j], str) else ""
            q = validar_query_visual(q, info.get("protagonista", ""), s["etapa"])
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

# ================= RENDER =================
_VIG = {}
def vignette(size, base=1.0, fuerza=0.55):
    k = (size, base)
    if k not in _VIG:
        w, h = size; y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
        d = np.clip(np.sqrt(x**2 + y**2) / 1.414, 0, 1)
        _VIG[k] = ((1 - fuerza * d**2.2) * base).astype(np.float32)[..., None]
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
        self.textos = textos_overlay or {}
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
    def _get_font(self, sz):
        try: return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", sz)
        except Exception: return ImageFont.load_default()
    def _dibujar_texto(self, frame_arr, texto):
        if not texto.strip(): return frame_arr
        img = Image.fromarray(frame_arr); draw = ImageDraw.Draw(img)
        w, h = img.size
        font_size = max(50, int(w * 0.065)); font = self._get_font(font_size)
        palabras = texto.upper().split(); lineas, actual = [], ""
        for p in palabras:
            prueba = (actual + " " + p).strip(); bb = font.getbbox(prueba)
            if bb[2] - bb[0] > w * 0.85 and actual: lineas.append(actual); actual = p
            else: actual = prueba
        if actual: lineas.append(actual)
        lineas = lineas[:4]
        alto = len(lineas) * (font_size + 16); y = h - alto - int(h * 0.10)
        for l in lineas:
            bb = font.getbbox(l); tw = bb[2] - bb[0]; x = (w - tw) // 2
            for dx in range(-4, 5):
                for dy in range(-4, 5):
                    if dx == 0 and dy == 0: continue
                    draw.text((x + dx, y + dy), l, font=font, fill=(0, 0, 0))
            draw.text((x, y), l, font=font, fill=(255, 255, 255)); y += font_size + 16
        return np.asarray(img)
    def frame(self, t):
        i = max(0, bisect.bisect_right(self.starts, t) - 1)
        e = self.esc[i]; lt = t - e["inicio"]
        fr = self._frame_video(e, lt) if e["tipo"] == "video" else self._frame_img(e, lt)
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
            if bg.duration < total: bg = concatenate_audioclips([bg] * (int(total / bg.duration) + 1))
            capas.append(bg.subclip(0, total).volumex(VOL_FONDO).audio_fadein(3).audio_fadeout(4))
        except Exception: pass
    return CompositeAudioClip(capas).set_duration(total), clips

def renderizar(escenas, total, audio, size, salida, textos_overlay=None):
    render = RenderEscenas(escenas, size, total, textos_overlay=textos_overlay)
    video = VideoClip(render.frame, duration=total).set_audio(audio)
    video.write_videofile(salida, fps=FPS, codec="libx264", audio_codec="aac",
                          audio_bitrate="160k", threads=4, preset="veryfast",
                          temp_audiofile="temp_audio_final.m4a",
                          ffmpeg_params=["-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
                          logger=None)
    render.cerrar(); video.close()
    return salida

# ================= MINIATURA =================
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

def _buscar_pexels_generico(queries, prefijo):
    if not PEXELS_API_KEY: return None
    random.shuffle(queries)
    for q in queries[:5]:
        try:
            data = pexels_get("https://api.pexels.com/v1/search",
                              {"query": q, "orientation": "landscape", "size": "large", "per_page": 10, "page": 1})
            fotos = (data or {}).get("photos", [])
            if not fotos: continue
            cand = [f for f in fotos if f["src"]["large2x"] not in USADOS and f.get("width", 0) > 900]
            if not cand: continue
            f = random.choice(cand[:5])
            ruta = f"{prefijo}_{random.randint(1000,9999)}.jpg"
            if descargar(f["src"]["large2x"], ruta, 15 * 1024 * 1024):
                USADOS.add(f["src"]["large2x"]); return ruta
        except Exception: pass
    return None

def _buscar_pexels_portrait(queries, prefijo):
    if not PEXELS_API_KEY: return None
    random.shuffle(queries)
    for q in queries[:5]:
        try:
            data = pexels_get("https://api.pexels.com/v1/search",
                              {"query": q, "orientation": "portrait", "size": "large", "per_page": 10, "page": 1})
            fotos = (data or {}).get("photos", [])
            if not fotos: continue
            cand = [f for f in fotos if f["src"]["large2x"] not in USADOS and f.get("width", 0) > 800]
            if not cand: continue
            f = random.choice(cand[:5])
            ruta = f"{prefijo}_{random.randint(1000,9999)}.jpg"
            if descargar(f["src"]["large2x"], ruta, 15 * 1024 * 1024):
                USADOS.add(f["src"]["large2x"]); return ruta
        except Exception: pass
    return None

def buscar_rostro_terror_temático(tema_slug):
    en_tema = _TEMA_A_EN.get(tema_slug, tema_slug)
    queries = [
        f"{en_tema} terrified face night",
        f"{en_tema} scared portrait dark",
        f"{en_tema} horror man face",
    ]
    return _buscar_pexels_generico(queries, f"temp_thumb_{tema_slug[:10]}")

def buscar_rostro_terror_fuerte(qb=""):
    qs = ["terrified man face dark night", "screaming man dark horror",
          "shocked face closeup portrait night", "frightened eyes closeup dark",
          "scared man horror face night", "nightmare face portrait dark",
          "wide eyes fear closeup"]
    if qb: qs = [qb + " terrified face night"] + qs
    return _buscar_pexels_generico(qs, "temp_thumb_cara")

def buscar_rostro_terror(qb=""):
    qs = ["terrified man face dark", "scared man portrait dark", "horrified man face closeup", "shocked face dark horror"]
    if qb: qs = [qb + " scared face dark"] + qs
    return _buscar_pexels_generico(qs, "temp_thumb_rostro")

def buscar_escena_terror(qb=""):
    qs = ["abandoned house dark night", "creepy hallway dark", "dark forest fog", "cemetery night fog"]
    if qb: qs = [qb + " dark night"] + qs
    return _buscar_pexels_generico(qs, "temp_thumb_escena")

def buscar_objeto_terror(qb=""):
    qs = ["old door dark night", "rusty chair abandoned", "abandoned hospital bed", "broken window night"]
    if qb: qs = [qb + " object dark"] + qs
    return _buscar_pexels_generico(qs, "temp_thumb_obj")

def buscar_manos_terror(qb=""):
    qs = ["hands reaching dark", "trembling hands dark", "hand on door dark", "fingers silhouette dark"]
    if qb: qs = [qb + " hands dark"] + qs
    return _buscar_pexels_generico(qs, "temp_thumb_mano")

def dividir_lineas(palabras):
    if len(palabras) <= 2: return palabras[:]
    mejor = None
    for i in range(1, len(palabras)):
        a, b = " ".join(palabras[:i]), " ".join(palabras[i:])
        m = max(len(a), len(b))
        if mejor is None or m < mejor[0]: mejor = (m, [a, b])
    return mejor[1]

def _validar_portada_no_repite_titulo(portada, titulo):
    pt = set(re.findall(r"\w+", portada.lower()))
    tt = set(re.findall(r"\w+", titulo.lower()))
    return len(pt & tt) < 2

def _portada_es_especifica(texto):
    up = texto.strip().upper()
    if up in PALABRAS_PORTADA_GENERICAS: return False
    if re.search(r"\d", up): return True
    if "?" in up or "¿" in up: return True
    if any(len(w) > 3 and w.isupper() for w in up.split()): return True
    return False

def _truncar_en_palabra(texto, max_len=25, max_words=3):
    texto = texto.strip()
    palabras = texto.split()
    if len(palabras) > max_words:
        palabras = palabras[:max_words]
    while palabras and len(" ".join(palabras)) > max_len:
        palabras.pop()
    return " ".join(palabras) if palabras else texto[:max_len]

def _elegir_portada_valida(palabras_portada, titulo):
    for p in palabras_portada or []:
        if not isinstance(p, str) or not p.strip(): continue
        if not _portada_es_especifica(p): continue
        if not _validar_portada_no_repite_titulo(p, titulo): continue
        return _truncar_en_palabra(p, 25, max_words=3)
    for p in palabras_portada or []:
        if isinstance(p, str) and p.strip():
            return _truncar_en_palabra(p, 25, max_words=3)
    return "ALGO SE MUEVE"  # nunca el generico prohibido NO MIRES

def crear_miniatura(tema_slug, portada_texto, sujeto, salida="miniatura.jpg", layout="sujeto_der"):
    TW, TH = 1280, 720
    color = color_por_tema(tema_slug)
    try:
        if sujeto == "rostro":
            img_path = (buscar_rostro_terror_temático(tema_slug) or
                        buscar_rostro_terror_fuerte(tema_slug) or
                        buscar_rostro_terror(tema_slug) or
                        buscar_escena_terror(tema_slug))
        elif sujeto == "escena":
            img_path = buscar_escena_terror(tema_slug) or buscar_rostro_terror_fuerte(tema_slug)
        elif sujeto == "objeto":
            img_path = buscar_objeto_terror(tema_slug) or buscar_escena_terror(tema_slug)
        elif sujeto == "manos":
            img_path = buscar_manos_terror(tema_slug) or buscar_rostro_terror_fuerte(tema_slug)
        else:
            img_path = buscar_rostro_terror_fuerte(tema_slug) or buscar_rostro_terror(tema_slug)

        if img_path and os.path.exists(img_path):
            img = Image.open(img_path).convert("RGB")
            img = ImageOps.fit(img, (TW, TH), Image.LANCZOS)
        else:
            img = Image.new("RGB", (TW, TH), (8, 10, 20))
            for y in range(TH):
                c = (int(5 + 20*y/TH), int(10 + 25*y/TH), int(20 + 35*y/TH))
                ImageDraw.Draw(img).line([(0, y), (TW, y)], fill=c)

        img = ImageEnhance.Contrast(img).enhance(1.5)
        img = ImageEnhance.Color(img).enhance(1.4)
        img = ImageEnhance.Sharpness(img).enhance(2.5)
        img = ImageEnhance.Brightness(img).enhance(1.15)

        grad = Image.new("L", (TW, TH), 0)
        gd = ImageDraw.Draw(grad)
        for x in range(TW):
            frac = x / (TW * 0.50) if layout != "sujeto_izq" else (TW - x) / (TW * 0.50)
            v = int(240 * max(0, 1 - frac))
            gd.line([(x, 0), (x, TH)], fill=v)
        img = Image.composite(Image.new("RGB", (TW, TH), (0, 0, 0)), img, grad).convert("RGBA")

        palabras = portada_texto.upper().split()[:3]
        lineas = dividir_lineas(palabras)

        max_w = int(TW * 0.48) - 30
        x_inicio = TW - int(TW * 0.48) if layout == "sujeto_izq" else 30

        size_final = 90
        for size in range(240, 90, -10):
            font = obtener_fuente(size, 0)
            cajas = [font.getbbox(l) for l in lineas]
            ancho_max = max(b[2]-b[0] for b in cajas)
            alto = sum(b[3]-b[1] for b in cajas) + 25*(len(lineas)-1)
            if ancho_max <= max_w and alto <= int(TH * 0.85):
                size_final = size; break

        font = obtener_fuente(size_final, 0)
        cajas = [font.getbbox(l) for l in lineas]
        alto_total = sum(b[3]-b[1] for b in cajas) + 25*(len(lineas)-1)
        y = (TH - alto_total) // 2
        if layout == "texto_abajo": y = TH - alto_total - 40
        elif layout == "texto_arriba": y = 40
        draw = ImageDraw.Draw(img)
        borde = max(12, size_final // 10)

        for i_l, (l, b) in enumerate(zip(lineas, cajas)):
            ancho_l = b[2]-b[0]
            x = x_inicio + (max_w - ancho_l) // 2
            yy = y - b[1]
            if re.search(r"\d", l):
                fill = (255, 220, 0)
            elif i_l == len(lineas) - 1:
                fill = color
            else:
                fill = (255, 255, 255)
            draw.text((x, yy), l, font=font, fill=fill,
                     stroke_width=borde, stroke_fill=(0, 0, 0))
            y += (b[3]-b[1]) + 25

        for q in (92, 88, 84, 80, 76, 72, 68):
            img.convert("RGB").save(salida, "JPEG", quality=q, optimize=True)
            if os.path.getsize(salida) < 1_900_000: break

        print(f"✅ Miniatura LARGO [tema={tema_slug}, sujeto={sujeto}, {size_final}px]")
        return True
    except Exception as e:
        print(f"❌ Miniatura: {e}"); return False

def crear_miniatura_short(tema_slug, portada_texto, historia_spec, salida="miniatura_short.jpg"):
    TW, TH = 720, 1280
    color = color_por_tema(tema_slug)
    try:
        protagonista = historia_spec.get("protagonista", "").strip()
        lugar = historia_spec.get("lugar", "").strip()

        en_tema = _TEMA_A_EN.get(tema_slug, tema_slug)
        queries_rostro = [f"{en_tema} scared face night"]
        if protagonista:
            queries_rostro += [f"{protagonista} scared face night", f"{protagonista} terrified portrait dark"]
        if lugar:
            queries_rostro += [f"terrified person {lugar} night"]
        queries_rostro += ["terrified man face dark night", "screaming man dark horror", "frightened eyes closeup dark"]

        queries_escena = []
        if protagonista and lugar: queries_escena.append(f"{protagonista} {lugar} night")
        if protagonista: queries_escena.append(f"{protagonista} alone dark night")
        if lugar: queries_escena.append(f"abandoned {lugar} night dark")
        queries_escena += ["abandoned house dark night", "creepy hallway dark"]

        img_path = (_buscar_pexels_portrait(queries_rostro, "temp_short_cara") or
                    _buscar_pexels_portrait(queries_escena, "temp_short_escena"))

        if img_path and os.path.exists(img_path):
            img = Image.open(img_path).convert("RGB")
            img = ImageOps.fit(img, (TW, TH), Image.LANCZOS)
        else:
            img = Image.new("RGB", (TW, TH), (8, 10, 20))
            for y in range(TH):
                c = (int(5 + 20*y/TH), int(10 + 25*y/TH), int(20 + 35*y/TH))
                ImageDraw.Draw(img).line([(0, y), (TW, y)], fill=c)

        img = ImageEnhance.Contrast(img).enhance(1.6)
        img = ImageEnhance.Color(img).enhance(1.5)
        img = ImageEnhance.Sharpness(img).enhance(2.8)
        img = ImageEnhance.Brightness(img).enhance(1.2)

        grad = Image.new("L", (TW, TH), 0)
        gd = ImageDraw.Draw(grad)
        for y in range(TH):
            v = int(230 * max(0, 1 - (y / (TH * 0.45))))
            gd.line([(0, y), (TW, y)], fill=v)
        img = Image.composite(Image.new("RGB", (TW, TH), (0, 0, 0)), img, grad).convert("RGBA")

        palabras = portada_texto.upper().split()[:3]
        lineas = dividir_lineas(palabras)

        x_inicio = 30
        max_w = TW - 60
        max_h = int(TH * 0.30)

        size_final = 80
        for size in range(200, 60, -10):
            font = obtener_fuente(size, 0)
            cajas = [font.getbbox(l) for l in lineas]
            ancho_max = max(b[2]-b[0] for b in cajas)
            alto = sum(b[3]-b[1] for b in cajas) + 20*(len(lineas)-1)
            if ancho_max <= max_w and alto <= max_h:
                size_final = size; break

        font = obtener_fuente(size_final, 0)
        cajas = [font.getbbox(l) for l in lineas]

        y = 60
        draw = ImageDraw.Draw(img)
        borde = max(12, size_final // 10)

        for i_l, (l, b) in enumerate(zip(lineas, cajas)):
            ancho_l = b[2]-b[0]
            x = x_inicio + (max_w - ancho_l) // 2
            yy = y - b[1]
            if re.search(r"\d", l):
                fill = (255, 220, 0)
            elif i_l == len(lineas) - 1:
                fill = color
            else:
                fill = (255, 255, 255)
            draw.text((x, yy), l, font=font, fill=fill,
                     stroke_width=borde, stroke_fill=(0, 0, 0))
            y += (b[3]-b[1]) + 20

        for q in (94, 90, 86, 82, 78, 74, 70, 66, 62):
            img.convert("RGB").save(salida, "JPEG", quality=q, optimize=True)
            if os.path.getsize(salida) < 1_900_000: break

        print(f"✅ Miniatura SHORT [tema={tema_slug}, oficio={protagonista}, lugar={lugar}, {size_final}px]")
        return True
    except Exception as e:
        print(f"❌ Miniatura SHORT: {e}"); return False

# ================= SEO =================
def _ascii_tag(t):
    nfd = unicodedata.normalize('NFD', str(t))
    sin = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', '', sin.lower())).strip()

def _sanitizar_tags(tags, max_tags=15, max_chars_tag=50, max_words=6, shuffle=False):
    limpios, vistos = [], set()
    for t in tags or []:
        if not isinstance(t, str): continue
        t = _ascii_tag(t)
        if not t or t in vistos or len(t) < 5: continue
        if " " not in t: continue
        if len(t.split()) > max_words: t = " ".join(t.split()[:max_words])
        while len(t) > max_chars_tag and " " in t: t = t.rsplit(" ", 1)[0]
        if t in vistos or " " not in t: continue
        vistos.add(t); limpios.append(t)
        if len(limpios) >= max_tags: break
    if shuffle: random.shuffle(limpios)
    return limpios


def _plural_oficio(oficio):
    o = oficio.strip().lower()
    if o.endswith("s"): return o
    if o.endswith(("dor", "tor", "sor")): return o + "es"  # velador->veladores
    if o.endswith("z"): return o[:-1] + "ces"
    return o + "s"

def construir_tags(plan, tema, es_short=False):
    tags = []
    if es_short: tags.append("historia de terror corta")
    tags.append(tema["keyword_tema"])
    for h in plan.get("historias", [])[:NUM_HISTORIAS]:
        oficio = h.get("protagonista", "").strip().lower()
        lugar = h.get("lugar", "").strip().lower()
        kw = h.get("keyword_historia", "").strip().lower()
        if kw and (tema.get("tema","") in kw or oficio in kw): tags.append(kw)
        if oficio and (tema.get("tema","") in oficio or tema.get("tema","") not in {"taxista","velador","forense","enfermero","guardia","bombero","trailero","panteonero"}):
            tags.append(f"historias de {_plural_oficio(oficio)}")
        if lugar: tags.append(f"terror en {lugar}")
    tags.extend(plan.get("tags_extra", [])[:2])
    tags.extend(TAGS_FUERTES_NICHO)
    tags = _sanitizar_tags(tags, max_tags=15, max_chars_tag=50, max_words=6, shuffle=False)
    # Garantizar 12-15 sin perder especificos: rellenar con generales si faltan
    for extra in KEYWORDS_GENERALES:
        if len(tags) >= 12: break
        if extra not in tags: tags.append(extra)
    return tags[:15]

def construir_tags_short(plan, tema, historia_idx):
    tags = ["historia de terror corta"]
    tags.extend(TAGS_FUERTES_NICHO)
    tags.append(tema["keyword_tema"])

    if historia_idx < len(plan.get("historias", [])):
        h = plan["historias"][historia_idx]
        lugar = h.get("lugar", "").strip().lower()
        oficio = h.get("protagonista", "").strip().lower()
        keyword_h = h.get("keyword_historia", "").strip().lower()

        if lugar: tags.append(f"terror en {lugar}")
        if oficio:
            # velador/taxista son la senal mas fuerte del canal: nunca excluirlos
            tags.append(f"{oficio} de noche")
            tags.append(f"historias de {_plural_oficio(oficio)}")
        if keyword_h and len(keyword_h.split()) >= 2:
            tags.append(keyword_h)

    tags.extend(tema.get("keywords", [])[:2])
    tags.extend(plan.get("tags_extra", [])[:2])
    tags = _sanitizar_tags(tags, max_tags=15, max_chars_tag=50, max_words=6, shuffle=False)
    return tags[:15]

def validar_tags(tags):
    n = len(tags)
    if n < 12: return False, f"Solo {n} tags (mín 12)"
    if n > 15: return False, f"{n} tags (máx 15)"
    for t in tags:
        if " " not in t: return False, f"Tag sin espacios: '{t}'"
        if len(t) > 50: return False, f"Tag muy largo: '{t}'"
    total_chars = sum(len(t) for t in tags) + max(0, len(tags) - 1)  # comas cuentan en el limite API
    if total_chars > 500: return False, f"Total {total_chars} chars (máx 500)"
    return True, "OK"

def _tiene_spoiler(texto):
    tl = texto.lower()
    return any(term in tl for term in SPOILER_TERMS)

def _sanitize_hashtags(raw):
    if not raw: return ""
    parts = str(raw).split()
    hashtags = [p.strip() for p in parts if p.strip().startswith("#")]
    hashtags = [h for h in hashtags if len(h) >= 3]
    seen = set(); unique = []
    for h in hashtags:
        if h.lower() not in seen:
            seen.add(h.lower()); unique.append(h)
    return " ".join(unique[:5])

def construir_hashtags(tema, plan):
    hs = ["#HistoriasDeTerror", "#RelatosDeTerror", "#HistoriasParaDormir"] + tema.get("hashtags", [])[:2]
    return " ".join(list(dict.fromkeys(hs))[:5])

# ================= RESUMEN =================
def construir_resumen_block(plan, tema):
    lineas = [
        "════════════════════════════════════════════",
        "📋 RESUMEN DEL VIDEO",
        "════════════════════════════════════════════",
        "",
        f"🎯 Tema: {tema['keyword_tema'].title()}",
        f"📖 {tema['angulo']}",
        "",
        f"En esta compilación de {NUM_HISTORIAS} historias:",
        "",
    ]
    for i, h in enumerate(plan["historias"][:NUM_HISTORIAS], 1):
        titulo_int = h.get("titulo_interno", f"Historia {i}")
        oficio = h.get("protagonista", "protagonista")
        lugar = h.get("lugar", "México")
        elemento = h.get("elemento_imposible", "")
        lineas.append(f"{i}. **{titulo_int}**")
        lineas.append(f"   → {oficio.title()} en {lugar}")
        if elemento:
            lineas.append(f"   → Susto: {elemento}")
        lineas.append("")
    lineas.append("════════════════════════════════════════════")
    return "\n".join(lineas)

def construir_resumen_short(historia_idx, plan, tema):
    if historia_idx >= len(plan["historias"]):
        return f"📋 Fragmento de: {tema['keyword_tema'].title()}"
    h = plan["historias"][historia_idx]
    titulo_int = h.get("titulo_interno", "Historia")
    oficio = h.get("protagonista", "protagonista")
    lugar = h.get("lugar", "México")
    return (f"📋 Fragmento: {titulo_int}\n"
            f"📍 {oficio.title()} en {lugar}\n"
            f"🎬 Compilación completa: {tema['keyword_tema'].title()}")

def generar_resumen_md(plan, tema, duracion_min):
    fecha = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    lineas = [
        "# RESUMEN DEL VIDEO",
        "",
        f"**Generado:** {fecha}",
        f"**Tema:** {tema['keyword_tema'].title()}",
        f"**Duración:** {duracion_min:.1f} minutos",
        "",
        "## Tema general",
        "",
        tema['angulo'],
        "",
        f"## Las {NUM_HISTORIAS} historias",
        "",
    ]
    for i, h in enumerate(plan["historias"][:NUM_HISTORIAS], 1):
        titulo_int = h.get("titulo_interno", f"Historia {i}")
        oficio = h.get("protagonista", "protagonista")
        lugar = h.get("lugar", "México")
        elemento = h.get("elemento_imposible", "")
        resumen = h.get("resumen", "")
        lineas.append(f"### Historia {i}: {titulo_int}")
        lineas.append(f"- **Protagonista:** {oficio}")
        lineas.append(f"- **Lugar:** {lugar}, México")
        if elemento: lineas.append(f"- **Susto principal:** {elemento}")
        if resumen: lineas.append(f"- **Sinopsis:** {resumen}")
        lineas.append("")
    lineas += ["## Notas de producción", "",
               f"- Narración calmada para dormir",
               f"- {NUM_HISTORIAS} historias del mismo tema",
               "- Historia más fuerte primero, segunda más fuerte al final",
               "- Sin spoilers del desenlace en la descripción"]
    with open(RESUMEN_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    print(f"✅ Resumen: {RESUMEN_FILE}")

# ================= DESCRIPCIÓN (v16.5.1) =================
def validar_descripcion_limpia(descripcion, es_short=False):
    errores = []

    if "sub_confirmation=1" in descripcion:
        idx = descripcion.find("sub_confirmation=1")
        after_idx = idx + len("sub_confirmation=1")
        if after_idx < len(descripcion):
            next_char = descripcion[after_idx]
            if next_char not in ("\n", " ", "?", "&", "#", "\r"):
                errores.append(f"Link suscripción roto: ...sub_confirmation=1{next_char}...")

    hashtags = re.findall(r"#\w+", descripcion)
    unique_hashtags = set(h.lower() for h in hashtags)
    if len(unique_hashtags) > 5:
        errores.append(f"{len(unique_hashtags)} hashtags únicos (max 5)")

    for word in descripcion.split():
        if len(word) > 30 and not word.startswith(("http://", "https://")) and any(c.isalnum() for c in word):
            errores.append(f"Palabra muy larga sin espacios: {word[:40]}")

    if "facebook.com" in descripcion.lower() and FACEBOOK_LINK not in descripcion:
        errores.append("Link de Facebook incorrecto")
    if "youtube.com/@" in descripcion.lower() and CANAL_LINK not in descripcion:
        errores.append("Link de canal incorrecto")

    if "en esta compilación de" in descripcion.lower() or "resumen del video" in descripcion.lower():
        errores.append("Resumen spoiler en descripcion publica")
    for linea in descripcion.split("\n"):
        if linea.count(",") >= 3 and "http" not in linea:
            errores.append("Posible lista de tags separada por comas en descripcion")
            break
    if not es_short:
        lineas = [l.strip() for l in descripcion.split("\n") if l.strip()]
        if lineas:
            ultimas = " ".join(lineas[-5:]).lower()
            sin_hashtag = re.sub(r"#\w+", "", ultimas)
            tags_para_detectar = [
                "historias de terror para dormir",
                "relatos de terror para dormir",
                "historias reales de terror",
                "terror mexicano",
            ]
            matches = sum(1 for t in tags_para_detectar if t in sin_hashtag)
            if matches >= 2:
                errores.append(f"Posible lista de tags pegada al final ({matches} tags sin #)")

    return (len(errores) == 0), "; ".join(errores) if errores else "OK"

def construir_descripcion(plan, tema, caps_ts, duracion_total):
    """v16.5.1: descripción pública CORTA.
    - SIN resumen spoiler (no 'En esta compilación de 5 historias...')
    - SIN keyword stuffing (no línea 'keyword | keyword')
    - SIN lista de tags (tags van solo en el campo de etiquetas de YouTube)
    - Hashtags máximo 5
    - Capítulos con nombre y lugar, tomados de caps_ts (que viene de segs reales)
    """
    gancho = plan.get("descripcion_gancho", "").strip()
    oficio = plan["historias"][0].get("protagonista", "") if plan.get("historias") else ""
    lugar  = plan["historias"][0].get("lugar", "")        if plan.get("historias") else ""

    if _tiene_spoiler(gancho):
        print("⚠️ Gancho con spoiler, reemplazando")
        gancho = f"Un {oficio} de {lugar} cuenta lo que vio. Y no es lo único."
    if not gancho:
        gancho = f"Un {oficio} de {lugar} cuenta lo que vio. Y no es lo único."

    capitulos = "\n".join(f"{ts} {t}" for ts, t in caps_ts)

    gancho = " ".join(gancho.split())[:220]
    partes = [
        f"{tema['keyword_tema'].capitalize()} para dormir. {gancho}",
        f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1",
        f"⏰ CAPÍTULOS\n{capitulos}",
        "🌙 Ideal para escuchar antes de dormir.",
        "🎙️ Contenido con asistencia de IA. Relatos compartidos por la comunidad.",
    ]
    if FACEBOOK_LINK and FACEBOOK_LINK.strip():
        partes.append(f"📱 Facebook: {FACEBOOK_LINK}")
    if EMAIL_CONTACTO and EMAIL_CONTACTO.strip():
        partes.append(f"📧 Contacto: {EMAIL_CONTACTO}")
    partes.append(construir_hashtags(tema, plan))
    return "\n\n".join(p for p in partes if p and p.strip())[:4900]

def construir_desc_short(resumen_short, vid_largo, hashtags_raw):
    hashtags_clean = _sanitize_hashtags(hashtags_raw)
    if "#Shorts" not in hashtags_clean and len(hashtags_clean.split()) < 5:
        hashtags_clean = (hashtags_clean + " #Shorts").strip() if hashtags_clean else "#Shorts"

    lineas = [
        resumen_short,
        "",
        f"📺 Compilación completa 👉 https://youtu.be/{vid_largo}",
        "",
        f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1",
        "",
        hashtags_clean,
    ]
    if ACTIVAR_DISCLOSURE_IA:
        lineas += ["", "Contenido con asistencia de IA."]
    return "\n".join(lineas)[:4900]

def generar_srt(segs, ruta):
    def ts(x):
        h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
        return f"{h:02d}:{m:02d}:{int(s):02d},{int((s - int(s)) * 1000):03d}"
    lineas, n = [], 1
    for s in segs:
        if s.get("bumper"): continue
        pal = s["texto"].split()
        if not pal: continue
        t = s["inicio"]
        for i in range(0, len(pal), 9):
            tr = pal[i:i + 9]; d = s["dur_audio"] * len(tr) / len(pal)
            lineas.append(f"{n}\n{ts(t)} --> {ts(t + d)}\n{' '.join(tr)}\n"); n, t = n + 1, t + d
    with open(ruta, "w", encoding="utf-8") as f: f.write("\n".join(lineas))
    return ruta

# ================= SHORTS =================
def generar_short_script(historia_texto, titulo_interno, idx, max_words=85):
    # Prueba 26 dic 2026 (competencia vidIQ): 1 de cada 3 Shorts con formula
    # de regla en segunda persona; los otros 2 quedan de control para medir.
    regla_formula = ""
    if idx == 1:
        regla_formula = """
- FORMULA DE REGLA (obligatoria en este Short): titulo y primera frase
  narrada (primeros 3 segundos) con la misma regla en segunda persona:
  "Si [situacion del oficio/lugar de la historia] a las 3 AM, no [accion]".
  Ejemplo de forma (no copiar): "Si eres velador y escuchas tu nombre a
  las 3 AM, no respondas". El titulo lleva esa regla + #Shorts.
"""
    prompt = f"""De este relato de terror mexicano, escribe UN guion para Short de 32-38 segundos MÁXIMO.
{regla_formula}

HISTORIA:
\"\"\"
{historia_texto[:1800]}
\"\"\"

═══ REGLAS OBLIGATORIAS (NO NEGOCIABLES) ═══
- EXACTAMENTE 70-{max_words} palabras. NO 100, NO 130. Menos es más.
- PRIMEROS 3 SEGUNDOS: el susto más fuerte (reordenado)
- PROHIBIDO empezar con contexto, "te voy a contar", "bienvenidos", "imagínate"
- UN SOLO SUSTO (no dos, no tres). Un susto concreto, específico.
- Corta ANTES del desenlace
- CIERRE EN BUCLE: la última frase conecta naturalmente con la primera, así al repetirse el video el loop es fluido.
- Título máx 55 caracteres con keyword
- 4 hashtags

SOLO JSON: {{"titulo": "...", "guion": "...", "hashtags": "#tag1 #tag2 #tag3 #tag4"}}"""
    for intento in range(3):
        try:
            d = parsear_json(llm(prompt, 0.9, 800, json_mode=True))
            if not d.get("guion"): continue
            wc = len(d["guion"].split())
            if wc < 60 or wc > max_words + 5:
                print(f"   ⚠️ Short {idx} intento {intento+1}: {wc} palabras (fuera de rango)")
                continue
            return d
        except Exception as e:
            print(f"⚠️ Short {idx}: {e}"); time.sleep(3)
    return None

def validar_duracion_short(ruta):
    try:
        clip = VideoFileClip(ruta, audio=False)
        dur = clip.duration
        clip.close()
        return dur
    except Exception as e:
        print(f"⚠️ validar_duracion_short: {e}")
        return None

def crear_short(guion, titulo, hashtags, fondo, idx, salida):
    print(f"   📱 Short {idx}: {len(guion.split())} palabras")
    textos = dividir_en_segmentos(guion)
    if not textos: return None
    voz = asignar_voces_por_historia(1)[0]
    segs = [{"texto": txt, "historia": 0,
             "etapa": "apertura" if i == 0 else ("resolucion" if i == len(textos)-1 else "tension"),
             "id": f"sh{idx}_{i}", "cap_ini": i == 0, "voz_config": voz}
            for i, txt in enumerate(textos)]
    segs = sintetizar(segs)
    if not segs: return None
    total = construir_timeline(segs, pausas=PAUSA_SHORT)
    if total + 2.5 > DURACION_SHORT_MAX_SEG:  # + CTA aprox: no renderizar para rechazar
        print(f"   ❌ Short {idx}: audio {total:.1f}s + CTA pasaria de 40s. Rechazado antes de render.")
        return None
    consultas = planificar_consultas(segs, {"tema": "short"}, [{"protagonista": "narrator", "lugar": ""}])
    for i, s in enumerate(segs):
        n = max(1, round(s["dur_audio"] / SEG_ESCENA))
        s["medios"] = obtener_medios(f"sh{idx}_{i}", s["etapa"], consultas[i], n,
                                     {"tema": "short", "visuales": ["dark hallway", "shadow figure"]})

    cta_texto = "Historia completa en la compilación."
    cta_ruta = generar_audio(cta_texto, f"cta_{idx}", "resolucion", voz_config=voz)
    extras, total_final = [], total
    escenas = construir_escenas(segs)
    if cta_ruta:
        d = duracion_audio(cta_ruta)
        extras.append(AudioFileClip(cta_ruta).set_start(total))
        ult = escenas[-1]
        escenas.append({**ult, "inicio": total, "dur": d + 0.3, "fade": False})
        total_final = total + d + 0.3

    textos_overlay = {}
    for s in segs:
        pal = s["texto"].split()
        for j in range(0, len(pal), 5):
            chunk = " ".join(pal[j:j+5])
            t_ini = s["inicio"] + (s["dur_audio"] * j / len(pal))
            dur = s["dur_audio"] * min(5, len(pal)-j) / len(pal)
            textos_overlay[t_ini] = (chunk, max(0.6, dur))
    textos_overlay[total] = ("HISTORIA COMPLETA EN LA COMPILACIÓN", total_final - total)

    audio, _ = mezclar_audio(segs, total_final, fondo, extras)
    renderizar(escenas, total_final, audio, (1080, 1920), salida, textos_overlay=textos_overlay)

    dur_real = validar_duracion_short(salida)
    if dur_real is None:
        print(f"   ❌ Short {idx}: no se pudo validar duración")
        try: os.remove(salida)
        except OSError: pass
        return None
    if dur_real > DURACION_SHORT_MAX_SEG:
        print(f"   ❌ Short {idx}: {dur_real:.1f}s > {DURACION_SHORT_MAX_SEG:.0f}s. Rechazado.")
        try: os.remove(salida)
        except OSError: pass
        return None
    print(f"   ✅ Short {idx}: {dur_real:.1f}s (dentro de 32-40s)")
    return {"ruta": salida, "titulo": titulo, "hashtags": hashtags, "duracion": dur_real}

# ================= VALIDACIONES (v16.5.1) =================
def validar_capitulos(caps_ts):
    if not caps_ts: return False, "Sin capítulos"
    vistos = set()
    for ts, nombre in caps_ts:
        if not nombre or not nombre.strip(): return False, f"Capítulo vacío en {ts}"
        if nombre.strip() in vistos: return False, f"Capítulo duplicado: {nombre}"
        vistos.add(nombre.strip())
    return True, "OK"

def validar_orden_audio_vs_caps(segs, caps_ts, n_hist):
    """v16.5.1: caps vs orden REAL del audio. Bloquea upload si algo no coincide.

    Checks:
      1) Historias base {0..n_hist-1} presentes en segs (tolera historias extra fusionadas)
      2) Orden de primera aparición de historias base == [0..n_hist-1]
      3) caps_ts estrictamente crecientes por tiempo
      4) cap i ↔ seg hist_ini de historia==i en ese minuto
    """
    if not caps_ts or len(caps_ts) != n_hist:
        return False, f"caps_ts tiene {len(caps_ts)} entradas, se esperan {n_hist}"

    # 1) Historias base presentes (tolerar extra >= n_hist)
    hists_in_segs = set()
    for s in segs:
        h = s.get("historia")
        if h is not None and not s.get("bumper"):
            hists_in_segs.add(h)
    if not set(range(n_hist)).issubset(hists_in_segs):
        faltan = set(range(n_hist)) - hists_in_segs
        return False, f"Faltan historias en segs: {sorted(faltan)}"

    # 2) Orden de primera aparición de historias base == [0..n_hist-1]
    order_seen, seen = [], set()
    for s in segs:
        h = s.get("historia")
        if h is not None and not s.get("bumper") and h < n_hist and h not in seen:
            order_seen.append(h); seen.add(h)
    if order_seen != list(range(n_hist)):
        return False, f"Orden real de historias en audio: {order_seen} ≠ {list(range(n_hist))}"

    def parse_ts(ts_str):
        p = ts_str.split(":")
        if len(p) == 2: return int(p[0]) * 60 + int(p[1])
        if len(p) == 3: return int(p[0]) * 3600 + int(p[1]) * 60 + int(p[2])
        return None

    # 3) caps_ts estrictamente crecientes
    tiempos = []
    for ts_str, _ in caps_ts:
        seg = parse_ts(ts_str)
        if seg is None: return False, f"Timestamp inválido: {ts_str}"
        if tiempos and seg <= tiempos[-1]:
            return False, f"Capítulo '{ts_str}' no creciente respecto al anterior ({tiempos[-1]}s)"
        tiempos.append(seg)

    # 4) Cap i ↔ seg hist_ini de historia==i en ese minuto
    for cap_idx, (ts_str, nombre) in enumerate(caps_ts):
        seg_t = parse_ts(ts_str)
        if seg_t is None: continue
        match = next(
            (s for s in segs
             if int(s["inicio"]) == seg_t  # fmt_ts trunca a segundos
             and s.get("hist_ini")
             and s.get("historia") == cap_idx),
            None,
        )
        if not match:
            return False, (
                f"Capítulo {cap_idx+1} ('{nombre}') a {ts_str} no coincide con "
                f"hist_ini de historia={cap_idx}. Capítulos cruzados."
            )

    return True, "OK"

def validar_antes_de_subir(titulo, miniatura, tags, plan, segs, caps_ts, descripcion=""):
    errores = []

    if len(tags) < 12: errores.append(f"❌ Solo {len(tags)} tags (mín 12)")
    if len(tags) > 15: errores.append(f"❌ {len(tags)} tags (máx 15)")

    if not miniatura or not os.path.exists(miniatura):
        errores.append("❌ Miniatura no existe")
    elif os.path.getsize(miniatura) > 2_000_000:
        errores.append(f"❌ Miniatura > 2MB")

    if not any(k in titulo.lower() for k in ["historias de terror", "relatos", "para dormir"]):
        errores.append("❌ Título sin keyword SEO")

    cat_real = " ".join(h.get("protagonista", "") for h in plan.get("historias", [])).lower()
    if "fantasmas" in titulo.lower() and any(k in cat_real for k in ["morgue", "forense", "hospital"]):
        errores.append("❌ Título genérico")

    total = (max((s.get("inicio", 0) + s.get("dur", s.get("dur_audio", 0)) for s in segs), default=0)) / 60
    if total < 40: errores.append(f"❌ Duración total {total:.1f} min (< 40)")
    if total > 55: errores.append(f"❌ Duración total {total:.1f} min (> 55)")

    ok_caps, msg_caps = validar_capitulos(caps_ts)
    if not ok_caps: errores.append(f"❌ Capítulos: {msg_caps}")

    for h in plan.get("historias", []):
        oficio = h.get("protagonista", "").lower()
        if any(f in oficio for f in ["enfermera", "maestra", "abuela", "señora", "mujer", "chica"]):
            errores.append(f"❌ Protagonista femenino: {oficio}")
            break

    if descripcion:
        ok_desc, msg_desc = validar_descripcion_limpia(descripcion, es_short=False)
        if not ok_desc:
            errores.append(f"❌ Descripción: {msg_desc}")

    if errores:
        print("\n🚨 VALIDACIÓN FALLÓ:")
        for e in errores: print(f"   {e}")
        return False

    print("✅ Validaciones OK: 12-15 tags, miniatura, título específico, duración 40-55, capítulos, protagonistas masculinos, descripción limpia")
    return True

# ================= PENDIENTES =================
def generar_pendientes_md(titulo, vid_largo, fecha_largo, shorts_info,
                          comentario_texto, resumen_texto, tema, duracion_min,
                          short_failures=None, manual_tasks=None, titulos_top5=None):
    fecha_gen = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")

    try:
        fecha_largo_dt = datetime.strptime(fecha_largo.split(" CDMX")[0], "%Y-%m-%d %H:%M")
        fecha_48h = (fecha_largo_dt + timedelta(hours=48)).strftime("%Y-%m-%d")
        fecha_7d = (fecha_largo_dt + timedelta(days=7)).strftime("%Y-%m-%d")
    except Exception:
        fecha_48h = "FECHA+48h"; fecha_7d = "FECHA+7d"

    shorts_lines = []
    for i, s in enumerate(shorts_info, 1):
        dur = s.get("duracion", "?")
        shorts_lines.append(f"""
### Short {i} - {s['fecha']}
- **Link público:** https://youtu.be/{s['vid']}
- **Link Studio:** https://studio.youtube.com/video/{s['vid']}/edit
- **Duración:** {dur}s
- **related_video_id:** `{vid_largo}` ← pegar como video relacionado en Studio
- [ ] Abrir en Studio
- [ ] **Video relacionado** → pegar `{vid_largo}`
- [ ] **Comentario fijado** → copiar: "📖 Video completo 👉 https://youtu.be/{vid_largo}"
- [ ] Verificar descripción del Short tiene link al largo
- [ ] Verificar tags 12-15 en el Short
- [ ] **Miniatura vertical** ya subida (revisar en Studio)
- [ ] **Marcar Short como TERMINADO** cuando todo esté hecho
""")
    shorts_section = "".join(shorts_lines)

    shorts_fail_section = ""
    if short_failures:
        shorts_fail_section = "\n### ❌ SHORTS QUE FALLARON\n\n"
        for sf in short_failures:
            shorts_fail_section += f"- **Short {sf['idx']}:** {sf['reason']}\n"
        shorts_fail_section += "\n**ACCIÓN MANUAL:** Re-ejecutar el bot o crear estos shorts manualmente en Studio.\n"

    tasks_section = ""
    if manual_tasks:
        tasks_section = "\n## ⚠️ TAREAS MANUALES (403 insufficient scopes)\n\n"
        for t in manual_tasks: tasks_section += f"- [ ] {t}\n"
        tasks_section += "\n**OPCIÓN:** Regenerar OAuth token con scopes `youtube.force-ssl` + `youtube.upload` para automatizar.\n"

    titulos_section = ""
    if titulos_top5:
        titulos_section = "\n### 🏆 5 VARIANTES DE TÍTULO PARA PUNTUAR\n\n"
        titulos_section += "El bot eligió la #1. Si prefieres otra, edítala en Studio antes del día +3:\n\n"
        for v in titulos_top5:
            titulos_section += f"- **{v['rank']}.** `{v['score']:+.1f}` [{v['fuente']}] {v['titulo']}\n"
        titulos_section += "\n"

    sep = "═" * 60

    lineas = [
        "# ⚠️ PENDIENTES - SOMBRAS DE MEDIANOCHE", "",
        f"**Generado:** {fecha_gen}", "",
        "---", "",
        "## 📹 VIDEO LARGO - Programado", "",
        f"**Título (auto-elegido):** {titulo}",
        f"**Tema:** {tema['keyword_tema'].title()}",
        f"**Duración:** {duracion_min:.1f} min",
        f"**Publicación programada:** {fecha_largo}",
        f"**Link público:** https://youtu.be/{vid_largo}",
        f"**Link Studio:** https://studio.youtube.com/video/{vid_largo}/edit",
        titulos_section,
        "---", "",
        "## 🖼️ MINIATURA - Pendiente de aprobación", "",
        "- [ ] **⚠️ MINIATURA FINAL PENDIENTE DE APROBACIÓN**",
        "- [ ] Revisar miniatura actual del video",
        "- [ ] Si no gusta, reemplazar por otra hecha a mano",
        "- [ ] Verificar legibilidad en celular y TV",
        "- [ ] Verificar que máximo 3 palabras en miniatura", "",
        "---", "",
        "## 📝 RESUMEN DEL VIDEO (revisar)", "",
        "```", resumen_texto, "```", "",
        "*Solo para revision interna (resumen.md/pendientes.md). NUNCA en la descripcion publica.*", "",
        "---", "",
        "## 💬 COMENTARIO FIJADO (copiar y fijar)", "",
        "Entra al link Studio del video y pega este comentario, luego fíjalo:", "",
        sep, comentario_texto, sep, "",
        "- [ ] Copiar el comentario de arriba",
        "- [ ] Ir a Studio → Comentarios",
        "- [ ] Pegar y fijar el comentario", "",
        "---", "",
        "## 🎬 PANTALLA FINAL", "",
        "- [ ] YouTube Studio → Editor → Pantalla final",
        "- [ ] Agregar 'Video anterior del mismo tema'",
        "- [ ] Agregar botón 'Suscripción'",
        "- [ ] Verificar suscripción apunta a @sombrasdemedianocheoficial",
        "- [ ] Verificar playlists contienen el video", "",
        tasks_section,
        "---", "",
        "## 📱 SHORTS - Publicados y programados", "",
        "Los shorts están subidos y programados. Solo falta configurar el video relacionado MANUALMENTE (API no lo permite).",
        "Las miniaturas verticales específicas de cada historia ya fueron subidas automáticamente.",
        shorts_section, shorts_fail_section,
        "---", "",
        f"## 📊 MEDICIÓN 48 HORAS - {fecha_48h}", "",
        "- [ ] Vistas del largo: ______",
        "- [ ] CTR: ______% (revisar en Studio)",
        "- [ ] Duración promedio: ______",
        "- [ ] Suscriptores ganados: ______",
        "- [ ] Vistas totales de Shorts: ______",
        "- [ ] **Regla:** si CTR < 2.5% tras 5K impresiones, cambiar SOLO miniatura",
        "- [ ] **NO cambiar título y miniatura al mismo tiempo**", "",
        "---", "",
        f"## 📊 MEDICIÓN 7 DÍAS - {fecha_7d}", "",
        "- [ ] Vistas del largo: ______",
        "- [ ] CTR: ______%",
        "- [ ] Duración promedio: ______",
        "- [ ] Suscriptores ganados: ______",
        "- [ ] Vistas totales de Shorts: ______",
        "- [ ] Identificar qué historia tiene mejor retención",
        "- [ ] Identificar qué capítulo se cae más", "",
        "---", "",
        f"**Generado por bot_youtube.py {BOT_VERSION}**",
    ]
    with open(PENDIENTES_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    print(f"✅ Pendientes: {PENDIENTES_FILE}")

# ================= PUBLICACIÓN =================
def proximo_slot(dias_offset, hora, minuto=0):
    ahora = datetime.now(TZ)
    return (ahora + timedelta(days=dias_offset)).replace(hour=hora, minute=minuto, second=0, microsecond=0)

def utc_iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

def subir_video(youtube, ruta, titulo, descripcion, tags, publish_at=None):
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if publish_at: status.update({"privacyStatus": "private", "publishAt": publish_at})
    tags = _sanitizar_tags(tags, max_tags=15, max_chars_tag=50, max_words=6)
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
                body["snippet"]["tags"] = _sanitizar_tags(tags, max_tags=12, max_words=3)
                req = youtube.videos().insert(part="snippet,status", body=body, media_body=media); continue
            if (isinstance(e, HttpError) and e.resp.status in (429, 500, 502, 503, 504)) or \
               isinstance(e, (ssl.SSLEOFError, ConnectionError, socket.timeout, OSError)):
                if reintentos < 8: reintentos += 1; time.sleep(2 ** reintentos); continue
            raise
    print(f"✅ Subido: https://youtu.be/{resp['id']} (programado {publish_at})")
    return resp["id"]

def extras_post_subida(youtube, vid, miniatura, srt, comentario, playlist_id=None):
    failed_tasks = []

    if miniatura and os.path.exists(miniatura):
        try:
            youtube.thumbnails().set(videoId=vid, media_body=MediaFileUpload(miniatura, mimetype="image/jpeg")).execute()
            print("✅ Miniatura subida (pendiente de aprobación)")
        except HttpError as e:
            if e.resp.status == 403:
                failed_tasks.append("Subir miniatura manualmente"); print(f"⚠️ Miniatura MANUAL (403)")
            else: failed_tasks.append("Subir miniatura manualmente"); print(f"⚠️ Miniatura: {e}")
        except Exception as e: print(f"⚠️ Miniatura: {e}")

    if srt and os.path.exists(srt):
        try:
            youtube.captions().insert(part="snippet",
                body={"snippet": {"videoId": vid, "language": "es", "name": "Español", "isDraft": False}},
                media_body=MediaFileUpload(srt, mimetype="application/octet-stream")).execute()
            print("✅ Subtítulos")
        except HttpError as e:
            if e.resp.status == 403:
                failed_tasks.append("Subir subtítulos en español manualmente (srt en repo)")
                print(f"⚠️ Subtítulos MANUAL (403)")
            else: failed_tasks.append("Subir subtitulos manualmente"); print(f"⚠️ Subtítulos: {e}")
        except Exception as e: print(f"⚠️ Subtítulos: {e}")

    if playlist_id:
        try:
            youtube.playlistItems().insert(part="snippet",
                body={"snippet": {"playlistId": playlist_id,
                                  "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            print("✅ Añadido a playlist")
        except HttpError as e:
            if e.resp.status == 403:
                failed_tasks.append(f"Agregar a playlist '{playlist_id}' manualmente en Studio")
                print(f"⚠️ Playlist MANUAL (403)")
            else: failed_tasks.append(f"Agregar a playlist {playlist_id} manualmente"); print(f"⚠️ Playlist: {e}")
        except Exception as e: print(f"⚠️ Playlist: {e}")

    if comentario:
        try:
            youtube.commentThreads().insert(part="snippet",
                body={"snippet": {"videoId": vid,
                                  "topLevelComment": {"snippet": {"textOriginal": comentario}}}}).execute()
            print("✅ Comentario publicado")
        except HttpError as e:
            if e.resp.status == 403:
                failed_tasks.append("Publicar y fijar comentario manualmente (texto en pendientes.md)")
                print(f"⚠️ Comentario MANUAL (403)")
            else: failed_tasks.append("Publicar y fijar comentario manualmente"); print(f"⚠️ Comentario: {e}")
        except Exception as e: print(f"⚠️ Comentario: {e}")

    return failed_tasks

# ================= CICLO =================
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
            return ruta
    return None

def limpiar_temporales():
    for f in os.listdir("."):
        if (f.startswith("temp_") or f.startswith("miniatura_short_") or
            f in ("miniatura.jpg", "subtitulos.srt")):
            try: os.remove(f)
            except OSError: pass

def verificar_envs():
    requeridas = ("DEEPSEEK_API_KEY", "PEXELS_API_KEY") if DRY_RUN else ("DEEPSEEK_API_KEY", "PEXELS_API_KEY", "YOUTUBE_USER_TOKEN")
    faltan = [v for v in requeridas if not os.getenv(v)]
    if DRY_RUN and not faltan: return None  # DRY_RUN no necesita cliente YouTube
    if faltan: print(f"❌ Faltan: {', '.join(faltan)}"); sys.exit(1)
    yt = crear_cliente_youtube()
    if yt is None: sys.exit(1)
    return yt

def generar_comentario(plan, n_hist):
    if plan.get("pregunta_comentario"):
        preg = plan["pregunta_comentario"]
    else:
        idxs = random.sample(range(1, n_hist + 1), 2) if n_hist >= 2 else [1]
        preg = f"¿Cuál te dio más miedo, la {idxs[0]} o la {idxs[1]}?" if len(idxs) > 1 else "¿Cuál historia te dio más miedo?"
    return (f"📖 Compilación de terror mexicano para dormir.\n\n"
            f"{preg} Los leo 👇\n\n"
            f"🔔 Suscríbete: {CANAL_LINK}?sub_confirmation=1\n\n"
            f"— El equipo de Sombras 🌙")

def deberia_preparar(estado):
    ult = estado.get("ultima_preparacion")
    if not ult and estado.get("ultima_fecha_largo"):
        try:
            ult = (datetime.fromisoformat(estado["ultima_fecha_largo"]) - timedelta(days=DIAS_ANTICIPACION_LARGO)).isoformat()
        except Exception: ult = None
    if not ult: return True
    try:
        dt = datetime.fromisoformat(ult)
        if dt.tzinfo is None: dt = dt.replace(tzinfo=TZ)
        dias = (datetime.now(TZ) - dt).days
        if dias < CICLO_DIAS:
            print(f"⏸️ Ciclo de {CICLO_DIAS} días. Última preparación hace {dias} día(s).")
            return False
        print(f"✅ Ciclo cumplido ({dias} días ≥ {CICLO_DIAS}). Preparando nueva compilación.")
    except Exception: pass
    return True

def revisar_metricas(youtube, estado):
    ultimo = estado.get("ultimo_video_id")
    fecha = estado.get("ultima_fecha_largo")
    if not ultimo or not fecha: return
    try: dias = (datetime.now(TZ) - datetime.fromisoformat(fecha)).days
    except Exception: return
    if dias < 2: return
    print(f"📊 Métricas ({dias} días)...")
    m24 = analizar_metrics_24h(youtube, ultimo)
    if m24:
        print(f"   Vistas 24h: {m24['views_24h']} | Ret {m24['retencion_24h_pct']}% | Dur prom {m24['duracion_prom_24h_seg']}s")
        if m24["views_24h"] >= 100 and m24["retencion_24h_pct"] < 25:
            cambios_previos = next((m for m in estado.get("metricas_48h", []) if m.get("video_id") == ultimo), {})
            if not cambios_previos.get("cambio_aplicado"):
                print(f"   🎯 Retención baja ({m24['retencion_24h_pct']}%) → cambiar SOLO miniatura")
                estado["metricas_48h"] = (estado.get("metricas_48h", []) + [{
                    "video_id": ultimo, "accion": "cambiar_miniatura",
                    "retencion_24h": m24["retencion_24h_pct"], "views_24h": m24["views_24h"],
                    "fecha": datetime.now(TZ).isoformat(), "cambio_aplicado": "miniatura"
                }])[-20:]
        if m24["retencion_24h_pct"] < 30: estado["reducir_historias"] = True

# ================= EJECUCIÓN (v16.5.1) =================
def ejecutar_compilacion(youtube, estado):
    print("=" * 70)
    print(f"👻 SOMBRAS {BOT_VERSION} — Preparación 3 días (desc corta + orden única)")
    print(f"📅 {datetime.now(TZ):%Y-%m-%d %H:%M}")
    print(f"🧪 DRY_RUN: {DRY_RUN}")
    print("=" * 70)

    if not DRY_RUN:
        revisar_metricas(youtube, estado)

    fecha_largo = proximo_slot(DIAS_ANTICIPACION_LARGO, HORA_COMPILACION, MINUTO_COMPILACION)
    fechas_shorts = [proximo_slot(DIAS_ANTICIPACION_SHORT + i, HORA_SHORT) for i in range(3)]

    print(f"📅 Largo programado: {fecha_largo:%Y-%m-%d %H:%M} CDMX")
    for i, f in enumerate(fechas_shorts, 1):
        print(f"📅 Short {i}: {f:%Y-%m-%d %H:%M} CDMX")

    tema = elegir_tema_compilacion(estado)
    print(f"🎭 Tema: {tema['tema']} | {NUM_HISTORIAS} historias (fijo)")

    tipo_texto = elegir_tipo_texto(estado)
    layout = elegir_layout_miniatura(estado)
    tema_cat = next((cat for cat, slugs in CATEGORIAS_TEMAS.items() if tema["tema"] in slugs), "muerte_panteon")
    sujeto = elegir_sujeto_miniatura(estado, tema_cat)
    print(f"🖼️  Sujeto miniatura largo: {sujeto}")

    plan = generar_plan_compilacion(tema, tipo_texto, estado)

    estructuras = elegir_estructuras_narrativas(NUM_HISTORIAS, estado)
    aperturas = elegir_aperturas(NUM_HISTORIAS)
    voces = asignar_voces_por_historia(NUM_HISTORIAS)
    print(f"🎭 {[e['name'] for e in estructuras]}")
    print(f"🎤 Voces (SOLO masculinas): {[v['voz'].replace('es-MX-','').replace('Neural','') for v in voces]}")

    reducir = estado.get("reducir_historias", False)

    historias_data = []
    usados_2014, usados_333 = False, False
    for i, hist in enumerate(plan["historias"][:NUM_HISTORIAS]):
        es_fuerte = i in (0, NUM_HISTORIAS - 1)
        print(f"   ✍️ {i+1}/{NUM_HISTORIAS} [{'FUERTE' if es_fuerte else 'media'}]")
        d = generar_historia(i, hist, estructuras[i], aperturas[i], 1500,
                             es_fuerte, usados_2014, usados_333, reducir)
        usados_2014 = usados_2014 or d["usar_2014"]
        usados_333 = usados_333 or d["usar_333"]
        historias_data.append(d["texto"])

    # Expandir historias cortas antes de sintetizar
    print("🔍 Verificando longitudes de historias...")
    for h_idx in range(len(historias_data)):
        wc = len(historias_data[h_idx].split())
        if wc < 1300:
            print(f"   ⚠️ Historia {h_idx+1} corta ({wc} pal), expandiendo...")
            prompt_exp = f"""Añade 400 palabras MÁS a este relato de terror, mismo tono, mismo narrador, con giro perturbador adicional. SOLO texto nuevo:

{historias_data[h_idx][-600:]}"""
            extra = llm(prompt_exp, temperature=0.85, max_tokens=1500)
            if extra:
                extra = limpiar_texto_narracion(extra)
                historias_data[h_idx] = historias_data[h_idx] + " " + extra
                print(f"      ✅ Expandida: {len(historias_data[h_idx].split())} pal")

    historias_data, plan = ordenar_por_fuerza(historias_data, plan)
    # Titulo DESPUES de ordenar: el candidato de oficio/lugar debe ser la historia 1 real
    titulo_final, titulos_top5 = elegir_titulo_final(plan, tema, NUM_HISTORIAS)
    plan["titulo_compilacion"] = titulo_final
    plan["titulos_top5"] = titulos_top5
    print(f"📌 Título final (auto): {titulo_final}")

    bumpers = generar_bumpers(plan, NUM_HISTORIAS)
    segs = crear_segmentos(historias_data, bumpers, voces)
    print("🎙️ Sintetizando...")
    segs = sintetizar(segs)

    ok, por_hist = validar_duraciones(segs)
    if not ok:
        for h_idx, d in por_hist.items():
            if d > DURACION_HISTORIA_MAX_SEG:
                print(f"   ✂️ Acortando historia {h_idx+1} ({d/60:.1f} min)")
                segs = acortar_historia_larga(segs, h_idx, DURACION_HISTORIA_MAX_SEG)

    total = construir_timeline(segs)
    print(f"⏱️ Duración: {total/60:.1f} min")

    if total < DURACION_COMPILACION_MIN:
        deficit = (DURACION_COMPILACION_MIN - total) / 60
        print(f"⚠️ {total/60:.1f} min < 40. Déficit {deficit:.1f}. Expandiendo última historia (fusión, sin índice nuevo)...")
        base = historias_data[-1]
        prompt_exp = (f"Añade 400 palabras a este relato de terror, mismo tono, "
                      f"con giro adicional. SOLO texto nuevo:\n\n{base[-800:]}")
        extra = llm(prompt_exp, temperature=0.85, max_tokens=1500)
        if extra:
            extra = limpiar_texto_narracion(extra)
            last_idx = NUM_HISTORIAS - 1
            nueva_voz = asignar_voces_por_historia(1)[0]
            nuevos = crear_segmentos([extra], [], [nueva_voz])
            for s in nuevos:
                s["historia"] = last_idx   # fusión, NO índice NUM_HISTORIAS
                s["hist_ini"] = False      # continuación, no abre capítulo
                s["cap_ini"]  = False
                s["id"] = f"exp_{last_idx}_{random.randint(0,9999)}"
            segs += sintetizar(nuevos)
            total = construir_timeline(segs)

    elif total > DURACION_COMPILACION_MAX:
        print(f"⚠️ {total/60:.1f} min > 55. Recortando...")
        while total > DURACION_COMPILACION_MAX and len(segs) > 15:
            _, por_hist = validar_duraciones(segs)  # recalcular: por_hist viejo = loop infinito
            idx_mas_larga = max(por_hist, key=por_hist.get)
            antes = len(segs)
            segs = acortar_historia_larga(segs, idx_mas_larga, DURACION_HISTORIA_MAX_SEG - 30)
            total = construir_timeline(segs)
            if len(segs) == antes:
                print("⚠️ Recorte sin progreso; se abortara en validacion de duracion.")
                break

    outro_textos = [
        "Y hasta aquí esta compilación. Si te mantuvo despierto, suscríbete.",
        "Esa fue la compilación de hoy. Si llegaste hasta el final, déjame un like.",
        "Si esta historia te movió algo, suscríbete. La siguiente compilación ya está lista.",
    ]
    outro = [{"historia": NUM_HISTORIAS - 1, "texto": random.choice(outro_textos),
              "hist_ini": False, "cap_ini": False,
              "etapa": "resolucion", "id": "outro",
              "voz_config": {"voz": "es-MX-JorgeNeural", "tono": "-4Hz", "rate": "+2%"}}]
    segs += sintetizar(outro); total = construir_timeline(segs)
    print(f"⏱️ Duración final: {total/60:.1f} min")

    if total < DURACION_COMPILACION_MIN or total > DURACION_COMPILACION_MAX:
        print(f"❌ Duración final {total/60:.1f} min fuera de 40-55. ABORTANDO.")
        return

    print("🖼️  Media...")
    consultas = planificar_consultas(segs, tema, plan["historias"])
    for i, s in enumerate(segs):
        n = max(1, round(s["dur"] / SEG_ESCENA))
        s["medios"] = obtener_medios(i, s["etapa"], consultas[i], n, tema)

    # ===== caps_ts DESPUÉS del audio, ordenados y validados (fuente única = segs) =====
    caps_ts = []
    for hi in range(len(historias_data)):
        primero = next((s for s in segs if s["historia"] == hi and s["hist_ini"]), None)
        if primero and hi < len(plan["historias"]):
            hs = plan["historias"][hi]
            nombre = f"Historia {hi+1}: {hs.get('titulo_interno', '')} | {hs.get('lugar', '')}".strip()
            caps_ts.append((fmt_ts(primero["inicio"]), nombre[:80]))
    # Sin sort: caps en orden de historia; validar_orden bloquea si no crecen
    if caps_ts: caps_ts[0] = ("00:00", caps_ts[0][1])

    print("📋 ORDEN FINAL DE HISTORIAS (fuente única = segs):")
    for i, (ts, nombre) in enumerate(caps_ts):
        print(f"   {i+1}. [{ts}] {nombre}")

    ok_orden, msg_orden = validar_orden_audio_vs_caps(segs, caps_ts, NUM_HISTORIAS)
    if not ok_orden:
        print(f"🚨 VALIDACIÓN ORDEN AUDIO/CAPS: FALLÓ → {msg_orden}")
        print("🚨 ABORTANDO upload (no se sube nada).")
        return
    print(f"✅ VALIDACIÓN ORDEN AUDIO/CAPS: OK (caps crecientes y cap i ↔ historia i)")

    # ===== Tags largos =====
    tags = construir_tags(plan, tema)
    ok_tags, msg_tags = validar_tags(tags)
    if not ok_tags:
        print(f"⚠️ VALIDACIÓN TAGS: {msg_tags}. Corrigiendo a 12-15...")
        while len(tags) < 12:
            for e in KEYWORDS_GENERALES[:8] + [tema["keyword_tema"]]:
                if e not in tags and len(tags) < 15: tags.append(e)
            if len(tags) >= 12: break
        ok_tags2, msg_tags2 = validar_tags(tags)
        if ok_tags2:
            print(f"✅ VALIDACIÓN TAGS (tras corrección): OK ({len(tags)} tags)")
        else:
            print(f"🚨 VALIDACIÓN TAGS: SIGUE FALLANDO → {msg_tags2}")
    else:
        print(f"✅ VALIDACIÓN TAGS: OK ({len(tags)} tags)")
    print(f"🏷️  {len(tags)} tags: {', '.join(tags[:5])}...")

    # ===== Descripción + validación ANTES de renderizar =====
    descripcion = construir_descripcion(plan, tema, caps_ts, total)
    srt = generar_srt(segs, "subtitulos.srt")

    ok_desc, msg_desc = validar_descripcion_limpia(descripcion, es_short=False)
    if not ok_desc:
        print(f"🚨 VALIDACIÓN DESCRIPCIÓN: FALLÓ → {msg_desc}")
        print("🚨 ABORTANDO upload.")
        return
    print(f"✅ VALIDACIÓN DESCRIPCIÓN: OK (sin resumen spoiler, sin tag-list, links limpios)")
    generar_resumen_md(plan, tema, total/60)  # antes de subir: si crashea, queda el resumen

    # ===== Miniatura =====
    portada = _elegir_portada_valida(plan.get("palabras_portada", []), titulo_final)
    print(f"🖼️  Portada: '{portada}'")
    miniatura = "miniatura.jpg" if crear_miniatura(tema["tema"], portada, sujeto, layout=layout) else None

    # ===== Render =====
    slug = slug_filename(titulo_final)
    filename = f"{slug}.mp4"
    print(f"🎬 Renderizando {filename}...")
    escenas = construir_escenas(segs)
    audio, _ = mezclar_audio(segs, total, seleccionar_fondo(estado))
    renderizar(escenas, total, audio, (W, H), filename)

    if DRY_RUN:
        print("\n" + "=" * 70)
        print(f"🧪 DRY_RUN COMPLETO — {BOT_VERSION} — no se subió nada")
        print("=" * 70)
        print(f"Largo:     {filename} ({os.path.getsize(filename)/1024/1024:.1f} MB)")
        print(f"Miniatura: {miniatura or 'NO'}")
        print(f"Título:    {titulo_final}")
        print(f"Duración:  {total/60:.1f} min")
        print(f"Tags:      {len(tags)}")
        print(f"Sujeto:    {sujeto}")
        print(f"Portada:   {portada}")
        print(f"Prog. largo: {fecha_largo:%Y-%m-%d %H:%M} CDMX")
        for i, f in enumerate(fechas_shorts, 1):
            print(f"Prog. short {i}: {f:%Y-%m-%d %H:%M} CDMX")
        limpiar_temporales()
        return

    if not validar_antes_de_subir(titulo_final, miniatura, tags, plan, segs, caps_ts, descripcion=descripcion):
        print("🚨 VALIDACIÓN PRE-UPLOAD FALLÓ. Abortando upload.")
        return
    print("✅ VALIDACIÓN PRE-UPLOAD: OK")

    playlist_id, playlist_failed = crear_o_obtener_playlist(youtube, f"Historias de Terror {tema['titulo_tema']}")

    vid_largo = subir_video(youtube, filename, titulo_final, descripcion, tags,
                            utc_iso(fecha_largo))
    print(f"🔗 LINK LARGO: https://youtu.be/{vid_largo}")
    # Checkpoint anti-duplicado: si crashea en Shorts, el proximo run no re-sube el largo
    guardar_titulo_largo(titulo_final)
    estado["ultima_preparacion"] = datetime.now(TZ).isoformat()
    estado["ultima_fecha_largo"] = fecha_largo.isoformat()
    estado["ultimo_video_id"] = vid_largo
    guardar_json(MUSICA_ESTADO_FILE, estado)
    comentario = generar_comentario(plan, NUM_HISTORIAS)
    failed_tasks = extras_post_subida(youtube, vid_largo, miniatura, srt, comentario, playlist_id=playlist_id)

    manual_tasks = list(failed_tasks)
    if playlist_failed:
        manual_tasks.append(f"Crear playlist 'Historias de Terror {tema['titulo_tema']}' y agregar https://youtu.be/{vid_largo}")

    shorts_info = []
    short_failures = []
    if GENERAR_SHORTS:
        print("📱 Generando 3 shorts (programados días +4, +5, +6)...")
        targets = [0, NUM_HISTORIAS // 2, NUM_HISTORIAS - 1][:3]
        for i, idx in enumerate(targets):
            if idx >= len(historias_data): continue
            short_ok = False
            for attempt, max_w in enumerate([85, 75]):
                try:
                    sd = generar_short_script(historias_data[idx],
                                              plan["historias"][idx].get("titulo_interno", ""),
                                              i+1, max_words=max_w)
                    if not sd:
                        print(f"   ⚠️ Short {i+1} intento {attempt+1}: sin guion")
                        continue
                    res = crear_short(sd["guion"], sd["titulo"], sd.get("hashtags", ""),
                                      seleccionar_fondo(estado), i+1, f"short_{i+1}.mp4")
                    if not res:
                        print(f"   ⚠️ Short {i+1} intento {attempt+1}: rechazado (>40s)")
                        continue

                    tags_short = construir_tags_short(plan, tema, idx)
                    ok_s, msg_s = validar_tags(tags_short)
                    if not ok_s:
                        print(f"   ⚠️ Tags short {i+1} inválidos: {msg_s}. Corrigiendo...")
                        while len(tags_short) < 12:
                            for e in KEYWORDS_GENERALES[:8] + [tema["keyword_tema"]]:
                                if e not in tags_short and len(tags_short) < 15: tags_short.append(e)
                            if len(tags_short) >= 12: break

                    resumen_short = construir_resumen_short(idx, plan, tema)
                    desc_short = construir_desc_short(resumen_short, vid_largo, sd.get("hashtags", ""))

                    ok_ds, msg_ds = validar_descripcion_limpia(desc_short, es_short=True)
                    if not ok_ds:
                        print(f"   🚨 Short {i+1}: descripción inválida: {msg_ds}. Rechazado.")
                        try: os.remove(res["ruta"])
                        except OSError: pass
                        continue

                    fecha_short = fechas_shorts[i]
                    print(f"   📅 Short {i+1} programado: {fecha_short:%Y-%m-%d %H:%M} CDMX")
                    vid_short = subir_video(youtube, res["ruta"], (sd["titulo"].replace("#Shorts", "").strip()[:88] + " #Shorts"),
                                            desc_short, tags_short, utc_iso(fecha_short))
                    print(f"   🔗 LINK SHORT {i+1}: https://youtu.be/{vid_short}")

                    # TikTok + Facebook via Cloudinary -> Make
                    try:
                        mp4_url = subir_short_cloudinary(res["ruta"], f"{vid_largo}_short{i+1}")
                        if mp4_url:
                            print(f"   ☁️ Cloudinary Short {i+1}: {mp4_url}")
                            fecha_tiktok = fecha_short.replace(hour=18, minute=0)
                            fecha_facebook = fecha_short.replace(hour=20, minute=0)
                            avisar_make({
                                "mp4_url": mp4_url,
                                "titulo": sd["titulo"],
                                "hashtags": sd.get("hashtags", ""),
                                "youtube_short": f"https://youtu.be/{vid_short}",
                                "youtube_compilacion": f"https://youtu.be/{vid_largo}",
                                "fecha_youtube": fecha_short.isoformat(),
                                "fecha_tiktok": fecha_tiktok.isoformat(),
                                "fecha_facebook": fecha_facebook.isoformat(),
                                "contenido_ia": True,
                            })
                            print(f"   📤 Make avisado Short {i+1} (TikTok 18:00, Facebook 20:00)")
                    except Exception as e:
                        print(f"   ⚠️ Cloudinary/Make Short {i+1}: {e}")
                        manual_tasks.append(f"Subir Short {i+1} a TikTok/Facebook manual (fallo Cloudinary/Make: {e})")

                    try:
                        short_spec = plan["historias"][idx] if idx < len(plan["historias"]) else {}
                        portadas_disp = plan.get("palabras_portada", [])
                        portadas_rotadas = portadas_disp[i:] + portadas_disp[:i] if portadas_disp else []
                        portada_short = _elegir_portada_valida(portadas_rotadas, sd["titulo"])
                        min_short_path = f"miniatura_short_{i+1}.jpg"
                        print(f"   🖼️  Miniatura SHORT {i+1} (720x1280) '{portada_short}'...")
                        if crear_miniatura_short(tema["tema"], portada_short, short_spec, min_short_path):
                            try:
                                youtube.thumbnails().set(videoId=vid_short,
                                    media_body=MediaFileUpload(min_short_path, mimetype="image/jpeg")).execute()
                                print(f"   ✅ Short {i+1}: miniatura vertical subida")
                            except Exception as e:
                                print(f"   ⚠️ Upload miniatura short {i+1}: {e}")
                    except Exception as e:
                        print(f"   ⚠️ Generando miniatura short {i+1}: {e}")

                    try:
                        youtube.commentThreads().insert(
                            part="snippet",
                            body={"snippet": {"videoId": vid_short,
                                "topLevelComment": {"snippet": {
                                    "textOriginal": f"📖 Video completo aquí 👉 https://youtu.be/{vid_largo}\n\n🔔 {CANAL_LINK}?sub_confirmation=1"
                                }}}}
                        ).execute()
                        print(f"   ✅ Short {i+1}: comentario con link")
                    except HttpError as e:
                        if e.resp.status == 403:
                            print(f"   ⚠️ Short {i+1}: comentario MANUAL (403)")
                            manual_tasks.append(f"Fijar comentario en Short {i+1} (https://youtu.be/{vid_short}) con link al largo")
                        else:
                            print(f"   ⚠️ Comentario short {i+1}: {e}")
                    except Exception as e:
                        print(f"   ⚠️ Comentario short {i+1}: {e}")

                    shorts_info.append({
                        "vid": vid_short,
                        "fecha": fecha_short.strftime("%Y-%m-%d %H:%M"),
                        "titulo": sd["titulo"],
                        "duracion": res["duracion"],
                    })
                    short_ok = True
                    break
                except Exception as e:
                    print(f"   ⚠️ Short {i+1} intento {attempt+1}: {e}")

            if not short_ok:
                print(f"   ❌ Short {i+1}: FALLÓ en todos los intentos. Se registra en pendientes.")
                short_failures.append({
                    "idx": i+1, "historia_idx": idx,
                    "reason": "duración >40s o error de generación"
                })

    resumen_texto = construir_resumen_block(plan, tema)
    generar_pendientes_md(
        titulo_final, vid_largo, fecha_largo.strftime("%Y-%m-%d %H:%M"),
        shorts_info, comentario, resumen_texto, tema, total/60,
        short_failures=short_failures,
        manual_tasks=manual_tasks,
        titulos_top5=titulos_top5,
    )

    # ===== Guardar estado =====
    estado["ultima_preparacion"] = datetime.now(TZ).isoformat()
    estado["ultima_fecha_largo"] = fecha_largo.isoformat()
    estado["ultimo_video_id"] = vid_largo
    estado["historias_usadas"] = (estado.get("historias_usadas", []) + [tema["tema"]])[-20:]
    estado["layouts_miniatura"] = (estado.get("layouts_miniatura", []) + [layout])[-5:]
    estado["sujetos_miniatura_usados"] = (estado.get("sujetos_miniatura_usados", []) + [sujeto])[-5:]
    estado["tipos_texto_usados"] = (estado.get("tipos_texto_usados", []) + [tipo_texto])[-5:]
    estado["estructuras_narrativas_usadas"] = (estado.get("estructuras_narrativas_usadas", []) +
                                                [e["name"] for e in estructuras])[-8:]
    guardar_titulo_largo(titulo_final)
    guardar_json(MUSICA_ESTADO_FILE, estado)

    limpiar_temporales()
    print("🎉 Preparación completa.")
    print(f"📅 Largo público: {fecha_largo:%Y-%m-%d %H:%M} CDMX")
    print(f"🔗 Link largo: https://youtu.be/{vid_largo}")
    if shorts_info:
        print(f"📱 Shorts públicos: {[s['fecha'] for s in shorts_info]}")
        for i, s in enumerate(shorts_info, 1):
            print(f"   🔗 Short {i}: https://youtu.be/{s['vid']} ({s['duracion']:.1f}s)")
    if short_failures:
        print(f"❌ Shorts FALLIDOS: {[sf['idx'] for sf in short_failures]}")
    if manual_tasks:
        print(f"⚠️ Tareas manuales: {len(manual_tasks)} (ver pendientes.md)")
    print(f"📅 Próxima preparación: {(datetime.now(TZ) + timedelta(days=CICLO_DIAS)):%Y-%m-%d}")

# ================= MAIN =================
def main():
    youtube = verificar_envs()
    limpiar_temporales()
    estado = cargar_estado()

    print(f"🧪 DRY_RUN: {DRY_RUN} | {BOT_VERSION}")

    if FORCE_PUBLISH and not DRY_RUN:
        print("⚡ FORCE_PUBLISH → preparando ahora")
        ejecutar_compilacion(youtube, estado)
        return

    if not deberia_preparar(estado):
        if not DRY_RUN:
            revisar_metricas(youtube, estado)
            guardar_json(MUSICA_ESTADO_FILE, estado)
        return

    ejecutar_compilacion(youtube, estado)

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except Exception as e:
        print(f"❌ {e}"); traceback.print_exc(); sys.exit(1)
