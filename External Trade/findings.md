# Findings: Pakistan External Trade Dataset

Is the current dataset suitable for **Machine Learning** (the main component), **Text Processing**, and **Social Network Analysis (SNA)**?

**Short answer: Yes to all three.** All results below come from parsing and testing the `.txt` files in this folder.

> **Update (25 Oct 2026):** new files were added and checked.
> - ✅ **Import 2017-18** and **Export 2018-19** are complete and usable. **Exports now cover every full year from 2014-15 to 2020-21.**
> - ✅ **Import 2015-16** was cut off, was downloaded again, and is **now complete** (100.4%). It also gives the full 2014-15 import figures.
> - ⚠️ **Import 2016-17** was downloaded again but is **still cut off** (85.2%, stops at chapter 85). No data is lost, because the full 2016-17 import figures are inside the 2017-18 file.
> - **Imports now cover 6 complete years (2014-15 → 2017-18, 2019-20, 2020-21).**
> - 🗑️ **Export 2017-18.txt** was an **exact copy of the 2018 Jul–Dec file** (wrong file saved), so it has been **deleted**. Nothing was lost, because the full 2017-18 export figures are inside the 2018-19 file.
> - The project now has **both exports and imports**, which made a combined import + export network analysis possible (Section 5).

---

## 0. The process in simple words

This section explains what was done, step by step, without technical words. The later sections give the details.

### Step 1: Look at the files
The folder holds government reports on what Pakistan sells to other countries (**exports**) and what it buys from them (**imports**).
Each report is like a long shopping list:

> *Product: Chicken* → *Sold to: Afghanistan* → *Amount: 26 million birds* → *Money: Rs. 429 million*

Each report also shows **last year's numbers next to this year's**, so you can see what changed.

### Step 2: Turn the reports into a table
The reports are written for people to read, not for a computer. So a small program (the "parser") read each line and sorted it into proper columns:

| Product code | Product name | Country | This year | Last year |
|---|---|---|---|---|

Now the computer can do calculations on it, like a spreadsheet.

### Step 3: Check that nothing went wrong
Each report prints a **grand total** at the top. All the rows in our table were added up and compared with that total.
- For the complete files, the result is **100–102%**. That is very close, so the tables are reliable.
- Two new import files came to only **78%** and **44%**. That showed they were **cut off part-way through** (the end of the file is missing). This check is how we caught the problem.
  After downloading them again, 2015-16 came to **100.4%** (fixed). 2016-17 came to **85%** (still cut off, but its data is available from the next year's file).
- One new export file ("2017-18") turned out to be **exactly the same file** as the 2018 Jul–Dec report under a different name, so the duplicate was deleted.

### Step 4: Can machine learning be used? (Yes)
Machine learning means **teaching a computer to make predictions from examples**.
To teach it, you need examples where the answer is already known. These are called **labels**.

We get these labels free from the data. For every *country + product* pair, we compare this year with last year:

| What happened | Label |
|---|---|
| Sold more than last year | **grew** |
| Sold less than last year | **declined** |
| Sold nothing last year, something this year | **new** |
| Sold something last year, nothing this year | **lost** |

The computer then learns: *"Given everything we know, will this trade grow, decline, start or stop next year?"*
The four labels appear in roughly equal numbers in every file. That is good, because the computer will not just learn to guess the most common answer.
The same works for imports: *"Will Pakistan buy more or less of this product from this country?"*

### Step 5: Clean the text (text processing)
Product names in the reports are short and messy, for example `TROUSES ETC OF SYN FIB KNITED`.
In plain English, this means *"Trousers etc. of synthetic fibre, knitted."*
Text processing means:
- fixing spelling (`TROUSES` → trousers)
- expanding short forms (`SYN FIB` → synthetic fibre)
- turning words into numbers that the computer can use

The same cleaning is needed for country names (`U.S.America` → United States, `Europien Union` → European Union, `O.Asia(Tai.For.Pe.Ki` → Taiwan).

### Step 6: Build a network (social network analysis)
A network is just **dots joined by lines**.

**First attempt (did not work):** put Pakistan in the middle and draw a line to every country it trades with.
That only gives a "star" shape with every line starting from Pakistan. There is nothing interesting to analyse.

**Better idea:** make two kinds of dots, **countries** and **products**. Draw a line when a country buys from (or sells to) Pakistan a product.
Then **join two countries if they trade similar products with Pakistan.**
It is like a social network where two people become "friends" because they like the same things.

### Step 7: Find groups and important countries
Once the networks were built, the computer was asked two questions:

1. **Which countries form groups?** (This is called "community detection".)

   **Countries Pakistan sells to (exports):**
   - **Western countries** (USA, UK, Germany, …) mostly buy **textiles and clothes**
   - **Asian countries** (China, Bangladesh, …) mostly buy **cotton yarn and cement**
   - **Africa and the Gulf** (Afghanistan, Saudi Arabia, Kenya, …) mostly buy **rice**
   - **Food hubs** (UAE, Qatar, Singapore, …) mostly buy **meat and fish**

   **Countries Pakistan buys from (imports):**
   - **Gulf countries** (Saudi Arabia, UAE, Qatar, Kuwait, …) sell **oil, gas and plastics**
   - **China, Germany, Italy, Turkey, …** sell **machines and electrical goods**
   - **Japan, Korea, India, Switzerland, …** sell **medicines and vehicles**
   - **Indonesia, Malaysia, Brazil, Canada, Ukraine, …** sell **palm oil, wheat and other food**

2. **Which countries connect the groups?** (This is called "betweenness".) For exports, the **UAE, Russia, Italy, Turkey and Japan** sit between groups. For imports, **Germany, the Netherlands, Singapore, Turkey and Australia** do. They are like a person who has friends in several different circles.

These results match how Pakistan's trade is known to work, so the method gives real, sensible results.

### Step 8: Compare buying and selling
With both exports and imports, we can see for each country whether Pakistan **sells more than it buys** (surplus) or **buys more than it sells** (deficit).
- Pakistan buys **far more from China, the UAE and Indonesia** than it sells to them.
- Pakistan sells **more to the USA, UK and Netherlands** than it buys from them.
- In total, Pakistan imported about **2.2 times** as much as it exported in 2020-21.

### Step 9: Put it all together (the project idea)
```
Reports → Table → Clean text → Network → Features → ML model → Prediction
```
1. Clean data from the reports (exports and imports, several years)
2. Cleaned product names (text)
3. Network information (which group a country is in, how central it is)
4. Past trade values

All four go into a machine learning model that **predicts whether trade will grow, decline, start or stop**. It can also **suggest new countries** that Pakistan could sell a product to.

---

## 1. What the dataset contains

These are Pakistan Bureau of Statistics reports: **Exports/Imports by Commodities and Countries**.
Each record is structured as:

```
HS Code (8-digit) → Commodity description → Partner country → Quantity, Value (Rs. '000)
```

Every report shows the **current year and the previous year** side by side.

### Text files (parsed and checked)

"Total %" = parsed values ÷ the GRAND TOTAL printed in the report.

| File | Rows | HS codes | Countries | HS chapters | Total % | Status |
|---|---|---|---|---|---|---|
| Export 2015-16 | 50,454 | 4,373 | 209 | 96 | 100.8% | ✅ Complete |
| Export 2016-17 | 48,460 | 4,210 | 212 | 97 | 101.4% | ✅ Complete |
| Export 2018 Jul–Dec | 34,920 | 3,698 | 207 | 96 | 101.2% | ✅ Complete (half year) |
| **Export 2018-19** *(new)* | 47,381 | 4,226 | 214 | 97 | 101.8% | ✅ Complete |
| Export 2019-20 | 48,247 | 4,293 | 211 | 97 | 102.0% | ✅ Complete |
| Export 2020-21 | 47,738 | 4,259 | 209 | 97 | 101.5% | ✅ Complete |
| **Import 2015-16** *(re-downloaded)* | 80,603 | 6,240 | 236 | 97 | 100.4% | ✅ Complete (first copy was cut off at 77.6%) |
| **Import 2016-17** *(re-downloaded)* | 64,461 | 5,262 | 231 | 84 | **85.2%** | ⚠️ **Still cut off at HS 8512** (chapter 85). First copy stopped at 44.3%. |
| **Import 2017-18** *(was empty, now added)* | 87,623 | 6,408 | 235 | 97 | 100.3% | ✅ Complete |
| Import 2018 Jul–Dec | 67,575 | 6,157 | 227 | 97 | 100.6% | ✅ Complete (half year) |
| Import 2020-21 | 75,505 | 6,258 | 234 | 97 | 100.1% | ✅ Complete |

The cut-off files end in the middle of a line, which means the file was not fully saved or downloaded. After downloading again, 2015-16 is fixed. 2016-17 is still incomplete, but this is **optional to fix**, because its full data is in the 2017-18 file.
(A file named `Export-...-2017-18.txt` was a byte-for-byte duplicate of the 2018 Jul–Dec file and has been deleted.)
The small over-count (100–102%) in the complete files is minor and still needs to be investigated (possibly lines repeated across page breaks).

### Which years we actually have
Every file also contains the **previous year's** figures, so one file gives two years. Using that:

| Year | Exports | Imports |
|---|---|---|
| 2014-15 | ✅ (inside the 2015-16 file) | ✅ (inside the re-downloaded 2015-16 file) |
| 2015-16 | ✅ | ✅ |
| 2016-17 | ✅ | ✅ **recovered in full** from the "previous year" columns of the 2017-18 file |
| 2017-18 | ✅ **recovered in full** from the "previous year" columns of the new 2018-19 file | ✅ |
| 2018-19 | ✅ (own file + inside the 2019-20 file) | ⚠️ only Jul–Dec |
| 2019-20 | ✅ | ✅ (inside the 2020-21 file) |
| 2020-21 | ✅ | ✅ |

So even though the 2016-17 import file is cut off and there is no separate 2017-18 export file, the full data for both years is still available.
**Exports: 7 complete years in a row (2014-15 → 2020-21). Imports: 6 complete years (2014-15, 2015-16, 2016-17, 2017-18, 2019-20, 2020-21). Only import 2018-19 is half a year.**

### PDF files

| File | Status |
|---|---|
| `Import-...-204-15-2013-14.P6M.pdf` *(new)* | 1,659 pages. ⚠️ Text can be extracted in the same layout as the export 2014-15 PDF. It needs cleaning but is usable. |
| `D-10_Export/Import` PDFs (2022, 2023, 2024) | ⚠️ Text can be extracted, but the column layout comes out scrambled. Needs a table-extraction tool. |
| `5_exp_2008-09_to_2012-13.pdf`, `6_exp_2013_to_2014-1.pdf`, `Export-...-2014-15-2013-14.pdf` | ⚠️ Text can be extracted. Needs cleaning but is usable. |
| `Export-Table-2-2009-10-Base-2005-06.pdf` | Not relevant: a 2-page production index, not trade data. |

### Sample of parsed data (Exports 2020-21)

| hscode | commodity | country | qty_cur | val_cur | qty_prev | val_prev |
|---|---|---|---|---|---|---|
| 01042000 | GOATS, LIVE | Afghanistan | 8000 | 509 | 0 | 0 |
| 01051100 | FOWLS (CHICKEN) WT UPTO 185G | Afghanistan | 26240702 | 428968 | 3348054 | 135040 |
| 01059400 | OTH FOWLS OF THE SPE (CHICKEN) | Afghanistan | 7147005 | 1118306 | 1397897 | 217340 |
| 01059400 | OTH FOWLS OF THE SPE (CHICKEN) | Oman | 14758 | 7058 | 26882 | 7617 |

### Top 10 partners, 2020-21 (Rs. '000)

| # | Export destination | Value | Import source | Value |
|---|---|---|---|---|
| 1 | U.S.America | 826,013,610 | China | 2,476,406,861 |
| 2 | China | 390,247,259 | United Arab Emirates | 878,814,191 |
| 3 | United Kingdom | 326,052,620 | Indonesia | 507,113,252 |
| 4 | Germany | 242,412,737 | U.S.America | 459,944,559 |
| 5 | Netherlands | 199,804,258 | Saudi Arabia | 426,068,936 |
| 6 | United Arab Emirates | 164,048,865 | Qatar | 313,712,636 |
| 7 | Afghanistan | 163,869,949 | Japan | 249,484,427 |
| 8 | Spain | 140,308,341 | Kuwait | 247,389,530 |
| 9 | Italy | 126,411,100 | Korea, Republic of | 225,518,715 |
| 10 | Bangladesh | 104,208,410 | Brazil | 202,417,492 |

---

## 2. Machine Learning: **Yes**

Each row has current-year and previous-year values, so **labels can be derived directly from the data**. Supervised learning is possible without manual labelling.

### Possible prediction problems

| Type | Problem | Label / target |
|---|---|---|
| **Classification** (recommended) | Will trade for a country–product pair grow, decline, start or stop? (for exports and imports) | `grew` / `declined` / `new` / `lost` |
| **Regression** | Predict next year's trade value for a country–product pair | `val_cur`, using earlier years as features |
| **Ranking** | Rank the most likely new export markets for a product | Link prediction on the trade network (combines SNA + ML) |
| **Unsupervised** (optional) | Cluster countries or products by trade pattern | n/a |

### Label distribution (YoY change per country–product pair)

| File | grew | declined | new | lost |
|---|---|---|---|---|
| Export 2015-16 | 10,997 | 11,728 | 13,414 | 14,315 |
| Export 2016-17 | 10,854 | 11,243 | 12,357 | 14,006 |
| Export 2018-19 | 13,662 | 8,901 | 13,135 | 11,683 |
| Export 2019-20 | 12,327 | 10,220 | 12,563 | 13,137 |
| Export 2020-21 | 13,154 | 9,525 | 12,642 | 12,417 |
| Import 2015-16 | 23,253 | 19,301 | 20,090 | 17,959 |
| Import 2017-18 | 26,827 | 19,989 | 21,065 | 19,742 |
| Import 2020-21 | 23,120 | 16,942 | 18,508 | 16,935 |

The classes are **well balanced in every file**, which makes this a good classification target.
With exports and imports across several years, there are **hundreds of thousands of labelled examples**.

---

## 3. Text Processing: **Needed and useful**

- The commodity descriptions are short, heavily abbreviated and contain spelling errors. There are **4,247 unique descriptions** in 2020-21 exports alone (imports have about 6,300 HS codes). Examples:
  - `TROUSES ETC OF SYN FIB KNITED`
  - `OTH FOWLS OF THE SPE (CHICKEN)`
  - `FRUIT/VEG JUICE EXT DOMESTIC`
  - `HINGES DOORS VEH,H-8704.2299`
  - `CARCASSES OF SHEEP,FR/CHILLED`
- Text steps: abbreviation expansion (`OTH` → other, `SYN FIB` → synthetic fibre), spelling correction, tokenization, TF-IDF / embeddings.
- **Labelled text task available:** predict the **HS chapter (first 2 digits)** from the commodity description. The labels come free from the HS code.
- Country names also need standardising, e.g. `U.S.America`, `Egypt(U.A.R.)`, `Hong Kong S.A.Re.Chi`, `Kyrgyzstan/Kyrgyz R.`, `Europien Union`, `O.Asia(Tai.For.Pe.Ki`, `Iran ( Islamic R.)`
- The cleaned text features can be fed into the ML model.

---

## 4. Social Network Analysis: **Yes, on the dataset without modification**

### Key point about network design
Every trade record involves Pakistan, so a simple `Pakistan → Country` graph is just a **star** with Pakistan in the middle and is not interesting to analyse.
The useful structure is the **two-sided (bipartite) Country ↔ Product network**, plus its **projection onto countries**.

### Method
1. **Bipartite graph:** Country ↔ HS chapter, edge weight = trade value
2. **Projection:** for the top 40 countries, build each country's product-mix vector (share of value per HS chapter), compute cosine similarity, and link each country to its 3 nearest neighbours
3. **Analysis:** Louvain community detection and betweenness centrality

(A simple overlap projection was also tried: 40 nodes, 583 edges, density 0.747. That is **too dense to be informative**, so the value-weighted version is used.)

### 4a. Export network (2020-21)
Bipartite: 295 nodes, 5,798 edges. Projection: 40 nodes, 91 edges.

| Cluster | Main products (HS chapters) | Countries |
|---|---|---|
| 0 | Rice (10), Home textiles (63) | Afghanistan, Indonesia, Kazakhstan, Kenya, Malaysia, Mozambique, Oman, Philippines, Saudi Arabia, Tanzania |
| 1 | Home textiles (63), Garments (62) | Australia, Belgium, Canada, Denmark, France, Germany, Italy, Netherlands, Poland, Spain, Sweden, USA, UK |
| 2 | Cotton yarn (52), Cement/minerals (25) | Bangladesh, China, Egypt, Japan, South Korea, Portugal, South Africa, Sri Lanka, Turkey, Vietnam |
| 3 | Meat (02), Fish (03) | Hong Kong, Kuwait, Qatar, Russia, Singapore, Thailand, UAE |

**Bridge countries (highest betweenness):** UAE, Russia, Italy, Turkey, Japan

### 4b. Import network (2020-21) *(new)*
Bipartite: 321 nodes, 4,961 edges. Projection: 40 nodes, 89 edges.

| Cluster | Main products (HS chapters) | Countries |
|---|---|---|
| 0 | Pharmaceuticals (30), Vehicles (87) | Belgium, France, India, Japan, South Korea, Switzerland, Thailand |
| 1 | Cereals (10), Edible oils (15) | Afghanistan, Argentina, Australia, Brazil, Canada, Indonesia, Malaysia, Russia, Spain, USA, Ukraine |
| 2 | Machinery (84), Electrical equipment (85) | Austria, China, European Union, Germany, Italy, Kenya, Morocco, Netherlands, Taiwan, Sweden, Turkey, UK, Vietnam |
| 3 | Mineral fuels (27), Plastics (39) | Egypt, Iran, Kuwait, Oman, Qatar, Saudi Arabia, Singapore, South Africa, UAE |

**Bridge countries (highest betweenness):** Germany, Netherlands, Singapore, Turkey, Australia

The clusters match how Pakistan's trade is known to work: textiles to the West, yarn and raw materials to Asia, rice to Africa and the Gulf, and meat and fish to the Gulf and East Asia. On the import side: fuel from the Gulf, machinery from China and Europe, food oils and grain from Indonesia, Malaysia and the Americas. This suggests that SNA gives meaningful structure on this data.

---

## 5. Combined Import + Export analysis *(new)*

Using exports and imports together (2020-21):

- **191 of 239** partner countries trade with Pakistan **in both directions**
- Total exports: Rs. 4.10 trillion · Total imports: Rs. 8.99 trillion, so imports are about **2.2× exports**

| Largest deficits (Pakistan buys more) | Balance (Rs. '000) | Largest surpluses (Pakistan sells more) | Balance (Rs. '000) |
|---|---|---|---|
| China | −2,086,159,602 | U.S.America | +366,069,051 |
| United Arab Emirates | −714,765,326 | United Kingdom | +219,415,237 |
| Indonesia | −482,784,809 | Netherlands | +117,150,731 |
| Saudi Arabia | −359,226,981 | Spain | +105,980,379 |
| Qatar | −250,693,661 | Bangladesh | +92,269,644 |

### What this adds to the project
- A **directed network** with two kinds of edges (Pakistan → country for exports, country → Pakistan for imports). Each country gets an "in" and an "out" weight.
- **New features for ML:** a country's trade balance, whether it is also a supplier, and its cluster in *both* networks.
- **New questions:** do countries that supply Pakistan's inputs (e.g. cotton, machinery) also buy its finished goods?

---

## 6. Recommended project framing

```
Raw reports ─► Parsing ─► Text cleaning (commodity + country names)
                               │
                               ▼
        Bipartite Country–Product networks (exports + imports)
        centrality, communities, similarity, trade balance
                               │
                               ▼
        Features (network + text + historical values)
                               │
                               ▼
   Supervised ML: Classify trade change (grew/declined/new/lost)
                  or Rank new export markets (link prediction)
```

- **Start with:** the 6 complete export `.txt` files and the 4 complete import `.txt` files (2015-16, 2017-18, 2018 Jul–Dec, 2020-21). Together these give **exports for every year from 2014-15 to 2020-21** and **imports for 2014-15 to 2017-18, 2019-20 and 2020-21**.
- **Optional fix:** the 2016-17 import file is still cut off (85%), but its data is already covered by the 2017-18 file.- **Add later (optional):** the 2022–24 D-10 PDFs after table extraction, for recent data. (The 2014-15 import PDF is no longer needed, because the 2015-16 file covers that year.)
- **Ignore:** the production index PDF.

---

## Appendix: Parser used

Python with `pandas` and `networkx` (`networkx` provides Louvain community detection).

```python
import re, pandas as pd
HS = re.compile(r'^\s*(\d{6,8})\s+(.{1,30}?)\s*(NO|KG|MT|LTR|SQM|DOZ|PAIR|M|SET|CUM|GRAM|CARAT|U|\w{1,4})?\s+((?:--|[\d,]+)(?:\s+(?:--|[\d,]+)){7})\s*$')
CT = re.compile(r'^\s{5,}([A-Za-z][A-Za-z .,&/\'()-]+?)\s{2,}((?:--|[\d,]+)(?:\s+(?:--|[\d,]+)){7})\s*$')
def num(x): return 0 if x=='--' else int(x.replace(',',''))
def parse(path, flow):
    rows=[]; hs=desc=None
    for line in open(path, encoding='latin-1'):
        m=HS.match(line)
        if m:
            hs, desc = m.group(1), m.group(2).strip(); continue
        m=CT.match(line)
        if m and hs:
            v=[num(x) for x in m.group(2).split()]
            rows.append(dict(flow=flow, hscode=hs, commodity=desc, country=m.group(1).strip(),
                             qty_cur=v[2], val_cur=v[3], qty_prev=v[6], val_prev=v[7]))
    return pd.DataFrame(rows)
```
