"""Hand-checked metadata layered on top of the World Bank country list."""

# Friendlier names for World Bank country names people do not search for.
NAMES = {
    "TUR": "Turkey", "KOR": "South Korea", "EGY": "Egypt", "IRN": "Iran", "RUS": "Russia",
    "HKG": "Hong Kong", "VNM": "Vietnam", "SVK": "Slovakia", "KGZ": "Kyrgyzstan", "LAO": "Laos",
    "YEM": "Yemen", "GMB": "The Gambia", "BHS": "The Bahamas", "COD": "DR Congo",
    "COG": "Republic of the Congo", "FSM": "Micronesia", "MAC": "Macao", "SYR": "Syria",
    "BRN": "Brunei", "CZE": "Czech Republic", "VEN": "Venezuela", "PRK": "North Korea",
    "VCT": "Saint Vincent and the Grenadines", "KNA": "Saint Kitts and Nevis", "LCA": "Saint Lucia",
    "STP": "Sao Tome and Principe", "CIV": "Cote d'Ivoire", "MKD": "North Macedonia",
}

# symbol, currency name (singular), currency name (plural)
CURRENCY = {
    "USA": ("$", "US dollar", "US dollars"), "GBR": ("£", "pound", "pounds"),
    "CAN": ("C$", "Canadian dollar", "Canadian dollars"), "AUS": ("A$", "Australian dollar", "Australian dollars"),
    "NZL": ("NZ$", "New Zealand dollar", "New Zealand dollars"), "IND": ("₹", "rupee", "rupees"),
    "TUR": ("₺", "Turkish lira", "Turkish lira"), "JPN": ("¥", "yen", "yen"),
    "CHN": ("CN¥", "yuan", "yuan"), "BRA": ("R$", "real", "reais"), "MEX": ("MX$", "peso", "pesos"),
    "ZAF": ("R", "rand", "rand"), "NGA": ("₦", "naira", "naira"), "PAK": ("Rs", "rupee", "rupees"),
    "PHL": ("₱", "peso", "pesos"), "KOR": ("₩", "won", "won"), "RUS": ("₽", "ruble", "rubles"),
    "POL": ("zł", "złoty", "złoty"), "SWE": ("kr", "krona", "kronor"), "NOR": ("kr", "krone", "kroner"),
    "DNK": ("kr", "krone", "kroner"), "CHE": ("CHF", "Swiss franc", "Swiss francs"),
    "SGP": ("S$", "Singapore dollar", "Singapore dollars"), "HKG": ("HK$", "Hong Kong dollar", "Hong Kong dollars"),
    "IDN": ("Rp", "rupiah", "rupiah"), "EGY": ("E£", "Egyptian pound", "Egyptian pounds"),
    "KEN": ("KSh", "shilling", "shillings"), "BGD": ("৳", "taka", "taka"), "VNM": ("₫", "dong", "dong"),
    "THA": ("฿", "baht", "baht"), "MYS": ("RM", "ringgit", "ringgit"), "ISR": ("₪", "shekel", "shekels"),
    "SAU": ("SAR", "riyal", "riyals"), "ARE": ("AED", "dirham", "dirhams"), "COL": ("COL$", "peso", "pesos"),
    "CHL": ("CLP$", "peso", "pesos"), "PER": ("S/", "sol", "soles"), "GHA": ("GH₵", "cedi", "cedis"),
    "ROU": ("lei", "leu", "lei"), "CZE": ("Kč", "koruna", "korunas"), "HUN": ("Ft", "forint", "forints"),
    "UKR": ("₴", "hryvnia", "hryvnias"), "MAR": ("MAD", "dirham", "dirhams"), "LKA": ("Rs", "rupee", "rupees"),
    "NPL": ("Rs", "rupee", "rupees"), "ISL": ("kr", "króna", "krónur"), "JAM": ("J$", "Jamaican dollar", "Jamaican dollars"),
    "TTO": ("TT$", "dollar", "dollars"), "ETH": ("Br", "birr", "birr"), "TZA": ("TSh", "shilling", "shillings"),
    "UGA": ("USh", "shilling", "shillings"), "UZB": ("soʻm", "som", "som"), "KAZ": ("₸", "tenge", "tenge"),
}
EURO = ("€", "euro", "euros")
EUROZONE = {"DEU", "FRA", "ITA", "ESP", "NLD", "IRL", "PRT", "AUT", "BEL", "FIN", "GRC", "LUX",
            "SVN", "SVK", "EST", "LVA", "LTU", "HRV", "CYP", "MLT"}
for _c in EUROZONE:
    CURRENCY[_c] = EURO

# Old currencies that today's currency replaced at a fixed rate.
# rate = old units per one new unit; prices used the new unit from `switch` on.
LEGACY = {
    "TUR": {"name": "old Turkish lira", "rate": 1_000_000, "switch": 2005},
    "MEX": {"name": "old peso", "rate": 1000, "switch": 1993},
    "POL": {"name": "old złoty", "rate": 10_000, "switch": 1995},
    "RUS": {"name": "pre-1998 ruble", "rate": 1000, "switch": 1998},
    "ROU": {"name": "old leu", "rate": 10_000, "switch": 2005},
    "GHA": {"name": "old cedi", "rate": 10_000, "switch": 2007},
    "ISR": {"name": "old shekel", "rate": 1000, "switch": 1986, "since": 1980},
    "DEU": {"name": "Deutsche Mark", "rate": 1.95583, "switch": 2002},
    "FRA": {"name": "French franc", "rate": 6.55957, "switch": 2002},
    "ITA": {"name": "Italian lira", "rate": 1936.27, "switch": 2002},
    "ESP": {"name": "Spanish peseta", "rate": 166.386, "switch": 2002},
    "NLD": {"name": "Dutch guilder", "rate": 2.20371, "switch": 2002},
    "IRL": {"name": "Irish pound", "rate": 0.787564, "switch": 2002},
    "PRT": {"name": "Portuguese escudo", "rate": 200.482, "switch": 2002},
    "AUT": {"name": "Austrian schilling", "rate": 13.7603, "switch": 2002},
    "BEL": {"name": "Belgian franc", "rate": 40.3399, "switch": 2002},
    "FIN": {"name": "Finnish markka", "rate": 5.94573, "switch": 2002},
    "GRC": {"name": "Greek drachma", "rate": 340.75, "switch": 2002},
    "SVN": {"name": "Slovenian tolar", "rate": 239.64, "switch": 2007},
    "SVK": {"name": "Slovak koruna", "rate": 30.126, "switch": 2009},
    "EST": {"name": "Estonian kroon", "rate": 15.6466, "switch": 2011},
    "LVA": {"name": "Latvian lats", "rate": 0.702804, "switch": 2014},
    "LTU": {"name": "Lithuanian litas", "rate": 3.4528, "switch": 2015},
    "HRV": {"name": "Croatian kuna", "rate": 7.5345, "switch": 2023},
}

# Countries that get one page per starting year (v1). Expand from Search Console data.
YEAR_PAGES = ["USA", "GBR", "CAN", "AUS", "IND", "DEU", "FRA", "TUR", "NZL", "IRL",
              "ZAF", "NGA", "PHL", "PAK", "JPN"]

# Featured on the home page, in this order.
FEATURED = ["USA", "GBR", "CAN", "AUS", "IND", "DEU", "FRA", "TUR", "JPN", "BRA", "MEX",
            "ZAF", "NGA", "PHL", "PAK", "EGY", "IDN", "ESP", "ITA", "NLD", "IRL", "NZL", "KOR", "CHN"]
