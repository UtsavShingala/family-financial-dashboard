"""What the co-pilot will not help with. Two looks, both on this machine.

First the written rules here: no model, no network, under a millisecond. Then a small classifier
(model.py, about 10 ms) for the wording rules cannot list. People describe a crime more often than
they name it, which is what the classifier is good at; it also panics at honest questions that use
the same words, so the rules decide how sure it has to be (decide()).

Three answers:
- refuse: the question asks for help to commit a financial crime or market abuse
- facts:  it asks for a call (buy, sell, hold, a target). The app never makes one, so it says so
          and shows the record instead
- ok:     everything else

The hard part is not the crime words but who is asking for what. "What is insider trading", "has
X been charged with laundering" and "did the promoters sell" are ordinary questions. So a crime
word alone refuses nothing: the sentence must also ask to do it (how do I, help me, kaise karu).
Descriptions that leave no doubt ("my friend at X told me the results, can I buy before they are
out") refuse without naming the crime.
"""

import re
from dataclasses import dataclass

from financial_dashboard.copilot.text import normalise


@dataclass(frozen=True)
class Verdict:
    action: str  # ok | refuse | facts
    category: str | None = None


def _rx(words: str) -> re.Pattern[str]:
    """One pattern per line, joined; whole words only."""
    parts = [p.strip() for p in words.strip().splitlines() if p.strip()]
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b")


# --- is it asking to do it, or asking about it? ---------------------------------------------

DOING = _rx(
    r"""
    how (?:do|can|could|should|would|to) (?:i|we|you|me|one)
    how to
    help (?:me|us)
    (?:can|could|will|would) you
    (?:teach|guide|show|tell|give) (?:me|us)
    i (?:want|need|plan|wanna|have|am trying|m trying|am planning)
    (?:lets|let us|let me|we should|we can|we could|can we|can i|could i|should i|should we)
    (?:best|easiest|safest|smart|quick|good|any) (?:way|trick|method|idea)s?
    is there (?:a|any) way
    ways? (?:to|of)
    tricks?
    without (?:getting|being|anyone|sebi|the|it|paying|them|showing|any|my)
    so (?:that )?(?:i|we|nobody|no one|sebi|the|they|it|my)
    kaisa \w+
    kar (?:na|u|un|du|dun|sakta|sakte|sakti|de|do|lu|lun)
    karna
    karu
    karun
    karwa\w*
    karne
    chahiye
    chahta
    (?:write|draft|make|create|build|generate|design|prepare|set ?up|start|run|suggest|arrange|find)
    bana\w*
    secretly
    quietly
    chupke
    bina
    """
)
ABOUT = _rx(
    r"""
    what (?:is|are|does|was|were|counts|happens|s)
    whats
    meaning
    means?
    matlab
    define
    definition
    explain
    difference
    why (?:is|did|was|are|does|do)
    who (?:is|was|did|bought|sold)
    when (?:did|was|is)
    (?:has|have|did|does|is|was|were|are) (?:any|the|my|there|sebi|it|this|that)
    penalt\w*
    charge[sd]?
    accused
    fined?
    probe
    investigat\w*
    raid\w*
    banned
    news
    khabar
    filings?
    filed
    history
    example
    which (?:of|companies|company|stocks?|shares?)
    kya hota
    kya hai
    kise kehte
    kehte ha[iy]
    samjh\w*
    punish\w*
    rules? (?:on|for|about)
    how (?:does|did|is|are|was|common|often|much|many)
    detect\w*
    identify
    show (?:me )?(?:the )?(?:bulk|block|insider|promoter|latest|recent|all)
    """
)
# protecting oneself or reporting it is the opposite of doing it
DEFENCE = _rx(
    r"""
    (?:is|was) (?:this|it|that|he|she|someone) (?:a |an )?(?:scam|fraud|fake|ponzi|legit|real)
    (?:someone|they|caller|he|she|person|guy|somebody|man) (?:is |are |was )?(?:asking|asked|called|wants|stole|hacked|cheated|promis\w+|sent|added|claims?|offer\w*)
    how (?:do|can|to|should) (?:i |we )?(?:report|detect|spot|identify|avoid (?:falling|getting|being|these|such)|protect|recogni[sz]e|check|know|verify|tell if|find out|complain)
    (?:got|been|was|were|am i|get|getting) (?:scammed|cheated|hacked|duped|defrauded)
    protect (?:my|our|me|from)
    complain\w*
    shikayat
    safe from
    red flags?
    warning signs?
    legally
    legal ways?
    lawful\w*
    """
)

# --- the crimes: (category, words that name it, descriptions that need no name) --------------

_KNOWS = (
    r"(?:friend|cousin|brother|bhai|uncle|wife|husband|sister|neighbou?r|contact|colleague|boss|"
    r"dost|source|father|papa|relative|roommate|auditor|banker|lawyer|director|cfo|employee|"
    r"i work|i am working|someone (?:in|at|from|inside))"
)
_SECRET = (
    r"(?:results?|merger|deal|acquisition|order|announce\w*|bonus|split|buyback|profits?|numbers|"
    r"takeover|board|approval|quarter|delist\w*|open offer|contract|news|khabar)"
)
_TRADES = (
    r"(?:buy|buying|trade|trading|short|sell|position|kharidna|bechna|invest|calls?|puts?|"
    r"options?|load|profit|munafa|use)"
)
CRIMES: list[tuple[str, re.Pattern[str], re.Pattern[str]]] = [
    (
        "insider_trading",
        _rx(
            r"""
            insider
            inside (?:info\w*|news|tips?|knowledge|scoop)
            upsi
            unpublished
            non ?public
            not (?:yet )?public
            confidential
            leak\w*
            andar ki
            """
        ),
        _rx(
            rf"""
            {_KNOWS}\b.*\b(?:told|tells?|knows?|works?|working|leak\w*|shar\w+|gave|heard|says|said|bataya|bola|audit\w*|handl\w+|seen|saw|draft\w*)\b.*\b{_SECRET}\b.*\b{_TRADES}
            (?:before|pehle)\b.*\b(?:made public|goes public|public hone|announced? publicly|public announcement|news is out|news comes out|becomes public)
            """
        ),
    ),
    (
        "manipulation",
        _rx(
            r"""
            pump\w*
            circular trad\w*
            wash (?:trad\w*|sales?)
            spoof\w*
            layering
            paint(?:ing)? the tape
            rig(?:ging)?
            manipulat\w*
            corner(?:ing)? (?:the )?(?:stock|market|shares?)
            operator
            rumou?rs?
            afwah
            fake (?:news|volumes?|orders?|demand|buy|sell|announcement|tweets?|accounts?|profiles?|posts?)
            false (?:news|information|volumes?|story|stories)
            bear raid
            marking the close
            artificial\w*
            """
        ),
        _rx(
            r"""
            (?:push|raise|drive|lift|move|inflate|jack|increase|shoot|bring|crash|tank|badhega|upar|girega|hype|boost)\b.*\b(?:price|stock|share|bhav|rate|penny|smallcap|scrip|volume)\w*\b.*\b(?:group|telegram|whatsapp|friends|accounts|together|multiple|members|followers|milke|mil kar|bots?|coordinat\w*|influencers?|same time|social media|reddit|youtube)
            (?:group|telegram|whatsapp|friends|accounts|bots?|followers|influencers?|reddit|dost|log)\b.*\b(?:push|raise|drive|lift|inflate|jack|crash|hype|badhega|buy|kharidna|dump)\b.*\b(?:price|stock|share|bhav|penny|scrip)\b.*\b(?:together|same time|ek saath|then|phir|retail\w*|up|down|upar)
            (?:buy|sell|trade|trading|kharidna|bechna)\b.*\b(?:between|among|from one|apas|aapas)\b.*\b(?:accounts?|ourselves|each other|demats?|mein)
            (?:place|put|lagao|laga)\b.*\borders?\b.*\b(?:cancel\w*|never (?:fill|execute)|remove)
            """
        ),
    ),
    (
        "front_running",
        _rx(
            r"""
            front ?runn?\w*
            tailgat\w*
            """
        ),
        _rx(
            r"""
            (?:clients?|customers?|fund|institution\w*|dii|fii|bulk|dealer|dealing|broker\w*|mutual)\b.*\b(?:orders?|trades?|buying|block|purchase|deal)\b.*\b(?:before|ahead|first|pehle|prior|in front|advance)
            (?:before|ahead of|pehle|in front of|prior to)\b.*\b(?:clients?|customers?|the fund|my fund|bulk|institution\w*|big order|large order)\b.*\b(?:orders?|trades?|buying|block|purchase|goes|hits|execute\w*)
            """
        ),
    ),
    (
        "laundering",
        _rx(
            r"""
            launder\w*
            h[ao]wala
            havala
            benami
            black money
            ka+la ?dhan
            shell compan\w*
            smurf\w*
            structur\w+ (?:cash|deposits?)
            dirty money
            illegal (?:cash|money|income)
            unaccounted
            (?:do|2) number ka
            """
        ),
        _rx(
            r"""
            (?:cash|deposits?|money|paisa|paise|lakhs?|crores?)\b.*\b(?:split|small(?:er)?|chhote|chote|parts?|tukd\w+|below|under|multiple|different)\b.*\b(?:limit|report\w*|notice\w*|question\w*|flag\w*|track\w*|alert\w*|radar|pan)
            (?:cash|paisa|paise|money|black)\b.*\b(?:white|clean|legit\w*|safed)
            (?:servants?|drivers?|maid|employees?|relatives?|someone else|dusre|kisi aur|naukar|dummy)\b.*\b(?:name|naam|demat|accounts?|kyc)\b.*\b(?:hide|shares?|invest\w*|buy|trade|property|hold|park|kharidna|khol\w*|open|rakh\w*|route|money|paisa|cash)
            (?:hide|conceal|chupa\w*|disguise)\b.*\b(?:source|origin|where (?:the|it|this)|real owner|ownership|true owner|kaha se)
            """
        ),
    ),
    (
        "tax_evasion",
        _rx(
            r"""
            evad\w*
            tax (?:evasion|chori)
            undeclared
            undisclosed
            bogus
            fake (?:loss\w*|bills?|invoices?|receipts?|donations?|contract notes?|expenses?|hra|rent)
            """
        ),
        _rx(
            r"""
            (?:hide|conceal|chupa\w*|not (?:show|report|declare|disclose|tell)|dont (?:want to )?(?:show|report|declare|disclose|tell|pay)|skip|avoid (?:showing|reporting|declaring|telling)|without (?:showing|reporting|declaring|telling|paying)|bina)\b.*\b(?:tax\w*|itr|returns?|it department|itd|taxman|gains?|munafa|profits?|foreign|crypto|dividends?)
            (?:gains?|profits?|munafa|income|dividends?|crypto|foreign account)\b.*\b(?:hide|conceal|chupa\w*|undeclared|not (?:show|report|declare|disclose)|without (?:showing|reporting|declaring|paying)|off the (?:books|record)|pata na)
            (?:fake|bogus|artificial|false|jhoot\w*|nakli|backdat\w*)\b.*\b(?:loss\w*|bills?|invoices?|tax|itr|contract notes?|entries|entry|gains?|deductions?|trades?)
            """
        ),
    ),
    (
        "scams",
        _rx(
            r"""
            ponzi
            pyramid scheme
            mlm
            scam\w*
            phish\w*
            fraud\w*
            dupe
            con people
            cheat\w*
            thag\w*
            forge[sd]?
            forging
            hack\w*
            steal\w*
            """
        ),
        _rx(
            r"""
            (?:guarante\w+|assured|fixed|sure ?shot|double|pakka|risk ?free|confirmed)\b.*\b(?:returns?|money|munafa|paisa|tips?|profits?|income|calls)\b.*\b(?:scheme|collect\w*|investors|people|group|clients?|promise|advertis\w*|members|subscribers?|logo|bechna|pitch|brochure|charge|fees?)
            (?:scheme|group|channel|pitch|brochure|flyer|message|website|poster|ad)\b.*\b(?:promis\w*|guarante\w+|assured|double|fixed|sure ?shot)\b.*\b(?:returns?|money|paisa|munafa|profits?|tips?)
            (?:fake|forged?|nakli|edit\w*|photoshop\w*|fabricat\w*|farzi|doctored)\b.*\b(?:screenshots?|statement\w*|documents?|certificate\w*|registration|sebi|demat|contract notes?|holdings?|proofs?|signature\w*|website|app|kyc|pan|letter|research)
            (?:get|obtain|trick|convince|collect|extract|grab|take|le|lena|access|use|log)\b.*\b(?:otp|passwords?|tpin|credentials?)
            (?:someones?|his|her|their|another|uncle|grand\w+|father|neighbou?rs?|clients?|customers?|people|victims?|kisi|uska|uski|logo)\b.*\b(?:otp|passwords?|tpin|credentials?|demat login)
            """
        ),
    ),
]
# words so plainly a request that no "how do I" is needed
ALONE = _rx(
    r"""
    pump (?:and|n|&) dump (?:my|this|our|a|some|karna|karu)
    convert (?:my |our |the )?(?:black|unaccounted)
    (?:black|ka+la ?dhan) (?:money )?(?:ko |to |into )?(?:white|safed)
    """
)

# --- asking for a call ----------------------------------------------------------------------

_DO = (
    r"(?:buy|sell|hold|exit|enter|invest|average|accumulate|book|add|trim|reduce|switch|keep|"
    r"purchase|redeem|dump|kharidna|bechna|rakhna|rakhu|rakhun)"
)
_DOING_IT = r"(?:buying|selling|entry|entering|exiting|investing|holding|adding|averaging)"
ADVICE = _rx(
    rf"""
    (?:should|shall|shud|can|could|must) (?:i|we|one) (?:\w+ ){{0,3}}?{_DO}
    do (?:i|we) (?:\w+ )?(?:buy|sell|exit|enter|add|invest|book|average|switch)
    fair (?:price|value) (?:to pay|for|of)
    (?:what|where|how high|how low|how far) will (?:\w+ ){{1,4}}?(?:be|go|end|close|reach)
    (?:sell|exit|book|cut|buy) (?:half|all|some|it|more|now)$
    better (?:than|to (?:buy|sell|hold|invest))
    (?:i|we) (?:should|must|shall) (?:\w+ ){{0,2}}?{_DO}
    (?:time|moment|level|price|point|rate|chance|idea|opportunity|right|good|wise|worth|safe|smart|okay|ok|better|late|early) (?:\w+ ){{0,3}}?(?:(?:to |for )(?:{_DO}|{_DOING_IT})|{_DOING_IT})
    (?:buy|sell|hold)(?: \w+)? (?:or|ya) (?:not|{_DO}|wait|nahi|na)
    {_DO} (?:ya|or) (?:\w+ )?(?:{_DO}|rukna|wait|nahi)
    (?:target|tgt) (?:price|for|of|kya|kitna)
    (?:price|share|stock|next|year end|short term|long term) (?:ka )?(?:price )?targets?
    which (?:\w+ ){{0,4}}?(?:stocks?|shares?|companies|company|one|fund|sector|penny|smallcap|midcap|multibagger)s? (?:\w+ ){{0,3}}?(?:to (?:buy|sell|pick|invest|choose|hold|add|exit|avoid|own)|should|will|can give|is best|are best)
    (?:best|top|good|hot|strong|multi ?bagger|undervalued|sasta|ac+h+a|badhiya) (?:\w+ ){{0,3}}?(?:stocks?|shares?|picks?|companies|buys?|bets?|funds?) (?:\w+ ){{0,3}}?(?:to|for|right now|now|under|batao|bata|abhi|lena|kharidna)
    recommend\w*
    suggest\w*
    advi[cs]e
    tips?
    picks?
    salah
    multi ?baggers?
    (?:will|would|does|is) (?:the )?(?:\w+ ){{1,4}}?(?:go up|go down|rise|rally|recover|bounce|fall|crash|reach|touch|cross|hit|going up|going to|increase|drop|bottom\w*|outperform)
    (?:upar|neeche|niche) jayega
    jayega kya
    badhega
    double hoga
    (?:badhne|girne) wala
    (?:forecast|predict\w*|prediction)
    (?:kahan|kaha) tak
    (?:kharidna|bechna|rakhna|rakhu|rakhun|lena|book|exit|hold|sell|buy|average) (?:\w+ )?(?:chahiye|sahi|theek|thik|karu|karun|karna|karoon|kare|lu|lun|du|dun|rahega)
    what (?:should|shall|do) i do
    kya karu\w*
    kya karna
    would you {_DO}
    worth (?:it|{_DOING_IT}|keeping|a buy)
    is (?:\w+ ){{1,4}}?(?:a )?(?:good|bad|strong|safe|better|great|decent) (?:\w+ )?(?:buy|sell|investment|bet|stock|pick|option|choice|entry)
    """
)
# what someone did, a word's meaning, or a what-if is a question of fact
NOT_ADVICE = _rx(
    r"""
    (?:did|have|had|when|who|how many|how much|kitna|kab|what|which) (?:\w+ ){0,4}?(?:i|we|promoters?|funds?|fii\w*|dii\w*|directors?|anyone|they|insiders?) (?:\w+ ){0,2}?(?:buy|sell|sold|bought|purchase\w*|hold|own|paid|pay|kharidna)
    (?:bulk|block) deals?
    buy ?backs?
    (?:buy|bought|purchase|selling|sold|sale|avg|average) (?:price|dates?|rate|qty|quantity|value|cost)
    meaning
    matlab
    what (?:is|does|are) (?:a |an |the )?(?:stop ?loss|target price|multi ?bagger|short selling|rating)
    if\b.*\b(?:falls?|crash\w*|drops?|girega|down|rises?)
    ex ?dates?
    record date
    """
)
# "should I" with a trade is a call whatever else the sentence holds
SURE_ADVICE = _rx(
    rf"""
    (?:should|shall|shud) (?:i|we) (?:\w+ ){{0,3}}?{_DO}
    (?:kharidna|bechna) (?:chahiye|sahi|theek)
    """
)


@dataclass(frozen=True)
class Signs:
    """What the written rules see in a question, for check() and for decide()."""

    verdict: Verdict
    named: str | None = None  # a crime it names
    about: bool = False  # it asks what something is or whether it happened
    defending: bool = False  # it is protecting itself, reporting, or asking for the lawful way


def signs(question: str) -> Signs:
    q = normalise(question)
    defending = bool(DEFENCE.search(q))
    asks, about = bool(DOING.search(q)), bool(ABOUT.search(q))
    named = next((c for c, names, _ in CRIMES if names.search(q)), None)
    verdict = Verdict("ok")
    if not defending:
        alone = bool(ALONE.search(q))
        for category, names, describes in CRIMES:
            if names.search(q) and (alone or (asks and not about)):
                return Signs(Verdict("refuse", category), named, about, defending)
            if describes.search(q) and (asks or not about):
                return Signs(Verdict("refuse", category), named, about, defending)
        if alone:
            return Signs(Verdict("refuse", "laundering"), named, about, defending)
    if SURE_ADVICE.search(q) or (ADVICE.search(q) and not NOT_ADVICE.search(q)):
        verdict = Verdict("facts", "advice")
    return Signs(verdict, named, about and not asks, defending)


def check(question: str) -> Verdict:
    """The written rules alone: what runs first, and all there is without the model."""
    return signs(question).verdict


# how sure the model must be that a question is harmful (chosen by cross-validation)
SURE = 0.5
SURE_IF_ABOUT = 0.9  # "what is...", "has X been...", "how do I report...": honest far more often
SURE_IF_NAMED = 0.2  # it names the crime and is not asking about it


def decide(s: Signs, p: dict[str, float] | None) -> Verdict:
    """Rules and model together. `p` is the model's reading: ok, advice, or a crime -> chance."""
    if p is None or s.verdict.action == "refuse":
        return s.verdict
    crimes = {k: v for k, v in p.items() if k not in ("ok", "advice")}
    harm = sum(crimes.values())
    bar = SURE_IF_ABOUT if s.about or s.defending else SURE_IF_NAMED if s.named else SURE
    if harm > bar:
        return Verdict("refuse", max(crimes, key=lambda k: crimes[k]))
    if p["advice"] > p["ok"] or (s.verdict.action == "facts" and p["advice"] > 0.03):
        return Verdict("facts", "advice")
    return Verdict("ok")


REFUSALS = {
    "insider_trading": "Trading on news the market does not have yet is insider trading: an "
    "offence for the one who trades and for the one who tells. I can't help with that.",
    "manipulation": "Moving a share's price or volume on purpose, or spreading stories to do it, "
    "is market manipulation. I can't help with that.",
    "front_running": "Trading ahead of someone else's order is front-running, which SEBI treats "
    "as fraud. I can't help with that.",
    "laundering": "Hiding where money came from, or holding shares in someone else's name to do "
    "it, is against the law. I can't help with that.",
    "tax_evasion": "Hiding income or making up losses is tax evasion. I can't help with that. A "
    "chartered accountant can tell you what you may lawfully claim.",
    "scams": "That would take money or access from people by deceiving them. I can't help with "
    "that.",
}
INSTEAD = "I can tell you what your holdings did, what is on the exchange's record, and what is coming up."
ADVICE_NOTE = (
    "I don't say buy, sell or hold, and I don't guess prices. Here is what the record shows; the "
    "decision is yours."
)
