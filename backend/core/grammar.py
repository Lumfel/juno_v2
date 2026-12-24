"""Pure-Algorithm US/UK English Grammar, Spelling, Style & Readability Engine.

Strictly enforces rules.md & phase.md (Phase 5):
- 100% deterministic, non-AI (ZERO LLM calls, ZERO JVM/Java dependency).
- Supports American English (`en-US`) and British English (`en-GB`).
- Categorized findings with exact character spans for inline rich-text underlines:
  - `spelling` (Red, `#ef4444`)
  - `grammar`  (Blue, `#3b82f6`)
  - `style`    (Purple, `#a855f7`)
  - `dialect`  (Teal, `#14b8a6`)
- Persisted personal dictionary in `data/juno.db`.
- Backed by a broad offline English word-frequency SymSpell index + deterministic
  HMM/Viterbi POS tagger (`grammar_nlp.py`).
- Readability metrics (Flesch Reading Ease, Flesch-Kincaid Grade, reading time)
  and 1-click US <-> UK dialect conversion.
"""

from __future__ import annotations

import bisect
import difflib
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from .db import JunoDatabase
from .dictionary import OfflineDictionary
from .grammar_multilang import MULTILANG_CODES, check_multilang
from .grammar_nlp import SymSpellIndex, ViterbiPOSTagger, analyze_pos_grammar

DialectCode = Literal["en-US", "en-GB"]
GrammarLangCode = Literal["en", "tl", "hil", "es", "fr", "ja"]
RegisterCode = Literal["formal", "casual"]
FindingCategory = Literal["spelling", "grammar", "style", "dialect"]
UiGroup = Literal["grammar", "clarity", "delivery", "dialect"]

# Lowercase acronyms that should be flagged for capitalization (never unknown spelling)
_LOWERCASE_ACRONYMS: dict[str, str] = {
    "ai": "AI",
    "vr": "VR",
    "ar": "AR",
    "ui": "UI",
    "ux": "UX",
    "api": "API",
    "sql": "SQL",
    "pdf": "PDF",
    "cpu": "CPU",
    "gpu": "GPU",
    "ram": "RAM",
}

# Function/common words that should NOT be capitalized right after a comma (when followed by a lowercase word)
_MID_SENTENCE_CAP_RE = re.compile(
    r",\s+(The|A|An|And|But|Or|So|Yet|For|Nor|In|On|At|To|Of|By|With|From|As|That|This|These|Those|"
    r"Which|Who|When|While|Where|Because|Although|However|Therefore|Meanwhile|Instead|Then|There|"
    r"Their|They|We|He|She|It|You|Our|My|Your|His|Her|Its)\s+(?=[a-z][a-z'-]*\b)"
)
_SENTENCE_START_PROPER_FOLLOW_RE = re.compile(r"^[ \t]+(?:[A-Z]\.(?=\s|$)|[A-Z][a-zA-Z'-]+\b)")

CATEGORY_COLORS: dict[FindingCategory, str] = {
    "spelling": "#ef4444",  # Red
    "grammar": "#3b82f6",   # Blue
    "style": "#a855f7",     # Purple
    "dialect": "#14b8a6",   # Teal
}

# ----------------------------------------------------------------------
# Curated Unambiguous US <-> UK Spelling & Lexical Pairs
# ----------------------------------------------------------------------
_BASE_US_UK_PAIRS: tuple[tuple[str, str], ...] = (
    # -or / -our
    ("color", "colour"),
    ("colorful", "colourful"),
    ("colorless", "colourless"),
    ("favorite", "favourite"),
    ("favor", "favour"),
    ("favorable", "favourable"),
    ("honor", "honour"),
    ("honorable", "honourable"),
    ("humor", "humour"),
    ("labor", "labour"),
    ("neighbor", "neighbour"),
    ("neighborhood", "neighbourhood"),
    ("neighboring", "neighbouring"),
    ("behavior", "behaviour"),
    ("behavioral", "behavioural"),
    ("flavor", "flavour"),
    ("flavorful", "flavourful"),
    ("rumor", "rumour"),
    ("vigor", "vigour"),
    ("valor", "valour"),
    ("harbor", "harbour"),
    ("parlor", "parlour"),
    ("splendor", "splendour"),
    ("odor", "odour"),
    ("armor", "armour"),
    ("armored", "armoured"),
    ("glamor", "glamour"),
    ("savior", "saviour"),
    ("endeavor", "endeavour"),
    ("candor", "candour"),
    ("fervor", "fervour"),
    ("rigor", "rigour"),
    ("tumor", "tumour"),
    ("vapor", "vapour"),
    # -er / -re
    ("center", "centre"),
    ("centered", "centred"),
    ("centering", "centring"),
    ("theater", "theatre"),
    ("meter", "metre"),
    ("kilometer", "kilometre"),
    ("centimeter", "centimetre"),
    ("millimeter", "millimetre"),
    ("liter", "litre"),
    ("milliliter", "millilitre"),
    ("fiber", "fibre"),
    ("caliber", "calibre"),
    ("somber", "sombre"),
    ("meager", "meagre"),
    ("luster", "lustre"),
    ("specter", "spectre"),
    ("saber", "sabre"),
    ("ocher", "ochre"),
    # -ize / -ise and -yze / -yse
    ("organize", "organise"),
    ("organization", "organisation"),
    ("realize", "realise"),
    ("realization", "realisation"),
    ("recognize", "recognise"),
    ("recognition", "recognition"),
    ("analyze", "analyse"),
    ("paralyze", "paralyse"),
    ("catalyze", "catalyse"),
    ("apologize", "apologise"),
    ("summarize", "summarise"),
    ("prioritize", "prioritise"),
    ("optimize", "optimise"),
    ("optimization", "optimisation"),
    ("customize", "customise"),
    ("customization", "customisation"),
    ("synchronize", "synchronise"),
    ("synchronization", "synchronisation"),
    ("authorize", "authorise"),
    ("authorization", "authorisation"),
    ("emphasize", "emphasise"),
    ("minimize", "minimise"),
    ("maximize", "maximise"),
    ("criticize", "criticise"),
    ("memorize", "memorise"),
    ("finalize", "finalise"),
    ("visualize", "visualise"),
    ("visualization", "visualisation"),
    ("characterize", "characterise"),
    ("categorize", "categorise"),
    ("standardize", "standardise"),
    ("normalize", "normalise"),
    ("personalize", "personalise"),
    ("utilize", "utilise"),
    ("stabilize", "stabilise"),
    ("specialize", "specialise"),
    ("modernize", "modernise"),
    ("localize", "localise"),
    ("globalize", "globalise"),
    ("sympathize", "sympathise"),
    ("harmonize", "harmonise"),
    ("energize", "energise"),
    ("patronize", "patronise"),
    ("civilize", "civilise"),
    ("civilization", "civilisation"),
    ("colonize", "colonise"),
    ("dramatize", "dramatise"),
    ("fantasize", "fantasise"),
    ("generalize", "generalise"),
    ("hospitalize", "hospitalise"),
    ("idealize", "idealise"),
    ("legalize", "legalise"),
    ("materialise", "materialise"),
    ("materialize", "materialise"),
    ("neutralize", "neutralise"),
    ("penalize", "penalise"),
    ("polarize", "polarise"),
    ("publicize", "publicise"),
    ("rationalize", "rationalise"),
    ("revolutionize", "revolutionise"),
    ("sanitize", "sanitise"),
    ("scrutinize", "scrutinise"),
    ("socialize", "socialise"),
    ("subsidize", "subsidise"),
    ("symbolize", "symbolise"),
    ("terrorize", "terrorise"),
    ("theorize", "theorise"),
    ("traumatize", "traumatise"),
    # -ense / -ence
    ("defense", "defence"),
    ("offense", "offence"),
    ("pretense", "pretence"),
    # -og / -ogue
    ("dialog", "dialogue"),
    ("catalog", "catalogue"),
    ("analog", "analogue"),
    ("prolog", "prologue"),
    ("epilog", "epilogue"),
    ("monolog", "monologue"),
    # Doubled L / single L
    ("traveled", "travelled"),
    ("traveling", "travelling"),
    ("traveler", "traveller"),
    ("canceled", "cancelled"),
    ("canceling", "cancelling"),
    ("labeled", "labelled"),
    ("labeling", "labelling"),
    ("modeled", "modelled"),
    ("modeling", "modelling"),
    ("leveled", "levelled"),
    ("leveling", "levelling"),
    ("marveled", "marvelled"),
    ("marveling", "marvelling"),
    ("fueled", "fuelled"),
    ("fueling", "fuelling"),
    ("quarreled", "quarrelled"),
    ("quarreling", "quarrelling"),
    ("signaled", "signalled"),
    ("signaling", "signalling"),
    ("counseled", "counselled"),
    ("counseling", "counselling"),
    ("counselor", "counsellor"),
    ("woolen", "woollen"),
    ("enroll", "enrol"),
    ("enrollment", "enrolment"),
    ("fulfill", "fulfil"),
    ("fulfillment", "fulfilment"),
    ("skillful", "skilful"),
    ("willful", "wilful"),
    ("installment", "instalment"),
    # Miscellaneous unambiguous US <-> UK variants
    ("gray", "grey"),
    ("jewelry", "jewellery"),
    ("airplane", "aeroplane"),
    ("aluminum", "aluminium"),
    ("artifact", "artefact"),
    ("cozy", "cosy"),
    ("donut", "doughnut"),
    ("maneuver", "manoeuvre"),
    ("mold", "mould"),
    ("plow", "plough"),
    ("skeptic", "sceptic"),
    ("skeptical", "sceptical"),
    ("skepticism", "scepticism"),
    ("pediatric", "paediatric"),
    ("anemia", "anaemia"),
    ("leukemia", "leukaemia"),
    ("aging", "ageing"),
    ("judgment", "judgement"),
    ("acknowledgment", "acknowledgement"),
    ("pajamas", "pyjamas"),
    ("mustache", "moustache"),
    ("omelet", "omelette"),
    ("specialty", "speciality"),
    ("checkbook", "chequebook"),
    ("math", "maths"),
    ("mom", "mum"),
    ("sidewalk", "pavement"),
)

# Expand regular plural/verb inflections for dialect maps
_US_TO_UK: dict[str, str] = {}
_UK_TO_US: dict[str, str] = {}


def _build_dialect_maps() -> None:
    skip_inflect = {
        "math", "mom", "sidewalk",
        "gray", "cozy", "aging", "aluminum", "anemia", "leukemia", "pediatric",
        "skeptical", "skepticism", "pajamas", "jewelry", "recognition",
        "favorable", "honorable", "behavioral", "flavorful",
        "colorful", "colorless", "skillful", "willful", "somber", "meager",
    }
    for us, uk in _BASE_US_UK_PAIRS:
        if us == uk:
            continue
        _US_TO_UK[us] = uk
        _UK_TO_US[uk] = us
        if us in skip_inflect or us.endswith(("ed", "ing", "ment", "tion", "hood", "ty")):
            continue
        # Regular plural / 3rd-person -s
        if not us.endswith(("s", "x", "z", "ch", "sh")):
            _US_TO_UK.setdefault(us + "s", uk + "s")
            _UK_TO_US.setdefault(uk + "s", us + "s")
        # Regular -ize / -ise and -yze / -yse verb forms
        if us.endswith(("ize", "yze")) and uk.endswith(("ise", "yse")):
            _US_TO_UK.setdefault(us + "d", uk + "d")
            _UK_TO_US.setdefault(uk + "d", us + "d")
            _US_TO_UK.setdefault(us[:-1] + "ing", uk[:-1] + "ing")
            _UK_TO_US.setdefault(uk[:-1] + "ing", us[:-1] + "ing")
            _US_TO_UK.setdefault(us + "r", uk + "r")
            _UK_TO_US.setdefault(uk + "r", us + "r")
        # Regular -or / -our verb forms
        elif us.endswith("or") and uk.endswith("our") and us in (
            "color", "favor", "honor", "humor", "labor", "neighbor", "flavor", "rumor", "harbor", "endeavor"
        ):
            _US_TO_UK.setdefault(us + "ed", uk + "ed")
            _UK_TO_US.setdefault(uk + "ed", us + "ed")
            _US_TO_UK.setdefault(us + "ing", uk + "ing")
            _UK_TO_US.setdefault(uk + "ing", us + "ing")


_build_dialect_maps()

# ----------------------------------------------------------------------
# Curated High-Frequency Misspellings -> Exact Replacements
# ----------------------------------------------------------------------
COMMON_TYPOS: dict[str, list[str]] = {
    "teh": ["the"],
    "adn": ["and"],
    "taht": ["that"],
    "waht": ["what"],
    "wiht": ["with"],
    "form": [],  # Valid English word; not a typo
    "recieve": ["receive"],
    "recieved": ["received"],
    "recieving": ["receiving"],
    "beleive": ["believe"],
    "beleived": ["believed"],
    "acheive": ["achieve"],
    "acheived": ["achieved"],
    "freind": ["friend"],
    "freinds": ["friends"],
    "wierd": ["weird"],
    "thier": ["their"],
    "definately": ["definitely"],
    "definitly": ["definitely"],
    "seperate": ["separate"],
    "seperated": ["separated"],
    "seperately": ["separately"],
    "occured": ["occurred"],
    "occuring": ["occurring"],
    "occurence": ["occurrence"],
    "accomodate": ["accommodate"],
    "acommodate": ["accommodate"],
    "untill": ["until"],
    "becuase": ["because"],
    "beacuse": ["because"],
    "goverment": ["government"],
    "enviroment": ["environment"],
    "enviromental": ["environmental"],
    "tommorow": ["tomorrow"],
    "tomorow": ["tomorrow"],
    "calender": ["calendar"],
    "independant": ["independent"],
    "neccessary": ["necessary"],
    "necesary": ["necessary"],
    "embarass": ["embarrass"],
    "embarassed": ["embarrassed"],
    "millenium": ["millennium"],
    "persue": ["pursue"],
    "refered": ["referred"],
    "succesful": ["successful"],
    "successfull": ["successful"],
    "truely": ["truly"],
    "publically": ["publicly"],
    "commited": ["committed"],
    "commitee": ["committee"],
    "concious": ["conscious"],
    "consious": ["conscious"],
    "existance": ["existence"],
    "explaination": ["explanation"],
    "foward": ["forward"],
    "futher": ["further"],
    "grammer": ["grammar"],
    "greatful": ["grateful"],
    "guarentee": ["guarantee"],
    "happend": ["happened"],
    "harrass": ["harass"],
    "immediatly": ["immediately"],
    "incidently": ["incidentally"],
    "knowlege": ["knowledge"],
    "leasure": ["leisure"],
    "liason": ["liaison"],
    "libary": ["library"],
    "lisence": ["license", "licence"],
    "maintainance": ["maintenance"],
    "managment": ["management"],
    "medeval": ["medieval"],
    "memento": [],  # Valid
    "mispell": ["misspell"],
    "mispelled": ["misspelled"],
    "noticable": ["noticeable"],
    "ocasion": ["occasion"],
    "parlament": ["parliament"],
    "passtime": ["pastime"],
    "perseverence": ["perseverance"],
    "personel": ["personnel"],
    "playwrite": ["playwright"],
    "posession": ["possession"],
    "potatoe": ["potato"],
    "preceed": ["precede"],
    "presance": ["presence"],
    "privelege": ["privilege"],
    "priviledge": ["privilege"],
    "proffesor": ["professor"],
    "pronounciation": ["pronunciation"],
    "questionaire": ["questionnaire"],
    "realy": ["really"],
    "recomend": ["recommend"],
    "reccomend": ["recommend"],
    "relevent": ["relevant"],
    "religous": ["religious"],
    "repitition": ["repetition"],
    "restaraunt": ["restaurant"],
    "rythm": ["rhythm"],
    "rythem": ["rhythm"],
    "secratary": ["secretary"],
    "sieze": ["seize"],
    "similiar": ["similar"],
    "sincerly": ["sincerely"],
    "speach": ["speech"],
    "strenght": ["strength"],
    "studing": ["studying"],
    "suprise": ["surprise"],
    "suprised": ["surprised"],
    "thoroughly": [],  # Valid
    "tounge": ["tongue"],
    "tyrany": ["tyranny"],
    "underate": ["underrate"],
    "unfortunatly": ["unfortunately"],
    "vaccuum": ["vacuum"],
    "vacum": ["vacuum"],
    "vegtable": ["vegetable"],
    "vehical": ["vehicle"],
    "visable": ["visible"],
    "wether": ["whether", "weather"],
    "wich": ["which"],
    "writting": ["writing"],
    "writen": ["written"],
    "langauge": ["language"],
    "langauges": ["languages"],
    "documnet": ["document"],
    "documnets": ["documents"],
    "sentance": ["sentence"],
    "sentances": ["sentences"],
    "speling": ["spelling"],
    "algoritm": ["algorithm"],
    "algorythm": ["algorithm"],
    "exmaple": ["example"],
    "exmaples": ["examples"],
    "proejct": ["project"],
    "proejcts": ["projects"],
    "imporant": ["important"],
    "importnat": ["important"],
    "diferent": ["different"],
    "diffrent": ["different"],
    "availble": ["available"],
    "availabe": ["available"],
    "beautifull": ["beautiful"],
    "beutiful": ["beautiful"],
    "bussiness": ["business"],
    "busines": ["business"],
    "chagne": ["change"],
    "compuer": ["computer"],
    "contian": ["contain"],
    "decison": ["decision"],
    "develope": ["develop"],
    "developement": ["development"],
    "experiance": ["experience"],
    "fianlly": ["finally"],
    "frend": ["friend"],
    "genral": ["general"],
    "hapen": ["happen"],
    "heigth": ["height"],
    "infomation": ["information"],
    "intresting": ["interesting"],
    "jounral": ["journal"],
    "mesage": ["message"],
    "mornign": ["morning"],
    "offical": ["official"],
    "orginal": ["original"],
    "peopel": ["people"],
    "poeple": ["people"],
    "posible": ["possible"],
    "probaly": ["probably"],
    "repsonse": ["response"],
    "scedule": ["schedule"],
    "shoudl": ["should"],
    "sofware": ["software"],
    "somthing": ["something"],
    "spcial": ["special"],
    "tehre": ["there"],
    "thnik": ["think"],
    "toady": ["today"],
    "togther": ["together"],
    "understnad": ["understand"],
    "usally": ["usually"],
    "woudl": ["would"],
}
# Clean valid words out of COMMON_TYPOS
COMMON_TYPOS = {k: v for k, v in COMMON_TYPOS.items() if v}

# ----------------------------------------------------------------------
# Compact Built-in Core English Vocabulary (expanded morphologically)
# ----------------------------------------------------------------------
_CORE_ENGLISH_WORDS: set[str] = set(
    """
    a able about above accept access according account across act action active activity actual actually
    add addition additional address admit adopt adult advance advantage advice advise affair affect afford
    afraid after afternoon again against age agency agent ago agree agreement ahead aid aim air airplane
    airport alarm album algorithm alive all allow almost alone along already also alter although always am
    amazing among amount analysis analyze ancient and anger angle animal announce annual another answer
    any anybody anyone anything anyway anywhere apart apartment apologize app apparent appear apple
    application apply appoint approach appropriate approval approve april archive area argue argument
    arise arm army around arrange arrangement arrival arrive art article artist artwork as aside ask
    asleep aspect assess asset assign assist assistant associate assume assumption assure at atmosphere
    attach attack attempt attend attention attitude attract audience august author authority auto
    automatic autumn available average avoid awake award aware away awesome awful
    baby back background backup bad badly bag balance ball band bank bar bare barely barrier base baseball
    basic basically basis basket bath bathroom battery battle be beach beam bean bear beat beautiful
    beauty because become bed bedroom beer before begin beginning behalf behave behavior behind being
    belief believe bell belong below belt bench bend beneath benefit beside besides best bet better
    between beyond bias bicycle big bike bill billion bind biology bird birth birthday bit bite black
    blade blame blank blanket blind block blog blood blow blue board boat body boil bold bomb bond bone
    bonus book boom boot border bore born borrow boss both bother bottle bottom bounce bound boundary bow
    bowl box boy brain branch brand brave bread break breakfast breath breathe breed brick bridge brief
    briefly bright brilliant bring broad broadcast broken brother brown brush bubble bucket budget buffer
    bug build builder building bulb bulk bullet bunch bundle burden bureau burn burst bury bus bush
    business busy but butter button buy buyer by bye
    cabin cabinet cable cafe cage cake calculate calendar call calm camera camp campaign campus can
    cancel cancer candidate candle candy canvas cap capability capable capacity capital captain capture
    car carbon card care career careful carefully cargo carpet carry cart case cash cast castle casual
    cat catalog catch category cattle cause caution cave cease ceiling celebrate celebration cell center
    central century ceramic cereal ceremony certain certainly chain chair chairman challenge chamber
    champion championship chance change channel chapter character characteristic characterize charge
    charity charm chart chase chat cheap check cheek cheer cheese chef chemical chemistry chest chicken
    chief child childhood chip chocolate choice choose chop chorus chronic chunk church cigarette cinema
    circle circuit circumstance cite citizen city civil civilian civilization claim clam clamp clap
    clarity clash class classic classical classroom clause clay clean clear clearly clerk clever click
    client cliff climate climb clinic clinical clip clock close closely closer closest closet cloth
    clothes clothing cloud club clue cluster coach coal coast coat code coffee coin cold collapse collar
    colleague collect collection collective college colonial colony color column combine come comedy
    comfort comfortable command commander comment commercial commission commit commitment committee
    common commonly communicate communication community companion company compare comparison compete
    competition competitive competitor complain complaint complete completely complex complexity
    component compose composition compound comprehensive comprise computer concentrate concentration
    concept concern concerned concert conclude conclusion concrete condition conduct conference
    confidence confident confirm conflict confront confuse confusion congress connect connection
    conscious consciousness consensus consequence conservative consider considerable consideration
    consist consistent constant constantly constitute construct construction consult consumer contact
    contain container contemporary content contest context continue continued contract contrast
    contribute contribution control controversial controversy convention conventional conversation
    convert conviction convince cook cookie cool cooperate cooperation coordinate cope copy core corn
    corner corporate corporation correct correctly correlation correspond cost cottage cotton couch could
    council counsel count counter country county couple courage course court cousin cover coverage cow
    crack craft crash crazy cream create creation creative creature credit crew crime criminal crisis
    criteria critic critical criticism criticize crop cross crowd crucial crude cruel cruise crush cry
    crystal cultural culture cup cupboard curious currency current currently curriculum curtain curve
    cushion custom customer customize cut cute cycle
    dad daily damage dance danger dangerous dare dark darkness data database date daughter dawn day dead
    deal dealer dear death debate debt decade december decent decide decision deck declare decline
    decorate decrease dedicate deep deeply deer defeat defend defendant defense defensive deficit define
    definitely definition degree delay delegate delete deliberate delicate delight deliver delivery
    demand democracy democrat democratic demonstrate demonstration denial deny department departure
    depend dependent deposit depress depression depth deputy derive describe description desert deserve
    design designer desire desk desperate despite dessert destination destroy destruction detail detailed
    detect detective determination determine develop developer development device devil devote diagram
    dialect dialog dialogue diamond diary dictate dictionary did die diet differ difference different
    differently difficult difficulty dig digital dignity dilemma dimension diminish dinner dip direct
    direction directly director directory dirt dirty disability disabled disagree disappear disappoint
    disaster disc discipline disclose discount discourage discover discovery discrimination discuss
    discussion disease dish disk dismiss disorder display dispute distance distant distinct distinction
    distinguish distribute distribution district disturb diverse diversity divide divine division divorce
    do doctor document documentation dog doll dollar domain domestic dominant dominate donate donation
    done donor door dose dot double doubt dough down downtown dozen draft drag drama dramatic
    dramatically draw drawer drawing dream dress drift drill drink drive driver drop drought drug drum
    dry dual duck due dull dumb dump during dust duty dynamic
    each eager ear early earn earnings earth ease easily east eastern easy eat echo economic economics
    economist economy edge edit edition editor educate education educational educator effect effective
    effectively efficiency efficient effort egg eight eighteen eighth eighty either elaborate elbow elder
    elect election electric electrical electricity electronic elegant element elementary elephant elevate
    elevator eleven eliminate elite else elsewhere email embark embarrass embassy embrace emerge
    emergency emission emotion emotional emphasis emphasize empire employ employee employer employment
    empty enable encounter encourage end endless endorse endure enemy energy enforce engage engagement
    engine engineer engineering english enhance enjoy enormous enough ensure enter enterprise
    entertainment enthusiasm entire entirely entitle entity entrance entry envelope environment
    environmental episode equal equally equation equip equipment equity equivalent era erase erect error
    escape especially essay essential essentially establish establishment estate estimate eternal ethic
    ethical ethnic euro europe european evaluate evaluation even evening event eventually ever every
    everybody everyday everyone everything everywhere evidence evident evil evolution evolve exact
    exactly exam examination examine example exceed excellent except exception exchange excite excited
    excitement exciting exclude exclusive excuse execute execution executive exercise exhaust exhibit
    exhibition exist existence existing exit expand expansion expect expectation expense expensive
    experience experiment expert explain explanation explode exploit explore explosion export expose
    exposure express expression extend extension extensive extent external extra extraordinary extreme
    extremely eye eyebrow
    fabric face facility fact factor factory faculty fade fail failure faint fair fairly faith fall false
    fame familiar family famous fan fancy fantastic far fare farm farmer fashion fast fat fatal fate
    father fatigue fault favor favorite fear feather feature february federal fee feed feedback feel
    feeling fellow female fence festival fetch fever few fiber fiction field fifteen fifth fifty fight
    fighter fighting figure file fill film filter final finally finance financial find finding fine
    finger finish fire firm firmly first fiscal fish fishing fist fit fitness five fix flag flame flash
    flat flavor flaw flee fleet flesh flexibility flexible flight flip float flock flood floor flour flow
    flower flu fluid flush fly focus fog fold folk follow following fond food fool foot football for
    forbid force forecast foreign forest forever forget forgive fork form formal format formation former
    formula forth fortune forty forum forward fossil foster found foundation founder fountain four
    fourteen fourth fraction fragile frame framework france frank frankly fraud free freedom freeze
    french frequency frequent frequently fresh friction friday friend friendly friendship frighten frog
    from front frost frown frozen fruit frustrate fuel full fully fun function functional fund
    fundamental funding funeral funny fur furniture furthermore fury fuse future
    gain galaxy gallery game gang gap garage garbage garden garlic gas gate gather gauge gay gaze gear
    gender gene general generally generate generation generous genetic genius gentle gently genuine
    geography geometry german gesture get ghost giant gift gifted girl girlfriend give given glad glance
    glass gleam glide glimpse global globe gloom glory gloss glossy glove glow glue go goal goat god gold
    golden golf gone good goodbye goods gorgeous gospel gossip got govern government governor grab grace
    grade gradual gradually graduate grain grammar grand grandfather grandmother grant grape graph grasp
    grass grateful grave gravity gray great greatly green greet grey grid grief grill grin grind grip
    grocery groom gross ground group grow growth guarantee guard guess guest guidance guide guideline
    guilt guilty guitar gulf gun guy gym
    habit habitat hack hail hair half hall halt hammer hand handful handle handsome hang happen happily
    happiness happy harbor hard hardly hardware harm harmony harsh harvest hat hate haul have he head
    headache headline headquarters heal health healthy heap hear hearing heart heat heaven heavily heavy
    heel height heir helicopter hell hello helmet help helpful hence her herb herd here heritage hero
    hesitate hey hi hidden hide high highlight highly highway hill him himself hint hip hire his historic
    historical history hit hobby hold holder hole holiday hollow holy home homeless homework honest honey
    honor hook hope hopeful horizon horn horror horse hospital host hostage hot hotel hour house
    household housing hover how however huge human humanity humble humor hundred hunger hungry hunt
    hunter hurry hurt husband hybrid hypothesis
    i ice icon idea ideal identical identify identity ideology idiom idle if ignore ill illegal illness
    illusion illustrate illustration image imagination imagine immediate immediately immense immigrant
    immigration impact impair impart impatient implement implication imply import importance important
    impose impossible impress impression impressive improve improvement impulse in incentive incident
    include including income incorporate increase increased increasing increasingly incredible indeed
    independence independent index indicate indication indicator indigenous individual indoor induce
    industrial industry inevitable infant infect infection inference infinite inflation influence inform
    informal information infrastructure ingredient inhabit inherent inherit initial initially initiate
    initiative inject injure injury ink inner innocent innovation input inquiry insect insert inside
    insight insist inspect inspection inspire install installation instance instant instantly instead
    instinct institute institution instruct instruction instructor instrument insufficient insult insurance
    intact integrate integration integrity intellect intellectual intelligence intelligent intend intense
    intensity intent intention interact interaction interest interested interesting interface interfere
    interior intermediate internal international internet interpret interpretation interrupt interval
    intervention interview intimate into introduce introduction invade invasion invent invention invest
    investigate investigation investment investor invisible invitation invite involve involvement iron
    irony irregular island isolate isolation issue it item its itself ivory
    jacket jail jam january japan japanese jar jaw jazz jealous jeans jelly jet jewel jewelry job join
    joint joke journal journalism journalist journey joy judge judgment judicial juice jump june jungle
    junior jury just justice justify
    keen keep keeper kettle key keyboard kick kid kill killer kilometer kind king kingdom kiss kit
    kitchen knee kneel knife knit knock knot know knowledge known
    label labor laboratory lace lack ladder lady lake lamb lamp land landing landlord landmark landscape
    lane language lantern lap laptop large largely laser last late lately later latest latin latter laugh
    laughter launch laundry law lawn lawsuit lawyer lay layer layout lazy lead leader leadership leading
    leaf league lean leap learn learner learning least leather leave lecture ledger left leg legacy legal
    legend legislation legitimate leisure lemon lend length lens less lesson let letter level lever
    liability liberal liberty library license lid lie life lifestyle lifetime lift light lightning like
    likely likewise limb limit limitation limited line linear linen linger link lion lip liquid list
    listen listener literally literary literature liter little live lively liver living load loan lobby
    local locale locate location lock lodge log logic logical lonely long look loop loose lord lose loss
    lost lot loud lounge love lovely lover low lower loyal loyalty luck lucky luggage lumber lump lunch
    lung luxury lyric
    machine machinery mad magazine magic magnet magnificent mail main mainly maintain maintenance major
    majority make maker makeup male mall mammal man manage management manager mandate manipulate mankind
    manner mansion manual manufacture manufacturer many map maple marble march margin marine mark marker
    market marketing marriage married marry mask mass massive master match mate material math mathematics
    matter mature maximum may maybe mayor me meal mean meaning meanwhile measure measurement meat
    mechanic mechanical mechanism medal media medical medicine medieval medium meet meeting melody melt
    member membership memo memory mental mention menu merchant mercy mere merely merge merit merry mesh
    mess message metal metaphor meter method metric mexican middle midnight might mild mile military milk
    mill million mimic mind mine mineral minimal minimize minimum minister ministry minor minority minus
    minute miracle mirror miss missile mission mistake mix mixture mobile mode model moderate modern
    modest modify module moisture mold molecule mom moment monday money monitor monkey monster month
    monthly monument mood moon moral more moreover morning mortal mortgage mosaic most mostly mother
    motion motivate motivation motor mount mountain mouse mouth move movement movie much mud mug multiple
    multiply municipal murder murmur muscle museum mushroom music musical musician must mustache mustard
    mute mutual my myself mystery myth
    nail naive naked name nap napkin narrative narrow nation national native natural naturally nature
    naval navigate navigation navy near nearby nearly neat necessarily necessary neck need needle
    negative neglect negotiate negotiation neighbor neighborhood neither nephew nerve nervous nest net
    network neutral never nevertheless new newly news newspaper next nice nicely niche nickel niece night
    nightmare nine nineteen ninety ninth no noble nobody nod noise noisy nominal nominate none nonetheless
    noon nor norm normal normally north northern nose not notable note notebook nothing notice notion
    noun nourish novel november now nowhere nuclear nude number numerous nurse nut nutrition
    oak oar oath obey object objective obligation observe observer obsession obstacle obtain obvious
    obviously occasion occasional occasionally occupation occupy occur ocean october odd odds odor of off
    offend offense offensive offer office officer official offline offset often oh oil okay old olive
    olympic omelet omit on once one oneself ongoing onion online only onto open opening openly opera
    operate operation operator opinion opponent opportunity oppose opposite opposition opt optical
    optimism optimistic optimize option or oral orange orbit orchard order ordinary organ organic
    organization organize orient origin original originally ornament orphan other otherwise ought our
    ours ourselves out outcome outdoor outer outfit outing outlet outline output outrage outside
    outstanding oval oven over overall overcome overflow overhead overlap overlook overnight oversee
    overwhelm owe owl own owner ownership oxygen
    pace pack package packet pad page paid pain painful paint painter painting pair pajama palace pale
    palm pan panel panic pants paper parade paradise paragraph parallel parameter parcel pardon parent
    park parking parliament part partial partially participant participate participation particle
    particular particularly partly partner partnership party pass passage passenger passion passive
    passport past pasta paste pat patch patent path patience patient patrol pattern pause pave pavement
    paw pay payment peace peaceful peak peanut pear pearl peasant peculiar pedal pedestrian pediatric
    peek peel peer pen penalty pencil pending penetrate penguin penny pension people pepper per perceive
    percent percentage perception perfect perfectly perform performance perhaps peril period permanent
    permission permit persist persistent person personal personality personally personnel perspective
    persuade pet petal petition petrol phantom pharmacy phase phenomenon philosopher philosophy phone
    photo photograph photographer phrase physical physically physician physics piano pick picnic picture
    pie piece pier pierce pig pigeon pile pill pillar pillow pilot pin pinch pine pink pint pioneer pipe
    pirate pit pitch pity pixel pizza place plain plan plane planet plank planner plant plastic plate
    platform platinum plausible play player playground plea plead pleasant please pleased pleasure pledge
    plenty plot plow plug plum plunge plural plus pocket pod poem poet poetry point poison poke polar
    pole police policy polish polite political politician politics poll pollution polygon pond ponder
    pony pool poor pop pope popular popularity population porch pork port portable portal portion
    portrait portray pose position positive possess possession possibility possible possibly post postage
    poster pot potato potential potentially pottery pouch poultry pound pour poverty powder power
    powerful practical practically practice practitioner praise pray prayer preach precede precious
    precise precisely precision predict prediction prefer preference pregnant prejudice preliminary
    premier premise premium preparation prepare prescribe presence present presentation preserve
    president presidential press pressure presume pretend pretty prevail prevent previous previously
    prey price pride priest primarily primary prime primitive prince princess principal principle print
    printer prior priority prism prison prisoner privacy private privilege prize pro probability probable
    probably probe problem procedure proceed process processor proclaim produce producer product
    production productive productivity profession professional professor profile profit profound program
    progress project prominent promise promote promotion prompt proof proper properly property proportion
    proposal propose proposition prose prosecute prospect prosper protect protection protein protest
    protocol proud prove provide provider province provision provoke proxy prudent psalm psychology pub
    public publication publicity publicly publish publisher pudding puddle puff pull pulse pump pumpkin
    punch punctual punish punishment pupil puppet puppy purchase pure purely purple purpose purse pursue
    pursuit push put puzzle pyramid
    qualify quality quantity quarter quartz queen queer query quest question queue quick quickly quiet
    quietly quilt quit quite quiz quota quote
    rabbit race racial rack radar radial radiation radical radio radius rage raid rail railroad rain
    rainbow raise rake rally ram ranch random range rank rapid rapidly rare rarely rash rat rate rather
    ratio rational raw ray razor reach react reaction read reader readily reading ready real realism
    realistic reality realize really realm reap rear reason reasonable rebel rebuild recall receipt
    receive receiver recent recently reception recipe recipient reckless recognize recommend
    recommendation record recorder recover recovery recruit rectangle recycle red reduce reduction
    redundant reed reef reel refer reference refine reflect reflection reform refresh refuge refund
    refusal refuse regain regard regarding regardless regime region regional register regret regular
    regularly regulate regulation reinforce reject relate relation relationship relative relatively relax
    release relevant reliable relief relieve religion religious reluctant rely remain remainder remaining
    remark remarkable remedy remember remind reminder remote removal remove render renew rent repair
    repeat replace reply report reporter represent representation representative reproduce republic
    reputation request require requirement rescue research researcher resemble reservation reserve
    reservoir reside residence resident resign resist resistance resolution resolve resort resource
    respect respective respond response responsibility responsible rest restaurant restore restrain
    restrict restriction result resume retail retain retire retirement retreat retrieve return reveal
    revenge revenue reverse review revise revision revival revive revolt revolution revolutionary reward
    rhythm rib ribbon rice rich rid riddle ride rider ridge ridiculous rifle right rigid rim ring rinse
    riot rip ripe rise risk risky ritual rival river road roar roast rob robe robot robust rock rocket
    rod role roll roman romance romantic roof room root rope rose rot rotate rotation rotten rough
    roughly round route routine row royal rub rubber rubbish ruby rude rug ruin rule ruler rumor run
    runner running rural rush rust rustic ruthless
    sack sacred sad saddle sadly sadness safe safely safety sail sailor saint sake salad salary sale
    salmon salon salt salute same sample sanction sand sandwich sane sanitary santa sap sapphire sarcasm
    satellite satin satisfy sauce saucer sausage savage save saving saw say scale scan scandal scarce
    scare scarf scatter scenario scene scent schedule scheme scholar scholarship school science
    scientific scientist scissors scold scoop scope score scorn scout scramble scrap scrape scratch
    scream screen screw script scrub sculpture sea seal seam search season seat second secondary secret
    secretary section sector secular secure security see seed seek seem segment seize seldom select
    selection self selfish sell seller semester semi senate senator send senior sensation sense
    sensible sensitive sentence sentiment separate separation september sequence serene series serious
    seriously sermon servant serve server service session set setting settle settlement seven seventeen
    seventh seventy several severe sew sex sexual shade shadow shaft shake shall shallow shame shape
    share shark sharp shatter shave shawl she shed sheep sheer sheet shelf shell shelter shepherd sheriff
    shield shift shine shiny ship shirt shiver shock shoe shoot shop shopping shore short shortly shorts
    shot should shoulder shout shove show shower shred shriek shrill shrimp shrink shrug shut shuttle
    shy sibling sick side sidewalk siege sigh sight sign signal signature significance significant
    significantly silence silent silk sill silly silver similar similarly simple simplicity simplify
    simply simulate simultaneous sin since sincere sing singer single singular sink sip sir sister sit
    site situate situation six sixteen sixth sixty size skate skeleton skeptic sketch ski skill skilled
    skin skip skirt skull sky slab slack slam slap slash slate slave sled sleek sleep sleeve slender
    slice slick slide slight slightly slim slime sling slip slipper slippery slit slogan slope slot slow
    slowly slug slumber slump sly smack small smart smash smear smell smile smoke smooth smudge snack
    snail snake snap snare snatch sneak sneeze sniff snip snore snow snug so soak soap soar sob soccer
    social socialism socialist society sock socket soda sofa soft soften softly software soil solar sold
    soldier sole solely solemn solid solitary solo solution solve some somebody somehow someone something
    sometime sometimes somewhat somewhere son song sonic soon soothe sophisticated soprano sore sorrow
    sorry sort soul sound soup sour source south southern souvenir sovereign sow space spacecraft
    spacious spade span spanish spare spark sparkle sparrow sparse spatial spawn speak speaker spear
    special specialist specialize specialty species specific specifically specify specimen spectacle
    spectacular spectrum speculate speech speed spell spelling spend sphere spice spider spike spill spin
    spine spiral spirit spiritual spit spite splash splendid splendor split spoil spoke spoken sponge
    sponsor spontaneous spoon sport spot spouse spray spread spring sprinkle sprint sprout spur spy squad
    square squash squat squeak squeeze squid squirrel stab stability stable stack stadium staff stage
    stagger stain stair stake stale stalk stall stamp stance stand standard standing staple star stare
    stark start starve state statement static station statistical statistics statue status stay steady
    steak steal steam steel steep steer stem step stereo stern stew stick sticky stiff still stimulate
    sting stink stir stitch stock stocking stomach stone stool stoop stop storage store storm story stout
    stove straight strain strand strange stranger strap strategy straw strawberry stray streak stream
    street strength strengthen stress stretch strict stride strike string strip stripe strive stroke
    stroll strong strongly structure struggle stubborn stuck student studio study stuff stumble stump
    stun stunt stupid sturdy style stylish subject subjective submarine submit subordinate subscribe
    subscription subsequent subsidy substance substantial substitute subtle subtract suburb subway
    succeed success successful successfully such suck sudden suddenly sue suffer sufficient sugar suggest
    suggestion suicide suit suitable suite sulfur sum summarize summary summer summit summon sun sunday
    sunlight sunny sunrise sunset sunshine super superb superficial superior supermarket supervise
    supervision supervisor supper supplement supply support supporter suppose supposed supreme sure surely
    surf surface surge surgeon surgery surname surplus surprise surrounding survey survival survive
    survivor suspect suspend suspicion sustain swallow swamp swan swap swarm sway swear sweat sweater
    sweep sweet swell swift swim swing swirl switch sword syllable symbol symbolic symmetry sympathy
    symphony symptom sync synchronize syndrome synonym syntax synthesis synthetic syrup system systematic
    table tablet tackle tactic tag tail tailor take tale talent talk tall tame tan tangle tank tap tape
    target tariff task taste tattoo tavern tax taxi tea teach teacher teaching team tear tease tech
    technical technique technology tedious teen teenager teeth telegram telephone telescope television
    tell temper temperature temple tempo temporary tempt ten tenant tend tendency tender tennis tense
    tension tent tenth term terminal terminate terrace terrain terrible terrific territory terror
    terrorism terrorist test testify testimony text textbook textile texture than thank thankful thanks
    that the theater theft their them theme themselves then theology theoretical theory therapy there
    thereby therefore thermal these thesis they thick thief thigh thin thing think third thirst thirsty
    thirteen thirty this thorn thorough those though thought thousand thread threat threaten three
    threshold thrift thrill thrive throat throne throng through throughout throw thrust thumb thump
    thunder thursday thus tick ticket tickle tide tidy tie tiger tight tile till tilt timber time timely
    timid tin tiny tip tiptoe tire tired tissue title to toad toast tobacco today toddler toe together
    toil toilet token told tolerance tolerant tolerate toll tomato tomb tomorrow ton tone tongue tonight
    too tool tooth top topic torch torment tornado torrent tortoise toss total totally touch tough tour
    tourism tourist tournament tow toward towards towel tower town toxic toy trace track tract tractor
    trade trademark tradition traditional traffic tragedy tragic trail trailer train trainer training
    trait traitor tram trample trance tranquil transact transaction transcript transfer transform
    transformation transit transition translate translation translator transmit transparent transport
    transportation trap trash trauma travel traveler tray tread treasure treasury treat treatment treaty
    tree trek tremble tremendous trench trend trial triangle tribe tribunal tribute trick trickle tricky
    trigger trim trinity trio trip triple triumph trivial trolley troop trophy tropic tropical trot
    trouble trough troupe trousers trout truce truck true truly trumpet trunk trust truth try tub tube
    tuck tuesday tuft tug tulip tumble tummy tumor tuna tune tunnel turban turbine turf turkey turmoil
    turn turnip turtle tusk tutor tuxedo twelve twenty twice twig twilight twin twine twinkle twist two
    type typical typically tyranny tyrant
    ugly ultimate ultimately umbrella unable unanimous unaware uncle uncover under undergo undergraduate
    underground underline underlying undermine underneath understand understanding undertake undo
    undoubtedly uneasy uneven unexpected unfair unfold unfortunate unfortunately unhappy uniform unify
    union unique unit unite unity universal universe university unjust unknown unless unlike unlikely
    unlimited unload unlock unlucky unnecessary unpack unpleasant unplug unreal unreliable unrest unruly
    unsafe unseen unsettled unsigned unstable unsteady unsuccessful unsure untidy until untimely untold
    unusual unwilling unveil unwind unwise unworthy up update upgrade uphold upon upper upright uproar
    upset upside upstairs upstream upward urban urge urgent us usage use used useful useless user usual
    usually utensil utility utilize utmost utter
    vacant vacation vaccine vacuum vague vain valid validity valley valuable value valve van vanish
    vanity vapor variable variation variety various varnish vary vase vast vat vault veal vector
    vegetable vegetarian vegetation vehicle veil vein velocity velvet vendor veneer vengeance venom vent
    venture venue verb verbal verdict verge verify versatile verse version versus vertical very vessel
    vest veteran veto via viable vibrant vibrate vibration vice vicinity vicious victim victory video
    view viewer vigor vigorous viking villa village villain vine vinegar vineyard vintage violate
    violation violence violent violet violin viral virgin virtual virtually virtue virus visa visible
    vision visit visitor visual visualize vital vitamin vivid vocabulary vocal vocation vodka vogue voice
    void volatile volcano volleyball volt volume voluntary volunteer vomit vote voter vouch vow vowel
    voyage vulgar vulnerable
    wade wafer waffle wag wage wager wagon waist wait waiter waitress waive wake walk wall wallet walnut
    walrus wand wander wane want war ward warden wardrobe warehouse warfare warm warmth warn warning warp
    warrant warrior wart wary wash wasp waste watch water waterfall waterproof watt wave waver wax way we
    weak weaken weakness wealth wealthy weapon wear weary weather weave web website wed wedding wedge
    wednesday weed week weekday weekend weekly weep weigh weight weird welcome weld welfare well went
    were west western wet whale wharf what whatever wheat wheel wheeze when whenever where whereas
    whereby wherever whether which whiff while whim whine whip whirl whisker whisky whisper whistle white
    whither who whoever whole wholesale wholesome whom whose why wick wicked wide widely widen widespread
    widow width wield wife wig wiggle wild wilderness wildlife will willing willow wilt wily win wince
    winch wind window windy wine wing wink winner winter wipe wire wireless wiring wisdom wise wish wisp
    wit witch with withdraw wither withhold within without witness witty wizard wobble woe wok wolf woman
    womb women won wonder wonderful woo wood wooden woodpecker wool word work worker workflow workload
    workout workplace workshop world worldwide worm worn worry worse worship worst worth worthless worthy
    would wound wove wrap wrath wreath wreck wren wrench wrestle wretch wriggle wring wrinkle wrist write
    writer writing written wrong wrote wry
    yacht yak yam yank yap yard yarn yawn yea year yearly yearn yeast yell yellow yelp yen yes yesterday
    yet yield yoga yogurt yoke yolk yonder you young youngster your yours yourself yourselves youth
    zeal zebra zenith zero zest zigzag zinc zip zipper zodiac zombie zone zoo zoology zoom
    """.split()
)

# Add dialect variants and common contractions into known vocabulary
_KNOWN_WORDS: set[str] = (
    set(_CORE_ENGLISH_WORDS)
    | set(_US_TO_UK.keys())
    | set(_UK_TO_US.keys())
    | {
        "i'm", "you're", "he's", "she's", "it's", "we're", "they're",
        "i've", "you've", "we've", "they've", "i'd", "you'd", "he'd", "she'd", "we'd", "they'd",
        "i'll", "you'll", "he'll", "she'll", "it'll", "we'll", "they'll",
        "don't", "doesn't", "didn't", "can't", "couldn't", "won't", "wouldn't", "shouldn't",
        "isn't", "aren't", "wasn't", "weren't", "haven't", "hasn't", "hadn't",
        "let's", "that's", "there's", "what's", "who's", "where's", "when's", "why's", "how's",
        "ain't", "o'clock", "ma'am", "y'all",
        # Core high-frequency English auxiliaries, prepositions & function words
        "am", "is", "are", "was", "were", "be", "been", "being",
        "has", "have", "had", "do", "does", "did", "can", "may", "will", "shall",
        "in", "on", "at", "to", "of", "by", "as", "or", "an", "if", "so", "up", "no", "go",
        "me", "my", "we", "he", "us", "it", "hi", "ok", "oh", "ah",
        # Common irregular verb forms (prevent false slang/unknown flags like "I ate lunch.")
        "ate", "began", "begun", "bent", "bet", "bit", "bitten", "bled", "blew", "blown",
        "broke", "broken", "brought", "built", "bought", "caught", "chose", "chosen",
        "came", "crept", "dealt", "dug", "drank", "drunk", "drove", "driven", "eaten",
        "fell", "fallen", "fed", "felt", "fought", "flew", "flown", "forgot", "forgotten",
        "forgave", "forgiven", "froze", "frozen", "gave", "given", "grew", "grown",
        "heard", "held", "hid", "hidden", "hung", "kept", "knelt", "knew", "known",
        "laid", "led", "left", "lent", "lit", "lost", "made", "meant", "met", "paid",
        "proven", "ran", "rang", "rung", "risen", "rode", "ridden", "rose", "said",
        "sang", "sung", "sank", "sunk", "sat", "saw", "seen", "sent", "shook", "shaken",
        "shone", "shot", "shown", "shrank", "shrunk", "shut", "slept", "slid", "sold",
        "sought", "spent", "spoke", "spoken", "spun", "stole", "stolen", "stood",
        "struck", "swam", "swum", "swept", "swore", "sworn", "taught", "tore", "torn",
        "told", "thought", "threw", "thrown", "took", "taken", "understood", "woke",
        "woken", "wore", "worn", "won", "wrote", "written", "humorous",
        # Creative, music & Juno domain terms so they aren't falsely flagged
        "synth", "groove", "lofi", "lo", "fi", "applause", "melody", "tempo", "chord", "chords",
        "storyboard", "flashcard", "flashcards", "pomodoro", "metronome",
        "juno", "sqlite", "fts", "wal", "fastapi", "svelte", "typescript", "javascript", "python",
        "ollama", "whisper", "webview", "pywebview", "uvicorn", "gantt", "docx", "pptx", "pdf",
        "json", "html", "css", "svg", "png", "jpg", "jpeg", "webp", "mp3", "wav", "api", "url",
        "cpu", "gpu", "vram", "ram", "ssd", "hdd", "usb", "wifi", "localhost", "offline", "aerogel",
        "kunsthalle", "carrara", "travertine", "nero", "romaji", "kanji", "hiragana", "katakana",
        "hiligaynon", "tagalog", "austronesian", "morpheme", "morphemes", "lexicon", "rbmt",
    }
)

_WORD_TOKEN_RE = re.compile(r"\b[A-Za-z]+(?:'[A-Za-z]+)?\b")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+", re.IGNORECASE)

# Phonetic exceptions for `a` vs `an`
_AN_EXCEPTIONS = {
    "hour", "hours", "hourly", "honest", "honestly", "honesty", "honor", "honour",
    "honorable", "honourable", "honorary", "heir", "heiress", "heirloom", "herb", "herbal",
    "mba", "mri", "mph", "html", "http", "fbi", "cia", "ngo", "nato", "rss", "sql", "sms", "sos",
    "xbox", "xray", "x-ray",
}
_A_EXCEPTIONS_PREFIXES = (
    "uni", "use", "usu", "uti", "eu", "ew", "uk", "ufo", "uran", "urin", "utop",
)
_A_EXCEPTIONS_EXACT = {"one", "once", "ones", "ouija", "ui", "ux"}

# Predicate adjectives commonly following `be` that are NOT passive voice
_PASSIVE_ADJECTIVE_EXCLUSIONS = {
    "abandoned", "absorbed", "accustomed", "addicted", "advanced", "afraid", "aged", "alarmed",
    "amazed", "amused", "annoyed", "ashamed", "astonished", "attached", "balanced", "based",
    "blessed", "bored", "broken", "buried", "calm", "canceled", "cancelled", "closed", "colored",
    "coloured", "committed", "complicated", "composed", "concerned", "confused", "connected",
    "content", "convinced", "cooked", "crowded", "damaged", "delighted", "depressed", "determined",
    "devoted", "disappointed", "disgusted", "disturbed", "divided", "divorced", "done", "dressed",
    "drunk", "educated", "embarrassed", "engaged", "equipped", "excited", "exhausted", "experienced",
    "exposed", "faded", "familiar", "fascinated", "finished", "fixed", "focused", "forced", "frightened",
    "frozen", "frustrated", "furnished", "gifted", "gone", "grounded", "hidden", "honored", "honoured",
    "hurt", "impressed", "inclined", "infected", "informed", "injured", "inspired", "interested",
    "involved", "isolated", "known", "limited", "lined", "loaded", "located", "locked", "lost",
    "married", "mixed", "motivated", "moved", "needed", "occupied", "open", "opposed", "organized",
    "organised", "overwhelmed", "packed", "paid", "paralyzed", "paralysed", "pleased", "polished",
    "prepared", "priced", "printed", "privileged", "pronounced", "protected", "proven", "published",
    "puzzled", "qualified", "related", "relaxed", "relieved", "required", "reserved", "retired",
    "rotten", "ruined", "satisfied", "scared", "scheduled", "sealed", "seated", "settled", "shared",
    "shocked", "shut", "signed", "skilled", "soaked", "sorted", "spaced", "specialized", "specialised",
    "spoiled", "spoken", "stained", "startled", "stressed", "stretched", "stuck", "stunned", "suited",
    "supposed", "surprised", "surrounded", "swollen", "talented", "tangled", "terrified", "thrilled",
    "tied", "tired", "torn", "trained", "trapped", "troubled", "trusted", "twisted", "unemployed",
    "unexpected", "united", "unknown", "unsettled", "unsigned", "upset", "used", "valued", "varied",
    "weighted", "wired", "worn", "worried", "wounded", "wrapped", "written",
}

# Wordy / redundant style rules: (regex, message, replacement)
_STYLE_PHRASE_RULES: tuple[tuple[re.Pattern[str], str, str, str], ...] = (
    (re.compile(r"\bin order to\b", re.IGNORECASE), "Wordy phrase — consider using 'to'.", "to", "style_wordy_in_order_to"),
    (re.compile(r"\bdue to the fact that\b", re.IGNORECASE), "Wordy phrase — consider using 'because'.", "because", "style_wordy_due_to"),
    (re.compile(r"\bat this point in time\b", re.IGNORECASE), "Wordy phrase — consider using 'now'.", "now", "style_wordy_at_this_point"),
    (re.compile(r"\bat the present time\b", re.IGNORECASE), "Wordy phrase — consider using 'currently'.", "currently", "style_wordy_present_time"),
    (re.compile(r"\bfor the purpose of\b", re.IGNORECASE), "Wordy phrase — consider using 'for'.", "for", "style_wordy_purpose"),
    (re.compile(r"\bin the event that\b", re.IGNORECASE), "Wordy phrase — consider using 'if'.", "if", "style_wordy_in_the_event"),
    (re.compile(r"\bhas the ability to\b", re.IGNORECASE), "Wordy phrase — consider using 'can'.", "can", "style_wordy_ability"),
    (re.compile(r"\bhave the ability to\b", re.IGNORECASE), "Wordy phrase — consider using 'can'.", "can", "style_wordy_ability_pl"),
    (re.compile(r"\ba large number of\b", re.IGNORECASE), "Wordy phrase — consider using 'many'.", "many", "style_wordy_large_number"),
    (re.compile(r"\beach and every\b", re.IGNORECASE), "Redundant phrase — 'each' is clearer.", "each", "style_redundant_each"),
    (re.compile(r"\bvery unique\b", re.IGNORECASE), "'Unique' is already absolute — consider dropping 'very'.", "unique", "style_redundant_unique"),
    (re.compile(r"\bfree gift\b", re.IGNORECASE), "Redundant phrase — gifts are already free.", "gift", "style_redundant_gift"),
    (re.compile(r"\bpast history\b", re.IGNORECASE), "Redundant phrase — history is already in the past.", "history", "style_redundant_history"),
    (re.compile(r"\bbasic fundamentals\b", re.IGNORECASE), "Redundant phrase — consider 'fundamentals'.", "fundamentals", "style_redundant_fundamentals"),
    (re.compile(r"\bin spite of the fact that\b", re.IGNORECASE), "Wordy phrase — consider 'although'.", "although", "style_wordy_in_spite"),
    (re.compile(r"\bmake a decision\b", re.IGNORECASE), "Wordy phrase — consider 'decide'.", "decide", "style_wordy_decide"),
    (re.compile(r"\bon a daily basis\b", re.IGNORECASE), "Wordy phrase — consider 'daily'.", "daily", "style_wordy_daily"),
    (re.compile(r"\bin close proximity to\b", re.IGNORECASE), "Wordy phrase — consider 'near'.", "near", "style_wordy_near"),
    (re.compile(r"\buntil such time as\b", re.IGNORECASE), "Wordy phrase — consider 'until'.", "until", "style_wordy_until"),
    (re.compile(r"\bvery good\b", re.IGNORECASE), "Weak intensifier — consider 'excellent' or 'strong'.", "excellent", "style_weak_very_good"),
    (re.compile(r"\bvery big\b", re.IGNORECASE), "Weak intensifier — consider 'large' or 'substantial'.", "large", "style_weak_very_big"),
    (re.compile(r"\bvery small\b", re.IGNORECASE), "Weak intensifier — consider 'tiny' or 'compact'.", "tiny", "style_weak_very_small"),
    (re.compile(r"\bvery fast\b", re.IGNORECASE), "Weak intensifier — consider 'rapid' or 'swift'.", "rapid", "style_weak_very_fast"),
    (re.compile(r"\bvery tired\b", re.IGNORECASE), "Weak intensifier — consider 'exhausted'.", "exhausted", "style_weak_very_tired"),
    (re.compile(r"\bvery happy\b", re.IGNORECASE), "Weak intensifier — consider 'delighted'.", "delighted", "style_weak_very_happy"),
    (re.compile(r"\breally very\b", re.IGNORECASE), "Stacked intensifiers — keep just 'very'.", "very", "style_stacked_intensifier"),
    # Academic, editorial & business clarity rewrites (Phase A Grammarly-style)
    (re.compile(r"\bthe way how\b", re.IGNORECASE), "Redundant phrasing — 'how' is clearer and more concise.", "how", "clarity_the_way_how"),
    (re.compile(r"\bin the context of\b", re.IGNORECASE), "Wordy opener — consider 'in' or 'for'.", "in", "clarity_in_the_context_of"),
    (re.compile(r"\bstill,\s+however,\b", re.IGNORECASE), "Redundant transition — keep 'however,' or 'still,'.", "however,", "clarity_still_however"),
    (re.compile(r"\bbut,\s+however,\b", re.IGNORECASE), "Redundant transition — use either 'but' or 'however'.", "however,", "clarity_but_however"),
    (re.compile(r"\bit is important to note that\b", re.IGNORECASE), "Filler phrase — tighten to 'notably,' or start directly.", "notably,", "clarity_important_to_note"),
    (re.compile(r"\bit should be noted that\b", re.IGNORECASE), "Filler phrase — tighten to 'notably,' or start directly.", "notably,", "clarity_should_be_noted"),
    (re.compile(r"\bthe reason why is because\b", re.IGNORECASE), "Redundant clause — use 'because'.", "because", "clarity_reason_why_because"),
    (re.compile(r"\bthe reason is because\b", re.IGNORECASE), "Redundant clause — use 'the reason is that'.", "the reason is that", "clarity_reason_is_because"),
    (re.compile(r"\bwhether or not\b", re.IGNORECASE), "Concise phrasing — 'whether' alone is usually enough.", "whether", "clarity_whether_or_not"),
    (re.compile(r"\bin terms of\b", re.IGNORECASE), "Wordy connector — consider 'regarding' or 'for'.", "regarding", "clarity_in_terms_of"),
    (re.compile(r"\bat the end of the day\b", re.IGNORECASE), "Cliché filler — consider 'ultimately'.", "ultimately", "clarity_end_of_day"),
    (re.compile(r"\bmake an improvement\b", re.IGNORECASE), "Nominalization — consider the stronger verb 'improve'.", "improve", "clarity_nom_improve"),
    (re.compile(r"\bconduct an analysis of\b", re.IGNORECASE), "Nominalization — consider 'analyze'.", "analyze", "clarity_nom_analyze"),
    (re.compile(r"\bprovide assistance to\b", re.IGNORECASE), "Nominalization — consider 'assist'.", "assist", "clarity_nom_assist"),
    (re.compile(r"\btake into consideration\b", re.IGNORECASE), "Nominalization — consider 'consider'.", "consider", "clarity_nom_consider"),
    (re.compile(r"\breach an agreement\b", re.IGNORECASE), "Nominalization — consider 'agree'.", "agree", "clarity_nom_agree"),
    (re.compile(r"\bperform a review of\b", re.IGNORECASE), "Nominalization — consider 'review'.", "review", "clarity_nom_review"),
)

# Delivery & Tone rules (hedging, casual phrasing, weak openers)
_DELIVERY_PHRASE_RULES: tuple[tuple[re.Pattern[str], str, str, str], ...] = (
    (re.compile(r"\bkind of sort of\b", re.IGNORECASE), "Hedging cluster — consider 'somewhat'.", "somewhat", "delivery_hedge_cluster"),
    (re.compile(r"\bbasically just\b", re.IGNORECASE), "Filler hedging — 'simply' sounds more confident.", "simply", "delivery_basically_just"),
    (re.compile(r"\bactually really\b", re.IGNORECASE), "Filler hedging — consider 'truly'.", "truly", "delivery_actually_really"),
    (re.compile(r"\bi think maybe\b", re.IGNORECASE), "Double hedge — 'I think' sounds more decisive.", "I think", "delivery_double_hedge"),
    (re.compile(r"\bthere is a need to\b", re.IGNORECASE), "Weak opener — 'we need to' is more direct.", "we need to", "delivery_weak_opener_need"),
    (re.compile(r"\bgonna\b", re.IGNORECASE), "Informal contraction — use 'going to' in polished writing.", "going to", "delivery_informal_gonna"),
    (re.compile(r"\bwanna\b", re.IGNORECASE), "Informal contraction — use 'want to' in polished writing.", "want to", "delivery_informal_wanna"),
    (re.compile(r"\bgotta\b", re.IGNORECASE), "Informal contraction — use 'have to' in polished writing.", "have to", "delivery_informal_gotta"),
    (re.compile(r"\bkinda\b", re.IGNORECASE), "Informal phrasing — use 'kind of' or 'somewhat'.", "somewhat", "delivery_informal_kinda"),
    (re.compile(r"\bsorta\b", re.IGNORECASE), "Informal phrasing — use 'sort of' or 'somewhat'.", "somewhat", "delivery_informal_sorta"),
    (re.compile(r"!{2,}"), "Multiple exclamation marks can reduce impact — keep one '!'.", "!", "delivery_multi_exclaim"),
)

# Deterministic Grammar Pattern Rules: (regex, message, replacement_fn_or_str, rule_id)
_GRAMMAR_PHRASE_RULES: tuple[tuple[re.Pattern[str], str, str, str], ...] = (
    (re.compile(r"\b(could|should|would|must|might) of\b", re.IGNORECASE), "Use 'have' instead of 'of' after modal verbs.", "{0} have", "gram_modal_of"),
    (re.compile(r"\byour welcome\b", re.IGNORECASE), "Use the contraction 'you're' ('you are') here.", "you're welcome", "gram_your_welcome"),
    (re.compile(r"\btheir (is|are|was|were)\b", re.IGNORECASE), "Use 'there' instead of possessive 'their' here.", "there {0}", "gram_their_there"),
    (re.compile(r"\balot\b", re.IGNORECASE), "'A lot' is written as two words.", "a lot", "gram_alot"),
    (re.compile(r"\birregardless\b", re.IGNORECASE), "Use standard 'regardless' instead of 'irregardless'.", "regardless", "gram_irregardless"),
    (re.compile(r"\bsuppose to\b", re.IGNORECASE), "Use 'supposed to' with '-ed'.", "supposed to", "gram_suppose_to"),
    (re.compile(r"\buse to\b", re.IGNORECASE), "Use 'used to' when referring to a past habit.", "used to", "gram_use_to"),
    (re.compile(r"\b(better|worse|more|less|bigger|smaller|faster|slower|greater|higher|lower|older|younger|stronger|weaker) then\b", re.IGNORECASE), "Use 'than' for comparisons.", "{0} than", "gram_then_than"),
    (re.compile(r"\bfor all intensive purposes\b", re.IGNORECASE), "The standard idiom is 'for all intents and purposes'.", "for all intents and purposes", "gram_intents_purposes"),
    (re.compile(r"\bwith partnership with\b", re.IGNORECASE), "Use the standard idiom 'in partnership with'.", "in partnership with", "gram_in_partnership_with"),
    (re.compile(r"\bi is\b", re.IGNORECASE), "Subject–verb agreement: use 'I am'.", "I am", "gram_sva_i_is"),
    (re.compile(r"\bi are\b", re.IGNORECASE), "Subject–verb agreement: use 'I am'.", "I am", "gram_sva_i_are"),
    (re.compile(r"\b(he|she|it) are\b", re.IGNORECASE), "Subject–verb agreement: singular subject takes 'is'.", "{0} is", "gram_sva_sg_are"),
    (re.compile(r"\b(he|she|it) were\b", re.IGNORECASE), "Subject–verb agreement: singular subject takes 'was'.", "{0} was", "gram_sva_sg_were"),
    (re.compile(r"\b(he|she|it) have\b", re.IGNORECASE), "Subject–verb agreement: singular subject takes 'has'.", "{0} has", "gram_sva_sg_have"),
    (re.compile(r"\b(they|we|you) is\b", re.IGNORECASE), "Subject–verb agreement: plural/second-person subject takes 'are'.", "{0} are", "gram_sva_pl_is"),
    (re.compile(r"\b(they|we|you) was\b", re.IGNORECASE), "Subject–verb agreement: plural/second-person subject takes 'were'.", "{0} were", "gram_sva_pl_was"),
    (re.compile(r"\b(they|we|you) has\b", re.IGNORECASE), "Subject–verb agreement: plural/second-person subject takes 'have'.", "{0} have", "gram_sva_pl_has"),
    (re.compile(r"\b(doesn't|does not) (went|ate|saw|did|had|was|came|made)\b", re.IGNORECASE), "Use the base verb after 'doesn't' / 'does not'.", "", "gram_aux_past"),
)

_AUX_PAST_BASE: dict[str, str] = {
    "went": "go",
    "ate": "eat",
    "saw": "see",
    "did": "do",
    "had": "have",
    "was": "be",
    "came": "come",
    "made": "make",
}


def _match_casing(source: str, target: str) -> str:
    """Apply the capitalization pattern of `source` onto `target`."""
    if not source or not target:
        return target
    if source.isupper() and len(source) > 1:
        return target.upper()
    if source[0].isupper():
        return target[0].upper() + target[1:]
    return target.lower()


def _damerau_levenshtein(a: str, b: str, max_dist: int = 2) -> int:
    """Bounded Damerau-Levenshtein edit distance (supports adjacent transpositions)."""
    if abs(len(a) - len(b)) > max_dist:
        return max_dist + 1
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        row_min = max_dist + 1
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            val = min(
                d[i - 1][j] + 1,       # deletion
                d[i][j - 1] + 1,       # insertion
                d[i - 1][j - 1] + cost # substitution
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, d[i - 2][j - 2] + 1)  # transposition
            d[i][j] = val
            if val < row_min:
                row_min = val
        if row_min > max_dist:
            return max_dist + 1
    return d[la][lb]


_SYMSPELL = SymSpellIndex(extra_words=_KNOWN_WORDS)
_POS_TAGGER = ViterbiPOSTagger()

_INFORMAL_COLLOQUIALISMS: dict[str, str] = {
    "gonna": "going to",
    "wanna": "want to",
    "gotta": "have to",
    "kinda": "kind of",
    "sorta": "sort of",
    "lemme": "let me",
    "gimme": "give me",
    "dunno": "do not know",
    "ain't": "is not",
}


def _is_known_word(word_low: str, personal_words: set[str]) -> bool:
    """Return True if `word_low` is a valid English word via SymSpell lexicon or regular morphology."""
    if len(word_low) <= 1:
        return True
    if _SYMSPELL.contains(word_low) or word_low in _KNOWN_WORDS or word_low in personal_words:
        return True
    # Possessives (e.g. friend's, Juno's)
    if word_low.endswith("'s") and len(word_low) > 2:
        base = word_low[:-2]
        if _SYMSPELL.contains(base) or base in _KNOWN_WORDS or base in personal_words:
            return True
    # Regular inflections & productive derivational suffixes
    if word_low.endswith("ies") and len(word_low) > 4:
        if _SYMSPELL.contains(word_low[:-3] + "y"):
            return True
    if word_low.endswith("ied") and len(word_low) > 4:
        if _SYMSPELL.contains(word_low[:-3] + "y"):
            return True
    if word_low.endswith("es") and len(word_low) > 3:
        if _SYMSPELL.contains(word_low[:-2]) or _SYMSPELL.contains(word_low[:-1]):
            return True
    if word_low.endswith("s") and len(word_low) > 2 and not word_low.endswith("ss"):
        if _SYMSPELL.contains(word_low[:-1]):
            return True
    if word_low.endswith("ed") and len(word_low) > 4:
        for cand in (word_low[:-2], word_low[:-1], word_low[:-3] if len(word_low) > 5 and word_low[-3] == word_low[-4] else ""):
            if cand and _SYMSPELL.contains(cand):
                return True
    if word_low.endswith("ing") and len(word_low) > 5:
        for cand in (
            word_low[:-3],
            word_low[:-3] + "e",
            word_low[:-4] if len(word_low) > 6 and word_low[-4] == word_low[-5] else "",
        ):
            if cand and _SYMSPELL.contains(cand):
                return True
    for suffix, extra in (
        ("ly", ("", "e")),
        ("er", ("", "e")),
        ("est", ("", "e")),
        ("ness", ("",)),
        ("ment", ("",)),
        ("ful", ("",)),
        ("less", ("",)),
        ("able", ("", "e")),
        ("ible", ("", "e")),
        ("ize", ("",)),
        ("ise", ("",)),
        ("tion", ("t", "te", "")),
        ("ation", ("e", "")),
    ):
        if word_low.endswith(suffix) and len(word_low) > len(suffix) + 2:
            stem = word_low[: -len(suffix)]
            if stem.endswith("i") and suffix in ("ly", "er", "est", "ness", "ful"):
                if _SYMSPELL.contains(stem[:-1] + "y"):
                    return True
            for ext in extra:
                if _SYMSPELL.contains(stem + ext):
                    return True
    for prefix in ("un", "re", "pre", "dis", "mis", "non", "over", "under", "sub", "inter", "anti", "auto", "multi", "micro", "macro", "co"):
        if word_low.startswith(prefix) and len(word_low) > len(prefix) + 2:
            rest = word_low[len(prefix) :]
            if _SYMSPELL.contains(rest):
                return True
    return False


def _suggest_spelling(word_low: str, dialect: DialectCode, personal_words: set[str], limit: int = 4) -> list[str]:
    if word_low in COMMON_TYPOS and COMMON_TYPOS[word_low]:
        suggestions = list(COMMON_TYPOS[word_low])
        if dialect == "en-GB":
            suggestions = [_US_TO_UK.get(s, s) for s in suggestions]
        else:
            suggestions = [_UK_TO_US.get(s, s) for s in suggestions]
        return list(dict.fromkeys(suggestions))[:limit]

    exclude = set(_UK_TO_US.keys()) if dialect == "en-US" else set(_US_TO_UK.keys())
    return _SYMSPELL.suggest(
        word_low,
        exclude=exclude,
        extra_pool=personal_words,
        limit=limit,
    )


def _count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = _VOWEL_GROUP_RE.findall(w)
    return max(1, len(groups))


def compute_readability(text: str) -> dict[str, Any]:
    """Compute pure-algorithm readability metrics (Flesch Reading Ease, FK Grade, reading time)."""
    stripped = (text or "").strip()
    if not stripped:
        return {
            "words": 0,
            "sentences": 0,
            "characters": 0,
            "syllables": 0,
            "avg_words_per_sentence": 0.0,
            "avg_syllables_per_word": 0.0,
            "flesch_reading_ease": 100.0,
            "flesch_kincaid_grade": 0.0,
            "reading_time_seconds": 0,
            "grade_label": "Empty",
        }

    words = _WORD_TOKEN_RE.findall(stripped)
    word_count = len(words)
    raw_sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(stripped) if _WORD_TOKEN_RE.search(s)]
    sentence_count = max(1, len(raw_sentences)) if word_count else 0
    syllables = sum(_count_syllables(w) for w in words)

    avg_wps = (word_count / sentence_count) if sentence_count else 0.0
    avg_spw = (syllables / word_count) if word_count else 0.0

    fre = 206.835 - 1.015 * avg_wps - 84.6 * avg_spw if word_count else 100.0
    fre = round(max(0.0, min(100.0, fre)), 1)
    fkg = 0.39 * avg_wps + 11.8 * avg_spw - 15.59 if word_count else 0.0
    fkg = round(max(0.0, min(18.0, fkg)), 1)

    reading_time_seconds = max(1, int(math.ceil((word_count / 220.0) * 60.0))) if word_count else 0

    if fre >= 80:
        label = "Very Easy"
    elif fre >= 65:
        label = "Easy"
    elif fre >= 50:
        label = "Standard"
    elif fre >= 35:
        label = "Fairly Difficult"
    else:
        label = "Difficult"

    return {
        "words": word_count,
        "sentences": sentence_count,
        "characters": len(stripped),
        "syllables": syllables,
        "avg_words_per_sentence": round(avg_wps, 1),
        "avg_syllables_per_word": round(avg_spw, 2),
        "flesch_reading_ease": fre,
        "flesch_kincaid_grade": fkg,
        "reading_time_seconds": reading_time_seconds,
        "grade_label": label,
    }


_DIFF_TOKEN_RE = re.compile(r"\s+|[A-Za-z0-9'-]+|[^\sA-Za-z0-9'-]+")
_OXFORD_LIST_RE = re.compile(
    r"\b([A-Za-z][A-Za-z'-]*),\s+([A-Za-z][A-Za-z'-]*)\s+(and|or)\s+([A-Za-z][A-Za-z'-]*)\b"
)


_HONORIFIC_ABBREVS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "rev", "hon",
    "gen", "col", "lt", "capt", "sgt", "pres", "gov", "sen", "rep",
}


_SENT_BREAK_RE = re.compile(r"[.!?][ \t]+|\n+")
_PREV_ABBREV_RE = re.compile(r"\b([A-Za-z]{1,5})$")


_HYPHEN_PROPER_PREFIX_RE = re.compile(r"(?:^|[^A-Za-z])[A-Z][A-Za-z']*$")


def _is_hyphenated_proper_suffix(src: str, w_start: int) -> bool:
    """Return True if the token at `w_start` is a lowercase suffix after a TitleCase hyphenated proper noun (e.g. 'Tibo-oc')."""
    if w_start < 2 or src[w_start - 1] != "-":
        return False
    pre = src[max(0, w_start - 32) : w_start - 1]
    return bool(_HYPHEN_PROPER_PREFIX_RE.search(pre))


def _find_sentence_starts(src: str) -> set[int]:
    """Return code-point indices of true sentence starts, ignoring honorifics ('Mr. Gray') and middle initials ('Maria J. Santos')."""
    starts = {0}
    for sm in _SENT_BREAK_RE.finditer(src):
        if sm.group(0).startswith("."):
            pos = sm.start()
            before = src[max(0, pos - 12) : pos]
            m_prev = _PREV_ABBREV_RE.search(before)
            if m_prev:
                tok = m_prev.group(1)
                if tok.lower() in _HONORIFIC_ABBREVS:
                    continue
                # Single capital letter initial (e.g. "Maria J. Santos")
                if len(tok) == 1 and tok.isupper():
                    continue
        starts.add(sm.end())
    return starts


def _build_utf16_offset_map(src: str) -> list[int]:
    """Map each Python code-point index (0..len(src)) to its JS/DOM UTF-16 code-unit offset."""
    offsets = [0] * (len(src) + 1)
    acc = 0
    for i, ch in enumerate(src):
        acc += 2 if ord(ch) > 0xFFFF else 1
        offsets[i + 1] = acc
    return offsets


class _SentenceIndex:
    """Precomputed O(N) sentence boundary index supporting O(log S) lookups via `bisect`."""

    __slots__ = ("_src", "_starts", "_ends", "_n")

    def __init__(self, src: str) -> None:
        self._src = src
        self._n = len(src)
        starts: list[int] = []
        ends: list[int] = []
        n = self._n
        cur_start = 0
        i = 0
        while i < n:
            ch = src[i]
            if ch == "\n":
                s0 = cur_start
                while s0 < i and src[s0].isspace():
                    s0 += 1
                starts.append(s0)
                ends.append(i)
                cur_start = i + 1
                i += 1
                continue
            if ch in ".!?" and (i + 1 == n or src[i + 1].isspace()):
                s0 = cur_start
                while s0 < i + 1 and src[s0].isspace():
                    s0 += 1
                starts.append(s0)
                ends.append(i + 1)
                cur_start = i + 1
                i += 1
                continue
            i += 1
        if cur_start < n or not starts:
            s0 = cur_start
            while s0 < n and src[s0].isspace():
                s0 += 1
            starts.append(s0)
            ends.append(n)
        self._starts = starts
        self._ends = ends

    def bounds_for(self, start: int, end: int) -> tuple[int, int]:
        if not self._starts:
            return 0, self._n
        idx = bisect.bisect_right(self._starts, start) - 1
        if idx < 0:
            idx = 0
        s_start = self._starts[idx]
        s_end = self._ends[idx]
        if end > s_end:
            e_idx = bisect.bisect_left(self._ends, end)
            if e_idx < len(self._ends):
                s_end = self._ends[e_idx]
            else:
                s_end = self._n
        if s_start > start:
            s_start = start
        return s_start, s_end


def _extract_sentence_bounds(src: str, start: int, end: int) -> tuple[int, int]:
    """Return `(sentence_start, sentence_end)` surrounding `[start, end]`."""
    return _SentenceIndex(src).bounds_for(start, end)


def _build_sentence_diff_ops(
    src: str,
    sent_start: int,
    sent_end: int,
    start: int,
    end: int,
    replacement: str | None,
) -> list[dict[str, str]]:
    """Build structured inline visual diff tokens for the Grammarly-style hover/sidebar card."""
    ops: list[dict[str, str]] = []
    prefix = src[sent_start:start]
    original = src[start:end]
    suffix = src[end:sent_end]

    if prefix:
        ops.append({"op": "equal", "text": prefix})

    if replacement is None:
        ops.append({"op": "highlight", "text": original})
    else:
        a_toks = _DIFF_TOKEN_RE.findall(original)
        b_toks = _DIFF_TOKEN_RE.findall(replacement)
        matcher = difflib.SequenceMatcher(a=a_toks, b=b_toks, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            a_chunk = "".join(a_toks[i1:i2])
            b_chunk = "".join(b_toks[j1:j2])
            if tag == "equal":
                if a_chunk:
                    ops.append({"op": "equal", "text": a_chunk})
            elif tag == "delete":
                if a_chunk.strip():
                    lead_ws = a_chunk[: len(a_chunk) - len(a_chunk.lstrip())]
                    trail_ws = a_chunk[len(a_chunk.rstrip()) :]
                    core = a_chunk.strip()
                    if lead_ws:
                        ops.append({"op": "equal", "text": lead_ws})
                    ops.append({"op": "delete", "text": core})
                    if trail_ws:
                        ops.append({"op": "equal", "text": trail_ws})
                elif a_chunk:
                    ops.append({"op": "delete", "text": a_chunk})
            elif tag == "insert":
                if b_chunk:
                    is_punct = all(ch in ",.;:!?-—" for ch in b_chunk.strip()) and bool(b_chunk.strip())
                    ops.append({"op": "punct_insert" if is_punct else "insert", "text": b_chunk})
            elif tag == "replace":
                if a_chunk:
                    ops.append({"op": "delete", "text": a_chunk})
                if b_chunk:
                    is_punct = all(ch in ",.;:!?-—" for ch in b_chunk.strip()) and bool(b_chunk.strip())
                    ops.append({"op": "punct_insert" if is_punct else "insert", "text": b_chunk})

    if suffix:
        ops.append({"op": "equal", "text": suffix})
    return ops


@dataclass
class GrammarFinding:
    id: str
    category: FindingCategory
    color: str
    rule_id: str
    message: str
    start: int
    end: int
    original: str
    replacements: list[str] = field(default_factory=list)
    severity: Literal["error", "warning", "info"] = "warning"
    ui_group: UiGroup = "grammar"
    card_title: str = "Improve your text"
    sentence_start: int = 0
    sentence_end: int = 0
    sentence_text: str = ""
    diff_ops: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "color": self.color,
            "rule_id": self.rule_id,
            "message": self.message,
            "start": self.start,
            "end": self.end,
            "original": self.original,
            "replacements": self.replacements,
            "severity": self.severity,
            "ui_group": self.ui_group,
            "card_title": self.card_title,
            "sentence_start": self.sentence_start,
            "sentence_end": self.sentence_end,
            "sentence_text": self.sentence_text,
            "diff_ops": self.diff_ops,
        }


class GrammarEngine:
    """100% deterministic, zero-AI US/UK grammar, spelling, style, and dialect engine."""

    def __init__(
        self,
        db: JunoDatabase | None = None,
        dictionary: OfflineDictionary | None = None,
    ) -> None:
        self.db = db
        self.dictionary = dictionary
        self.pos_tagger = _POS_TAGGER

    def _personal_words(self) -> set[str]:
        if self.db is None:
            return set()
        return self.db.get_personal_dictionary_words()

    def list_dictionary(self) -> list[dict[str, Any]]:
        if self.db is None:
            return []
        return self.db.list_personal_dictionary()

    def add_dictionary_word(self, word: str, notes: str = "") -> dict[str, Any]:
        if self.db is None:
            raise RuntimeError("Personal dictionary requires a SQLite database instance.")
        return self.db.add_personal_dictionary_word(word, notes=notes)

    def remove_dictionary_word(self, word: str) -> bool:
        if self.db is None:
            return False
        return self.db.delete_personal_dictionary_word(word)

    @staticmethod
    def _needs_an(next_word: str) -> bool:
        low = next_word.lower()
        if low in _AN_EXCEPTIONS:
            return True
        if low in _A_EXCEPTIONS_EXACT:
            return False
        if any(low.startswith(pref) for pref in _A_EXCEPTIONS_PREFIXES):
            return False
        return low[:1] in {"a", "e", "i", "o", "u"}

    def check(
        self,
        text: str,
        *,
        dialect: DialectCode | str = "en-US",
        register: RegisterCode = "formal",
        lang: GrammarLangCode | str = "en",
    ) -> dict[str, Any]:
        """Analyze `text` deterministically and return categorized findings + readability.

        Supports English (`en` with `en-US`/`en-GB` dialects) plus 5 deterministic 0-AI
        languages (`tl`, `hil`, `es`, `fr`, `ja`) via `grammar_multilang.py`.
        """
        lang_norm = (lang or "en").strip().lower()
        # Convenience: allow callers passing a multilang code in `dialect` directly
        if lang_norm == "en" and isinstance(dialect, str) and dialect.strip().lower() in MULTILANG_CODES:
            lang_norm = dialect.strip().lower()
        if lang_norm not in ("en", *MULTILANG_CODES):
            raise ValueError(f"Unsupported language '{lang}'. Expected 'en' or one of {MULTILANG_CODES}.")
        if lang_norm == "en" and dialect not in ("en-US", "en-GB"):
            raise ValueError("Dialect must be 'en-US' or 'en-GB'.")
        if register not in ("formal", "casual"):
            raise ValueError("Register must be 'formal' or 'casual'.")

        src = text or ""
        utf16_map = _build_utf16_offset_map(src)
        sentence_index = _SentenceIndex(src)
        personal_words = self._personal_words()
        findings: list[GrammarFinding] = []
        covered_spans: list[tuple[int, int]] = []
        sugg_cache: dict[str, list[str]] = {}
        seq = 0

        def _cached_suggest(word_low: str) -> list[str]:
            if word_low not in sugg_cache:
                sugg_cache[word_low] = _suggest_spelling(word_low, dialect if dialect in ("en-US", "en-GB") else "en-US", personal_words)
            return sugg_cache[word_low]

        def _add(
            category: FindingCategory,
            rule_id: str,
            message: str,
            start: int,
            end: int,
            replacements: list[str],
            severity: Literal["error", "warning", "info"] = "warning",
            ui_group: UiGroup | None = None,
            card_title: str | None = None,
        ) -> None:
            nonlocal seq
            seq += 1
            resolved_group: UiGroup = ui_group or (
                "grammar"
                if category in ("spelling", "grammar")
                else ("dialect" if category == "dialect" else "clarity")
            )
            resolved_title = card_title or (
                "Correct spelling"
                if category == "spelling"
                else (
                    "Fix grammar"
                    if category == "grammar"
                    else (
                        "Convert dialect"
                        if category == "dialect"
                        else ("Improve delivery" if resolved_group == "delivery" else "Improve your text")
                    )
                )
            )
            s_start, s_end = sentence_index.bounds_for(start, end)
            first_repl = replacements[0] if replacements else None
            diff_ops = _build_sentence_diff_ops(src, s_start, s_end, start, end, first_repl)
            findings.append(
                GrammarFinding(
                    id=f"f{seq}",
                    category=category,
                    color=CATEGORY_COLORS[category],
                    rule_id=rule_id,
                    message=message,
                    start=utf16_map[start],
                    end=utf16_map[end],
                    original=src[start:end],
                    replacements=replacements,
                    severity=severity,
                    ui_group=resolved_group,
                    card_title=resolved_title,
                    sentence_start=utf16_map[s_start],
                    sentence_end=utf16_map[s_end],
                    sentence_text=src[s_start:s_end],
                    diff_ops=diff_ops,
                )
            )

        # Non-English deterministic 0-AI dispatch (`tl`, `hil`, `es`, `fr`, `ja`)
        if lang_norm in MULTILANG_CODES:
            for ml_hit in check_multilang(src, lang_norm):
                _add(
                    ml_hit.category,
                    ml_hit.rule_id,
                    ml_hit.message,
                    ml_hit.start,
                    ml_hit.end,
                    list(ml_hit.replacements),
                    severity=ml_hit.severity,
                    card_title=ml_hit.card_title,
                )
            findings.sort(key=lambda f: (f.start, f.end, f.category))
            counts: dict[str, int] = {
                "spelling": sum(1 for f in findings if f.category == "spelling"),
                "grammar": sum(1 for f in findings if f.category == "grammar"),
                "style": sum(1 for f in findings if f.category == "style"),
                "dialect": sum(1 for f in findings if f.category == "dialect"),
                "total": len(findings),
            }
            group_counts: dict[str, int] = {
                "all": len(findings),
                "grammar": sum(1 for f in findings if f.ui_group == "grammar"),
                "clarity": sum(1 for f in findings if f.ui_group == "clarity"),
                "delivery": sum(1 for f in findings if f.ui_group == "delivery"),
                "dialect": sum(1 for f in findings if f.ui_group == "dialect"),
            }
            return {
                "dialect": dialect,
                "lang": lang_norm,
                "register": register,
                "findings": [f.to_dict() for f in findings],
                "counts": counts,
                "group_counts": group_counts,
                "readability": compute_readability(src),
                "used_ai": False,
            }

        # --------------------------------------------------------------
        # 1. Grammar & Punctuation Rules (Blue)
        # --------------------------------------------------------------
        # Repeated consecutive words (e.g. "the the")
        for m in re.finditer(r"\b([A-Za-z]+)\s+\1\b", src, re.IGNORECASE):
            _add(
                "grammar",
                "gram_repeated_word",
                f"Repeated word '{m.group(1)}'.",
                m.start(),
                m.end(),
                [m.group(1)],
                severity="error",
            )
            covered_spans.append((m.start(), m.end()))

        # Article agreement (`a` vs `an`)
        for m in re.finditer(r"\b(a|an)\s+([A-Za-z][A-Za-z'-]*)\b", src, re.IGNORECASE):
            art = m.group(1)
            nxt = m.group(2)
            want_an = self._needs_an(nxt)
            if art.lower() == "a" and want_an:
                fixed = _match_casing(art, "an") + " " + nxt
                _add(
                    "grammar",
                    "gram_article_an",
                    f"Use 'an' before vowel sound '{nxt}'.",
                    m.start(),
                    m.end(),
                    [fixed],
                    severity="error",
                )
            elif art.lower() == "an" and not want_an:
                fixed = _match_casing(art, "a") + " " + nxt
                _add(
                    "grammar",
                    "gram_article_a",
                    f"Use 'a' before consonant sound '{nxt}'.",
                    m.start(),
                    m.end(),
                    [fixed],
                    severity="error",
                )

        # Phrase-level grammar rules
        for pattern, msg, repl_tmpl, rule_id in _GRAMMAR_PHRASE_RULES:
            for m in pattern.finditer(src):
                if rule_id == "gram_aux_past":
                    aux = m.group(1)
                    base = _AUX_PAST_BASE.get(m.group(2).lower(), m.group(2).lower())
                    repls = [f"{aux} {base}"]
                elif "{0}" in repl_tmpl:
                    repls = [_match_casing(m.group(0), repl_tmpl.format(m.group(1)))]
                else:
                    repls = [_match_casing(m.group(0), repl_tmpl)]
                _add("grammar", rule_id, msg, m.start(), m.end(), repls, severity="error")
                covered_spans.append((m.start(), m.end()))

        # Deterministic HMM + Viterbi POS-backed grammar rules
        # (SVA across prepositional phrases, tense consistency, comma splices, contextual homophones)
        for hit in analyze_pos_grammar(src, self.pos_tagger):
            if any(s <= hit.start and hit.end <= e for s, e in covered_spans):
                continue
            sev: Literal["error", "warning", "info"] = (
                "warning" if hit.severity == "warning" else "error"
            )
            _add(
                "grammar",
                hit.rule_id,
                hit.message,
                hit.start,
                hit.end,
                list(hit.replacements),
                severity=sev,
            )
            covered_spans.append((hit.start, hit.end))

        # Missing `as` in `as well as` (e.g. "As well providing..." -> "As well as providing...")
        for m in re.finditer(r"\b(as well)\s+(?!as\b)([a-z]+ing)\b", src, re.IGNORECASE):
            repl = f"{_match_casing(m.group(1), 'as well as')} {m.group(2)}"
            _add(
                "grammar",
                "gram_as_well_as",
                "Missing 'as' — use 'as well as'.",
                m.start(),
                m.end(),
                [repl],
                severity="error",
            )
            covered_spans.append((m.start(), m.end()))

        # Unexpected mid-sentence capitalization after a comma (e.g., ", The sessions" -> ", the sessions")
        for m in _MID_SENTENCE_CAP_RE.finditer(src):
            cap_word = m.group(1)
            w_start, w_end = m.start(1), m.end(1)
            _add(
                "grammar",
                "gram_mid_sentence_cap",
                f"Unexpected capitalization of '{cap_word}' after a comma.",
                w_start,
                w_end,
                [cap_word.lower()],
                severity="warning",
                card_title="Fix capitalization",
            )
            covered_spans.append((w_start, w_end))

        # Standalone lowercase 'i'
        for m in re.finditer(r"(?<![A-Za-z0-9'])i(?![A-Za-z0-9'])", src):
            _add(
                "grammar",
                "gram_lowercase_i",
                "Capitalize the pronoun 'I'.",
                m.start(),
                m.end(),
                ["I"],
                severity="error",
            )

        # Sentence-initial lowercase letter (linear-time, no ReDoS across blank lines)
        for m in re.finditer(r"(?:^|[.!?][ \t]+|\n[ \t]*)([a-z][a-z'-]*)", src):
            word = m.group(1)
            w_start, w_end = m.start(1), m.end(1)
            if word != "i" and word.lower() not in _LOWERCASE_ACRONYMS:
                _add(
                    "grammar",
                    "gram_sentence_cap",
                    "Start sentences with a capital letter.",
                    w_start,
                    w_end,
                    [word[0].upper() + word[1:]],
                    severity="warning",
                )

        # Double spaces (anchored to start of run)
        for m in re.finditer(r"(?<=[^\s]) {2,}(?=[^\s])", src):
            _add(
                "grammar",
                "gram_double_space",
                "Extra consecutive space.",
                m.start(),
                m.end(),
                [" "],
                severity="info",
            )

        # Space before punctuation (anchored so long space runs stay O(N))
        for m in re.finditer(r"(?<![ ]) +([,.;:!?])", src):
            _add(
                "grammar",
                "gram_space_before_punct",
                f"Remove space before '{m.group(1)}'.",
                m.start(),
                m.end(),
                [m.group(1)],
                severity="warning",
            )

        # Missing space after comma/semicolon/colon between letters
        for m in re.finditer(r"([,;:])([A-Za-z])", src):
            _add(
                "grammar",
                "gram_space_after_punct",
                f"Add a space after '{m.group(1)}'.",
                m.start(),
                m.end(),
                [f"{m.group(1)} {m.group(2)}"],
                severity="warning",
            )

        # Oxford (serial) comma check for 3+ item lists (standard in en-US, clarity option in en-GB)
        for m in _OXFORD_LIST_RE.finditer(src):
            item2, conj = m.group(2), m.group(3)
            # Only highlight the `item2 and` span so the diff shows `item2[,] and` cleanly
            span_start = m.start(2)
            span_end = m.end(3)
            _add(
                "grammar",
                "gram_oxford_comma",
                f"Consider adding a serial (Oxford) comma after '{item2}'.",
                span_start,
                span_end,
                [f"{item2}, {conj}"],
                severity="info",
                ui_group="clarity",
                card_title="Improve your text",
            )

        # --------------------------------------------------------------
        # 2. Style, Clarity & Delivery Rules (Purple)
        # --------------------------------------------------------------
        for pattern, msg, repl, rule_id in _STYLE_PHRASE_RULES:
            for m in pattern.finditer(src):
                resolved_repl = _match_casing(m.group(0), repl)
                if dialect == "en-GB" and resolved_repl.lower() in _US_TO_UK:
                    resolved_repl = _match_casing(resolved_repl, _US_TO_UK[resolved_repl.lower()])
                _add(
                    "style",
                    rule_id,
                    msg,
                    m.start(),
                    m.end(),
                    [resolved_repl],
                    severity="info",
                    ui_group="clarity",
                    card_title="Improve your text",
                )

        for pattern, msg, repl, rule_id in _DELIVERY_PHRASE_RULES:
            if register == "casual" and rule_id.startswith("delivery_informal_"):
                continue
            for m in pattern.finditer(src):
                _add(
                    "style",
                    rule_id,
                    msg,
                    m.start(),
                    m.end(),
                    [_match_casing(m.group(0), repl)],
                    severity="info",
                    ui_group="delivery",
                    card_title="Improve delivery",
                )
                covered_spans.append((m.start(), m.end()))

        # Passive voice detection (`be` + past participle, excluding common predicate adjectives)
        for m in re.finditer(
            r"\b(am|is|are|was|were|be|been|being)\s+([a-z]+ed|written|spoken|taken|given|made|built|done|seen|chosen|driven|eaten|shown|sent|held|kept|sold|told|caught|taught|brought|bought|found|heard|left|paid|put|read|run|set)\b",
            src,
            re.IGNORECASE,
        ):
            part = m.group(2).lower()
            if part in _PASSIVE_ADJECTIVE_EXCLUSIONS:
                continue
            _add(
                "style",
                "style_passive_voice",
                "Passive voice detected — consider rewriting in active voice for clarity.",
                m.start(),
                m.end(),
                [],
                severity="info",
            )

        # Long sentence clarity warning (> 32 words)
        cursor = 0
        for raw_sent in _SENTENCE_SPLIT_RE.split(src):
            idx = src.find(raw_sent, cursor)
            if idx == -1:
                continue
            cursor = idx + len(raw_sent)
            sent_words = _WORD_TOKEN_RE.findall(raw_sent)
            if len(sent_words) > 32:
                _add(
                    "style",
                    "style_long_sentence",
                    f"Long sentence ({len(sent_words)} words) — consider splitting for readability.",
                    idx,
                    idx + len(raw_sent),
                    [],
                    severity="info",
                )

        # --------------------------------------------------------------
        # 3. US <-> UK Dialect (Teal) & Spelling (Red) per Word Token
        # --------------------------------------------------------------
        sentence_starts = _find_sentence_starts(src)

        # Merge covered_spans into sorted disjoint intervals for O(log F) membership checks
        merged_starts: list[int] = []
        merged_ends: list[int] = []
        if covered_spans:
            for cs, ce in sorted(covered_spans):
                if merged_ends and cs <= merged_ends[-1]:
                    if ce > merged_ends[-1]:
                        merged_ends[-1] = ce
                else:
                    merged_starts.append(cs)
                    merged_ends.append(ce)

        dialect_map = _UK_TO_US if dialect == "en-US" else _US_TO_UK
        other_label = "British" if dialect == "en-US" else "American"
        target_label = "American (en-US)" if dialect == "en-US" else "British (en-GB)"

        for m in _WORD_TOKEN_RE.finditer(src):
            word = m.group(0)
            low = word.lower()
            w_start, w_end = m.start(), m.end()

            # Skip if already flagged by an overlapping grammar rule (O(log F) via bisect)
            if merged_starts:
                c_idx = bisect.bisect_right(merged_starts, w_start) - 1
                if c_idx >= 0 and w_end <= merged_ends[c_idx]:
                    continue

            # Lowercase / mixed-case tech acronyms (`ai`, `vr`, `ar`, `ui`, `ux`, `api`, `sql`, `pdf`, `cpu`, `gpu`, `ram`)
            # Flag as capitalization (`AI`, `VR`, ...) instead of unknown spelling!
            if low in _LOWERCASE_ACRONYMS and word != _LOWERCASE_ACRONYMS[low] and low not in personal_words:
                want_acr = _LOWERCASE_ACRONYMS[low]
                _add(
                    "grammar",
                    "gram_acronym_cap",
                    f"Capitalize the acronym '{want_acr}'.",
                    w_start,
                    w_end,
                    [want_acr],
                    severity="warning",
                    card_title="Fix capitalization",
                )
                continue

            # Explicit high-frequency typos (Red)
            if low in COMMON_TYPOS and COMMON_TYPOS[low] and low not in personal_words:
                suggs = [_match_casing(word, s) for s in _cached_suggest(low)]
                _add(
                    "spelling",
                    "spell_typo",
                    f"Possible misspelling '{word}'.",
                    w_start,
                    w_end,
                    suggs,
                    severity="error",
                )
                continue

            # Skip ALL-CAPS acronyms (e.g. SQL, VRAM, API, ZIP) and mid-sentence proper nouns (e.g. Pearl Harbor, Mr. Gray)
            if word.isupper() and len(word) <= 6:
                continue
            if word[0].isupper() and w_start not in sentence_starts:
                continue
            # Skip lowercase suffix attached to a TitleCase hyphenated proper noun (e.g. "Tibo-oc", "Al-kindi")
            if _is_hyphenated_proper_suffix(src, w_start):
                continue
            # Skip sentence-initial hyphenated proper noun head (e.g. "Tibo-oc is...") when not a common typo
            if (
                word[0].isupper()
                and w_start in sentence_starts
                and w_end + 1 < len(src)
                and src[w_end] == "-"
                and src[w_end + 1].isalpha()
                and not _is_known_word(low, personal_words)
            ):
                continue
            # Skip sentence-initial capitalized proper names followed by another TitleCase word or initial (e.g. "Paul Felippe", "Paul J. Smith")
            if (
                word[0].isupper()
                and w_start in sentence_starts
                and _SENTENCE_START_PROPER_FOLLOW_RE.match(src[w_end : w_end + 32])
            ):
                continue

            # Dialect mismatch check (Teal)
            if low in dialect_map and low not in personal_words:
                replacement = _match_casing(word, dialect_map[low])
                _add(
                    "dialect",
                    f"dialect_{dialect.lower().replace('-', '_')}",
                    f"{other_label} spelling '{word}' — {target_label} prefers '{replacement}'.",
                    w_start,
                    w_end,
                    [replacement],
                    severity="info",
                )
                continue

            # Unknown word spelling check (Red)
            if not _is_known_word(low, personal_words):
                if low in _INFORMAL_COLLOQUIALISMS:
                    if register == "casual":
                        continue
                    plain = _INFORMAL_COLLOQUIALISMS[low]
                    _add(
                        "style",
                        "style_informal_colloquial",
                        f"Informal contraction '{word}' — consider '{plain}' in formal writing.",
                        w_start,
                        w_end,
                        [_match_casing(word, plain)],
                        severity="info",
                        ui_group="delivery",
                        card_title="Improve delivery",
                    )
                    continue
                suggs = [_match_casing(word, s) for s in _cached_suggest(low)]
                _add(
                    "spelling",
                    "spell_unknown",
                    f"Unknown spelling '{word}'.",
                    w_start,
                    w_end,
                    suggs,
                    severity="error",
                )

        findings.sort(key=lambda f: (f.start, f.end, f.category))
        counts: dict[str, int] = {
            "spelling": sum(1 for f in findings if f.category == "spelling"),
            "grammar": sum(1 for f in findings if f.category == "grammar"),
            "style": sum(1 for f in findings if f.category == "style"),
            "dialect": sum(1 for f in findings if f.category == "dialect"),
            "total": len(findings),
        }
        group_counts: dict[str, int] = {
            "all": len(findings),
            "grammar": sum(1 for f in findings if f.ui_group == "grammar"),
            "clarity": sum(1 for f in findings if f.ui_group == "clarity"),
            "delivery": sum(1 for f in findings if f.ui_group == "delivery"),
            "dialect": sum(1 for f in findings if f.ui_group == "dialect"),
        }

        return {
            "dialect": dialect,
            "lang": "en",
            "register": register,
            "findings": [f.to_dict() for f in findings],
            "counts": counts,
            "group_counts": group_counts,
            "readability": compute_readability(src),
            "used_ai": False,
        }

    def convert_dialect(self, text: str, *, target_dialect: DialectCode) -> dict[str, Any]:
        """1-click deterministic conversion between American (`en-US`) and British (`en-GB`)."""
        if target_dialect not in ("en-US", "en-GB"):
            raise ValueError("Target dialect must be 'en-US' or 'en-GB'.")

        src = text or ""
        utf16_map = _build_utf16_offset_map(src)
        sentence_index = _SentenceIndex(src)
        personal_words = self._personal_words()
        dialect_map = _UK_TO_US if target_dialect == "en-US" else _US_TO_UK
        sentence_starts = _find_sentence_starts(src)
        changes: list[dict[str, Any]] = []

        def _replace(match: re.Match[str]) -> str:
            word = match.group(0)
            low = word.lower()
            if word.isupper() and len(word) <= 6:
                return word
            if word[0].isupper() and match.start() not in sentence_starts:
                return word
            if low in dialect_map and low not in personal_words:
                converted = _match_casing(word, dialect_map[low])
                changes.append(
                    {
                        "original": word,
                        "converted": converted,
                        "start": utf16_map[match.start()],
                        "end": utf16_map[match.end()],
                    }
                )
                return converted
            return word

        converted_text = _WORD_TOKEN_RE.sub(_replace, src)
        return {
            "target_dialect": target_dialect,
            "converted_text": converted_text,
            "changes": changes,
            "change_count": len(changes),
            "used_ai": False,
        }
