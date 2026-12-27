# The last connected person

## A data story of food, phones, and health information in Pakistan

**Dataset:** HIES 2024-25 Phase 1, cleaned microdata  
**Unit:** 30,123 households and 184,564 people, weighted to about 40.1 million households  
**Lifecycle:** Obtain, Scrub, Explore, Model, iNterpret

A national average can hide the household that matters. In this survey, 18.4% of households experienced moderate or severe food insecurity on a raw FIES score. That number is real, and it is not the story. The story is who sits inside that 18.4%, who in the house can get online, and whether anyone in the house uses the internet to look up health information.

This project asks five linked questions:

1. Where is moderate or severe food insecurity concentrated, and what does the food basket look like?
2. Who is left out of meaningful digital life: not only internet use, but phones, accounts, and skills?
3. Do disconnected and food-insecure households also miss health information and care?
4. As household consumption rises, which Ghani-style living-standard markers move, and do the phone and account gaps close?
5. Can a model flag at-risk households, explain the flag, and retrieve similar households from the national sample?

The five course building blocks map as follows. **Big data** is the 2.25 million cleaned consumption rows. **Social network analysis**, in the limited form this survey allows, is the kinship graph inside each household. Households are not linked to one another, so this is not a national social network. **Information retrieval** treats each household food basket as a document and retrieves nearest neighbours. **Machine learning** predicts moderate or severe food insecurity. **NLP** is out of scope: the survey is coded, not free text.

---

## 1. Obtain

The source is the Pakistan Bureau of Statistics HIES 2024-25 Phase 1 extract already cleaned in `outputs/cleaned/`. The QC run on 11 December 2026 found 26 Stata files, 0 failed checks, and household weights that reproduce the published total of about 40.1 million households.

Files used here:

| File | Grain | Why it is in the story |
|---|---|---|
| `plist_roster` | person | age, sex, kinship IDs |
| `sec_05m4_fies` | household | food insecurity experience |
| `sec_02c_ict` | person | phone, internet, accounts, health-information seeking |
| `sec_05m1_housingchar` | household | rooms, fuel, smartphone, internet facility |
| `sec_05m2_watersanitation` | household | water, toilet, soap |
| `sec_2ab_education` | person | literacy |
| `sec_1b_emp_income` | person | work and digital-platform work |
| `Sec_04e_decisionmaking` | woman 15-49 | who decides food purchases |
| `Sec_03a_diarrhoea` | child | illness and care seeking |
| `sec_03c_malaria` | person | malaria/dengue and TB knowledge |
| `sec_6a_consum_exp` | item | 2,252,450 cleaned consumption rows |
| `weight` | PSU | survey weights |

Survey weights are merged on `prcode`. National shares in this report are weighted. Model training uses the sample households, not the weights, and that limitation is stated later.

## 2. Scrub

Phase 1 already handled keys, labels, sentinel codes, and item-total rows. This project adds analysis rules only:

- FIES yes/no items `q1` to `q8` are scored only when all eight answers are present: 27,772 households. Raw score 4 or higher is treated as moderate or severe; 7 or higher as severe. This is a transparent raw-score rule, not the FAO Rasch prevalence used for SDG reporting.
- ICT comparisons use people aged 15 and over, because the female ICT module starts earlier than the male module.
- Kinship edges use spouse, father, and mother IDs only when the relative is present in the same household. Codes 98 and 99 stay non-links.
- Food diversity still uses the food-item list. A separate consumption rank annualises Section 6 with the 2024-25 questionnaire recall periods: Part A food times 26, Parts B and C times 12, Parts D and E left as yearly amounts. House rent is yearly in this round.
- Islamabad is split out with the pipeline flag, because some files code it inside Punjab.
- Skip-pattern blanks stay missing. They are not filled with zero.

## 3. Explore: the story in seven movements

### Movement 1. Hunger is provincial, and the basket gets narrower

Weighted moderate or severe food insecurity:

| Area | Rate |
|---|---:|
| Balochistan | 27.2% |
| Sindh | 23.5% |
| Punjab | 17.4% |
| Islamabad | 14.5% |
| KP | 12.2% |
| Pakistan | 18.4% |

Severe food insecurity is 8.5% nationally. Rural households are at 19.9% moderate or severe; urban households at 16.2%. The provincial gap is larger than the rural-urban gap.

The consumption file makes the same point in the language of the basket. Food-insecure households recorded 24.2 distinct Part A food items in the fortnight. Other households recorded 28.5. Fruit items, rooms per person, and literacy later become leading model signals. Hunger here is not only "less money". It is a thinner diet, tighter housing, and fewer literate adults.

![Food insecurity by province](../outputs/figures/01_fies_by_province.png)

![Food diversity](../outputs/figures/05_food_diversity.png)

### Movement 2. The telecom gap is not the internet-use gap

These rates are weighted survey statistics, not model estimates. Each adult was asked the question directly.

Among adults 15 and over, weighted internet use is 60.1% for men and 59.3% for women. Approximate 95% intervals, using a Kish effective sample size, are about 59.7–60.6% and 58.8–59.7%. A dashboard that stops at "who used the internet" will report that the gender gap has almost closed.

It has not. The survey separates three different things:

- `s2cq01`: used a cell phone in the last three months
- `s2cq02`: owns a cell phone
- `s2cq15`: currently has a bank account, a mobile-money account such as Easypaisa, JazzCash, or Omni, or both

That last item is a financial account. It is not a Facebook, WhatsApp, or other social-media account.

| Indicator, adults 15+ | Men | Women |
|---|---:|---:|
| Used the internet | 60.1% | 59.3% |
| Used a phone | 96.6% | 90.5% |
| Owns a phone | 81.2% | 36.7% |
| Owns a smartphone | 50.4% | 23.9% |
| Has a bank or mobile-money account | 49.6% | 8.3% |

Most adult women used a phone. Only 36.7% owned one. Half of adult men have a bank or mobile-money account. Fewer than one in twelve adult women do.

The national internet near-tie is not hiding a large rural female internet gap. Rural internet use is 52.8% for men and 50.0% for women. Urban use is 70.3% for men and 73.1% for women. The ownership and account gaps remain large in both places. Rural women own a phone at 28.4%, against 78.3% of rural men.

The sharper question is whether women who are already online still lack their own financial account. They do. Among women who used the internet, 88.1% have no bank or mobile-money account. Among men who used the internet, the figure is 37.9%. For rural women online, 91.9% have no such account.

For a telecom or mobile-money operator, the unfinished market is not "get women onto WhatsApp". Many women already use a phone and the internet, often on a device they do not own, and usually without an account in their own name.

Households tell the same story from the other side. 72.0% of households have at least one internet user. 28.0% have none. Among households with no internet user, moderate or severe food insecurity is 33.1%. Among households with at least one user, it is 12.8%. The connectivity gap and the food gap travel together, in rural and urban areas alike.

People who stayed offline could cite more than one reason. Among offline respondents, 41.3% said they did not need the internet, 29.9% said they did not know how to use it, and 21.5% said the cost was too high. Coverage failure, "service not available in the area", was cited by 9.8%. Skills, perceived usefulness, and price are the larger telecom problems in this file.

![Digital gender gap](../outputs/figures/03_digital_gender_gap.png)

![Digital gender gap by region](../outputs/figures/03b_digital_gender_by_region.png)

![Online without an account](../outputs/figures/03c_online_without_account.png)

![Food insecurity by internet access](../outputs/figures/02_fies_by_internet_region.png)

![Reasons offline](../outputs/figures/06_reasons_offline.png)

### Movement 3. Health information follows the same divide

The ICT module asks whether an internet user looked up health information on injury, disease, or nutrition. Among adults who were online, 13.4% of men and 8.2% of women did so. At household level, 18.6% of food-secure households had at least one member who sought health information online. Among food-insecure households the figure is 12.3%.

The offline health modules show why this matters. 6.5% of households reported a child with diarrhoea. In those households, 77.1% consulted someone and 60.3% gave ORS. Consultation was 78.3% where the household had an internet user and 74.8% where it did not. That care-seeking gap is smaller than the food and account gaps. Digital health is not yet the main path to a clinic. It is an unequal extra channel, used less by women and less by food-insecure homes.

16.6% of households reported malaria or dengue in the past year. Soap use, at 87.0% of households, later appears in the model as a marker of household conditions, not as a treatment effect.

![Health information seeking](../outputs/figures/04_health_information.png)

### Movement 4. Inside the household, one person often holds the connection

HIES does not record friendships or ties between families. The only network the roster supports is inside the household. Nodes are members. Edges are spouse or parent links that land inside the roster. Mean weighted kinship density is 0.56. About 5.0% of members have no such link inside the household. This is within-household kinship structure, not a social network of Pakistani families.

Two findings cut against a simple slogan:

- Three-generation households have **lower** moderate or severe food insecurity, 12.1% versus 19.7%. Extended living is not, in this file, a hunger marker by itself.
- 11.1% of households have exactly one adult internet user and at least two adults. Call that person the information broker. Broker households have slightly **higher** food insecurity, 21.2% versus 18.1%.

The example below is a food-insecure broker household of six. The only internet user is a 15-year-old male. The head, the mother, and the other children are offline. A health message, a price alert, or a mobile-money prompt that assumes "the household is connected" never reaches the people who buy food or care for a sick child.

![Food-insecure broker household](../outputs/figures/08_network_food_insecure_broker.png)

![Food-secure connected household](../outputs/figures/08_network_food_secure_connected.png)

### Movement 5. Money raises internet use. It does not give women an account.

The earlier movements showed a national pattern: adult men and women use the internet at almost the same rate, while phone ownership and financial accounts remain far apart. A consumption rank asks a sharper question. If the remaining gaps are mostly a money problem, they should shrink in richer households. If they stay wide, or widen, then a higher living standard is not enough.

The rank is a reconstruction, not the official PBS quintile and not Ghani's $2 to $10 middle class. Monthly per capita consumption in this file averages Rs 13,552, against the published HIES figure of Rs 13,240. The reconstructed quintile bounds sit close to the published bounds. Quintiles split the weighted population into five groups of about 20% each. Q1 is the poorest fifth. Q5 is the richest fifth.

Two results from that rank belong with the digital story.

**Internet-use parity hides the ownership and account gaps.** "Parity" means the share of adult men who used the internet is almost the same as the share of adult women. In Q1 those rates are 34.0% and 30.7%. In Q5 they are 81.4% and 82.2%. A chart of internet use therefore says the gender gap has closed, and that richer households are simply more connected.

That reading is incomplete. A woman can use a phone she does not own, and she can use the internet without a bank or mobile-money account in her own name. Phone ownership and account ownership measure control and financial inclusion. Internet use measures access, often shared access.

**The gaps do not close in the same way as households get richer.** Phone ownership rises for women, from 16.3% in Q1 to 61.7% in Q5, but men remain ahead: 71.7% versus 89.9%. The ownership gap narrows from 55 to 28 percentage points and stays large. Account ownership moves the other way. Women's accounts rise only from 3.2% to 18.5%. Men's accounts rise from 27.9% to 70.7%. The account gap therefore widens from 25 to 52 percentage points. Richer homes put more men on an account. They do not bring women along at the same pace.

Online health-information seeking stays uncommon. Among adults already online, 18.2% of men and 12.4% of women in Q5 looked up health information, against 11.0% and 8.4% in Q1.

Food insecurity and connectivity do move with the rank. Moderate or severe food insecurity is 37.7% in Q1 and 6.4% in Q5. The share of households with at least one internet user rises from 43.3% to 90.0%. Consumption rank organises hunger and household connectivity. It does not organise women's accounts.

![Digital levels by consumption quintile](../outputs/figures/16b_digital_levels_by_quintile.png)

![Gender gaps by consumption quintile](../outputs/figures/16_gaps_by_quintile.png)

![Food insecurity and internet by quintile](../outputs/figures/17_fies_internet_by_quintile.png)

### Movement 6. The 2011 durable ladder has moved

Ghani's 2011 sequence was a television, then a washing machine and refrigerator, then a motorcycle, with a car and air conditioner marking the top. Section 7 records what the household presently owns. Housing records the household smartphone.

That sequence no longer holds in the same order. The fan is already common in the poorest fifth, at 83.8%. The motorcycle is not a late purchase: 35.5% of Q1 households own one, above the television at 21.4% and the refrigerator at 18.9%. The smartphone now sits on the early part of the ladder. Household smartphone ownership is 33.8% in Q1 and 83.8% in Q5, close to the washing machine by the top of the rank.

The steep middle rungs are still appliances. From Q1 to Q5, washing-machine ownership rises from 25.4% to 85.9%, and refrigerator ownership from 18.9% to 83.2%. Television ownership rises from 21.4% to 77.8%. Sewing-machine ownership rises from 28.7% in Q1 to 57.5% in Q5, then levels off. The top of the ladder is still thin. In Q5, 24.7% of households have a computer or laptop, 31.2% an air conditioner, and 20.1% a car. In Q1 those three rates are all under 1%.

The basket changes in the direction Ghani described. Food falls from 51.2% of annual consumption in Q1 to 34.2% in Q5. The essential-food share falls from 28.7% to 11.2%. Fruit, transport, and education take a larger share. Health stays near 3% across the rank.

Household profiles move as well. Average household size falls from 7.6 in Q1 to 4.7 in Q5. Rooms rise from 1.9 to 3.1. The share of households with at least one member who completed intermediate or higher education rises from 9.8% to 58.3%. Rural households still cook with gas far less often than urban households, 14.3% versus 74.1%, and they receive remittances more often, 23.9% versus 14.9%.

These ranks are relative. They show who is better off inside this survey. They do not place a household in Ghani's PPP middle class.

![Durable ladder by quintile](../outputs/figures/14_durable_ladder.png)

![Engel shares by quintile](../outputs/figures/15_engel_shares.png)

### Movement 7. The remaining gaps survive a closer look

The quintile averages could still be a rural story, a schooling story, or a story about women who are offline. The closer cuts say otherwise.

Rural and urban households show the same account pattern. In the richest rural fifth, 65.0% of men have a bank or mobile-money account and 12.8% of women do. In the richest urban fifth the rates are 74.2% and 22.5%. The account gap widens from Q1 to Q5 in both places: from 24 to 52 percentage points in rural areas, and from 28 to 52 in urban areas. Internet use converges in both places.

Being online is still not the same as holding the account. Among women who used the internet, 95.5% had no account in Q1 and 78.4% had none in Q5. Among online men in Q5, 23.9% had no account. Online women also often use a phone they do not own: 82.0% in Q1 and 34.3% in Q5. In the richest fifth, 83.8% of households have a smartphone, while 51.4% of adult women own a smartphone themselves.

Education and paid work raise women's accounts. They do not close the gap. In Q5, 35.7% of women with intermediate or higher education have an account, against 90.8% of men with that education. Women in paid work reach 65.2%. Women whose main status is housekeeping, the largest group in Q5, are at 13.1%. Women aged 15 to 24 in Q5 use the internet at 88.6%, own a phone at 48.1%, and have an account at 11.7%.

Mobile money is a small part of women's accounts in this file. In Q5, 4.1% of women have a mobile-money account only, against 17.0% of men. Among households that already have an internet user, 71.6% of Q5 homes still have no adult woman with an account.

The offline reasons stay gendered even in richer homes. Among Q5 women who did not use the internet, 55.5% said they did not know how. Among Q5 men offline, that share is 26.5%. "Not allowed" is cited by 2.3% of offline Q5 women and by almost no offline Q5 men.

Food and connectivity still travel together inside the rank. Joint food-insecurity and offline risk falls from 25.4% of Q1 households to 1.9% of Q5 households. Even in Q5, households with no internet user have a 18.7% food-insecurity rate, against 5.0% where someone is online. Broker households become less common, from 11.2% in Q1 to 7.7% in Q5, and they remain part of the connected picture.

![Internet use and accounts by region and quintile](../outputs/figures/18_internet_account_by_region_quintile.png)

![Online exclusion by quintile](../outputs/figures/19_online_exclusion_by_quintile.png)

The joint distribution is the planning table:

| Profile | Weighted share of households |
|---|---:|
| Food secure and connected | 63.0% |
| Food secure but offline | 18.5% |
| Food insecure, some internet | 9.3% |
| Food insecure and offline | 9.2% |

The last group, about one household in eleven, is the joint-risk group for both a food programme and a connectivity programme.

![Joint profiles](../outputs/figures/07_joint_profiles.png)

## 4. Model

The prediction task is binary: did the household have a raw FIES score of 4 or higher? Features exclude the eight FIES answers. They include housing, literacy, work, WASH, food-basket diversity, kinship density, internet and account shares, women's voice in food decisions, and recent child diarrhoea or malaria/dengue.

The sample is split by PSU, so households from the same `prcode` stay together. The split has 20,807 training households from 1,609 PSUs and 6,965 test households from 537 PSUs. The test positive rate is 19.2%.

| Model | ROC-AUC | PR-AUC |
|---|---:|---:|
| Logistic regression, balanced | 0.751 | 0.411 |
| LightGBM, balanced | 0.770 | 0.450 |

At a 0.50 threshold, LightGBM recalls 68.3% of food-insecure test households. Precision is 36.7%, about twice the base rate. That is a screening aid, not a targeting list.

### Explainability

SHAP values on the LightGBM model show what moved the prediction. The largest mean absolute contributions are rooms per person, adult literacy, fruit items in the food basket, living in KP, and household smartphone ownership. Internet share and account share also contribute.

Direction is read together with the raw rates, not from the beeswarm alone. Fewer rooms per person, lower literacy, no smartphone, and a narrower basket line up with higher observed food insecurity. Flush-toilet status is weaker and changes once province and urban location are taken into account, so it is not treated as a standalone lever.

![Model curves](../outputs/figures/11_model_curves.png)

![SHAP summary](../outputs/figures/12_shap_summary.png)

![SHAP importance](../outputs/figures/13_shap_bar.png)

## 5. Information retrieval, on top of the big consumption file

Each household becomes a document. The words are the Part A food-item codes it consumed. TF-IDF and cosine nearest neighbours then answer a retrieval question: if a rural, offline, food-insecure household walks in, which other households look like it?

Over 200 such queries, the 10 nearest neighbours were themselves moderate or severe food-insecure in 41.5% of cases. The sample base rate is 19.3%. Retrieval lift is 2.15. The same neighbours were offline in 50.7% of cases. A narrow basket is not a diagnosis, but it retrieves households that share the risk.

One query household in rural Punjab had recorded 11 food items. Several of its nearest neighbours were also rural Punjab households with 9 to 15 items, and several were food insecure and offline. The neighbour table is in `outputs/tables/retrieval_example_neighbors.csv`.

![Retrieval lift](../outputs/figures/10_retrieval_lift.png)

## 6. Interpret: what to do with the story

**For a food or social-protection programme.** Do not allocate only by province, and do not allocate only by "has a smartphone". Balochistan and Sindh are the high-prevalence provinces. Inside every province, the household with no internet user has about two and a half times the food-insecurity rate of a household with a user. The joint-risk group is 9.2% of households.

**For a telecom or mobile-money operator.** Internet-use parity between adult men and women is the wrong success metric. Phone ownership is 81.2% versus 36.7%. Bank or mobile-money account ownership is 49.6% versus 8.3%. Among women already online, 88.1% still have no such account. The consumption rank makes the account problem sharper: in the richest fifth, 70.7% of men have an account and 18.5% of women do. That gap is about 52 percentage points in both rural and urban Q5. Among women already online in Q5, 78.4% still have no account. College education and paid work raise women's account rates, and housekeeping remains the low-account group. Offline people more often lack need or skill than coverage. Offline women in Q5 most often say they do not know how to use the internet. In 11.1% of households, one person is the only adult online. Products, agent networks, and health or price services have to reach that broker and the people who depend on them. A household smartphone is now an early durable, not a marker of the top quintile alone.

**For a health programme.** Online health-information seeking is uncommon, lower for women, and lower in food-insecure households. Child diarrhoea care-seeking is already high and only slightly lower in offline households. Digital health content should be built for the broker, in plain language, and should not be assumed to replace the clinic visit.

**What this does not show.** These are associations in one cross-section. Internet use, phone ownership, and account ownership do not, by themselves, cause food security. The FIES rates here are raw-score rates, not FAO Rasch rates. The confidence intervals are Kish approximations, not full survey-design variances. The model is unweighted. The train-test split keeps PSUs intact, but it is still one split. The consumption rank annualises the 2024-25 recall periods and lands close to the published HIES averages, but it is not the official PBS aggregate and it is not a 2005 PPP middle-class class. Women's food-decision voice is not a simple protective marker in the raw rates, and it is reported as a model feature rather than a causal claim. The household graphs are kinship links inside the roster, not observed ties between families.

## Reproduce

From the dataset folder:

```bash
python -m pip install -r project/requirements.txt
python project/src/run_pipeline.py
```

The notebook `project/notebooks/hies_food_digital_health.ipynb` walks the same OSEMN path and displays the tables and figures.
