"""Fixed label dictionary for the UI and charts. NOT produced by an LLM.

!!! Everything marked DRAFT below must be checked by your native Yoruba and Igbo speakers
!!! before any user sees it. I wrote it to make the app run, not as a verified translation."""

MONTHS = {  # DRAFT
    "English": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "Yoruba": ["Ṣẹ́rẹ́", "Èrèlé", "Ẹrẹ̀nà", "Ìgbé", "Ẹ̀bibi", "Òkúdù", "Agẹmọ", "Ògún", "Owewe", "Ọ̀wàrà", "Bélú", "Ọ̀pẹ̀"],
    "Igbo": ["Jenụwarị", "Febụwarị", "Machị", "Eprel", "Mee", "Jun", "Julaị", "Ọgọst", "Septemba", "Ọktoba", "Nọvemba", "Disemba"],
}

TEXT = {  # DRAFT (Yoruba, Igbo); English is the reference wording
    "English": {
        "price": "Price", "date": "Date", "highest": "Highest", "lowest": "Lowest",
        "average_markets": "All markets (average)", "wholesale": "Wholesale", "retail": "Retail",
        "source": "Data: WFP Food Prices (HDX).",
        "notice": "Information only, not financial advice.",
        "thinking": "Looking up the prices…", "no_chart": "",
        "placeholder": "Ask about a crop price…",
    },
    "Yoruba": {
        "price": "Iye owó", "date": "Ọjọ́", "highest": "Tó ga jù", "lowest": "Tó kéré jù",
        "average_markets": "Gbogbo ọjà (àpapọ̀)", "wholesale": "Ọjà títà lọ́pọ̀", "retail": "Ọjà títà wẹ́ẹ́rẹ́",
        "source": "Dátà: WFP Food Prices (HDX).",
        "notice": "Ìwífún nìkan ni, kì í ṣe ìmọ̀ràn nípa owó.",
        "thinking": "Mò ń wá iye owó…", "no_chart": "",
        "placeholder": "Béèrè nípa iye owó irè oko…",
    },
    "Igbo": {
        "price": "Ọnụahịa", "date": "Ụbọchị", "highest": "Kachasị elu", "lowest": "Kachasị ala",
        "average_markets": "Ahịa niile (nkezi)", "wholesale": "Ahịa ọtụtụ", "retail": "Ahịa obere",
        "source": "Data: WFP Food Prices (HDX).",
        "notice": "Ozi naanị, ọ bụghị ndụmọdụ ego.",
        "thinking": "Ana m achọ ọnụahịa…", "no_chart": "",
        "placeholder": "Jụọ maka ọnụahịa ihe ọkụkụ…",
    },
}

COMMODITY = {  # DRAFT, extend for the crops that exist in the data.
    "Yoruba": {"Maize": "Àgbàdo", "Rice": "Ìrẹsì", "Beans": "Ẹ̀wà", "Yam": "Iṣu", "Tomatoes": "Tòmátì"},
    "Igbo": {"Maize": "Ọka", "Rice": "Osikapa", "Beans": "Agwa", "Yam": "Ji", "Tomatoes": "Tomato"},
    "English": {},
}

# Example-questions.
EXAMPLES = {
    "Yoruba": [
        "Kí ni iye owó àgbàdo ní Kano ní oṣù kẹta ọdún 2022?",
        "Fi bí iye owó ìrẹsì ṣe yí padà ní ọdún 2021 hàn mí.",
        "Oṣù wo ni tòmátì kéré jù ní ọdún 2021?",
    ],
    "Igbo": [
        "Gịnị bụ ọnụahịa ọka na Kano n'ọnwa nke atọ n'afọ 2022?",
        "Gosi m ka ọnụahịa osikapa si gbanwee n'afọ 2021.",
        "Ọnwa ole ka tomato dị ọnụ ala kachasị n'afọ 2021?",
    ],
}


def t(language: str, key: str) -> str:
    return TEXT.get(language, TEXT["English"]).get(key, TEXT["English"][key])


def month_year(language: str, date) -> str:
    return f"{MONTHS[language][date.month - 1]} {date.year}"


def commodity_label(language: str, name: str) -> str:
    base, _, rest = name.partition(" (")
    local = COMMODITY.get(language, {}).get(base)
    if not local:
        return name
    return f"{local} ({rest}" if rest else local
