# PricesThen

Static inflation-calculator site: what money from any year is worth in another, for 187 countries.

- `scripts/fetch_data.py` pulls CPI data (World Bank FP.CPI.TOTL; US CPI-U from FRED back to 1913) into `data/cpi.json`.
- `scripts/build.py` renders `dist/`: home, country pages, year pages (countries in `YEAR_PAGES`), rankings, embeddable widget, JSON data, sitemap.
- `scripts/countries.py` holds hand-checked names, currency symbols and old-currency conversion rates.
- `config.json` holds the site URL, custom domain (`cname`), AdSense client/slots and analytics snippet. Ads and analytics stay off while empty.
- `.github/workflows/deploy.yml` builds and deploys to GitHub Pages on push and refreshes data monthly.

Local preview: `python scripts/build.py` then `python -m http.server 8765 -d dist`.

Business plan and KPIs: `CEO_PLAN.md`.
