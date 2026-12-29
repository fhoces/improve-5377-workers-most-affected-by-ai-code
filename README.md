# Improvement of "Who will be the workers most affected by AI? A closer look at the impact of AI on women, low-skilled workers and other groups" (Lane)

OECD Artificial Intelligence Papers No. 26, October 2024.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, for the regression behind its headline (Annex B, Table A B.1, columns 1 and 2: employment growth from 2012 to 2022 across
country-occupation cells of 22 countries, regressed on exposure to AI; one standard deviation of exposure gives 11.3 percentage points), with tests
on made-up files. Our code has never run on the author's data. Everything is in `improved/`. It holds none of the author's materials and no input data.

## Where to get the original materials

- **The paper**: https://doi.org/10.1787/14dc6f89-en. The author published no code and no data for it. Section 2 of the report lists the places searched.
- **Matrix of AI applications and abilities** (Felten, Raj and Seamans, public): https://github.com/AIOE-Data/AIOE, file
  `Input/mturk_mapping_matrix.dta`. Put it in `inputs/frs/`. The tests need it too.
- **The PIAAC tasks, their 12 groups and the link of abilities to the tasks**: made by Georgieff and Hyee (2021), whose approach the paper follows
  (Box 2.1); not published; from those authors or the OECD. Files `inputs/private/task_categories.csv` (`task,category`) and
  `inputs/private/ability_task_link.csv` (`ability,task,link`).
- **PIAAC** (OECD Survey of Adult Skills): public-use files at https://webfs.oecd.org/piaac/ for most countries. Austria, Estonia and Finland
  need the national files with two-digit occupations, on application.
- **Employment, 2012 and 2022**: EU-LFS microdata from Eurostat, on application by a research body (Eurostat's free table lfsa_egai2d can stand in
  for the counts, but has no industry and no UK figures for 2022); US CPS basic monthly files from the Census Bureau (public); UK-LFS from the UK
  Data Service (registration and licence). Crosswalks: Census Bureau, BLS and ONS.
- **Controls**: Webb (2020) occupation exposure to software and robots, with US full-time-equivalent employment; Autor and Dorn (2013)
  offshorability. Public with those papers.

## Running

Python 3.11 with pandas, numpy and statsmodels (statsmodels for the tests only). From `improved/`:

    python3 test/make_fake.py inputs/frs/mturk_mapping_matrix.dta test/fake/inputs   # made-up files
    python3 test/test_all.py test/fake/inputs out                                    # tests
    python3 test/planted.py test/fake/inputs out                                     # planted errors, each must be caught
    python3 code/run_all.py <inputs folder> out                                      # with real inputs, laid out as in the head of code/run_all.py
