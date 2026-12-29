# Improvement report: code for the aggregate regression of AI exposure and employment growth, 2012 to 2022

| | |
|---|---|
| Study | Who will be the workers most affected by AI? A closer look at the impact of AI on women, low-skilled workers and other groups |
| Authors | Marguerita Lane, 2024 |
| Version used | OECD Artificial Intelligence Papers No. 26, October 2024, https://doi.org/10.1787/14dc6f89-en |
| Census score before | 3 of 7: method described in detail; no code or data published |
| Census score after | 4 of 7: the code now exists; it cannot run, because the link of abilities to survey tasks behind the exposure measure is not published and two of the inputs need an application; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Opus 5.5 (search, code and tests), under the census project's improvement protocol |
| Cost | 6.34 dollars at API list prices: 3.56 for the searches, the code and its checks and 2.78 for the second check and this repository |

## 1. Summary
The paper describes its method in detail, and no code or data have been published. This improvement adds Python code, written from the paper and from the companion paper it sends the reader to, for its main number: in Annex B, Table A B.1, column 2, the coefficient on exposure to AI with controls is 64.09928 (robust standard error 19.2406, 786 country-occupation cells), and one standard deviation of exposure (0.176) times it gives the 11.3 percentage points of higher employment growth from 2012 to 2022 (p. 28 and p. 59). The code is tested on made-up files only, so the new score says that the steps now exist as code, not that the number has been computed again.

## 2. What the authors published
The paper. It has no data or code availability statement. On 28 December 2026 these places were searched: GitHub repository search (two queries, no result), the DataCite index (which covers openICPSR, Zenodo, Dryad, Mendeley Data and figshare; no candidate), the Zenodo search by title (no result). The OSF search and the OECD page of the paper refused the script (HTTP 403); the OECD page can be opened in a browser. Earlier searches by the census project (22 December 2026) found nothing either.

## 3. What was improved
Two modules, a runner and a settings file, in `improved/code/`.
- `chain.py` holds each step. Exposure of each O*NET ability to AI from the public matrix of Felten, Raj and Seamans (all ten applications, weight 1, as in their 2021 measure that the paper uses). Mean frequency of each task of the Survey of Adult Skills (PIAAC) by country and two-digit ISCO-08 occupation. Ability intensity and exposure by country and occupation, as in Georgieff and Hyee (2021), which the paper follows (Box 2.1). Employment and employment in tradable sectors by country, occupation and year from EU-LFS, US CPS and UK-LFS person records, with crosswalks from US and UK codes to ISCO-08. The software, robot and offshorability controls from US occupation scores, averaged within two-digit ISCO-08 with US full-time-equivalent weights. The sample (22 countries, 36 occupations, cells with every variable), exposure scaled from 0 to 1, and the regression of the equation on p. 28: OLS with country and one-digit occupation effects and robust (HC1) standard errors. It returns columns 1 and 2 of Table A B.1 with and without controls, the standard deviation of exposure and the converted headline.
- A reader for Eurostat's free table of employment by two-digit occupation (lfsa_egai2d), as a stand-in for the EU-LFS counts. It is off by default; it has no industry, so the trade control cannot come from it.
- `run_all.py` runs the chain from one folder of inputs, stops with a clear message when an input is missing, and lists the cells dropped for a missing variable.
- `settings.json` holds every open choice of section 6 as a named switch.

## 4. How it was checked
All checks ran on made-up files shaped like the real ones (PIAAC person files with blanks, valid skips and non-response codes; EU-LFS records by quarter, CPS records by month and UK-LFS records by quarter with unemployed and inactive persons; crosswalks with many-to-many links; 22 countries times 36 occupations, 6 cells without a 2012 count, so 786 cells as in the paper). The outcome of each cell was planted from exposure and controls computed by a separate implementation.
- The separate implementation (dictionaries and matrix algebra, no shared code) gives the same exposure, growth, trade share and controls for all 786 cells (largest gap below 1e-11), and the same coefficients and standard errors in all four regressions (statsmodels, HC1), within one part in a million (observed gaps near 1e-10).
- Hand-made records give the expected employment through a two-step crosswalk with equal splits, and the expected tradable employment; a hand-made case gives the expected FTE-weighted control. Two hand-made cases added by the second check: a cell with no record in one of two months (the empty month counts as zero), and controls through uneven crosswalk links that cross two-digit groups.
- Eight planted errors were each caught by at least five tests: IT occupations kept, unemployed counted as employed, controls without FTE weights, construction counted as tradable, exposure merged on occupation only, classical instead of robust standard errors, column 2 in log points, PIAAC weights dropped.
- The conversion of note 8 on printed values: 0.176 times 64.09928 rounds to 11.3; note 31: 0.176 times -4.76429 rounds to -0.84.
- A clean copy in a new folder gave identical outputs. 29 of 29 tests pass.
- Second check (28 December 2026, a new agent): its own code, written from the frozen note and the paper before reading ours, gives the same 786 cells and the same column 2 coefficients and standard errors (51.06516 [1.44751] with controls, 56.01069 [2.43583] without). It found two faults that the made-up files could not show, because every made-up crosswalk code has exactly two links inside one two-digit group and every cell has records in every month or quarter. (1) The annual mean of employment was taken over the periods in which a cell appears, not over all periods of the year: fixed, with a test. (2) No test could fail if the controls ignored the equal split of crosswalk links: a test was added. Of three errors it planted (controls without the split, employment without the split, the PIAAC codes of the Slovak Republic and Slovenia swapped), the first was missed before the new test and caught after it; the other two were caught. On the made-up files the main number did not move.

## 5. What it does not do
It does not compute the paper's number: no real input was run. Made-up data give no number of the paper. It does not build columns 3 and 4 (usual hours), Table 3.1 (nine groups) or chapters 2, 4 and 5. It does not hold the link of abilities to PIAAC tasks, the task list or the task groups: these were made by the companion's authors and are not published, so a run on real data needs them from the authors. The PIAAC public files carry no two-digit occupation for Austria, Estonia and Finland, so the exposure of those three countries needs the restricted files.

## 6. Choices the paper does not state
Every choice is a switch in `settings.json` and a line of `choices.tsv`, with its place in the paper. The ones that matter most:
- Application weights in the exposure measure: all ten weighted 1 (the 2021 measure the paper cites); the companion's progress-weighted version is a switch.
- The crosswalks from US Census and UK SOC codes to ISCO-08, by year (the US codes changed in 2020, the UK codes in 2021), with an equal split of many-to-many links. Not printed in the paper.
- The UK in 2012 from the UK-LFS, for one coding in both years (EU-LFS is a switch).
- The trade control: the share of the cell's employment in agriculture, industry (B to E, without construction) and finance, measured in 2012.
- Exposure scaled from 0 to 1 over the regression cells, and the standard deviation of note 8 taken over the same cells, unweighted.
- The occupations: all two-digit groups except the armed forces (01 to 03), the two IT groups (25 and 35, note 9) and 63 and 95 (our inference from the companion's list of 36 occupations).
- No adjustment for the 2021 break in the EU-LFS (stated in note 7).

## 7. How to get the data
- Felten, Raj and Seamans matrix of applications and abilities: public, github.com/AIOE-Data/AIOE (folder Input). Obtained.
- PIAAC files with two-digit ISCO-08: public-use files from the OECD for most countries; restricted files by application for Austria, Estonia and Finland. Not obtained.
- The link of abilities to tasks, the task list and the task groups: held by the companion's authors (OECD). Not published.
- EU-LFS yearly microdata (20 countries and Norway): Eurostat, by research application. Free stand-in for counts: Eurostat table lfsa_egai2d (thousand persons; no 2022 data for the UK). Not obtained.
- US CPS basic monthly files 2012 and 2022: public, US Census Bureau. Not obtained.
- UK-LFS 2012 and 2022: UK Data Service, registration and licence. Not obtained.
- Crosswalks: US Census Bureau and BLS (Census to SOC, SOC 2018 to SOC 2010, SOC 2010 to ISCO-08); ONS (SOC to ISCO-08). Not obtained.
- Controls: Webb (2020) occupation exposure scores to software and robots, with US full-time-equivalent employment; Autor and Dorn (2013) offshorability. Public with those papers. Not obtained.
The repository holds no data.

## 8. How to run it
Python 3.11 with pandas 2.2, numpy 1.26 and statsmodels 0.14 (tests only).
From the folder `improved/`:
- `python3 code/run_all.py <inputs folder> <out folder>` runs the chain (layout of the folder at the top of `run_all.py`).
- `python3 test/make_fake.py inputs/frs/mturk_mapping_matrix.dta test/fake/inputs` makes the made-up files from the public matrix (see section 7 for where to get it); `python3 test/test_all.py test/fake/inputs out` and `python3 test/planted.py test/fake/inputs out` run the tests and the planted errors.

## 9. Files
- `improved/code/`: `chain.py`, `run_all.py`, `settings.json`.
- `improved/test/`: `independent.py` (separate implementation), `make_fake.py`, `test_all.py`, `planted.py`.
- `improved/out/`: `checks.txt`, `planted.txt`, `choices.tsv`.
- `improved/inputs/SOURCES.tsv`: the public input, its address and checksum; the inputs themselves are not in the repository.
