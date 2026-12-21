"""6-Language Seed Lexicon for Juno v2 Offline RBMT Translator.

Languages:
- `en`:  English
- `tl`:  Tagalog
- `hil`: Hiligaynon
- `fr`:  French
- `es`:  Spanish
- `ja`:  Japanese (with `ja_romaji` Hepburn romanization)

Tuple layout:
    (en, tl, hil, fr, es, ja, ja_romaji, pos, gender)
where `gender` is `"m"`, `"f"`, or `""` (used by direct Romance `fr <-> es` agreement).
"""

from __future__ import annotations

# All 141 original EN/TL/HIL entries preserved verbatim, expanded with FR, ES, JA, and Romaji.
SEED_LEXICON: list[tuple[str, str, str, str, str, str, str, str, str]] = [
    # ------------------------------------------------------------------
    # Multi-word Phrases (Stage 2 Phrase Trie)
    # ------------------------------------------------------------------
    ("good morning", "magandang umaga", "maayong aga", "bonjour", "buenos días", "おはようございます", "ohayou gozaimasu", "phrase", ""),
    ("good afternoon", "magandang hapon", "maayong hapon", "bon après-midi", "buenas tardes", "こんにちは", "konnichiwa", "phrase", ""),
    ("good evening", "magandang gabi", "maayong gab-i", "bonsoir", "buenas noches", "こんばんは", "konbanwa", "phrase", ""),
    ("good night", "magandang gabi", "maayong gab-i", "bonne nuit", "buenas noches", "おやすみなさい", "oyasuminasai", "phrase", ""),
    ("thank you", "salamat", "madamo nga salamat", "merci", "gracias", "ありがとうございます", "arigatou gozaimasu", "phrase", ""),
    ("thank you very much", "maraming salamat", "madamo gid nga salamat", "merci beaucoup", "muchas gracias", "どうもありがとうございます", "doumo arigatou gozaimasu", "phrase", ""),
    ("you are welcome", "walang anuman", "wala sing ano man", "de rien", "de nada", "どういたしまして", "dou itashimashite", "phrase", ""),
    ("how are you", "kumusta ka", "kamusta ka", "comment allez-vous", "cómo estás", "お元気ですか", "ogenki desu ka", "phrase", ""),
    ("i am fine", "ayos lang ako", "maayo man ako", "je vais bien", "estoy bien", "元気です", "genki desu", "phrase", ""),
    ("take care", "ingat ka", "halong ka", "prends soin de toi", "cuídate", "お気をつけて", "oki o tsukete", "phrase", ""),
    ("see you tomorrow", "kita tayo bukas", "kitaay ta bwas", "à demain", "hasta mañana", "また明日", "mata ashita", "phrase", ""),
    ("i love you", "mahal kita", "palangga ta ka", "je t'aime", "te quiero", "愛しています", "aishite imasu", "phrase", ""),
    ("excuse me", "makikiraan po", "tabi anay", "excusez-moi", "disculpe", "すみません", "sumimasen", "phrase", ""),
    ("i am sorry", "pasensya na", "pasensya na gid", "je suis désolé", "lo siento", "ごめんなさい", "gomennasai", "phrase", ""),
    ("what is your name", "ano ang pangalan mo", "ano ang ngalan mo", "comment vous appelez-vous", "cómo te llamas", "お名前は何ですか", "onamae wa nan desu ka", "phrase", ""),
    ("where are you going", "saan ka pupunta", "diin ka makadto", "où vas-tu", "adónde vas", "どこへ行きますか", "doko e ikimasu ka", "phrase", ""),
    ("let us eat", "kain tayo", "kaon kita", "mangeons", "vamos a comer", "食べましょう", "tabemashou", "phrase", ""),
    ("no problem", "walang problema", "wala problema", "pas de problème", "no hay problema", "問題ありません", "mondai arimasen", "phrase", ""),
    ("how much", "magkano", "tagpila", "combien", "cuánto cuesta", "いくらですか", "ikura desu ka", "phrase", ""),
    ("nice to meet you", "ikinagagalak kitang makilala", "malipayon ako nga makilala ka", "enchanté", "mucho gusto", "はじめまして", "hajimemashite", "phrase", ""),
    ("goodbye", "paalam", "paalam", "au revoir", "adiós", "さようなら", "sayounara", "phrase", ""),
    # ------------------------------------------------------------------
    # Pronouns
    # ------------------------------------------------------------------
    ("i", "ako", "ako", "je", "yo", "私", "watashi", "pronoun", ""),
    ("me", "ako", "ako", "moi", "mí", "私", "watashi", "pronoun", ""),
    ("you", "ikaw", "ikaw", "tu", "tú", "あなた", "anata", "pronoun", ""),
    ("he", "siya", "siya", "il", "él", "彼", "kare", "pronoun", "m"),
    ("she", "siya", "siya", "elle", "ella", "彼女", "kanojo", "pronoun", "f"),
    ("we", "tayo", "kita", "nous", "nosotros", "私たち", "watashitachi", "pronoun", ""),
    ("they", "sila", "sila", "ils", "ellos", "彼ら", "karera", "pronoun", "m"),
    ("my", "aking", "akon", "mon", "mi", "私の", "watashi no", "pronoun", ""),
    ("your", "iyong", "imo", "ton", "tu", "あなたの", "anata no", "pronoun", ""),
    ("our", "ating", "aton", "notre", "nuestro", "私たちの", "watashitachi no", "pronoun", ""),
    ("this", "ito", "ini", "ceci", "esto", "これ", "kore", "pronoun", ""),
    ("that", "iyan", "ina", "cela", "eso", "それ", "sore", "pronoun", ""),
    # ------------------------------------------------------------------
    # Markers, Articles, Connectors, Question Words, Negators
    # ------------------------------------------------------------------
    ("the", "ang", "ang", "le", "el", "", "", "marker", "m"),
    ("a", "isang", "isa ka", "un", "un", "", "", "marker", "m"),
    ("of", "ng", "sang", "de", "de", "の", "no", "marker", ""),
    ("in", "sa", "sa", "dans", "en", "で", "de", "marker", ""),
    ("at", "sa", "sa", "à", "en", "に", "ni", "marker", ""),
    ("to", "sa", "sa", "à", "a", "に", "ni", "marker", ""),
    ("with", "kasama", "upod", "avec", "con", "と", "to", "marker", ""),
    ("and", "at", "kag", "et", "y", "と", "to", "conjunction", ""),
    ("or", "o", "ukon", "ou", "o", "または", "matawa", "conjunction", ""),
    ("but", "pero", "pero", "mais", "pero", "しかし", "shikashi", "conjunction", ""),
    ("because", "dahil", "tungod", "parce que", "porque", "なぜなら", "nazenara", "conjunction", ""),
    ("if", "kung", "kon", "si", "si", "もし", "moshi", "conjunction", ""),
    ("not", "hindi", "indi", "ne pas", "no", "ない", "nai", "adverb", ""),
    ("no", "hindi", "indi", "non", "no", "いいえ", "iie", "adverb", ""),
    ("yes", "oo", "huo", "oui", "sí", "はい", "hai", "adverb", ""),
    ("none", "wala", "wala", "aucun", "ninguno", "なし", "nashi", "adverb", ""),
    ("very", "sobra", "gid", "très", "muy", "とても", "totemo", "adverb", ""),
    ("also", "din", "man", "aussi", "también", "も", "mo", "adverb", ""),
    ("please", "paki", "palihog", "s'il vous plaît", "por favor", "お願いします", "onegaishimasu", "adverb", ""),
    ("here", "dito", "diri", "ici", "aquí", "ここ", "koko", "adverb", ""),
    ("there", "doon", "didto", "là", "allí", "そこ", "soko", "adverb", ""),
    ("what", "ano", "ano", "quoi", "qué", "何", "nani", "interrogative", ""),
    ("who", "sino", "sin-o", "qui", "quién", "誰", "dare", "interrogative", ""),
    ("where", "saan", "diin", "où", "dónde", "どこ", "doko", "interrogative", ""),
    ("when", "kailan", "san-o", "quand", "cuándo", "いつ", "itsu", "interrogative", ""),
    ("why", "bakit", "ngaa", "pourquoi", "por qué", "なぜ", "naze", "interrogative", ""),
    ("how", "paano", "paano", "comment", "cómo", "どうやって", "douyatte", "interrogative", ""),
    # ------------------------------------------------------------------
    # Core Verbs (base / infinitive / dictionary lemmas)
    # ------------------------------------------------------------------
    ("eat", "kain", "kaon", "manger", "comer", "食べる", "taberu", "verb", ""),
    ("drink", "inom", "inom", "boire", "beber", "飲む", "nomu", "verb", ""),
    ("sleep", "tulog", "tulog", "dormir", "dormir", "寝る", "neru", "verb", ""),
    ("wake", "gising", "bugtaw", "réveiller", "despertar", "起きる", "okiru", "verb", ""),
    ("walk", "lakad", "lakat", "marcher", "caminar", "歩く", "aruku", "verb", ""),
    ("run", "takbo", "dalagan", "courir", "correr", "走る", "hashiru", "verb", ""),
    ("go", "punta", "kadto", "aller", "ir", "行く", "iku", "verb", ""),
    ("come", "dating", "abot", "venir", "venir", "来る", "kuru", "verb", ""),
    ("read", "basa", "basa", "lire", "leer", "読む", "yomu", "verb", ""),
    ("write", "sulat", "sulat", "écrire", "escribir", "書く", "kaku", "verb", ""),
    ("speak", "salita", "hambal", "parler", "hablar", "話す", "hanasu", "verb", ""),
    ("listen", "kinig", "pamati", "écouter", "escuchar", "聞く", "kiku", "verb", ""),
    ("see", "kita", "kita", "voir", "ver", "見る", "miru", "verb", ""),
    ("look", "tingin", "tulok", "regarder", "mirar", "見る", "miru", "verb", ""),
    ("work", "trabaho", "obra", "travailler", "trabajar", "働く", "hataraku", "verb", ""),
    ("study", "aral", "tuon", "étudier", "estudiar", "勉強する", "benkyou suru", "verb", ""),
    ("help", "tulong", "bulig", "aider", "ayudar", "助ける", "tasukeru", "verb", ""),
    ("buy", "bili", "bakal", "acheter", "comprar", "買う", "kau", "verb", ""),
    ("cook", "luto", "luto", "cuisiner", "cocinar", "料理する", "ryouri suru", "verb", ""),
    ("give", "bigay", "hatag", "donner", "dar", "あげる", "ageru", "verb", ""),
    ("take", "kuha", "kuha", "prendre", "tomar", "取る", "toru", "verb", ""),
    ("wait", "hintay", "hulat", "attendre", "esperar", "待つ", "matsu", "verb", ""),
    ("rest", "pahinga", "pahuway", "reposer", "descansar", "休む", "yasumu", "verb", ""),
    ("smile", "ngiti", "yuhom", "sourire", "sonreír", "微笑む", "hohoemu", "verb", ""),
    ("love", "mahal", "palangga", "aimer", "amar", "愛する", "aisuru", "verb", ""),
    ("like", "gusto", "gusto", "aimer", "gustar", "好き", "suki", "verb", ""),
    ("want", "gusto", "luyag", "vouloir", "querer", "欲しい", "hoshii", "verb", ""),
    ("need", "kailangan", "kinahanglan", "avoir besoin", "necesitar", "必要", "hitsuyou", "verb", ""),
    ("know", "alam", "bal-an", "savoir", "saber", "知る", "shiru", "verb", ""),
    ("think", "isip", "panumdom", "penser", "pensar", "考える", "kangaeru", "verb", ""),
    ("make", "gawa", "himo", "faire", "hacer", "作る", "tsukuru", "verb", ""),
    ("have", "may", "may", "avoir", "tener", "持つ", "motsu", "verb", ""),
    ("live", "tira", "puyo", "vivre", "vivir", "住む", "sumu", "verb", ""),
    ("learn", "matuto", "makatuon", "apprendre", "aprender", "学ぶ", "manabu", "verb", ""),
    # ------------------------------------------------------------------
    # Nouns (with Romance grammatical gender `m` / `f`)
    # ------------------------------------------------------------------
    ("rice", "kanin", "kan-on", "riz", "arroz", "ご飯", "gohan", "noun", "m"),
    ("water", "tubig", "tubig", "eau", "agua", "水", "mizu", "noun", "f"),
    ("food", "pagkain", "pagkaon", "nourriture", "comida", "食べ物", "tabemono", "noun", "f"),
    ("coffee", "kape", "kape", "café", "café", "コーヒー", "koohii", "noun", "m"),
    ("tea", "tsaa", "tsaa", "thé", "té", "お茶", "ocha", "noun", "m"),
    ("bread", "tinapay", "tinapay", "pain", "pan", "パン", "pan", "noun", "m"),
    ("fish", "isda", "isda", "poisson", "pescado", "魚", "sakana", "noun", "m"),
    ("house", "bahay", "balay", "maison", "casa", "家", "ie", "noun", "f"),
    ("home", "tahanan", "puluy-an", "foyer", "hogar", "ホーム", "hoomu", "noun", "m"),
    ("school", "paaralan", "eskwelahan", "école", "escuela", "学校", "gakkou", "noun", "f"),
    ("book", "libro", "libro", "livre", "libro", "本", "hon", "noun", "m"),
    ("friend", "kaibigan", "abyan", "ami", "amigo", "友達", "tomodachi", "noun", "m"),
    ("family", "pamilya", "pamilya", "famille", "familia", "家族", "kazoku", "noun", "f"),
    ("mother", "nanay", "iloy", "mère", "madre", "母", "haha", "noun", "f"),
    ("father", "tatay", "amay", "père", "padre", "父", "chichi", "noun", "m"),
    ("child", "bata", "bata", "enfant", "niño", "子供", "kodomo", "noun", "m"),
    ("person", "tao", "tawo", "personne", "persona", "人", "hito", "noun", "f"),
    ("day", "araw", "adlaw", "jour", "día", "日", "hi", "noun", "m"),
    ("night", "gabi", "gab-i", "nuit", "noche", "夜", "yoru", "noun", "f"),
    ("morning", "umaga", "aga", "matin", "mañana", "朝", "asa", "noun", "m"),
    ("afternoon", "hapon", "hapon", "après-midi", "tarde", "午後", "gogo", "noun", "m"),
    ("today", "ngayon", "subong", "aujourd'hui", "hoy", "今日", "kyou", "noun", "m"),
    ("tomorrow", "bukas", "bwas", "demain", "mañana", "明日", "ashita", "noun", "m"),
    ("yesterday", "kahapon", "kahapon", "hier", "ayer", "昨日", "kinou", "noun", "m"),
    ("rain", "ulan", "ulan", "pluie", "lluvia", "雨", "ame", "noun", "f"),
    ("sun", "araw", "adlaw", "soleil", "sol", "太陽", "taiyou", "noun", "m"),
    ("moon", "buwan", "bulan", "lune", "luna", "月", "tsuki", "noun", "f"),
    ("star", "bituin", "bituon", "étoile", "estrella", "星", "hoshi", "noun", "f"),
    ("sea", "dagat", "dagat", "mer", "mar", "海", "umi", "noun", "f"),
    ("pearl", "perlas", "perlas", "perle", "perla", "真珠", "shinju", "noun", "f"),
    ("heart", "puso", "tagipusuon", "cœur", "corazón", "心", "kokoro", "noun", "m"),
    ("money", "pera", "kwarta", "argent", "dinero", "お金", "okane", "noun", "m"),
    ("time", "oras", "oras", "temps", "tiempo", "時間", "jikan", "noun", "m"),
    ("task", "gawain", "hilikuton", "tâche", "tarea", "仕事", "shigoto", "noun", "f"),
    ("market", "palengke", "tiangge", "marché", "mercado", "市場", "ichiba", "noun", "m"),
    ("road", "daan", "dalan", "route", "camino", "道", "michi", "noun", "f"),
    ("flower", "bulaklak", "bulak", "fleur", "flor", "花", "hana", "noun", "f"),
    ("cat", "pusa", "kuring", "chat", "gato", "猫", "neko", "noun", "m"),
    ("dog", "aso", "ido", "chien", "perro", "犬", "inu", "noun", "m"),
    ("city", "lungsod", "siyudad", "ville", "ciudad", "都市", "toshi", "noun", "f"),
    ("music", "musika", "musika", "musique", "música", "音楽", "ongaku", "noun", "f"),
    ("language", "wika", "lenggwahe", "langue", "idioma", "言語", "gengo", "noun", "f"),
    ("world", "mundo", "kalibutan", "monde", "mundo", "世界", "sekai", "noun", "m"),
    # ------------------------------------------------------------------
    # Adjectives
    # ------------------------------------------------------------------
    ("good", "mabuti", "maayo", "bon", "bueno", "良い", "yoi", "adjective", ""),
    ("beautiful", "maganda", "matahom", "beau", "hermoso", "美しい", "utsukushii", "adjective", ""),
    ("happy", "masaya", "malipayon", "heureux", "feliz", "嬉しい", "ureshii", "adjective", ""),
    ("sad", "malungkot", "masubo", "triste", "triste", "悲しい", "kanashii", "adjective", ""),
    ("tired", "pagod", "kapoy", "fatigué", "cansado", "疲れた", "tsukareta", "adjective", ""),
    ("calm", "kalmado", "kalma", "calme", "tranquilo", "穏やか", "odayaka", "adjective", ""),
    ("gentle", "mahinahon", "malulo", "doux", "suave", "優しい", "yasashii", "adjective", ""),
    ("warm", "mainit", "mainit", "chaud", "cálido", "暖かい", "atatakai", "adjective", ""),
    ("cold", "malamig", "matugnaw", "froid", "frío", "寒い", "samui", "adjective", ""),
    ("big", "malaki", "dako", "grand", "grande", "大きい", "ookii", "adjective", ""),
    ("small", "maliit", "gamay", "petit", "pequeño", "小さい", "chiisai", "adjective", ""),
    ("fast", "mabilis", "dasig", "rapide", "rápido", "速い", "hayai", "adjective", ""),
    ("slow", "mabagal", "hinay", "lent", "lento", "遅い", "osoi", "adjective", ""),
    ("new", "bago", "bag-o", "nouveau", "nuevo", "新しい", "atarashii", "adjective", ""),
    ("old", "luma", "daan", "vieux", "viejo", "古い", "furui", "adjective", ""),
    ("delicious", "masarap", "namit", "délicieux", "delicioso", "美味しい", "oishii", "adjective", ""),
    ("hungry", "gutom", "gutom", "affamé", "hambriento", "お腹が空いた", "onaka ga suita", "adjective", ""),
    ("clean", "malinis", "tinlo", "propre", "limpio", "きれい", "kirei", "adjective", ""),
    ("quiet", "tahimik", "malinong", "silencieux", "silencioso", "静か", "shizuka", "adjective", ""),
    ("red", "pula", "pula", "rouge", "rojo", "赤い", "akai", "adjective", ""),
    ("blue", "asul", "asul", "bleu", "azul", "青い", "aoi", "adjective", ""),
    ("white", "puti", "puti", "blanc", "blanco", "白い", "shiroi", "adjective", ""),
]

from .lexicon_expanded import EXPANDED_LEXICON

ALL_SEED_LEXICON: list[tuple[str, str, str, str, str, str, str, str, str]] = [
    *SEED_LEXICON,
    *EXPANDED_LEXICON,
]

