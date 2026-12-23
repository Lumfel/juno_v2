"""Broad Offline English Word-Frequency Vocabulary & Irregular Forms (0 AI).

Backs Juno's SymSpell delete-index spellchecker and HMM/Viterbi POS tagger so common everyday,
academic, technical, and literary English words are never falsely flagged as misspellings.
"""

from __future__ import annotations

# High-frequency everyday, function, academic, technical & literary English words (whitespace-separated)
# Combined with dictionary_lexicon.py + automatic morphological inflections, this yields 15,000+ valid surface forms.
CORE_ENGLISH_WORDS_TEXT = """
a about above abroad absence absolute absolutely absorb abstract abuse academic accent accept acceptable acceptance
access accessible accident accommodate accompany accomplish accordance account accountability accounting accuracy
accurate accurately accuse achieve achievement acid acknowledge acquire acquisition across act action active actively
activity actor actress actual actually adapt adaptation add addition additional additionally address adequate adjust
adjustment administration administrative admire admission admit adopt adult advance advanced advantage adventure
advertising advice advise adviser advocate affair affect afford afraid african after afternoon again against age
agency agenda agent aggressive ago agree agreement agricultural agriculture ahead aid aide aim air aircraft airline
airport alarm album alcohol alive all alliance allow ally almost alone along alongside already also alter alternative
although always amazing ambition ambitious amend amendment american amid among amount analysis analyst analyze
ancient and anger angle angry animal anniversary announce announcement annual annually another answer anticipate
anxiety anxious any anybody anymore anyone anything anyway anywhere apart apartment apparent apparently appeal
appear appearance apple application apply appoint appointment appreciate appreciation approach appropriate approval
approve approximately april architect architecture archive area argue argument arise arm armed army around arrange
arrangement array arrest arrival arrive art article artist artistic as ash aside ask asleep aspect assault assert
assess assessment asset assign assignment assist assistance assistant associate association assume assumption assure
at athlete athletic atmosphere attach attachment attack attempt attend attention attitude attorney attract attraction
attractive attribute auction audience audio audit august aunt author authority auto automatic automatically autumn
available average avoid award aware awareness away awful axis
baby back background backup bad badly bag bake balance ball ballet balloon ban band bank banker banking bar bare
barely barrel barrier base baseball basic basically basis basket basketball bath bathroom battery battle bay be beach
beam bean bear beard beast beat beautiful beauty because become bed bedroom bee beef beer before begin beginning
behalf behave behavior behind being belief believe bell belong below belt bench bend beneath benefit beside besides
best bet better between beyond bias bible bicycle bid big bike bill billion bind biology bird birth birthday bit bite
bitter black blade blame blank blanket blast blend bless blind block blog blood bloom blow blue board boat body boil
bold bolt bomb bond bone bonus book boom boost boot border bore boring born borrow boss both bother bottle bottom
bounce bound boundary bow bowl box boy boyfriend brain branch brand brave bread break breakfast breast breath breathe
breed breeze brick bridge brief briefly bright brilliant bring broad broadcast broken broker bronze brother brown brush
bubble buck bucket budget buffer bug build builder building bulb bulk bull bullet bunch bundle burden bureau burn
burst bury bus bush business busy but butter button buy buyer by bye
cabin cabinet cable cafe cage cake calculate calculation calendar calf call calm camera camp campaign campus can canal
cancel cancer candidate candle candy canvas cap capability capable capacity cape capital captain capture car carbon
card care career careful carefully cargo carpet carrier carrot carry cart cartoon carve case cash cast castle casual
cat catalog catch category cattle cause cave cease ceiling celebrate celebration cell cellular cement cemetery center
central century ceramic cereal ceremony certain certainly chain chair chairman challenge chamber champion championship
chance change channel chaos chapter character characteristic characterize charge charity charm chart charter chase
cheap cheat check cheek cheer cheese chef chemical chemistry chest chew chicken chief child childhood chill chin chip
chocolate choice choir choke choose chop chord chorus chronic chunk church cigar cigarette cinema circle circuit
circumstance cite citizen city civil civilian civilization claim clap clarify clarity clash class classic classical
classify classroom clause clay clean clear clearly clerk clever click client cliff climate climb clinic clinical clip
clock close closely closer closest closet cloth clothes clothing cloud club clue cluster coach coal coast coastal coat
code coffee cognitive coin coincide cold collapse collar colleague collect collection collective collector college
colonial colony color colorful column combination combine come comedy comfort comfortable command commander comment
commercial commission commit commitment committee common commonly communicate communication community compact company
comparable compare comparison compass compel compensate compete competition competitive competitor compile complain
complaint complement complete completely complex complexity compliance complicate complicated component compose composer
composition compound comprehensive compress comprise compromise computer compute conceal concentrate concentration
concept conception concern concerned concert conclude conclusion concrete condemn condition conduct conference confess
confidence confident confirm conflict confront confuse confusion congress connect connection conscious consciousness
consensus consent consequence conservative consider considerable consideration consist consistent constant constantly
constitute constitution construct construction consult consultant consume consumer consumption contact contain container
contemporary contend content contest context continue continued continuous contract contrast contribute contribution
control controversial controversy convenience convenient convention conventional conversation convert convey convince
cook cookie cool cooperate cooperation coordinate cope copy copyright cord core corn corner corporate corporation
correct correctly correlation correspond corridor cost costume cottage cotton couch could council counsel counselor
count counter country county couple courage course court cousin cover coverage cow crack craft crash crawl crazy cream
create creation creative creativity creature credit creek crew cricket crime criminal crisis crisp criteria critic
critical criticism criticize crop cross crowd crucial crude cruel cruise crush cry crystal cube cue cultural culture
cup cupboard cure curiosity curious curl currency current currently curriculum curtain curve cushion custom customer
cut cute cycle
dad daily dairy dam damage damp dance dancer danger dangerous dare dark darkness data database date daughter dawn day
dead deadline deadly deal dealer dear death debate debt decade decay december decent decide decision deck declare
decline decorate decrease dedicate deep deeply deer defeat defend defender defense defensive deficit define definitely
definition degree delay delegate delete deliberate delicate delight deliver delivery demand democracy democrat
democratic demonstrate demonstration denial dense density dental deny depart department departure depend dependent
depict deploy deposit depressed depression depth deputy derive descend describe description desert deserve design
designer desire desk desperate despite dessert destination destroy destruction detail detailed detect detective
determination determine develop developer development device devil devote diabetes diagnose diagnosis diagram dialect
dialogue diamond diary dictate dictionary die diet differ difference different differently difficult difficulty dig
digital dignity dilemma dimension diminish dine dinner dip diplomat direct direction directly director dirt dirty
disability disable disabled disagree disappear disappoint disaster disc discipline disclose discount discourage
discourse discover discovery discriminate discrimination discuss discussion disease dish disk dismiss disorder display
dispute dissolve distance distant distinct distinction distinguish distort distract distribute distribution district
disturb diverse diversity divide dividend divine division divorce do dock doctor doctrine document documentary dog doll
dollar domain domestic dominant dominate donate donation done donkey donor door dose dot double doubt dough down
downtown dozen draft drag drain drama dramatic dramatically draw drawer drawing dream dress drift drill drink drive
driver drop drought drown drug drum drunk dry duck due dull dumb dump during dusk dust duty dwarf dwell dynamic
each eager ear early earn earnings earth earthquake ease easily east eastern easy eat echo economic economics economist
economy edge edit edition editor educate education educational educator effect effective effectively efficiency
efficient effort egg eight eighteen eighth eighty either elaborate elbow elder elderly elect election electric
electrical electricity electronic elegance elegant element elementary elephant elevate elevator eleven eliminate elite
else elsewhere email embark embarrass embassy embed embrace emerge emergency emission emit emotion emotional emphasis
emphasize empire employ employee employer employment empty enable encounter encourage end endless endorse endure enemy
energy enforce engage engagement engine engineer engineering enhance enjoy enormous enough ensure enter enterprise
entertainment enthusiasm enthusiastic entire entirely entitle entity entrance entry envelope environment environmental
envy episode equal equality equally equation equip equipment equity equivalent era erase erect error escape especially
essay essence essential essentially establish establishment estate estimate eternal ethic ethical ethnic evaluate
evaluation even evening event eventually ever every everybody everyday everyone everything everywhere evidence evident
evil evolution evolve exact exactly exaggerate exam examination examine example exceed excellent except exception
excess excessive exchange excite excited excitement exciting exclude exclusive excuse execute execution executive
exercise exhaust exhibit exhibition exist existence existing exit exotic expand expansion expect expectation expense
expensive experience experiment experimental expert expertise explain explanation explicit explode exploit exploration
explore explosion export expose exposure express expression extend extension extensive extent external extra extract
extraordinary extreme extremely eye eyebrow
fabric face facility fact factor factory faculty fade fail failure faint fair fairly faith faithful fall false fame
familiar family famous fan fancy fantastic fantasy far fare farm farmer fashion fast fat fatal fate father fatigue
fault favor favorable favorite fear feast feather feature february federal fee feed feedback feel feeling fellow female
fence festival fetch fever few fiber fiction field fierce fifteen fifth fifty fight fighter figure file fill film
filter final finally finance financial find finding fine finger finish fire firm firmly first fiscal fish fist fit
five fix fixed flag flame flash flat flavor flaw flee fleet flesh flexibility flexible flight flip float flock flood
floor flour flow flower fluid flush fly foam focus fog fold folk follow following fond food fool foot football
for forbid force forecast foreign forest forever forget forgive fork form formal format formation former formula
forth fortune forty forum forward fossil foster found foundation founder fountain four fourteen fourth fox fraction
fragile fragment frame framework frank frankly fraud free freedom freeze freight french frequency frequent frequently
fresh friday fridge friend friendly friendship fright frighten frog from front frost frown frozen fruit frustrate
frustration fry fuel fulfill full fully fun function functional fund fundamental funding funeral funny fur furious
furniture furthermore fury fuse fusion future
gain galaxy gallery gallon gamble game gang gap garage garbage garden garlic gas gasoline gate gather gauge gay gaze
gear gender gene general generally generate generation generous genetic genius gentle gently genuine geography geology
geometry gesture get ghost giant gift gifted girl girlfriend give given glad glance glass gleam glide glimpse global
globe gloom gloomy glory gloss glove glow glue go goal goat god gold golden golf gone good goodbye goods gorgeous
gospel gossip govern government governor grab grace graceful grade gradual gradually graduate grain gram grammar grand
grandfather grandmother grant grape graph grasp grass grateful grave gravity gray great greatly green greet grey
grief grill grim grin grind grip grocery groom gross ground group grow growth guarantee guard guess guest guidance
guide guideline guilt guilty guitar gulf gun gut guy gym
habit habitat hair half hall halt ham hammer hand handful handle hang happen happily happiness happy harbor hard hardly
hardware harm harmful harmony harsh harvest haste hasty hat hate hatred haul have haven hay hazard he head headache
headline headquarters heal health healthy heap hear hearing heart heat heaven heavily heavy heel height heir helicopter
hell hello helmet help helpful hence her herb herd here heritage hero heroic hesitate hey hi hidden hide high
highlight highly highway hike hill him himself hint hip hire his historian historic historical history hit hive hobby
hockey hold holder hole holiday hollow holy home homeless homework honest honesty honey honor hook hope hopeful
hopefully horizon horizontal horn horror horse hospital host hostage hostile hot hotel hour house household housing how
however hug huge human humanity humble humor hundred hunger hungry hunt hunter hurry hurt husband hut hybrid
ice icon idea ideal identical identify identity ideology idiom idle if ignore ill illegal illness illustrate image
imagination imagine imitate immediate immediately immense immigrant immigration immune impact impair impart impatient
implement implication imply import importance important impose impossible impress impression impressive improve
improvement impulse in inability inadequate incentive incident include including income incorporate increase increased
increasingly incredible indeed independence independent index indicate indication indicator indigenous individual indoor
induce industrial industry inevitable inevitably infant infect infection infer inference inflation influence inform
informal information infrastructure ingredient inhabit inherent inherit initial initially initiate initiative inject
injure injury ink inland inn inner innocent innovation innovative input inquire inquiry insect insert inside insight
insist inspect inspection inspector inspiration inspire install installation instance instant instantly instead instinct
institute institution instruct instruction instructor instrument insufficient insult insurance intact integrate
integration integrity intellect intellectual intelligence intelligent intend intense intensity intensive intent intention
interact interaction interest interested interesting interface interfere interior intermediate internal international
internet interpret interpretation interrupt interval intervene intervention interview intimate into introduce
introduction invade invasion invent invention inventory invest investigate investigation investigator investment
investor invisible invitation invite involve involvement iron irony irregular irrelevant island isolate isolation issue
it italic item its itself ivory
jacket jail jam january jar jaw jazz jealous jeans jelly jet jewel jewelry job join joint joke journal journalism
journalist journey joy joyful judge judgment judicial juice juicy july jump junction june jungle junior jury just
justice justify
keen keep kernel kettle key keyboard kick kid kidney kill killer kilogram kilometer kind kindly kindness king kingdom
kiss kit kitchen kite knee kneel knife knight knit knock knot know knowledge known
lab label labor laboratory lace lack ladder lady lake lamb lamp land landing landlord landscape lane language lap laptop
large largely laser last late lately later latest latin latter laugh laughter launch laundry law lawn lawsuit lawyer lay
layer lazy lead leader leadership leading leaf league lean leap learn learning lease least leather leave lecture ledge
ledger left leg legacy legal legend legislation legitimate leisure lemon lend length lens less lesson let letter level
lever liability liable liberal liberty library license lid lie life lifetime lift light lighting lightly lightning like
likely likewise limb lime limit limitation limited line linear linen linger link lion lip liquid list listen listener
literacy literal literally literary literature little live lively liver living load loaf loan lobby local locate
location lock lodge loft log logic logical logo lonely long look loop loose loosen lord lose loss lost lot loud
loudly lounge love lovely lover low lower loyal loyalty luck lucky luggage lumber lump lunch lung luxury lyric
machine machinery mad magazine magic magical magnet magnetic magnitude maid mail main mainly mainstream maintain
maintenance major majority make maker makeup male mall mammal man manage management manager mandate mandatory mango
manipulate manner mansion manual manufacture manuscript many map maple marble march margin marine mark market
marketing marriage married marry marsh mask mass massive master mat match mate material math mathematical mathematics
matrix matter mature maximum may maybe mayor me meadow meal mean meaning meaningful means meanwhile measure
measurement meat mechanic mechanical mechanism medal media medical medication medicine medieval medium meet meeting
melody melt member membership memo memory mental mentally mention menu merchant mercy mere merely merge merit merry
mesh mess message metal metaphor meter method metric metropolitan mexican mice micro microphone microscope microwave
mid middle midnight midst might mighty migrate migration mild mile military milk mill millimeter million mimic mind
mine mineral mingle minimal minimize minimum minister ministry minor minority mint minus minute miracle mirror misery
miss missile missing mission mist mistake mix mixed mixture mobile mode model moderate modern modest modify module
moisture mold molecule mom moment momentum monday money monitor monkey monster month monthly monument mood moon moral
more moreover morning mortal mortgage most mostly motel mother motion motivate motivation motive motor mount mountain
mouse mouth move movement movie much mud mug multiple multiply municipal murder muscle museum mushroom music musical
musician must mutual my myself mystery myth
nail naive naked name nap napkin narrative narrow nasty nation national native natural naturally nature naval navigate
navigation navy near nearby nearly neat necessarily necessary necessity neck need needle negative neglect negotiate
negotiation neighbor neighborhood neither nerve nervous nest net network neutral never nevertheless new newly news
newspaper next nice nicely nickel niece night nightmare nine nineteen ninety ninth no noble nobody nod node noise
noisy nominate nomination none nonetheless noon nor norm normal normally north northern nose not notable note notebook
nothing notice notion noun novel november now nowhere nuclear nucleus nude nuisance number numerous nurse nut nylon
oak oar oat oath obey object objection objective obligation oblige obscure observe observer obsession obstacle obtain
obvious obviously occasion occasional occasionally occupation occupy occur occurrence ocean october odd odds odor of
off offend offense offensive offer office officer official often oh oil okay old olive olympic omit on once one ongoing
onion online only onto open opening openly opera operate operation operator opinion opponent opportunity oppose
opposite opposition optic optimal optimism optimistic option or oral orange orbit orchestra order ordinary organ
organic organism organization organize orient orientation origin original originally ornament orphan other otherwise
ought our ours ourselves out outcome outdoor outer outfit outing outlet outline output outrage outside outstanding oven
over overall overcome overflow overhead overlap overlook overnight overseas oversee overwhelm owe own owner ownership
oxygen
pace pack package packet pad paddle page pain painful paint painter painting pair palace pale palm pan panel panic pant
paper parade paragraph parallel parameter parcel pardon parent park parking parliament part partial partially
participant participate participation particle particular particularly partly partner partnership party pass passage
passenger passing passion passionate passive passport past pasta paste pat patch patent path patience patient patio
patrol patron pattern pause pave paw pay payment pea peace peaceful peach peak peanut pear pearl peasant pebble pedal
peek peel peer pen penalty pencil pending penetrate penguin peninsula penny pension people pepper per perceive percent
percentage perception perfect perfectly perform performance performer perfume perhaps period permanent permission
permit persist persistent person personal personality personally personnel perspective persuade persuasion pest pet
petal petition petrol phase phenomenon philosopher philosophy phone photo photograph photographer phrase physical
physically physician physics piano pick pickle picnic picture pie piece pier pig pigeon pile pill pillar pillow pilot
pin pinch pine pink pint pioneer pipe pit pitch pitcher pity pizza place plain plan plane planet planning plant plastic
plate platform play player playground plea plead pleasant please pleasure pledge plenty plot plow plug plum plumber
plunge plural plus pocket pod poem poet poetic poetry point poison poke polar pole police policy polish polite
political politician politics poll pollute pollution pond pony pool poor pop popular popularity population porch pork
port portable portal portion portrait pose position positive possess possession possibility possible possibly post
poster pot potato potential potentially pottery pouch poultry pound pour poverty powder power powerful practical
practice praise pray prayer preach precede precious precise precisely precision predict prediction prefer preference
prefix pregnant prejudice preliminary premier premise premium prepare prescription presence present presentation
preserve president presidential press pressure presume pretend pretty prevail prevent previous previously prey price
pride priest primarily primary prime primitive prince princess principal principle print printer prior priority prison
prisoner privacy private privilege prize pro probable probably problem procedure proceed process produce producer
product production productive productivity profession professional professor profile profit program progress project
prominent promise promote promotion prompt proof proofread proper properly property proportion proposal propose prose
prosecute prospect prosper protect protection protein protest protocol proud prove provide provider province provision
provoke psychological psychologist psychology pub public publication publicity publicly publish publisher pudding puddle
pull pulse pump pumpkin punch punctual punish punishment pupil puppy purchase pure purple purpose purse pursue
pursuit push put puzzle pyramid
qualify quality quantity quarter quart quartz queen query quest question queue quick quickly quiet quietly quilt quit
quite quiz quote
rabbit race racial rack radar radiation radical radio radius rag rage raid rail railroad rain rainbow raise rake rally
ram ramp ranch random range rank rapid rapidly rare rarely rash rat rate rather rating ratio rational rattle raw ray
razor reach react reaction read reader readily reading ready real realism realistic reality realize really realm rear
reason reasonable rebel rebuild recall receipt receive receiver recent recently reception recipe recipient recite
reckon recognize recommend recommendation reconcile record recorder recover recovery recruit rectangle red redeem
reduce reduction redundant reed reef reel refer reference refine reflect reflection reform refresh refrigerator refuge
refugee refund refusal refuse regard regardless regime region regional register regret regular regularly regulate
regulation rehearse reign reinforce reject relate relation relationship relative relatively relax release relevant
reliability reliable relief relieve religion religious reluctant rely remain remainder remaining remark remarkable
remedy remember remind reminder remote removal remove rename render renew rent repair repeat replace reply report
reporter represent representation representative republic reputation request require requirement rescue research
researcher resemble reservation reserve reservoir reside residence resident residual resign resist resistance resolution
resolve resort resource respect respective respond response responsibility responsible rest restaurant restore restrain
restrict restriction result resume retail retain retire retirement retreat return reveal revenge revenue reverse review
revise revision revive revolution revolutionary reward rhythm rib ribbon rice rich rid riddle ride ridge ridiculous
rifle right rigid rim ring rinse riot rip ripe ripple rise risk risky ritual rival river road roar roast rob robe robot
robust rock rocket rod role roll roman romance romantic roof room root rope rose rot rotate rotation rotten rough
roughly round route routine row royal rub rubber rubbish ruby rude rug ruin rule ruler rumor run runner rural rush
rust
sacred sad saddle sadly sadness safe safely safety sail sailor saint sake salad salary sale salmon salt same sample
sanction sanctuary sand sandwich sane sanity sap satin satisfaction satisfy sauce saucer sausage save saving saw say
scale scan scandal scar scarce scare scarf scatter scenario scene scent schedule scheme scholar scholarship school
science scientific scientist scissors scope score scorn scout scramble scrap scrape scratch scream screen screw
script scroll scrub sculpture sea seal seam search season seat second secondary secret secretary section sector secure
security see seed seek seem segment seize seldom select selection self sell seller senate senator send senior sense
sensible sensitive sensitivity sentence separate separation september sequence serene series serious seriously servant
serve server service session set setting settle settlement seven seventeen seventh seventy several severe sew sex
shade shadow shaft shake shall shallow shame shape share shark sharp sharply shatter shave shawl she shed sheep sheer
sheet shelf shell shelter shepherd sheriff shield shift shine shiny ship shirt shiver shock shoe shoot shop shore
short shortage shortly shot should shoulder shout shove show shower shred shriek shrill shrimp shrink shrug shut
shuttle shy sibling sick side sidewalk siege sigh sight sign signal signature significance significant significantly
silence silent silk silly silver similar similarly simple simplicity simplify simply simulate sin since sincere sing
singer single singular sink sip sir sister sit site situate situation six sixteen sixth sixty size skate skeleton
sketch ski skill skilled skim skin skip skirt skull sky slab slack slam slap slash slate slave sled sleek sleep
sleeve slender slice slide slight slightly slim slip slope slot slow slowly slug slumber slump sly small smart smash
smell smile smoke smooth smoothly smudge snack snail snake snap snare snatch sneak sneeze sniff snow snug so soak
soap soar sob soccer social society sock soda sodium sofa soft soften softly software soil solar soldier sole solely
solid solo solution solve some somebody somehow someone something sometime sometimes somewhat somewhere son song soon
soothe sore sorrow sorry sort soul sound soup sour source south southern sovereign sow space spade span spare spark
sparkle sparrow spatial speak speaker spear special specialist specialize species specific specifically specify specimen
spectacle spectrum speech speed spell spend sphere spice spider spike spill spin spine spiral spirit spiritual spit
spite splash splendid split spoil spoke sponsor spoon sport spot spouse spray spread spring sprinkle sprint sprout
spruce spur spy squad square squash squat squeeze squid squirrel stab stability stable stack stadium staff stage stain
stair stake stale stalk stall stamp stand standard standing staple star stare stark start starve state statement
static station statistical statistics statue status stay steady steak steal steam steel steep steer stem step stereo
stern stew stick sticky stiff still stimulate sting stink stir stitch stock stomach stone stool stoop stop storage
store storm story stout stove straight strain strand strange stranger strap strategy straw strawberry stray streak
stream street strength strengthen stress stretch strict strictly stride strike string strip stripe strive stroke stroll
strong strongly structure struggle stubborn stuck student studio study stuff stumble stump stun stunt stupid sturdy
style stylish subject subjective submit subordinate subscribe subscription subsequent substance substantial substitute
subtle subtract suburb subway succeed success successful successfully such suck sudden suddenly sue suffer sufficient
sugar suggest suggestion suicide suit suitable suite sulfur sum summarize summary summer summit summon sun sunday
sunlight sunny sunrise sunset sunshine super superb superior supermarket supervise supervision supervisor supper
supplement supply support supporter suppose supreme sure surely surface surge surgeon surgery surname surplus surprise
surrender surround survey survival survive survivor suspect suspend suspicion sustain swallow swamp swan swap swarm
sway swear sweat sweater sweep sweet swell swift swim swing switch sword syllable symbol symmetry sympathy symphony
symptom sync synchronize syndrome synonym syntax synthesis synthetic syrup system systematic
table tablet tackle tactic tag tail tailor take tale talent talk tall tame tan tangle tank tap tape target tariff task
taste tattoo tavern tax taxi tea teach teacher team tear tease technical technique technology tedious teen teenager
teeth telephone telescope television tell temper temperature temple temporary tempt ten tenant tend tendency tender
tennis tense tension tent tenth term terminal terminate terrace terrain terrible terrific territory terror test
testimony text textbook texture than thank thanks that the theater theft their theirs them theme themselves then
theology theoretical theory therapy there thereby therefore thermal these they thick thief thigh thin thing think
third thirst thirsty thirteen thirty this thorn thorough thoroughly those though thought thousand thread threat threaten
three threshold thrift thrill thrive throat throne through throughout throw thrust thumb thunder thursday thus tick
ticket tickle tide tidy tie tiger tight tighten tile till tilt timber timbre time timely timetable timid tin tiny tip
tire tired tissue title to toad toast tobacco today toe together toil toilet token tolerate toll tomato tomb tomorrow
ton tone tongue tonight too tool tooth top topic torch torment tornado torrent tortoise toss total totally touch tough
tour tourism tourist tournament toward towards towel tower town toxic toy trace track tract trade trademark tradition
traditional traffic tragedy tragic trail trailer train trainer trait traitor tram tramp tranquil transact transaction
transcript transfer transform transformation transit transition translate translation transmit transparent transport
trap trash trauma travel traveler tray tread treasure treasury treat treatment treaty tree trek tremble tremendous
trench trend trial triangle tribe tribute trick tricky trigger trim trio trip triple triumph trivial troop trophy
tropical trot trouble trough trousers trout truck true truly trumpet trunk trust truth try tub tube tuck tuesday tuft
tug tulip tumble tuna tune tunnel turkey turn turtle tutor twelve twenty twice twig twilight twin twine twinkle twist
two type typical typically tyrant
ugly ultimate ultimately umbrella unable unanimous unaware uncle uncover under undergo undergraduate underground
underlying undermine underneath understand understanding undertake undo uneasy unemployed unemployment unexpected
unfair unfold unfortunate unfortunately unhappy uniform unify union unique unit unite unity universal universe
university unjust unknown unless unlike unlikely unlimited unload unlock unmount unnecessary unpack unpleasant
unprecedented unpredictable unreal unrelated unreliable unsafe unseen unusual unwrap up update upgrade uphold upon
upper upright upset upstairs upstream upward urban urge urgent us usage use used useful useless user usual usually
utility utilize utmost utter
vacant vacation vacuum vague vain valid validate validity valley valuable value valve van vanish vanity vapor variable
variation varied variety various vary vase vast vault vegetable vehicle veil vein velvet vendor venture venue verb
verbal verdict verify verse version versus vertical very vessel vest veteran veto via viable vibrant vibrate vice
victim victory video view viewer vigor vigorous viking villa village villain vine vinegar vineyard vintage violate
violation violence violent violet violin virtual virtually virtue virus visa visible vision visit visitor visual vital
vitamin vivid vocabulary vocal vocation voice void volcano volleyball volt voltage volume voluntary volunteer vote
voter voucher vow vowel voyage vulnerable
wade wafer wage wagon waist wait waiter wake walk wall wallet walnut wander want war ward warehouse warm warmth warn
warning warp warrant warrior wary wash wasp waste watch water waterfall watermark waterproof watt wave wax way we weak
weaken weakness wealth wealthy weapon wear weary weather weave web wedding wedge wednesday weed week weekend weekly
weep weigh weight weird welcome weld welfare well west western wet whale what whatever wheat wheel when whenever
where whereas whereby wherever whether which while whim whine whip whirl whisk whisker whiskey whisper whistle white
who whoever whole wholesale wholly whom whose why wicked wide widely widen widespread widow width wife wild wilderness
wildlife will willing willow win wince winch wind window wine wing wink winner winter wipe wire wisdom wise wish wit
witch with withdraw within without witness witty wizard wobble woke wolf woman wonder wonderful wood wooden wool word
work worker workflow working workout workshop world worldwide worm worn worry worse worship worst worth worthy would
wound wrap wrath wreath wreck wrench wrestle wring wrinkle wrist write writer wrong wrote
yacht yard yarn yawn yeah year yearly yearn yeast yell yellow yes yesterday yet yield yoga yogurt yoke yolk you young
your yours yourself youth
zeal zebra zen zero zest zigzag zinc zip zipper zone zoo zoom
"""

# Common English irregular verbs & plurals -> base lemma (used by both Dictionary lemmatizer and Grammar)
IRREGULAR_LEMMAS: dict[str, str] = {
    # Irregular verbs
    "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "been": "be", "being": "be",
    "had": "have", "has": "have", "having": "have",
    "did": "do", "does": "do", "done": "do", "doing": "do",
    "went": "go", "gone": "go", "goes": "go", "going": "go",
    "ran": "run", "running": "run", "runs": "run",
    "ate": "eat", "eaten": "eat", "eating": "eat",
    "wrote": "write", "written": "write", "writing": "write",
    "read": "read", "reading": "read",
    "saw": "see", "seen": "see", "seeing": "see",
    "came": "come", "coming": "come",
    "took": "take", "taken": "take", "taking": "take",
    "made": "make", "making": "make",
    "gave": "give", "given": "give", "giving": "give",
    "got": "get", "gotten": "get", "getting": "get",
    "knew": "know", "known": "know",
    "thought": "think", "found": "find", "told": "tell", "said": "say",
    "became": "become", "begun": "begin", "began": "begin", "beginning": "begin",
    "broke": "break", "broken": "break", "brought": "bring", "built": "build",
    "bought": "buy", "caught": "catch", "chose": "choose", "chosen": "choose",
    "cut": "cut", "cutting": "cut", "dealt": "deal", "drew": "draw", "drawn": "draw",
    "drank": "drink", "drunk": "drink", "drove": "drive", "driven": "drive", "driving": "drive",
    "fell": "fall", "fallen": "fall", "felt": "feel", "fought": "fight", "flew": "fly", "flown": "fly",
    "forgot": "forget", "forgotten": "forget", "forgave": "forgive", "forgiven": "forgive",
    "froze": "freeze", "frozen": "freeze", "grew": "grow", "grown": "grow",
    "heard": "hear", "held": "hold", "hid": "hide", "hidden": "hide",
    "kept": "keep", "laid": "lay", "led": "lead", "left": "leave", "lent": "lend",
    "lost": "lose", "losing": "lose", "meant": "mean", "met": "meet", "paid": "pay",
    "put": "put", "putting": "put", "rode": "ride", "ridden": "ride", "rang": "ring", "rung": "ring",
    "rose": "rise", "risen": "rise", "sent": "send", "set": "set", "setting": "set",
    "shook": "shake", "shaken": "shake", "shone": "shine", "shot": "shoot", "shown": "show",
    "shut": "shut", "sang": "sing", "sung": "sing", "sank": "sink", "sunk": "sink",
    "sat": "sit", "sitting": "sit", "slept": "sleep", "slid": "slide", "spoke": "speak", "spoken": "speak",
    "spent": "spend", "spun": "spin", "split": "split", "spread": "spread", "stood": "stand",
    "stole": "steal", "stolen": "steal", "stuck": "stick", "struck": "strike", "swore": "swear", "sworn": "swear",
    "swept": "sweep", "swam": "swim", "swum": "swim", "swung": "swing", "taught": "teach",
    "tore": "tear", "torn": "tear", "threw": "throw", "thrown": "throw", "understood": "understand",
    "woke": "wake", "woken": "wake", "wore": "wear", "worn": "wear", "won": "win", "winning": "win",
    # Irregular nouns & adjectives
    "children": "child", "men": "man", "women": "woman", "people": "person",
    "mice": "mouse", "teeth": "tooth", "feet": "foot", "geese": "goose",
    "leaves": "leaf", "knives": "knife", "lives": "life", "wives": "wife", "wolves": "wolf",
    "shelves": "shelf", "halves": "half", "calves": "calf", "loaves": "loaf", "thieves": "thief",
    "analyses": "analysis", "crises": "crisis", "theses": "thesis", "indices": "index", "matrices": "matrix",
    "criteria": "criterion", "phenomena": "phenomenon", "alumni": "alumnus",
    "better": "good", "best": "good", "worse": "bad", "worst": "bad",
    "further": "far", "furthest": "far", "farther": "far", "farthest": "far",
    "less": "little", "least": "little", "more": "much", "most": "much",
}


def build_english_frequency_dict() -> dict[str, int]:
    """Build a ranked English word-frequency dictionary including regular inflections (0 AI)."""
    freq: dict[str, int] = {}
    words = CORE_ENGLISH_WORDS_TEXT.split()
    total = len(words)
    for idx, w in enumerate(words):
        lw = w.strip().lower()
        if not lw:
            continue
        rank_score = max(10, total - idx + 100)
        freq[lw] = max(freq.get(lw, 0), rank_score)

    # Add irregular forms at high frequency
    for form, base in IRREGULAR_LEMMAS.items():
        freq[form] = max(freq.get(form, 0), freq.get(base, 500))

    # Generate regular inflections (-s, -es, -ies, -ed, -ied, -ing, -er, -est, -ly) cleanly
    base_snapshot = list(freq.items())
    for w, sc in base_snapshot:
        if len(w) < 3 or not w.isalpha():
            continue
        inf_sc = max(5, sc // 2)
        # Plurals / 3rd person
        if w.endswith(("s", "x", "z", "ch", "sh")):
            freq.setdefault(w + "es", inf_sc)
        elif w.endswith("y") and len(w) > 3 and w[-2] not in "aeiou":
            freq.setdefault(w[:-1] + "ies", inf_sc)
            freq.setdefault(w[:-1] + "ied", inf_sc)
            freq.setdefault(w[:-1] + "ier", inf_sc)
            freq.setdefault(w[:-1] + "iest", inf_sc)
            freq.setdefault(w[:-1] + "ily", inf_sc)
        else:
            freq.setdefault(w + "s", inf_sc)
        # Past / participle / agentive
        if w.endswith("e"):
            freq.setdefault(w + "d", inf_sc)
            freq.setdefault(w + "r", inf_sc)
            freq.setdefault(w + "st", inf_sc)
            if len(w) > 3 and not w.endswith(("ee", "ye", "oe")):
                freq.setdefault(w[:-1] + "ing", inf_sc)
        else:
            freq.setdefault(w + "ed", inf_sc)
            freq.setdefault(w + "ing", inf_sc)
            freq.setdefault(w + "er", inf_sc)
            freq.setdefault(w + "est", inf_sc)
            # CVC doubling (run -> running, stop -> stopped, plan -> planned)
            if (
                len(w) >= 3
                and w[-1] in "bdfglmnprt"
                and w[-2] in "aeiou"
                and w[-3] not in "aeiou"
            ):
                freq.setdefault(w + w[-1] + "ed", inf_sc)
                freq.setdefault(w + w[-1] + "ing", inf_sc)
                freq.setdefault(w + w[-1] + "er", inf_sc)
        if not w.endswith("ly"):
            freq.setdefault(w + "ly", inf_sc)

    # Academic, scientific, technical & literary supplement
    extra_academic = (
        "empirical", "ecosystem", "ecosystems", "salinity", "biological", "architectural", "durable",
        "biodiversity", "methodology", "quantitative", "qualitative", "hypothesis", "hypotheses",
        "correlation", "algorithmic", "ecological", "geological", "physiological", "chronological",
        "sustainability", "sustainable", "infrastructure", "morphology", "morphological", "syntactic",
        "phonetic", "semantic", "pragmatic", "serendipity", "ephemeral", "melancholy", "eloquent",
        "catalyst", "solitude", "luminescent", "cadence", "nuance", "lucid", "candid", "tenacious",
        "meticulous", "ubiquitous", "altruism", "resilient", "resilience", "coastal", "timber",
        "saline", "microbial", "botanical", "chemical", "physical", "mechanical", "analytical",
        "statistical", "theoretical", "experimental", "observational", "environmental", "structural",
        "computational", "mathematical", "historical", "philosophical", "psychological", "sociological",
        "economical", "technological", "pedagogical", "epidemiological", "archaeological", "geographical",
        "meteorological", "astronomical", "neurological", "immunological", "pharmacological", "toxicological",
        "deterministic", "probabilistic", "stochastic", "heuristic", "recursive", "iterative", "modular",
        "scalable", "portable", "immutable", "idempotent", "asynchronous", "synchronous", "concurrent",
        "serialization", "deserialization", "encapsulation", "abstraction", "polymorphism", "inheritance",
        "lemmatization", "tokenization", "disambiguation", "concatenation", "interpolation", "extrapolation",
        "reconciliation", "amortization", "depreciation", "accrual", "solvency", "liquidity", "fiduciary",
        "choreography", "orchestration", "counterpoint", "polyphony", "timbre", "arpeggio", "crescendo",
        "diminuendo", "staccato", "legato", "syncopation", "transposition", "intonation", "resonance",
        "foreshadowing", "protagonist", "antagonist", "denouement", "soliloquy", "allegory", "metaphor",
        "simile", "alliteration", "assonance", "consonance", "onomatopoeia", "juxtaposition", "paradox",
        "wag", "wagged", "wagging", "bark", "barked", "barking",
        # Everyday & modern tech/project roots (+ common inflections)
        "portfolio", "portfolios", "startup", "startups", "diversify", "diversifies", "diversified",
        "diversifying", "gist", "workspace", "workspaces", "hosting", "hosted", "hackathon", "hackathons",
        "capstone", "capstones", "frontend", "frontends", "backend", "backends", "offline",
        "workflow", "workflows", "dataset", "datasets", "prototype", "prototypes", "roadmap", "roadmaps",
    )
    for extra in extra_academic:
        freq.setdefault(extra, 350)

    return freq
