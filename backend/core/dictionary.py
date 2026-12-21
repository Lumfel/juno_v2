"""Full Offline Dictionary & Generational Slang Lexicon (`data/dictionary.db`, FTS5).

Strictly enforces rules.md & phase.md (Phase 5):
- 100% offline, pure-algorithm SQLite WAL + FTS5 lexicon stored at
  `G:\\june\\juno_v2\\data\\dictionary.db` (zero AI, zero browser RAM bloat).
- Covers English (`en-US`/`en-GB`), Hiligaynon (`hil`), Tagalog (`tl`), and
  Spanish (`es`) with definitions, part of speech, synonyms/antonyms, usage
  examples, and cross-language lookups.
- Includes a tagged Generational Slang & Era Lexicon spanning:
  - Boomer (1960s-70s)
  - Gen X (1980s-90s)
  - Millennial (2000s-10s)
  - Gen Z (2020s+)
- Supports importing larger open-source offline dictionary packs (CSV / JSONL)
  directly into `data/dictionary.db`.
"""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DICTIONARY_DB_PATH = ROOT_DIR / "data" / "dictionary.db"

DICTIONARY_LANGS = ("en", "hil", "tl", "es")
SLANG_ERAS = ("Boomer", "Gen X", "Millennial", "Gen Z")
ERA_YEARS_MAP: dict[str, str] = {
    "Boomer": "1960s–70s",
    "Gen X": "1980s–90s",
    "Millennial": "2000s–10s",
    "Gen Z": "2020s+",
}
SEED_VERSION = "2026.05.1"

_FTS_TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ÿñÑ'-]+")


# ----------------------------------------------------------------------
# Curated Cross-Language Quadruplets (EN / HIL / TL / ES)
# Format: (en, hil, tl, es, pos, en_def, hil_def, tl_def, es_def, en_syn, en_ant, en_ex)
# ----------------------------------------------------------------------
_QUAD_ENTRIES: tuple[tuple[Any, ...], ...] = (
    ("water", "tubig", "tubig", "agua", "noun", "A clear, colorless liquid essential for life.", "Tin-aw nga likido nga kinahanglanon sa kabuhi.", "Malinaw na likidong mahalaga sa buhay.", "Líquido transparente esencial para la vida.", ["H2O", "aqua", "liquid"], ["drought", "dryness"], "Drink cold water after a long walk."),
    ("house", "balay", "bahay", "casa", "noun", "A building where people live as a home.", "Estruktura ukon puluy-an sang pamilya.", "Gusaling tinitirhan ng pamilya.", "Edificio destinado a vivienda familiar.", ["home", "dwelling", "residence"], ["wilderness"], "Their house sits quietly beside the bay."),
    ("friend", "abyan", "kaibigan", "amigo", "noun", "A person bonded by mutual affection and trust.", "Tawo nga imo ginasaligan kag ginaupdan.", "Taong pinagkakatiwalaan at katuwang sa buhay.", "Persona unida por afecto y confianza mutua.", ["companion", "ally", "confidant"], ["enemy", "foe"], "A steady friend listens without rushing to judge."),
    ("love", "gugma", "pag-ibig", "amor", "noun", "Deep affection, devotion, and care for another.", "Madalom nga pagpalangga kag pag-ulikid.", "Malalim na pagmamahal at malasakit.", "Sentimiento profundo de afecto y entrega.", ["affection", "devotion", "fondness"], ["hatred", "apathy"], "Quiet love often shows itself in small daily habits."),
    ("heart", "kasingkasing", "puso", "corazón", "noun", "The organ pumping blood; also the seat of emotion.", "Organo sa dughan; sentro sang balatyagon.", "Bahagi ng katawan at simbolo ng damdamin.", "Órgano vital y símbolo del afecto.", ["core", "center", "spirit"], ["periphery"], "Write from the heart, then edit with clarity."),
    ("book", "libro", "aklat", "libro", "noun", "A written or printed work bound into pages.", "Ginsulat nga tulun-an nga may mga pahina.", "Nakasulat o nakalimbag na babasahing may mga pahina.", "Obra escrita o impresa reunida en páginas.", ["volume", "tome", "text"], [], "She kept a notebook beside every book she read."),
    ("music", "musika", "musika", "música", "noun", "Vocal or instrumental sounds arranged in harmony and rhythm.", "Matahum nga kombinasyon sang tono kag ritmo.", "Sining ng pag-aayos ng tunog, himig, at ritmo.", "Arte de combinar sonidos en melodía y ritmo.", ["melody", "harmony", "song"], ["silence", "noise"], "Soft piano music helped him focus all evening."),
    ("light", "kapawa", "liwanag", "luz", "noun", "Natural or artificial illumination that makes things visible.", "Sanag nga nagahatag sing kasanag sa palibot.", "Sinag na nagpapakita ng mga bagay sa paligid.", "Claridad natural o artificial que permite ver.", ["glow", "radiance", "brightness"], ["darkness", "shadow"], "Morning light spilled across the desk."),
    ("night", "gab-i", "gabi", "noche", "noun", "The period of darkness between sunset and sunrise.", "Tion sang kadulom halin sa pagtunod tubtob sa kaagahon.", "Panahon ng dilim mula paglubog hanggang pagsikat ng araw.", "Periodo de oscuridad entre el atardecer y el amanecer.", ["evening", "dusk", "midnight"], ["day", "morning"], "Stars sharpen quickly on a clear winter night."),
    ("morning", "aga", "umaga", "mañana", "noun", "The early part of the day from sunrise to noon.", "Una nga bahin sang adlaw halin sa pagbutlak sang adlaw.", "Unang bahagi ng araw mula pagsikat hanggang tanghali.", "Primera parte del día desde el amanecer hasta el mediodía.", ["dawn", "daybreak", "forenoon"], ["night", "evening"], "She drafts her best chapters in the quiet morning."),
    ("sun", "adlaw", "araw", "sol", "noun", "The star at the center of our solar system providing warmth and light.", "Bituon nga nagahatag sing init kag kasanag sa kalibutan.", "Bituing nagbibigay ng init at liwanag sa mundo.", "Estrella que ilumina y calienta la Tierra.", ["star", "sunshine", "daylight"], ["moon", "night"], "The sun dipped behind the ridge in warm amber."),
    ("moon", "bulan", "buwan", "luna", "noun", "Earth's natural satellite shining by reflected sunlight.", "Natural nga satelayt sang duta nga nagasiga kon gab-i.", "Natural na satelayt ng mundo na nagliliwanag sa gabi.", "Satélite natural de la Tierra visible por la noche.", ["crescent", "lunar orb"], ["sun"], "A pale moon hung above the harbor."),
    ("star", "bituon", "bituin", "estrella", "noun", "A luminous celestial body visible as a point of light in the night sky.", "Nagasilak nga lawas sa kalangitan kon gab-i.", "Nagliliwanag na bagay sa kalangitan tuwing gabi.", "Astro luminoso visible en el cielo nocturno.", ["celestial body", "luminary"], [], "Each note burst into a quiet star on the canvas."),
    ("rain", "ulan", "ulan", "lluvia", "noun", "Moisture condensed from the atmosphere falling in drops.", "Mga tulo sang tubig nga nagahulog halin sa panganod.", "Mga patak ng tubig na bumabagsak mula sa ulap.", "Precipitación de gotas de agua desde las nubes.", ["drizzle", "downpour", "shower"], ["drought", "sunshine"], "Gentle rain tapped steadily against the windowpane."),
    ("wind", "hangin", "hangin", "viento", "noun", "The perceptible natural movement of air.", "Paghulag sang hangin sa palibot.", "Likas na paggalaw ng hangin sa kapaligiran.", "Corriente natural de aire en la atmósfera.", ["breeze", "gust", "gale"], ["calm", "stillness"], "A cool evening wind rustled the cherry blossoms."),
    ("sea", "dagat", "dagat", "mar", "noun", "A vast body of saltwater covering much of Earth.", "Malapad nga tubig-asin sa kalibutan.", "Malawak na katubigang maalat sa mundo.", "Gran extensión de agua salada.", ["ocean", "waves", "deep"], ["land", "desert"], "The sea reflected the twilight indigo."),
    ("mountain", "bukid", "bundok", "montaña", "noun", "A large natural elevation of the earth's surface.", "Mataas kag dako nga bahin sang duta.", "Mataas at malaking anyong lupa.", "Gran elevación natural del terreno.", ["peak", "summit", "ridge"], ["valley", "plain"], "Mist curled slowly around the mountain ridge."),
    ("food", "pagkaon", "pagkain", "comida", "noun", "Any nutritious substance eaten to sustain life and energy.", "Bisan ano nga ginakaon para sa kusog kag kabuhi.", "Anumang kinakain upang magbigay ng lakas at sustansiya.", "Alimento que se ingiere para nutrir el cuerpo.", ["meal", "nourishment", "fare"], ["fasting"], "Warm home-cooked food brings everyone to the table."),
    ("bread", "tinapay", "tinapay", "pan", "noun", "A staple baked food made from flour and water.", "Pagkaon nga ginhimo halin sa harina kag ginluto sa hurno.", "Pagkaing gawa sa harina na niluto sa pugon.", "Alimento básico horneado con harina y agua.", ["loaf", "roll", "pastry"], [], "Freshly baked bread scented the whole kitchen."),
    ("coffee", "kape", "kape", "café", "noun", "A warm roasted-bean beverage prized for its aroma and focus.", "Mainit nga ilimnon halin sa ginsangag nga liso sang kape.", "Inuming gawa sa inihaw at giniling na butil ng kape.", "Bebida aromática elaborada con granos tostados.", ["espresso", "brew", "roast"], [], "A cup of black coffee started the study session."),
    ("mother", "iloy", "ina", "madre", "noun", "A female parent who nurtures and raises a child.", "Babayi nga ginikanan nga nagaatipan sang anak.", "Babaeng magulang na nag-aaruga sa anak.", "Mujer que tiene uno o más hijos.", ["mom", "parent", "matriarch"], [], "Her mother taught her patience and craft."),
    ("father", "amay", "ama", "padre", "noun", "A male parent who guides and cares for a child.", "Lalaki nga ginikanan nga nagagiya sang pamilya.", "Lalaking magulang na gumagabay sa pamilya.", "Hombre que tiene uno o más hijos.", ["dad", "parent", "patriarch"], [], "His father repaired watches at the wooden bench."),
    ("child", "bata", "bata", "niño", "noun", "A young human being below the age of adulthood.", "Lamharon nga tawo nga nagatubo pa.", "Murang edad na tao na lumalaki pa.", "Persona de corta edad en etapa de crecimiento.", ["kid", "youth", "youngster"], ["adult", "elder"], "Every child notices small wonders adults walk past."),
    ("time", "tion", "oras", "tiempo", "noun", "The indefinite continued progress of existence and events.", "Pagdalagan sang mga inadlaw kag higayon.", "Tuloy-tuloy na daloy ng mga sandali at pangyayari.", "Duración y sucesión continua de los acontecimientos.", ["era", "moment", "duration"], ["timelessness"], "Good tools protect your time and attention."),
    ("today", "subong", "ngayon", "hoy", "adverb", "On or during this present day.", "Sa sini nga adlaw mismo.", "Sa kasalukuyang araw.", "En el día presente.", ["presently", "nowadays"], ["yesterday", "tomorrow"], "We finalize the outline today."),
    ("tomorrow", "buas", "bukas", "mañana", "adverb", "On the day after today.", "Sa adlaw nga magasunod subong.", "Sa araw na kasunod ng ngayon.", "En el día siguiente al de hoy.", ["next day"], ["yesterday"], "We review the new flashcards tomorrow."),
    ("yesterday", "kahapon", "kahapon", "ayer", "adverb", "On the day before today.", "Sa nagligad nga adlaw antes subong.", "Sa araw na nauna bago ngayon.", "En el día inmediatamente anterior a hoy.", ["prior day"], ["tomorrow"], "She finished the storyboard draft yesterday."),
    ("work", "ubra", "trabaho", "trabajo", "noun", "Purposeful mental or physical effort toward a result.", "Buluhaton ukon pangabudlay agod makatapos sang tuyo.", "Gawain o pagsisikap upang makabuo ng resulta.", "Esfuerzo físico o intelectual con un fin productivo.", ["labor", "craft", "task"], ["idleness", "rest"], "Deep work flourishes in a calm workspace."),
    ("school", "eskwelahan", "paaralan", "escuela", "noun", "An institution dedicated to teaching and learning.", "Buluthuan diin nagatuon ang mga estudyante.", "Institusyong pinag-aaralan ng mga mag-aaral.", "Institución dedicada a la enseñanza y el aprendizaje.", ["academy", "college", "campus"], [], "The neighborhood school hosts a weekend art fair."),
    ("teacher", "manunudlo", "guro", "maestro", "noun", "A person who instructs and mentors learners.", "Tawo nga nagatudlo kag nagagiya sa pagtuon.", "Taong nagtuturo at gumagabay sa mga mag-aaral.", "Persona dedicada a enseñar y orientar estudiantes.", ["educator", "mentor", "instructor"], ["student"], "A patient teacher makes complex grammar feel natural."),
    ("student", "estudyante", "estudyante", "estudiante", "noun", "A person engaged in study or formal learning.", "Tawo nga nagatuon sa eskwelahan ukon sa iya kaugalingon.", "Taong nag-aaral upang matuto ng bagong kaalaman.", "Persona que cursa estudios o aprende activamente.", ["learner", "scholar", "pupil"], ["teacher"], "Each student built a custom spaced-repetition deck."),
    ("write", "sulat", "sulat", "escribir", "verb", "To compose words or music onto a surface or screen.", "Maghimo sang mga tinaga ukon dinalan sa papel ukon screen.", "Bumuo ng mga salita o kaisipan sa pamamagitan ng pagsulat.", "Representar ideas o palabras mediante signos escritos.", ["compose", "draft", "author"], ["erase", "delete"], "Write freely in casual mode, then polish later."),
    ("read", "basa", "basa", "leer", "verb", "To look at and comprehend written or printed language.", "Magtan-aw kag maghangop sang nasulat nga teksto.", "Unawain ang kahulugan ng mga nakasulat na salita.", "Interpretar y comprender un texto escrito.", ["peruse", "study", "scan"], [], "Read the paragraph aloud to test its cadence."),
    ("speak", "hambal", "salita", "hablar", "verb", "To express thoughts or feelings in spoken words.", "Magmitlang sang mga tinaga agod makighambal.", "Magpahayag ng kaisipan gamit ang tinig.", "Expresar ideas o sentimientos mediante palabras habladas.", ["talk", "converse", "articulate"], ["hush", "silence"], "They speak Hiligaynon, Tagalog, and English at home."),
    ("listen", "pamati", "kinig", "escuchar", "verb", "To give attentive ear to sound or speech.", "Maghatag sing bug-os nga igtalupangod sa ginahambal.", "Magbigay ng buong atensiyon sa naririnig.", "Prestar atención cuidadosa a lo que se oye.", ["hear", "heed", "attend"], ["ignore"], "Listen closely to the violin entrance at bar four."),
    ("think", "hunahuna", "isip", "pensar", "verb", "To direct one's mind to reason, reflect, or imagine.", "Maggamit sang painuino sa pagpamalandong ukon pagplano.", "Gamitin ang isipan upang magnilay o magplano.", "Reflexionar, razonar o formar ideas en la mente.", ["ponder", "reflect", "reason"], [], "Think carefully before locking the fiscal period."),
    ("dream", "damgo", "panaginip", "sueño", "noun", "Images during sleep, or a cherished aspiration.", "Palaligban sa katulogon ukon mataas nga handom.", "Larawan sa pagtulog o minimithing pangarap sa buhay.", "Imágenes durante el descanso o anhelo profundo.", ["aspiration", "vision", "reverie"], ["reality"], "Every creative project starts as a quiet dream."),
    ("hope", "paglaum", "pag-asa", "esperanza", "noun", "A feeling of expectation and trust in a brighter outcome.", "Pagtuo kag pagsalig nga may maayo nga magaabot.", "Tiwala at pananabik sa mabuting kinabukasan.", "Confianza en lograr un futuro favorable.", ["optimism", "faith", "expectation"], ["despair", "doubt"], "Hope keeps the storyboard moving through dark chapters."),
    ("peace", "kalinong", "kapayapaan", "paz", "noun", "Freedom from disturbance; deep calm and harmony.", "Katawhayan sang hunahuna kag palibot.", "Katahimikan at kawalan ng kaguluhan.", "Estado de serenidad, calma y armonía.", ["calm", "serenity", "tranquility"], ["chaos", "conflict"], "The studio was designed for focus and peace."),
    ("happy", "malipayon", "masaya", "feliz", "adjective", "Feeling or showing genuine joy and contentment.", "Nagabatyag sing kalipay kag kasadya.", "Nakadarama ng galak at kasiyahan.", "Que experimenta alegría y bienestar.", ["joyful", "glad", "cheerful"], ["sad", "gloomy"], "She felt happy seeing the finished gallery room."),
    ("sad", "masubo", "malungkot", "triste", "adjective", "Feeling sorrow, melancholy, or quiet grief.", "Nagabatyag sing kasubo ukon kamingaw.", "Nakadarama ng lungkot o pighati.", "Que siente pena o melancolía.", ["sorrowful", "melancholic", "blue"], ["happy", "joyful"], "The cello played a soft, sad motif in minor key."),
    ("beautiful", "matahum", "maganda", "hermoso", "adjective", "Pleasing the senses or mind aesthetically.", "Manami tulokon kag puno sang kaanyag.", "Kaaya-aya sa paningin at damdamin.", "Que posee belleza y armonía estética.", ["lovely", "radiant", "graceful"], ["ugly", "plain"], "The marbled floor cast a beautiful reflection."),
    ("strong", "mabakod", "malakas", "fuerte", "adjective", "Possessing resilience, power, or structural integrity.", "May kusog kag mabakod nga pundasyon.", "May tibay, lakas, at katatagan.", "Que tiene vigor, resistencia o solidez.", ["sturdy", "resilient", "robust"], ["weak", "fragile"], "A strong opening line hooks the reader immediately."),
    ("kind", "mabuot", "mabait", "amable", "adjective", "Considerate, generous, and gentle toward others.", "Maluluy-on, matinahuron, kag maayo sa isigkatawo.", "Maalalahanin, magalang, at mapagbigay sa kapwa.", "Afectuoso, cortés y considerado con los demás.", ["gentle", "warm", "compassionate"], ["cruel", "harsh"], "Kind feedback helps writers improve faster."),
    ("quiet", "malinong", "tahimik", "tranquilo", "adjective", "Making little or no noise; calm and unhurried.", "Malinong, wala gahod, kag matawhay.", "Walang ingay at payapa ang paligid.", "Silencioso, sosegado y libre de ruido.", ["calm", "hushed", "still"], ["loud", "noisy"], "A quiet interface lets your ideas stand out."),
    ("fast", "madasig", "mabilis", "rápido", "adjective", "Moving or operating at high speed.", "Madasig maghulag ukon mag-obra.", "Matulin ang kilos o takbo.", "Que se mueve o actúa con gran velocidad.", ["quick", "swift", "brisk"], ["slow", "sluggish"], "SQLite FTS5 delivers fast offline dictionary lookup."),
    ("slow", "mahinay", "mabagal", "lento", "adjective", "Moving or happening without haste; unhurried.", "Mahinay kag kalma ang dalagan.", "Marahan at hindi nagmamadali.", "Que avanza despacio o con calma.", ["unhurried", "gradual", "leisurely"], ["fast", "swift"], "Take a slow tempo while practicing a new phrase."),
    ("new", "bag-o", "bago", "nuevo", "adjective", "Recently created, discovered, or begun.", "Bag-o lang ginhimo ukon nasugdan.", "Kamakailan lamang ginawa o sinimulan.", "Recién hecho, estrenado o descubierto.", ["fresh", "novel", "modern"], ["old", "ancient"], "Every new chapter adds tension to the arc."),
    ("old", "daan", "luma", "viejo", "adjective", "Having existed for a long time; antique or aged.", "Madugay na nga nagaluntad ukon naglabay na.", "Matagal nang umiiral o napaglipasan na ng panahon.", "Que tiene muchos años o antigüedad.", ["ancient", "vintage", "classic"], ["new", "modern"], "Old idioms often resurface with fresh meanings."),
    ("good", "maayo", "mabuti", "bueno", "adjective", "Of high quality, beneficial, or morally sound.", "Maayo ang kalidad kag makabulig.", "May mataas na kalidad at kapaki-pakinabang.", "De calidad positiva, útil o virtuoso.", ["fine", "worthy", "solid"], ["bad", "poor"], "Clear structure makes a good presentation memorable."),
    ("big", "dako", "malaki", "grande", "adjective", "Of considerable size, extent, or significance.", "Dako ang kadakuon ukon importante.", "Malawak o may malaking sukat at halaga.", "De gran tamaño, alcance o importancia.", ["large", "vast", "major"], ["small", "tiny"], "Break a big project into calm, verifiable steps."),
    ("small", "gamay", "maliit", "pequeño", "adjective", "Limited in physical size, scale, or quantity.", "Gamay ang sukat ukon kadamuon.", "Munti ang laki o bilang.", "De tamaño o proporción reducida.", ["tiny", "compact", "modest"], ["big", "large"], "Even small daily reviews build durable memory."),
    ("thank you", "salamat", "salamat", "gracias", "interjection", "A polite expression of gratitude.", "Tinaga sang pagpasalamat.", "Pagpapahayag ng pasasalamat.", "Expresión de agradecimiento.", ["thanks", "much obliged"], [], "Thank you for sharing the draft."),
    ("please", "palihog", "pakiusap", "por favor", "adverb", "Used as a polite request or courteous appeal.", "Ginagamit sa matinahuron nga pangabay.", "Magalang na salita sa paghiling.", "Fórmula de cortesía para pedir algo.", ["kindly"], [], "Please keep the margins consistent on export."),
    ("hello", "kamusta", "kumusta", "hola", "interjection", "A warm greeting used when meeting or starting a conversation.", "Pagtamyaw kon magkitaay ukon magsugod istorya.", "Pagbati sa pagsisimula ng pag-uusap.", "Saludo amistoso al iniciar una conversación.", ["hi", "greetings", "welcome"], ["goodbye"], "Hello, welcome back to your workspace."),
    ("goodbye", "paalam", "paalam", "adiós", "interjection", "A parting expression when leaving someone.", "Tinaga sang pagpanamilit antes maghalin.", "Pagbati sa paghihiwalay o pag-alis.", "Expresión de despedida al marcharse.", ["farewell", "so long"], ["hello"], "They waved goodbye as the evening train departed."),
    ("money", "kwarta", "pera", "dinero", "noun", "A medium of exchange used for goods, services, and savings.", "Kuwarta nga ginagamit sa pagbakal kag pagsupot.", "Salaping ginagamit sa kalakalan at pag-iimpok.", "Medio de intercambio económico y reserva de valor.", ["currency", "funds", "cash"], [], "Track money calmly in integer cents to prevent drift."),
    ("road", "dalan", "daan", "camino", "noun", "A wide way or path leading from one place to another.", "Alagyan halin sa isa ka lugar pakadto sa iban.", "Landas o kalsadang dinaraanan patungo sa paroroonan.", "Vía o sendero que conecta lugares.", ["path", "route", "avenue"], [], "The coastal road glowed after the summer rain."),
    ("story", "istorya", "kwento", "historia", "noun", "An account of real or imagined events told for meaning or delight.", "Sugilanon sang mga hitabo nga matuod ukon ginhanduraw.", "Salaysay ng mga pangyayaring totoo o likhang-isip.", "Relato estructurado de hechos reales o imaginarios.", ["narrative", "tale", "chronicle"], [], "Map every scene of the story on the Storyboard."),
    ("song", "kanta", "awit", "canción", "noun", "A short musical composition with melody and often lyrics.", "Ambahanon nga may matahum nga tono kag liriko.", "Maikling piyesang musikal na may himig at titik.", "Composición musical breve con melodía.", ["melody", "ballad", "tune"], [], "Export your piano song directly into the music folder."),
    ("flower", "bulak", "bulaklak", "flor", "noun", "The colorful, blossoming part of a plant.", "Matahum kag masami mahamot nga bahin sang tanom.", "Makulay at namumukadkad na bahagi ng halaman.", "Parte colorida y aromática de una planta.", ["blossom", "bloom", "petal"], [], "A single white flower rested beside the teacup."),
    ("tree", "kahoy", "puno", "árbol", "noun", "A tall perennial plant with a wooden trunk and branches.", "Mataas nga tanom nga may puno kag mga sanga.", "Mataas na halamang may matibay na katawan at sanga.", "Planta perenne de tronco leñoso y copa frondosa.", ["timber", "sapling", "oak"], [], "Lanterns swayed gently under the old tree."),
    ("sky", "langit", "langit", "cielo", "noun", "The expanse of atmosphere and space visible above the earth.", "Malapad nga ibabaw nga may panganod kag bituon.", "Malawak na kalawakan sa itaas ng mundo.", "Espacio atmosférico y celeste sobre la Tierra.", ["heavens", "firmament", "horizon"], ["ground", "earth"], "The sky turned deep cobalt before dusk."),
    ("smile", "yuhom", "ngiti", "sonrisa", "noun", "A warm upward curve of the mouth showing kindness or joy.", "Mahinay kag malipayon nga pagyuhom.", "Masiglang ekspresyon ng mukha na nagpapakita ng saya.", "Expresión amable y alegre del rostro.", ["grin", "beam"], ["frown", "scowl"], "A genuine smile eases tension in any room."),
)

# ----------------------------------------------------------------------
# Curated English Core Lexicon (EN-US / EN-GB Literary, Academic & Everyday)
# Format: (word, dialect, pos, definition, synonyms, antonyms, example, register)
# ----------------------------------------------------------------------
_ENGLISH_CORE_ENTRIES: tuple[tuple[Any, ...], ...] = (
    ("color", "en-US", "noun", "The visual quality of light reflected by an object (UK: colour).", ["hue", "shade", "tint"], ["monochrome"], "Choose a warm accent color for the headline.", "standard"),
    ("colour", "en-GB", "noun", "British English spelling of color: the visual quality of reflected light.", ["hue", "shade", "tint"], ["monochrome"], "The painter balanced deep colour with quiet white space.", "standard"),
    ("organize", "en-US", "verb", "To arrange systematically into a structured order (UK: organise).", ["arrange", "structure", "order"], ["scatter", "jumble"], "Organize your research notes before drafting.", "standard"),
    ("organise", "en-GB", "verb", "British English spelling of organize: to arrange systematically.", ["arrange", "structure", "order"], ["scatter"], "Let us organise the slides by narrative arc.", "standard"),
    ("analyze", "en-US", "verb", "To examine methodically in detail to understand structure or cause (UK: analyse).", ["examine", "inspect", "dissect"], ["ignore", "gloss over"], "Analyze the quarterly cash flow before setting budgets.", "formal"),
    ("analyse", "en-GB", "verb", "British English spelling of analyze: to examine methodically in detail.", ["examine", "inspect", "evaluate"], ["overlook"], "We will analyse both drafts side by side.", "formal"),
    ("resilient", "both", "adjective", "Able to recover quickly and gracefully from setbacks or pressure.", ["adaptable", "hardy", "buoyant"], ["fragile", "brittle"], "Resilient teams treat mistakes as calm data.", "standard"),
    ("ephemeral", "both", "adjective", "Lasting for only a brief, fleeting moment.", ["fleeting", "transient", "momentary"], ["permanent", "enduring"], "Sunset clouds have an ephemeral beauty.", "literary"),
    ("serendipity", "both", "noun", "The occurrence of fortunate discoveries made by pleasant chance.", ["fortuity", "happy accident", "providence"], ["misfortune"], "Finding that rare essay was pure serendipity.", "literary"),
    ("foreshadow", "both", "verb", "To hint subtly at a future plot event before it unfolds.", ["hint", "portend", "prefigure"], ["spoil"], "The cracked pocket watch foreshadows the final chapter.", "literary"),
    ("protagonist", "both", "noun", "The central character whose choices drive a story forward.", ["hero", "lead", "central figure"], ["antagonist"], "Give the protagonist a clear desire in scene one.", "literary"),
    ("antagonist", "both", "noun", "A force or character opposing the protagonist's goal.", ["adversary", "rival", "opponent"], ["protagonist", "ally"], "An effective antagonist believes their own logic.", "literary"),
    ("melancholy", "both", "noun", "A gentle, thoughtful sadness or wistful longing.", ["wistfulness", "sorrow", "pensiveness"], ["elation", "cheer"], "Rain on brick streets often carries a soft melancholy.", "literary"),
    ("eloquent", "both", "adjective", "Fluent, expressive, and persuasive in speech or writing.", ["articulate", "expressive", "lucid"], ["inarticulate", "halting"], "Her closing remarks were brief yet deeply eloquent.", "formal"),
    ("pragmatic", "both", "adjective", "Dealing with problems practically and realistically rather than theoretically.", ["practical", "realistic", "sensible"], ["impractical", "idealistic"], "A pragmatic architecture favors simple local files.", "formal"),
    ("catalyst", "both", "noun", "A person, event, or agent that sparks rapid change.", ["spark", "trigger", "impetus"], ["deterrent", "impediment"], "One honest question became the catalyst for the twist.", "standard"),
    ("clarity", "both", "noun", "The quality of being transparent, coherent, and easy to understand.", ["lucidity", "precision", "clearness"], ["ambiguity", "fog"], "Trimming filler words immediately sharpens clarity.", "standard"),
    ("concise", "both", "adjective", "Expressing much meaning cleanly in few words.", ["brief", "succinct", "crisp"], ["wordy", "verbose"], "Keep slide bullets concise and scannable.", "standard"),
    ("empathy", "both", "noun", "The capacity to understand and share another person's feelings.", ["compassion", "understanding", "sympathy"], ["indifference", "apathy"], "Empathy turns feedback into collaboration.", "standard"),
    ("solitude", "both", "noun", "Peaceful, voluntary aloneness conducive to reflection.", ["seclusion", "stillness", "privacy"], ["crowding", "commotion"], "A half hour of morning solitude restores focus.", "literary"),
    ("luminescent", "both", "adjective", "Emitting a soft, cool glow without intense heat.", ["glowing", "radiant", "luminous"], ["dim", "dull"], "Luminescent pearls drifted across the dark canvas.", "literary"),
    ("nostalgia", "both", "noun", "A sentimental affection for a past time or cherished memory.", ["longing", "reminiscence", "wistfulness"], ["detachment"], "Cassette tapes often evoke warm nostalgia.", "standard"),
    ("cadence", "both", "noun", "The rhythmic flow and rise-and-fall of speech or music.", ["rhythm", "tempo", "lilt"], ["monotony"], "Varying sentence length gives prose a natural cadence.", "literary"),
    ("nuance", "both", "noun", "A subtle distinction in meaning, tone, or expression.", ["subtlety", "shade", "refinement"], ["bluntness"], "Good translation preserves emotional nuance.", "formal"),
    ("vivid", "both", "adjective", "Producing clear, intense, lifelike mental images.", ["striking", "graphic", "lively"], ["dull", "faded"], "One vivid sensory detail beats three vague adjectives.", "standard"),
    ("lucid", "both", "adjective", "Expressed clearly and effortlessly easy to follow.", ["clear", "coherent", "transparent"], ["obscure", "muddled"], "His explanation of double-entry accounting was remarkably lucid.", "formal"),
    ("candid", "both", "adjective", "Truthful, open, and straightforward without pretense.", ["frank", "honest", "direct"], ["evasive", "guarded"], "Thanks for your candid review of the chapter.", "standard"),
    ("tenacious", "both", "adjective", "Holding firmly to a purpose with quiet persistence.", ["persistent", "determined", "steadfast"], ["irresolute", "yielding"], "Tenacious practice turns awkward chords into muscle memory.", "formal"),
    ("synthesis", "both", "noun", "The combination of separate ideas or elements into a unified whole.", ["integration", "blend", "fusion"], ["separation", "division"], "The final essay offered a crisp synthesis of all three studies.", "formal"),
    ("integrity", "both", "noun", "Adherence to honest principles; also wholeness and structural soundness.", ["honesty", "soundness", "rectitude"], ["corruption", "flaw"], "Exact integer cents safeguard ledger integrity.", "formal"),
    ("crescendo", "both", "noun", "A gradual increase in musical loudness or dramatic intensity.", ["swell", "buildup", "climax"], ["diminuendo", "fade"], "Hold the tension until the strings reach a crescendo.", "standard"),
    ("staccato", "both", "adjective", "Played with each note sharply detached and crisp.", ["detached", "crisp", "clipped"], ["legato", "smooth"], "Use short staccato eighth notes for a playful rhythm.", "standard"),
    ("legato", "both", "adjective", "Played smoothly with notes flowing seamlessly together.", ["smooth", "flowing", "connected"], ["staccato"], "Sustain the cello melody in warm legato.", "standard"),
    ("ubiquitous", "both", "adjective", "Present, appearing, or found seemingly everywhere.", ["everywhere", "pervasive", "omnipresent"], ["rare", "scarce"], "Offline-first tools remain valuable even when cloud apps are ubiquitous.", "formal"),
    ("meticulous", "both", "adjective", "Showing great attention to precision and small details.", ["thorough", "careful", "exacting"], ["careless", "sloppy"], "Meticulous proofreading catches homophones spellcheckers miss.", "formal"),
    ("anticipation", "both", "noun", "Excited or tense expectation of what is about to happen.", ["expectation", "suspense", "foretaste"], ["indifference"], "The Anticipation Bar tracks how suspense builds across scenes.", "standard"),
    ("foreshadowing", "both", "noun", "A narrative device planting early clues about later events.", ["clueing", "hinting", "prefiguring"], [], "Check off every foreshadowing setup once its payoff lands.", "literary"),
    ("altruism", "both", "noun", "Unselfish concern for the well-being of others.", ["selflessness", "generosity", "benevolence"], ["selfishness"], "Quiet altruism needs no applause.", "formal"),
    ("autumn", "both", "noun", "The season between summer and winter (US also: fall).", ["fall", "harvest"], ["spring"], "Crisp autumn air cleared the sky.", "standard"),
    ("apartment", "en-US", "noun", "A self-contained housing unit inside a building (UK: flat).", ["flat", "suite", "condo"], [], "She decorated her studio apartment with Swiss prints.", "standard"),
    ("flat", "en-GB", "noun", "British English for an apartment inside a residential building.", ["apartment", "unit"], [], "Their flat overlooks a quiet courtyard.", "standard"),
)

# ----------------------------------------------------------------------
# Tagged Generational Slang & Era Lexicon (Boomer -> Gen X -> Millennial -> Gen Z)
# Format: (word, era, pos, plain_meaning, definition, synonyms, example)
# ----------------------------------------------------------------------
_SLANG_ENTRIES: tuple[tuple[Any, ...], ...] = (
    # Boomer (1960s–70s)
    ("groovy", "Boomer", "adjective", "wonderful or stylish", "Cool, fashionable, or deeply enjoyable.", ["cool", "swell", "far out"], "That vintage synth bassline sounds genuinely groovy."),
    ("far out", "Boomer", "adjective", "amazing or unconventional", "Impressive, mind-expanding, or wonderfully unusual.", ["amazing", "wild", "extraordinary"], "Wait, the whole gallery runs offline in 3D? Far out."),
    ("dig it", "Boomer", "phrase", "understand or appreciate it", "To genuinely enjoy, approve of, or understand something.", ["get it", "love it", "appreciate"], "I really dig it when a piano piece starts softly."),
    ("bummer", "Boomer", "noun", "a disappointing event", "Something frustrating, unfortunate, or disheartening.", ["letdown", "shame", "drag"], "Missing the sunset train was a total bummer."),
    ("hip", "Boomer", "adjective", "trend-aware or cool", "In the know about current culture, music, or style.", ["savvy", "cool", "stylish"], "He knew every hip jazz record in the shop."),
    ("square", "Boomer", "noun", "an overly conventional person", "Someone rigidly traditional or out of touch with lively culture.", ["stuffy", "conventional"], "Don't be a square—try the casual register for dialogue."),
    ("pad", "Boomer", "noun", "a home or apartment", "One's personal living space or hangout.", ["apartment", "place", "crib"], "Come over to my pad after rehearsal."),
    ("hang loose", "Boomer", "phrase", "stay relaxed and calm", "To remain easygoing and not stress over minor troubles.", ["relax", "take it easy", "chill"], "Hang loose; we have plenty of time before launch."),
    ("psyched", "Boomer", "adjective", "very excited and eager", "Filled with enthusiastic anticipation.", ["thrilled", "stoked", "pumped"], "I am so psyched to test the orchestra sheet mode."),
    ("outta sight", "Boomer", "adjective", "extraordinarily good", "So impressive it goes beyond ordinary expectations.", ["incredible", "remarkable", "phenomenal"], "Her watercolor poster looks outta sight."),
    ("righteous", "Boomer", "adjective", "excellent or admirable", "Genuine, awesome, or morally upright in a cool way.", ["awesome", "solid", "noble"], "That was a righteous guitar solo."),
    ("copacetic", "Boomer", "adjective", "completely satisfactory", "In excellent order; totally fine and under control.", ["fine", "all good", "orderly"], "All 48 tests passed, so everything is copacetic."),
    ("bogus", "Boomer", "adjective", "fake or unfair", "Not genuine, disappointing, or unreasonable.", ["fake", "unfair", "phony"], "Getting charged a surprise fee felt completely bogus."),
    ("gnarly", "Boomer", "adjective", "intense, impressive, or challenging", "Originally surfing slang for massive waves; either awesome or rough.", ["intense", "wild", "extreme"], "That mountain trail gets gnarly after rain."),
    ("chill pill", "Boomer", "noun", "a reminder to calm down", "Playful advice telling someone to relax.", ["calm down", "breather"], "Take a chill pill—we can undo any edit in one click."),
    ("vibes", "Boomer", "noun", "emotional atmosphere or energy", "The subtle mood or feeling radiating from a place or person.", ["atmosphere", "energy", "aura"], "The lantern theme gives off warm, cozy vibes."),

    # Gen X (1980s–90s)
    ("rad", "Gen X", "adjective", "awesome or exciting", "Short for radical; remarkably cool or impressive.", ["awesome", "cool", "sweet"], "That 3D glass reflection looks seriously rad."),
    ("tubular", "Gen X", "adjective", "fantastic or thrilling", "1980s surf/skate slang for something exceptionally cool.", ["awesome", "rad", "epic"], "The retro synth riff sounded totally tubular."),
    ("wicked", "Gen X", "adverb", "very or exceptionally", "Used as an intensifier meaning 'very' or 'impressively cool'.", ["very", "super", "awesome"], "The offline search is wicked fast."),
    ("phat", "Gen X", "adjective", "stylish and impressive", "1990s slang praising bold style, beats, or quality.", ["cool", "rich", "stylish"], "The drum track has a phat bass pulse."),
    ("dope", "Gen X", "adjective", "really cool or well-made", "Excellent, impressive, or creatively sharp.", ["cool", "great", "solid"], "That custom theme palette is dope."),
    ("da bomb", "Gen X", "phrase", "the absolute best", "Unquestionably impressive or superior.", ["the best", "top-notch"], "Her homemade ramen is da bomb."),
    ("as if", "Gen X", "interjection", "certainly not", "Sarcastic dismissal meaning 'no way' or 'unlikely'.", ["no way", "unlikely", "yeah right"], "As if I would let cloud lag interrupt my writing."),
    ("whatever", "Gen X", "interjection", "indifferent dismissal", "A casual shrug signaling detachment or ending an argument.", ["fine", "never mind"], "Whatever, let's just move on to the next scene."),
    ("talk to the hand", "Gen X", "phrase", "I am not listening", "Playfully dramatic 90s dismissal cutting off complaints.", ["enough", "stop talking"], "Talk to the hand—I am in Focus Mode."),
    ("bling", "Gen X", "noun", "flashy jewelry or shine", "Eye-catching sparkle, luxury accessories, or visual polish.", ["sparkle", "glitz", "shine"], "Add just a hint of prism bling, never too much."),
    ("my bad", "Gen X", "phrase", "my mistake", "A brief, friendly way of owning a small error.", ["sorry", "my fault", "oops"], "My bad, I exported the draft before adding footnotes."),
    ("chillax", "Gen X", "verb", "chill out and relax", "Blend of 'chill' and 'relax'; unwind without worry.", ["unwind", "relax", "decompress"], "Chillax for ten minutes while the Pomodoro rests."),
    ("whack", "Gen X", "adjective", "unfair, odd, or poor quality", "Disappointing, strange, or badly handled.", ["lame", "unfair", "weird"], "Paying a subscription just to spellcheck offline is whack."),
    ("booyah", "Gen X", "interjection", "expression of triumph", "Exuberant shout celebrating a win or breakthrough.", ["yes!", "victory", "nailed it"], "Booyah! Zero warnings on the production build."),
    ("stoked", "Gen X", "adjective", "thrilled and enthusiastic", "Deeply excited and happy about something.", ["thrilled", "excited", "pumped"], "I am stoked to start drafting chapter three."),
    ("sketchy", "Gen X", "adjective", "suspicious or unreliable", "Questionable in safety, honesty, or quality.", ["shady", "dubious", "unreliable"], "Skip sketchy downloads and keep everything local."),
    ("legit", "Gen X", "adjective", "genuine or genuinely great", "Authentic, trustworthy, or impressively good.", ["real", "authentic", "solid"], "The offline translator's affix breakdown is legit."),
    ("psyche", "Gen X", "interjection", "just kidding", "Playful reveal that the preceding statement was a joke.", ["just kidding", "fooled you"], "I deleted the whole chapter—psyche, it's in Version History!"),

    # Millennial (2000s–10s)
    ("lit", "Millennial", "adjective", "exciting and full of energy", "Lively, amazing, or intensely enjoyable.", ["exciting", "amazing", "electric"], "The concert encore was absolutely lit."),
    ("fam", "Millennial", "noun", "close friends or community", "Short for family; trusted friends or group.", ["friends", "crew", "folks"], "Thanks for reviewing the slides, fam."),
    ("lowkey", "Millennial", "adverb", "subtly or quietly", "Secretly, modestly, or to a mild degree.", ["quietly", "subtly", "kind of"], "I lowkey love the Window Sill light theme."),
    ("highkey", "Millennial", "adverb", "openly and strongly", "Unmistakably, passionately, or with zero subtlety.", ["openly", "definitely", "very"], "I highkey need coffee before tackling this spreadsheet."),
    ("salty", "Millennial", "adjective", "mildly bitter or annoyed", "Resentful or irritated over a minor setback.", ["bitter", "annoyed", "grumpy"], "He was still salty about losing the trivia tiebreaker."),
    ("shade", "Millennial", "noun", "subtle disrespect or critique", "An indirect, witty insult or cool disapproval.", ["snark", "dig", "criticism"], "No shade, but that slide has way too much text."),
    ("tea", "Millennial", "noun", "interesting news or gossip", "The real story, juicy update, or insider truth.", ["news", "gossip", "scoop"], "Spill the tea—how did the audition go?"),
    ("basic", "Millennial", "adjective", "overly mainstream or predictable", "Conventional and lacking personal originality.", ["plain", "predictable", "cliche"], "Swap that basic template for a Swiss layout."),
    ("extra", "Millennial", "adjective", "over-the-top or dramatic", "Excessive in effort, flair, or theatricality.", ["dramatic", "excessive", "flamboyant"], "Putting fireworks on a budget slide is a bit extra."),
    ("fomo", "Millennial", "noun", "fear of missing out", "Anxiety that others are enjoying something exciting without you.", ["missing-out anxiety"], "Closing social feeds cured my FOMO immediately."),
    ("yolo", "Millennial", "interjection", "you only live once", "Encouragement to seize an opportunity boldly.", ["seize the day", "carpe diem"], "YOLO—let's compose a full string quartet tonight."),
    ("bae", "Millennial", "noun", "sweetheart or partner", "Affectionate nickname for a romantic partner or favorite person.", ["sweetheart", "partner", "darling"], "Made Sunday pancakes for bae."),
    ("adulting", "Millennial", "verb", "handling everyday grown-up chores", "Tackling mundane responsibilities like bills, taxes, and errands.", ["managing responsibilities"], "Reconciling the monthly ledger counts as top-tier adulting."),
    ("ghosting", "Millennial", "verb", "suddenly cutting off all replies", "Disappearing from a conversation or relationship without explanation.", ["vanishing", "ignoring"], "Ghosting a collaborator leaves the whole team stuck."),
    ("stan", "Millennial", "verb", "enthusiastically admire or support", "To be a deeply devoted fan of an artist, craft, or idea.", ["adore", "champion", "idolize"], "We stan clean offline software that respects privacy."),
    ("savage", "Millennial", "adjective", "fearlessly blunt or impressive", "Bold, sharp, and unapologetically direct.", ["fierce", "brutal", "bold"], "That one-sentence counterargument was savage."),
    ("flex", "Millennial", "verb", "show off proudly", "To display a skill, achievement, or possession proudly.", ["boast", "showcase", "flaunt"], "Exporting live Excel formulas offline is a quiet flex."),
    ("mood", "Millennial", "noun", "a highly relatable feeling", "Used to say an image, quote, or vibe captures how you feel.", ["relatable", "vibe", "feeling"], "Rainy Paris with lo-fi piano is a whole mood."),
    ("shook", "Millennial", "adjective", "visibly stunned or surprised", "Taken aback emotionally by an unexpected twist.", ["stunned", "shocked", "floored"], "The chapter five reveal left every reader shook."),
    ("yeet", "Millennial", "verb", "throw forcefully or discard", "To hurl something energetically or toss it away.", ["toss", "fling", "chuck"], "Yeet those bloated filler adverbs straight out of the draft."),
    ("goals", "Millennial", "noun", "something admirable to aspire to", "Short for life/craft goals; an inspiring benchmark.", ["aspiration", "ideal", "benchmark"], "Zero latency on a local 6 GB GPU is pure engineering goals."),
    ("tbh", "Millennial", "adverb", "to be honest", "Abbreviation signaling candid sincerity.", ["honestly", "frankly"], "Tbh, the minimalist ledger feels much calmer."),
    ("smh", "Millennial", "interjection", "shaking my head", "Expressing mild disbelief, exasperation, or amusement.", ["unbelievable", "sigh"], "Forgot to plug in the mic before recording, smh."),
    ("clapback", "Millennial", "noun", "a sharp, witty reply to criticism", "A swift and clever comeback.", ["comeback", "retort", "rejoinder"], "The protagonist delivered a quiet clapback that ended the debate."),

    # Gen Z (2020s+)
    ("rizz", "Gen Z", "noun", "effortless charm or charisma", "Short for charisma; natural magnetism in conversation.", ["charisma", "charm", "magnetism"], "The dialogue has serious rizz once you tighten the beats."),
    ("no cap", "Gen Z", "phrase", "seriously; without exaggeration", "Emphasizes that a statement is completely true.", ["honestly", "for real", "truly"], "No cap, that sunset palette matches the whole app."),
    ("cap", "Gen Z", "noun", "a lie or exaggeration", "Falsehood or bluffing; often used as 'that's cap'.", ["lie", "bluff", "nonsense"], "Saying offline apps can't look gorgeous is pure cap."),
    ("bussin", "Gen Z", "adjective", "exceptionally delicious or great", "Usually describing food so good it stands out immediately.", ["delicious", "amazing", "top-tier"], "This warm garlic fried rice is bussin."),
    ("bet", "Gen Z", "interjection", "agreed; consider it done", "Confident confirmation meaning 'okay' or 'sounds good'.", ["agreed", "deal", "got it"], "Want to run a quick Pomodoro before editing? Bet."),
    ("slay", "Gen Z", "verb", "excel with style and confidence", "To accomplish something remarkably well.", ["nail it", "shine", "excel"], "She went onstage and slayed the keynote."),
    ("mid", "Gen Z", "adjective", "mediocre or underwhelming", "Average at best; failing to live up to the hype.", ["average", "so-so", "unremarkable"], "The first draft felt mid until we sharpened the conflict."),
    ("sus", "Gen Z", "adjective", "suspicious or questionable", "Short for suspect; seeming untrustworthy or odd.", ["suspicious", "fishy", "shady"], "That duplicate bank entry looks a little sus."),
    ("delulu", "Gen Z", "adjective", "playfully unrealistic or overly optimistic", "Short for delusional; humorously daydreaming against the odds.", ["over-optimistic", "unrealistic", "dreamy"], "Thinking I can write ten chapters in one night is a bit delulu."),
    ("ate", "Gen Z", "verb", "delivered an outstanding performance", "Did something so impressively there were 'no crumbs left'.", ["nailed it", "crushed it", "excelled"], "The string arrangement in bar eight absolutely ate."),
    ("aura", "Gen Z", "noun", "cool presence or social poise", "Effortless composure, style, or memorable energy.", ["presence", "coolness", "gravitas"], "Staying calm during a live demo adds instant aura."),
    ("sigma", "Gen Z", "adjective", "independent and self-directed", "Slang for someone quietly focused, self-reliant, or playfully lone-wolf.", ["independent", "self-reliant"], "Pure focus mode with notifications off—total sigma workflow."),
    ("cheugy", "Gen Z", "adjective", "trying too hard or slightly dated", "Once-trendy aesthetics that now feel overly earnest or outdated.", ["dated", "try-hard", "passé"], "Avoid cheugy clip-art when clean typography works better."),
    ("simp", "Gen Z", "noun", "someone overly devoted to pleasing another", "Playful slang for excessive admiration or eagerness to impress.", ["devotee", "fanatic"], "Honestly I am a total simp for crisp Swiss grids."),
    ("hits different", "Gen Z", "phrase", "feels uniquely special or resonant", "Carries a deeper emotional impact than usual.", ["resonates deeply", "feels special"], "Lo-fi piano during midnight rain just hits different."),
    ("main character", "Gen Z", "noun", "confident protagonist energy", "Acting with self-assurance as the lead of your own story.", ["protagonist", "center stage"], "Walking home with headphones on gave full main character energy."),
    ("rent free", "Gen Z", "phrase", "occupying one's thoughts constantly", "Lingering in the mind without trying.", ["unforgettable", "on repeat"], "That melody has lived in my head rent free all week."),
    ("ick", "Gen Z", "noun", "a sudden wave of mild repulsion", "An unexpected tiny habit that instantly breaks attraction or charm.", ["turn-off", "cringe"], "Clipped dropdown menus are an instant UI ick."),
    ("situationship", "Gen Z", "noun", "an undefined romantic involvement", "A connection more than friendship but without an official label.", ["undefined relationship"], "Their slow-burn situationship drives act two of the novel."),
    ("let him cook", "Gen Z", "phrase", "give them space to create", "Wait patiently because someone is in the middle of doing something brilliant.", ["trust the process", "let them work"], "The outline looks wild right now, just let him cook."),
    ("glazing", "Gen Z", "verb", "over-praising excessively", "Flattering someone or something far beyond reason.", ["over-praising", "flattering"], "Keep the critique balanced instead of glazing the first draft."),
    ("npc", "Gen Z", "noun", "someone acting on autopilot", "From 'non-player character'; behaving predictably without independent thought.", ["robotic", "scripted"], "Give side characters real motives so they don't feel like NPCs."),
    ("fr", "Gen Z", "adverb", "for real; genuinely", "Abbreviation confirming earnest agreement or emphasis.", ["for real", "genuinely", "seriously"], "That offline speed is impressive, fr."),
    ("ngl", "Gen Z", "adverb", "not gonna lie", "Casual preface introducing an honest admission.", ["honestly", "to tell the truth"], "Ngl, I prefer drafting in Sepia paper mode at night."),
    ("iykyk", "Gen Z", "phrase", "if you know, you know", "Nods to an inside joke or shared niche experience.", ["inside joke"], "Debugging CSS overflow at 2 a.m.—iykyk."),
    ("goated", "Gen Z", "adjective", "greatest of all time; legendary", "Derived from GOAT; unmatched in quality or mastery.", ["legendary", "unmatched", "iconic"], "Keyboard shortcuts for formatting are genuinely goated."),
    ("ratio", "Gen Z", "noun", "getting outvoted by replies", "Online slang when critical replies outnumber likes on a post.", ["outnumbered", "backlash"], "Check your facts before posting unless you want a ratio."),
    ("touch grass", "Gen Z", "phrase", "step outside and take a break", "Playful reminder to log off and reconnect with the real world.", ["take a break", "go outside"], "After four hours of tuning shaders, go touch grass."),
    ("beige flag", "Gen Z", "noun", "a quirky, harmless trait", "Something neither good nor bad—just amusingly odd.", ["quirk", "eccentricity"], "Naming every playlist after weather is a total beige flag."),
    ("green flag", "Gen Z", "noun", "a healthy, reassuring sign", "A positive indicator of kindness, honesty, or quality.", ["good sign", "healthy trait"], "Clear undo support on every action is a huge green flag."),
    ("red flag", "Gen Z", "noun", "a clear warning sign", "An early indicator of trouble, risk, or poor intent.", ["warning sign", "danger signal"], "Hidden telemetry in an offline tool is an instant red flag."),
    ("unhinged", "Gen Z", "adjective", "chaotically funny or wildly bold", "Playfully exaggerated for comedic or eccentric behavior.", ["wild", "chaotic", "zany"], "That plot twist in chapter nine is gloriously unhinged."),
    ("locked in", "Gen Z", "adjective", "completely focused and determined", "In a state of deep, distraction-free concentration.", ["focused", "in the zone", "dialed in"], "Put on instrumental tracks and stay locked in for 25 minutes."),
    ("pookie", "Gen Z", "noun", "an affectionate pet name", "Endearing, playful term for a close friend or loved one.", ["sweetie", "bestie", "dear"], "Saved you the last pastry, pookie."),
    ("bestie", "Gen Z", "noun", "best friend", "Warm, casual way to address a close friend.", ["best friend", "pal", "confidant"], "Bestie, you have to hear this cello line."),
    ("periodt", "Gen Z", "interjection", "end of discussion", "Emphatic 'period' closing a point decisively.", ["full stop", "case closed"], "Offline tools should respect your drive space, periodt."),
    ("finna", "Gen Z", "verb", "about to; fixing to", "Informal contraction indicating imminent intention.", ["about to", "going to"], "I'm finna export this deck to PowerPoint."),
    ("bruh", "Gen Z", "interjection", "expression of disbelief or camaraderie", "Casual exclamation ranging from friendly greeting to stunned sigh.", ["dude", "man", "really?"], "Bruh, the violin actually sounds warm in Web Audio."),
    ("fire", "Gen Z", "adjective", "outstanding or super cool", "Intensely impressive in style, sound, or craftsmanship.", ["awesome", "stellar", "brilliant"], "That minimalist balance sheet layout is fire."),
    ("valid", "Gen Z", "adjective", "fair, understandable, and respected", "Legitimate, reasonable, or worthy of approval.", ["fair", "reasonable", "legit"], "Wanting a white paper toggle on dark themes is totally valid."),
    ("vibe check", "Gen Z", "noun", "a quick check of the mood", "Assessing how someone feels or whether a space feels right.", ["mood check", "pulse check"], "Quick vibe check before we start presenting."),
    ("cooked", "Gen Z", "adjective", "exhausted or in trouble; or done well", "Depending on context: thoroughly tired/doomed, or brilliantly executed.", ["done for", "exhausted", "finished"], "Without backups my thesis would be cooked."),
    ("skibidi", "Gen Z", "adjective", "absurd, nonsensical, or playfully weird", "Meme-era Gen Z/Alpha slang used ironically for wild or silly things.", ["absurd", "quirky", "meme-ish"], "That improvised drum fill got hilariously skibidi."),
)

# Common informal contractions / creative words accepted in Casual/Creative mode
_CASUAL_COLLOQUIALISMS: dict[str, str] = {
    "gonna": "going to",
    "wanna": "want to",
    "gotta": "got to",
    "kinda": "kind of",
    "sorta": "sort of",
    "outta": "out of",
    "dunno": "do not know",
    "lemme": "let me",
    "gimme": "give me",
    "ain't": "is not",
    "y'all": "you all",
    "ya'll": "you all",
    "cuz": "because",
    "cos": "because",
    "tho": "though",
    "thru": "through",
    "nah": "no",
    "yep": "yes",
    "yup": "yes",
    "nope": "no",
    "ok": "okay",
    "okay": "okay",
    "omg": "oh my goodness",
    "idk": "I do not know",
    "imo": "in my opinion",
    "imho": "in my humble opinion",
    "fyi": "for your information",
    "btw": "by the way",
    "afaik": "as far as I know",
    "lmao": "laughing hard",
    "lol": "laughing out loud",
    "rofl": "laughing out loud",
    "vibe": "atmosphere",
    "vibing": "relaxing and enjoying the mood",
    "chill": "relaxed",
    "chilling": "relaxing",
    "hype": "excitement",
    "hyped": "excited",
    "cringe": "awkward",
    "ghosted": "stopped replying to",
    "slayed": "excelled at",
    "flexing": "showing off",
    "bussin'": "exceptionally delicious",
}


def _safe_fts_query(raw: str) -> str:
    tokens = _FTS_TOKEN_RE.findall(raw or "")
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens[:8])


def _parse_str_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str):
        txt = val.strip()
        if not txt:
            return []
        if txt.startswith("["):
            try:
                parsed = json.loads(txt)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except Exception:
                pass
        return [part.strip() for part in re.split(r"[;|,]", txt) if part.strip()]
    return []


def _parse_cross_links(val: Any) -> dict[str, str]:
    if isinstance(val, dict):
        return {str(k).strip().lower(): str(v).strip() for k, v in val.items() if str(k).strip() and str(v).strip()}
    if isinstance(val, str):
        txt = val.strip()
        if not txt:
            return {}
        if txt.startswith("{"):
            try:
                parsed = json.loads(txt)
                if isinstance(parsed, dict):
                    return {
                        str(k).strip().lower(): str(v).strip()
                        for k, v in parsed.items()
                        if str(k).strip() and str(v).strip()
                    }
            except Exception:
                pass
        out: dict[str, str] = {}
        for part in re.split(r"[;|,]", txt):
            if ":" in part:
                k, v = part.split(":", 1)
                if k.strip() and v.strip():
                    out[k.strip().lower()] = v.strip()
        return out
    return {}


class OfflineDictionary:
    """100% offline SQLite WAL + FTS5 multilingual dictionary & generational slang lexicon."""

    def __init__(self, db_path: str | Path = DEFAULT_DICTIONARY_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._slang_cache: dict[str, dict[str, str]] | None = None
        self._init_db()
        self._seed_if_needed()

    def _connect(self, *, isolation_level: str | None = "") -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=isolation_level)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA mmap_size=67108864;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=15000;")
        return conn

    def checkpoint_and_release(self) -> dict[str, Any]:
        """Flush WAL frames (`PRAGMA wal_checkpoint(TRUNCATE)`) and close handles for safe drive eject."""
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout=5000;")
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE);").fetchone()
            return {
                "busy": int(row[0]) if row else 0,
                "log": int(row[1]) if row else 0,
                "checkpointed": int(row[2]) if row else 0,
                "db_path": str(self.db_path),
            }
        except Exception as exc:
            return {"error": str(exc), "db_path": str(self.db_path)}
        finally:
            conn.close()

    @contextmanager
    def _transaction(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = self._connect(isolation_level=None if immediate else "")
        try:
            if immediate:
                conn.execute("BEGIN IMMEDIATE;")
            yield conn
            if immediate:
                if conn.in_transaction:
                    conn.execute("COMMIT;")
            else:
                conn.commit()
        except Exception:
            if immediate:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
            else:
                conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS dict_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dictionary_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    word TEXT NOT NULL,
                    word_lower TEXT NOT NULL,
                    lang TEXT NOT NULL DEFAULT 'en',
                    dialect TEXT NOT NULL DEFAULT '',
                    pos TEXT NOT NULL DEFAULT 'noun',
                    definition TEXT NOT NULL,
                    synonyms_json TEXT NOT NULL DEFAULT '[]',
                    antonyms_json TEXT NOT NULL DEFAULT '[]',
                    examples_json TEXT NOT NULL DEFAULT '[]',
                    cross_links_json TEXT NOT NULL DEFAULT '{}',
                    era TEXT NOT NULL DEFAULT '',
                    era_years TEXT NOT NULL DEFAULT '',
                    register TEXT NOT NULL DEFAULT 'standard',
                    plain_meaning TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'bundled',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    UNIQUE(word_lower, lang, pos, era)
                );

                CREATE INDEX IF NOT EXISTS idx_dict_word_lower ON dictionary_entries(word_lower);
                CREATE INDEX IF NOT EXISTS idx_dict_lang ON dictionary_entries(lang);
                CREATE INDEX IF NOT EXISTS idx_dict_era ON dictionary_entries(era);

                CREATE VIRTUAL TABLE IF NOT EXISTS dictionary_fts USING fts5(
                    word,
                    lang,
                    definition,
                    plain_meaning,
                    synonyms_json,
                    examples_json,
                    cross_links_json,
                    era,
                    register,
                    content='dictionary_entries',
                    content_rowid='id'
                );

                CREATE TRIGGER IF NOT EXISTS dictionary_entries_ai AFTER INSERT ON dictionary_entries BEGIN
                    INSERT INTO dictionary_fts(
                        rowid, word, lang, definition, plain_meaning, synonyms_json, examples_json, cross_links_json, era, register
                    ) VALUES (
                        new.id, new.word, new.lang, new.definition, new.plain_meaning, new.synonyms_json, new.examples_json, new.cross_links_json, new.era, new.register
                    );
                END;

                CREATE TRIGGER IF NOT EXISTS dictionary_entries_ad AFTER DELETE ON dictionary_entries BEGIN
                    INSERT INTO dictionary_fts(
                        dictionary_fts, rowid, word, lang, definition, plain_meaning, synonyms_json, examples_json, cross_links_json, era, register
                    ) VALUES (
                        'delete', old.id, old.word, old.lang, old.definition, old.plain_meaning, old.synonyms_json, old.examples_json, old.cross_links_json, old.era, old.register
                    );
                END;

                CREATE TRIGGER IF NOT EXISTS dictionary_entries_au AFTER UPDATE ON dictionary_entries BEGIN
                    INSERT INTO dictionary_fts(
                        dictionary_fts, rowid, word, lang, definition, plain_meaning, synonyms_json, examples_json, cross_links_json, era, register
                    ) VALUES (
                        'delete', old.id, old.word, old.lang, old.definition, old.plain_meaning, old.synonyms_json, old.examples_json, old.cross_links_json, old.era, old.register
                    );
                    INSERT INTO dictionary_fts(
                        rowid, word, lang, definition, plain_meaning, synonyms_json, examples_json, cross_links_json, era, register
                    ) VALUES (
                        new.id, new.word, new.lang, new.definition, new.plain_meaning, new.synonyms_json, new.examples_json, new.cross_links_json, new.era, new.register
                    );
                END;
                """
            )
            conn.commit()
        finally:
            conn.close()

    def _seed_if_needed(self) -> None:
        with self._transaction(immediate=True) as conn:
            row = conn.execute("SELECT value FROM dict_meta WHERE key = 'seed_version'").fetchone()
            if row and row["value"] == SEED_VERSION:
                return

            batch: list[tuple[Any, ...]] = []

            # 1. Cross-language quadruplets (EN + HIL + TL + ES)
            for (
                en,
                hil,
                tl,
                es,
                pos,
                en_def,
                hil_def,
                tl_def,
                es_def,
                en_syn,
                en_ant,
                en_ex,
            ) in _QUAD_ENTRIES:
                cross = {"en": en, "hil": hil, "tl": tl, "es": es}
                cross_json = json.dumps(cross, ensure_ascii=False)
                batch.append(
                    (
                        en,
                        en.lower(),
                        "en",
                        "both",
                        pos,
                        en_def,
                        json.dumps(en_syn, ensure_ascii=False),
                        json.dumps(en_ant, ensure_ascii=False),
                        json.dumps([en_ex], ensure_ascii=False),
                        cross_json,
                        "",
                        "",
                        "standard",
                        "",
                        "bundled",
                    )
                )
                batch.append(
                    (
                        hil,
                        hil.lower(),
                        "hil",
                        "hil",
                        pos,
                        hil_def,
                        json.dumps([tl] if tl != hil else [], ensure_ascii=False),
                        "[]",
                        json.dumps([f'Hiligaynon "{hil}" → English "{en}"'], ensure_ascii=False),
                        cross_json,
                        "",
                        "",
                        "standard",
                        en,
                        "bundled",
                    )
                )
                batch.append(
                    (
                        tl,
                        tl.lower(),
                        "tl",
                        "tl",
                        pos,
                        tl_def,
                        json.dumps([hil] if hil != tl else [], ensure_ascii=False),
                        "[]",
                        json.dumps([f'Tagalog "{tl}" → English "{en}"'], ensure_ascii=False),
                        cross_json,
                        "",
                        "",
                        "standard",
                        en,
                        "bundled",
                    )
                )
                batch.append(
                    (
                        es,
                        es.lower(),
                        "es",
                        "es",
                        pos,
                        es_def,
                        "[]",
                        "[]",
                        json.dumps([f'Español "{es}" → English "{en}"'], ensure_ascii=False),
                        cross_json,
                        "",
                        "",
                        "standard",
                        en,
                        "bundled",
                    )
                )

            # 2. Rich English literary, academic & US/UK core entries
            for word, dialect, pos, definition, syns, ants, ex, reg in _ENGLISH_CORE_ENTRIES:
                batch.append(
                    (
                        word,
                        word.lower(),
                        "en",
                        dialect,
                        pos,
                        definition,
                        json.dumps(syns, ensure_ascii=False),
                        json.dumps(ants, ensure_ascii=False),
                        json.dumps([ex], ensure_ascii=False),
                        "{}",
                        "",
                        "",
                        reg,
                        "",
                        "bundled",
                    )
                )

            # 3. Generational Slang & Era Lexicon (Boomer -> Gen Z)
            for word, era, pos, plain_meaning, definition, syns, ex in _SLANG_ENTRIES:
                batch.append(
                    (
                        word,
                        word.lower(),
                        "en",
                        "both",
                        pos,
                        definition,
                        json.dumps(syns, ensure_ascii=False),
                        "[]",
                        json.dumps([ex], ensure_ascii=False),
                        "{}",
                        era,
                        ERA_YEARS_MAP.get(era, ""),
                        "slang",
                        plain_meaning,
                        "bundled",
                    )
                )

            conn.executemany(
                """
                INSERT OR IGNORE INTO dictionary_entries(
                    word, word_lower, lang, dialect, pos, definition,
                    synonyms_json, antonyms_json, examples_json, cross_links_json,
                    era, era_years, register, plain_meaning, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                batch,
            )
            conn.execute(
                "INSERT INTO dict_meta(key, value) VALUES ('seed_version', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (SEED_VERSION,),
            )
            self._slang_cache = None

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "word": str(row["word"]),
            "lang": str(row["lang"]),
            "dialect": str(row["dialect"]),
            "pos": str(row["pos"]),
            "definition": str(row["definition"]),
            "synonyms": json.loads(row["synonyms_json"] or "[]"),
            "antonyms": json.loads(row["antonyms_json"] or "[]"),
            "examples": json.loads(row["examples_json"] or "[]"),
            "cross_links": json.loads(row["cross_links_json"] or "{}"),
            "era": str(row["era"]),
            "era_years": str(row["era_years"]),
            "register": str(row["register"]),
            "plain_meaning": str(row["plain_meaning"]),
            "source": str(row["source"]),
        }

    def get_slang_map(self) -> dict[str, dict[str, str]]:
        """Return lowercase slang/colloquial word -> metadata map for the Grammar Engine."""
        if self._slang_cache is not None:
            return self._slang_cache

        slang_map: dict[str, dict[str, str]] = {}
        for w, meaning in _CASUAL_COLLOQUIALISMS.items():
            slang_map[w.lower()] = {
                "word": w,
                "era": "Casual",
                "era_years": "",
                "plain_meaning": meaning,
                "register": "casual",
            }
        with self._transaction() as conn:
            rows = conn.execute(
                "SELECT word, word_lower, era, era_years, plain_meaning, register "
                "FROM dictionary_entries WHERE register IN ('slang', 'casual') OR era != ''"
            ).fetchall()
            for r in rows:
                slang_map[str(r["word_lower"])] = {
                    "word": str(r["word"]),
                    "era": str(r["era"] or "Casual"),
                    "era_years": str(r["era_years"] or ""),
                    "plain_meaning": str(r["plain_meaning"] or ""),
                    "register": str(r["register"] or "slang"),
                }
        self._slang_cache = slang_map
        return slang_map

    def lookup(self, word: str, *, lang: str = "all") -> dict[str, Any]:
        """Exact word lookup + morphological stem fallback + cross-language & related FTS5 matches."""
        clean = (word or "").strip()
        if not clean:
            return {"query": "", "exact": [], "cross_matches": [], "related": [], "used_ai": False}

        low = clean.lower()
        lang_norm = (lang or "all").strip().lower()
        candidates = [low]
        # Lightweight English stem fallback for double-click lookup in documents
        if len(low) > 4:
            if low.endswith("ies"):
                candidates.append(low[:-3] + "y")
            if low.endswith("ing"):
                candidates.append(low[:-3])
                candidates.append(low[:-3] + "e")
            if low.endswith("ed"):
                candidates.append(low[:-2])
                candidates.append(low[:-1])
            if low.endswith("es"):
                candidates.append(low[:-2])
            if low.endswith("s") and not low.endswith("ss"):
                candidates.append(low[:-1])

        exact: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        with self._transaction() as conn:
            placeholders = ",".join("?" for _ in candidates)
            params: list[Any] = list(candidates)
            sql = f"SELECT * FROM dictionary_entries WHERE word_lower IN ({placeholders})"
            if lang_norm in DICTIONARY_LANGS:
                sql += " AND lang = ?"
                params.append(lang_norm)
            sql += " ORDER BY CASE WHEN word_lower = ? THEN 0 ELSE 1 END, lang, id LIMIT 16"
            params.append(low)
            for r in conn.execute(sql, params).fetchall():
                item = self._row_to_dict(r)
                if item["id"] not in seen_ids:
                    exact.append(item)
                    seen_ids.add(item["id"])

            # Cross-language links lookup (e.g., looking up 'tubig' finds linked 'water'/'agua')
            cross_matches: list[dict[str, Any]] = []
            like_pat = f'%"{low}"%'
            c_rows = conn.execute(
                "SELECT * FROM dictionary_entries WHERE lower(cross_links_json) LIKE ? LIMIT 12",
                (like_pat,),
            ).fetchall()
            for r in c_rows:
                item = self._row_to_dict(r)
                if item["id"] not in seen_ids:
                    cross_matches.append(item)
                    seen_ids.add(item["id"])

            # Related FTS5 matches
            related: list[dict[str, Any]] = []
            fts_q = _safe_fts_query(clean)
            if fts_q:
                r_sql = (
                    "SELECT d.* FROM dictionary_fts f "
                    "JOIN dictionary_entries d ON d.id = f.rowid "
                    "WHERE dictionary_fts MATCH ? "
                )
                r_params: list[Any] = [fts_q]
                if lang_norm in DICTIONARY_LANGS:
                    r_sql += "AND d.lang = ? "
                    r_params.append(lang_norm)
                r_sql += "ORDER BY bm25(dictionary_fts) LIMIT 10"
                try:
                    for r in conn.execute(r_sql, r_params).fetchall():
                        item = self._row_to_dict(r)
                        if item["id"] not in seen_ids:
                            related.append(item)
                            seen_ids.add(item["id"])
                except sqlite3.OperationalError:
                    pass

        return {
            "query": clean,
            "exact": exact,
            "cross_matches": cross_matches,
            "related": related,
            "used_ai": False,
        }

    def search(
        self,
        query: str = "",
        *,
        lang: str = "all",
        era: str = "all",
        slang_only: bool = False,
        limit: int = 40,
    ) -> dict[str, Any]:
        """Search the FTS5 dictionary with optional language, era, and slang filters."""
        q = (query or "").strip()
        lang_norm = (lang or "all").strip().lower()
        era_norm = (era or "all").strip()
        lim = max(1, min(int(limit), 120))

        filters: list[str] = []
        params: list[Any] = []
        if lang_norm in DICTIONARY_LANGS:
            filters.append("d.lang = ?")
            params.append(lang_norm)
        if era_norm and era_norm.lower() != "all":
            filters.append("lower(d.era) = lower(?)")
            params.append(era_norm)
        if slang_only:
            filters.append("(d.register = 'slang' OR d.era != '')")

        entries: list[dict[str, Any]] = []
        with self._transaction() as conn:
            fts_q = _safe_fts_query(q)
            if fts_q:
                where_extra = (" AND " + " AND ".join(filters)) if filters else ""
                sql = (
                    "SELECT d.* FROM dictionary_fts f "
                    "JOIN dictionary_entries d ON d.id = f.rowid "
                    f"WHERE dictionary_fts MATCH ?{where_extra} "
                    "ORDER BY CASE WHEN d.word_lower = ? THEN 0 ELSE 1 END, bm25(dictionary_fts) "
                    "LIMIT ?"
                )
                try:
                    rows = conn.execute(sql, [fts_q, *params, q.lower(), lim]).fetchall()
                    entries = [self._row_to_dict(r) for r in rows]
                except sqlite3.OperationalError:
                    entries = []
            else:
                where_clause = ("WHERE " + " AND ".join(filters)) if filters else ""
                sql = (
                    f"SELECT d.* FROM dictionary_entries d {where_clause} "
                    "ORDER BY CASE WHEN d.era != '' THEN 0 ELSE 1 END, d.word_lower ASC LIMIT ?"
                )
                rows = conn.execute(sql, [*params, lim]).fetchall()
                entries = [self._row_to_dict(r) for r in rows]

        return {
            "query": q,
            "lang": lang_norm,
            "era": era_norm,
            "slang_only": slang_only,
            "entries": entries,
            "count": len(entries),
            "used_ai": False,
        }

    def add_entry(
        self,
        *,
        word: str,
        definition: str,
        lang: str = "en",
        dialect: str = "",
        pos: str = "noun",
        synonyms: list[str] | None = None,
        antonyms: list[str] | None = None,
        examples: list[str] | None = None,
        cross_links: dict[str, str] | None = None,
        era: str = "",
        era_years: str = "",
        register: str = "standard",
        plain_meaning: str = "",
        source: str = "user",
    ) -> dict[str, Any]:
        """Add or update an entry in `data/dictionary.db`."""
        clean_word = (word or "").strip()
        clean_def = (definition or "").strip()
        if not clean_word or not clean_def:
            raise ValueError("Both 'word' and 'definition' are required.")

        lang_norm = (lang or "en").strip().lower()
        if lang_norm not in DICTIONARY_LANGS:
            raise ValueError(f"Unsupported dictionary language '{lang}'. Expected one of {DICTIONARY_LANGS}.")

        clean_era = (era or "").strip()
        resolved_years = (era_years or "").strip() or ERA_YEARS_MAP.get(clean_era, "")
        clean_reg = (register or "standard").strip().lower()
        if clean_era and clean_reg == "standard":
            clean_reg = "slang"

        with self._transaction(immediate=True) as conn:
            conn.execute(
                """
                INSERT INTO dictionary_entries(
                    word, word_lower, lang, dialect, pos, definition,
                    synonyms_json, antonyms_json, examples_json, cross_links_json,
                    era, era_years, register, plain_meaning, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(word_lower, lang, pos, era) DO UPDATE SET
                    word = excluded.word,
                    dialect = excluded.dialect,
                    definition = excluded.definition,
                    synonyms_json = excluded.synonyms_json,
                    antonyms_json = excluded.antonyms_json,
                    examples_json = excluded.examples_json,
                    cross_links_json = excluded.cross_links_json,
                    era_years = excluded.era_years,
                    register = excluded.register,
                    plain_meaning = excluded.plain_meaning,
                    source = excluded.source
                """,
                (
                    clean_word,
                    clean_word.lower(),
                    lang_norm,
                    (dialect or "").strip(),
                    (pos or "noun").strip().lower(),
                    clean_def,
                    json.dumps(synonyms or [], ensure_ascii=False),
                    json.dumps(antonyms or [], ensure_ascii=False),
                    json.dumps(examples or [], ensure_ascii=False),
                    json.dumps(cross_links or {}, ensure_ascii=False),
                    clean_era,
                    resolved_years,
                    clean_reg,
                    (plain_meaning or "").strip(),
                    source,
                ),
            )
            row = conn.execute(
                "SELECT * FROM dictionary_entries WHERE word_lower = ? AND lang = ? AND pos = ? AND era = ?",
                (clean_word.lower(), lang_norm, (pos or "noun").strip().lower(), clean_era),
            ).fetchone()
        self._slang_cache = None
        assert row is not None
        return self._row_to_dict(row)

    def import_pack(self, content: bytes, *, filename: str) -> dict[str, Any]:
        """Import an offline CSV or JSONL dictionary pack into `data/dictionary.db`."""
        ext = Path(filename or "").suffix.lower()
        if ext not in (".csv", ".jsonl", ".ndjson"):
            raise ValueError("Offline dictionary pack must be a .csv or .jsonl file.")

        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Dictionary pack must be UTF-8 encoded text.") from exc

        records: list[dict[str, Any]] = []
        if ext == ".csv":
            reader = csv.DictReader(io.StringIO(text))
            for raw in reader:
                if raw:
                    records.append({(k or "").strip().lower(): v for k, v in raw.items()})
        else:
            for line_no, raw_line in enumerate(text.splitlines(), start=1):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    obj = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {line_no}: {exc}") from exc
                if isinstance(obj, dict):
                    records.append({str(k).strip().lower(): v for k, v in obj.items()})

        imported = 0
        skipped = 0
        batch: list[tuple[Any, ...]] = []
        for rec in records:
            word = str(rec.get("word") or rec.get("term") or "").strip()
            definition = str(rec.get("definition") or rec.get("meaning") or "").strip()
            lang = str(rec.get("lang") or rec.get("language") or "en").strip().lower()
            if not word or not definition or lang not in DICTIONARY_LANGS:
                skipped += 1
                continue
            pos = str(rec.get("pos") or "noun").strip().lower() or "noun"
            dialect = str(rec.get("dialect") or "").strip()
            era = str(rec.get("era") or "").strip()
            era_years = str(rec.get("era_years") or "").strip() or ERA_YEARS_MAP.get(era, "")
            register = str(rec.get("register") or ("slang" if era else "standard")).strip().lower()
            plain_meaning = str(rec.get("plain_meaning") or "").strip()
            syns = _parse_str_list(rec.get("synonyms"))
            ants = _parse_str_list(rec.get("antonyms"))
            examples = _parse_str_list(rec.get("examples") or rec.get("example"))
            cross = _parse_cross_links(rec.get("cross_links"))
            batch.append(
                (
                    word,
                    word.lower(),
                    lang,
                    dialect,
                    pos,
                    definition,
                    json.dumps(syns, ensure_ascii=False),
                    json.dumps(ants, ensure_ascii=False),
                    json.dumps(examples, ensure_ascii=False),
                    json.dumps(cross, ensure_ascii=False),
                    era,
                    era_years,
                    register,
                    plain_meaning,
                    "pack",
                )
            )
            imported += 1

        if batch:
            with self._transaction(immediate=True) as conn:
                conn.executemany(
                    """
                    INSERT INTO dictionary_entries(
                        word, word_lower, lang, dialect, pos, definition,
                        synonyms_json, antonyms_json, examples_json, cross_links_json,
                        era, era_years, register, plain_meaning, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(word_lower, lang, pos, era) DO UPDATE SET
                        definition = excluded.definition,
                        synonyms_json = excluded.synonyms_json,
                        antonyms_json = excluded.antonyms_json,
                        examples_json = excluded.examples_json,
                        cross_links_json = excluded.cross_links_json,
                        era_years = excluded.era_years,
                        register = excluded.register,
                        plain_meaning = excluded.plain_meaning,
                        source = excluded.source
                    """,
                    batch,
                )
            self._slang_cache = None

        st = self.stats()
        return {
            "imported": imported,
            "skipped": skipped,
            "total_entries": st["total_entries"],
            "filename": Path(filename).name,
            "used_ai": False,
        }

    def stats(self) -> dict[str, Any]:
        """Return offline dictionary statistics grouped by language and generational era."""
        with self._transaction() as conn:
            total = int(conn.execute("SELECT COUNT(*) FROM dictionary_entries").fetchone()[0])
            by_lang = {lang: 0 for lang in DICTIONARY_LANGS}
            for r in conn.execute("SELECT lang, COUNT(*) AS c FROM dictionary_entries GROUP BY lang").fetchall():
                by_lang[str(r["lang"])] = int(r["c"])
            by_era = {era: 0 for era in SLANG_ERAS}
            for r in conn.execute(
                "SELECT era, COUNT(*) AS c FROM dictionary_entries WHERE era != '' GROUP BY era"
            ).fetchall():
                by_era[str(r["era"])] = int(r["c"])
            slang_total = int(
                conn.execute(
                    "SELECT COUNT(*) FROM dictionary_entries WHERE register = 'slang' OR era != ''"
                ).fetchone()[0]
            )
        return {
            "total_entries": total,
            "by_lang": by_lang,
            "by_era": by_era,
            "slang_total": slang_total,
            "db_path": str(self.db_path),
            "used_ai": False,
        }
