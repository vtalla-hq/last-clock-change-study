# Prior art check, 2026-12-26

**Verdict: PASS.** I couldn't find another before-and-after analysis of November 2026
electricity demand in BC or Alberta. The method is well established, though, and the closest
paper already covers the same provinces for 2001-2015. The new part is the event and the open,
repeatable pipeline. It is not the question or the technique.

This is a search result, not proof. See "Limits".

"Opened" means the page or paper was read. "Search result" means the claim comes from a
search summary and the page itself was not read.

## Closest matches

### 1. Shaffer, "Location matters: daylight saving time and electricity use" (2017; journal version 2019)
- [Preprint, MPRA 84053](https://mpra.ub.uni-muenchen.de/84053/1/MPRA_paper_84053.pdf) (opened, full text). [Journal page](https://onlinelibrary.wiley.com/doi/abs/10.1111/caje.12407) (search result; numbers below are from the preprint and may differ in the journal).
- **What it does:** hourly demand for Canadian provinces, 2001-2015 (BC and some others from 2007). The main model uses the changing dates of the clock change. A second model is a difference-in-differences with Saskatchewan as the comparison. It also estimates effects by hour for BC and Alberta.
- **What this project does that it doesn't:** measures what happened when BC and Alberta skipped the November 2026 change, with a plan committed beforehand and public code.

### 2. Bircan and Wirsching, "Daylight saving all year round? Evidence from a national experiment" (EBRD working paper, 2020; Energy Economics, 2023)
- [Working paper](https://www.ebrd.com/content/dam/ebrd_dxp/assets/pdfs/office-of-the-chief-economist/working-papers/working-papers-2020/WP-251.pdf) (opened, abstract and selected passages). [Journal page](https://www.sciencedirect.com/science/article/abs/pii/S0140988323005911) (blocked; publication details from a search result).
- **What it does:** the same kind of event. Turkey stayed on daylight time from October 2016. Hourly difference-in-differences with placebo runs. Little change in the daily total, but about 3.1% more use at 7:00 and 2.6% less at 17:00.
- **What this project does that it doesn't:** compares regions that skipped the change with regions that made it. Turkey changed as a whole country, so that paper compares hours and years instead.

### 3. Rivers, "Does Daylight Savings Time Save Energy? Evidence from Ontario" (2017; journal issue 2018)
- [SSRN](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2772048) (blocked, abstract unverified). [Authors' summary, C.D. Howe](https://cdhowe.org/publication/rivers-shaffer-does-daylight-saving-time-reduce-energy-consumption-part-1/) (opened).
- **What it does:** estimates that daylight time cut Ontario's electricity use by about 1.5%, mostly around the spring change.
- **What this project does that it doesn't:** covers BC and Alberta after 2026 and uses Ontario as a comparison, not as the subject.

## Other studies of the same design

| Study | What it does | What this project adds |
|---|---|---|
| [Kotchen and Grant, Indiana](https://resources.environment.yale.edu/kotchen/pubs/revDSTpaper.pdf) (search result) | Household bills around Indiana's 2006 adoption; about 1% more use | Hourly grid demand, and an end to clock changes, not a start |
| [Choi, Pellen and Masson, Western Australia](https://www.researchgate.net/profile/Virginie_Masson/publication/318255316_How_Does_Daylight_Saving_Time_Affect_Electricity_Demand_An_Answer_Using_Aggregate_Data_from_a_Natural_Experiment_in_Western_Australia/links/5a21e150a6fdcc8e86650d5f/How-Does-Daylight-Saving-Time-Affect-Electricity-Demand-An-Answer-Using-Aggregate-Data-from-a-Natural-Experiment-in-Western-Australia.pdf) (search result) | Difference-in-differences; little effect on the total, some shift between hours | Winter mornings at Canadian latitudes |
| [Kudela and co-authors, Slovakia](https://www.econstor.eu/bitstream/10419/203222/1/1664622063.pdf) (search result) | Hourly data 2010-2017; savings of roughly 1% a year | Places that skipped a change |

## Commentary and predictions from 2026

- [The Hub, 27 April 2026](https://thehub.ca/2026/04/27/how-albertas-proposed-clock-change-impacts-martinis-renewables-productivity-even-energy-independence/) (opened). Shaffer says daylight time raises Alberta demand, that it "will save in the evening peak, but it will increase in the morning peak", and that habits may adapt to a permanent change. Comment before the event, no new data.
- [EnergyRates.ca](https://energyrates.ca/how-permanent-daylight-savings-could-affect-albertas-electricity-market/) (opened, undated, 2026). Projects about 1% more Alberta demand from earlier studies. A prediction.
- [The Danload, 5 November 2026](https://danload.substack.com/p/where-noon-went) (opened). Written after the change. History and sunrise times; no BC or Alberta demand analysis.
- [Eurasia Review, 19 November 2026](https://www.eurasiareview.com/19112026-daylight-saving-time-energy-savings-or-higher-costs-oped/) (opened). Opinion piece on Turkey and Indiana. No Canadian data.
- [Bloomberg, 30 October 2026](https://www.bloomberg.com/news/articles/2026-10-30/what-the-latest-research-says-about-energy-savings-from-daylight-saving-time) (blocked, contents unverified). Published before the change, so it can't contain November results.

## Code repositories

No GitHub repository I found measures this event.

- [FlyinHedgehog/dst-impact-analysis](https://github.com/FlyinHedgehog/dst-impact-analysis): README describes a review of Turkey's permanent daylight time. Not Canadian.
- [Damorgal/Electrical-energy-consumption-daylight-saving-time](https://github.com/Damorgal/Electrical-energy-consumption-daylight-saving-time): README describes statistical comparisons for a region of Mexico. No comparison region is mentioned.
- [bougtoir/dst-sas-energy](https://github.com/bougtoir/dst-sas-energy): simulation of clock and schedule options, not measured demand.
- [aldervale/vancouver-pdt](https://github.com/aldervale/vancouver-pdt): Vancouver daylight infographic. No electricity data mentioned.

This project adds measured hourly demand, a comparison group and published placebo tests.
READMEs were read; the code was not.

## Facts checked

### Who changed clocks on 1 November 2026

| Place | Changed clocks? | Legal status |
|---|---|---|
| BC, most of it | No, stays UTC-7 | Interpretation Amendment Act, 2019, in force 9 March 2026 by Order in Council 63/2026, approved 2 March ([BC Gazette](https://free.bcpublications.ca/civix/document/id/bcgaz2/bcgaz2/v69n04_20-2026)) |
| Alberta | No, stays UTC-6 | Bill 31 got royal assent 14 May 2026 ([timeanddate](https://www.timeanddate.com/news/time/alberta-permanent-dst.html)). The Official Time Act was proclaimed 18 June 2026 by OC 204/2026 ([tz list](https://lists.iana.org/hyperkitty/list/tz@iana.org/message/C3Y3DHRYYI7FORENQ3N2ZL52YMDT5CYI/)). [Alberta's page](https://www.alberta.ca/albertas-new-time-system) gives 1 November as the practical start. The order itself was not opened |
| Manitoba | No, stays UTC-5 | [Official Time Amendment Act, S.M. 2023, c. 4](https://web2.gov.mb.ca/laws/statutes/2023/c00423.php?lang=en). Proclamation signed 25 September 2026 ([CP24](https://www.cp24.com/news/canada/2026/09/25/manitoba-premier-says-time-changes-are-officially-over-with-proclamation-signing/)). Legal date 31 October 2026 per the [tz database notes](https://raw.githubusercontent.com/eggert/tz/main/NEWS); proclamation text not opened |
| Saskatchewan | No, and it didn't before | UTC-6 all year. [Time Act, 2026](https://www.saskatchewan.ca/government/news-and-media/2026/october/30/it-was-only-a-matter-of-time-saskatchewans-new-time-act-in-effect-october-30) in force 30 October 2026. It kept Lloydminster from being out of step |
| Ontario, most of it | Yes | The Central Time northwest stayed on UTC-5: [Ontario's plan](https://news.ontario.ca/en/release/1008130/ontario-moving-to-permanent-daylight-saving-time-in-parts-of-northwestern-ontario), with the regulation reported in the tz database notes |
| Quebec, most of it | Yes | On 28 October 2026 the government said this would be [the last change](https://www.quebec.ca/nouvelles/actualites/details/le-gouvernement-du-quebec-souhaite-mettre-fin-au-changement-dheure-72823). It still needs a bill, with no date set |

Atlantic provinces changed clocks, and Yukon and the Northwest Territories did not
([Wikipedia](https://en.wikipedia.org/wiki/Daylight_saving_time_in_Canada), opened; not
checked against each government).

BC has exceptions. The northeast was already on UTC-7 all year. The southeast largely follows
Alberta. Golden was reported in September as
[planning to turn its clocks back](https://www.ctvnews.ca/calgary/article/bc-mountain-town-falls-back-an-hour-scrapping-alberta-time/)
to join the rest of BC. See [BC's page](https://www2.gov.bc.ca/gov/content/governments/celebrating-british-columbia/daylight-saving-time).

### What Shaffer's 2017 preprint found

Effect of daylight time on electricity use. Standard errors in brackets.

| Province | Main model (Table 2, model 4) | Against Saskatchewan (Table 3) |
|---|---|---|
| BC | -1.27% (1.10) | -1.76% (0.13) |
| Alberta | +1.54% (0.48) | +1.09% (0.07) |
| Manitoba | +1.56% (0.66) | +0.05% (0.11) |
| Ontario | -1.00% (0.53) | -1.36% (0.10) |

Values are log points shown as percent. The table's row labels are offset in the extracted
text; the paper's prose gives the same main-model figures, rounded.

### Corrections to the brief

1. **The count of "two provinces changed" is wrong.** Three newly skipped the change: BC, Alberta and Manitoba. The brief mentions Manitoba under Data, but its limits section says two. Say "two provinces we can study" if Manitoba is left out for lack of data.
2. **The BC finding is weaker than the brief suggests.** The signs are right: down in BC and Ontario, up in Alberta. But BC's main estimate is smaller than about 1.2 standard errors, so it can't be told apart from zero. Ontario's is borderline. The Saskatchewan comparison is much tighter, but it uses plain robust errors, which probably overstate certainty.
3. **"The opposite direction" needs care.** Shaffer estimated the effect of being on daylight time. Skipping the November change means staying on it, so his signs carry over directly: BC down, Alberta up. Don't flip them.
4. **The main estimates cover about seven weeks** around the spring and fall changes. December and January are outside that window, so they are an extrapolation, not a test of his result.
5. **Ontario is not a perfectly clean comparison.** Its northwest also skipped the change. More important, Ontario's own demand responds to the clock change. Compare with earlier Novembers, when all of them changed.
6. **Consider Saskatchewan as a second comparison.** It never changes clocks, and Shaffer used it. Whether its hourly data is public was not checked.
7. **Timezone data 2026e or newer is right.** BC arrived in 2026b, Alberta in 2026c and Manitoba in 2026e. These releases place the switch at 2:00 on 1 November as a temporary workaround, so the legal dates above won't match the files.

## Search terms used

Web search:
- BC Alberta stopped changing clocks November 2026 electricity demand before after
- Shaffer daylight saving electricity Canada; Shaffer permanent daylight time 2026; Shaffer November 2026 Alberta Time AESO load
- Antweiler, Leach or Shaffer blog November 2026
- AESO or BC Hydro permanent daylight time peak demand
- December 2026 early data, power grid, economist
- thesis, working paper or dashboard on the 2026 natural experiment
- arXiv or SSRN 2026, abolishing daylight saving, synthetic control
- permanent daylight time studies for Turkey, Russia, Jordan and Mexico
- Rivers 2017 Ontario
- Hacker News British Columbia daylight time electricity
- legal status searches for each province

GitHub repository search: combinations of daylight saving, DST, clock change or permanent
daylight with electricity, energy, load, demand, AESO, IESO or difference-in-differences.
Hacker News story search: "daylight time", plus four electricity phrases with no hits.

## Limits

- Google Scholar, SSRN and arXiv were not searched directly. Web search was used to reach them, so a very recent working paper could be missed.
- GitHub search covered repository names and descriptions, not code. Two queries hit a rate limit and were replaced with similar ones.
- Bloomberg, CBC, SSRN and ScienceDirect blocked access.
- Social media, paywalled reports, regulatory filings and unpublished work were not covered.
- No November 2026 demand values were looked up or recorded.
- Someone may publish at any time. Repeat this search before the write-up goes out.
