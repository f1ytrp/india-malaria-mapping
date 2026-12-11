# NCVBDC malaria 2025: source evidence

Source: `data/disease-reports/ncvbdc-malaria-2025.pdf`.
Original URL: https://ncvbdc.mohfw.gov.in/WriteReadData/l892s/87226817751785920429.pdf
SHA-256: `8e322071213338eaad7033c772a807fda757d934dfb381d2ad6a2459c4ca3b10`.

PDF page index; report prints no page numbers. Each page was extracted separately with `pdftotext -layout -f N -l N`.

Population stays in persons. The layer builder converts it to thousands for API.
API numerator = Total Cases / Total. No separate mass-screening case column is printed.
tests_examined = Sample Tested / Slides + RDT. Positive Others tested and printed Total Tested stay in row notes.
The PDF's printed ABER uses Total Tested (user decision, 13 Nov 2026).

Maharashtra 2025 exception: aggregate cases for Pune, Nagpur and Thane with their Mc# rows.
Use only the district row population for API. Preserve all printed populations for the source sum check.
The user approved the overlap hypothesis. Thane has no separate Mc# row in 2023.

## PDF columns

| PDF column | CSV column |
| --- | --- |
| State; SN; District | state; source_unit_id; source_unit_name |
| Population | population; population_unit = persons |
| Indigenous Cases / Total | indigenous_cases |
| Imported Cases / Total | imported_cases |
| Total Cases / Total | cases; total_cases |
| Sample Tested / Slides + RDT | tests_examined |
| Others tested; printed Total Tested | notes when Others tested is positive |

## Same-source sums

Compare the unit sums with the printed state rows quoted below. Tests use the approved Slides + RDT definition.
Only the exact approved Karnataka split is SOURCE_MISMATCH. Other differences FAIL. No source value is adjusted.

| State | Unit rows | Cases | Indigenous | Imported | Tests | Population, persons | Check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Andhra Pradesh | 28 | 7878 | 7818 | 60 | 12896194 | 53845600 | PASS |

## Documented source exception

Unlisted failures: none.

## Exact pdftotext lines

These are the exact source lines for every CSV row. The source page index and table line are also in the CSV.

### PDF page index 2

Command: `pdftotext -layout -f 2 -l 2 data/disease-reports/ncvbdc-malaria-2025.pdf -`.

```text
                                                                                      Sample Collected                     Sample Tested               Total                                         Indigenous Cases                                              Imported Cases                                           Total Cases                                                                           Treatme
SN             State                             District           Population                                                                                    Total Tested                                                                                                                                                                                      Pf%     ABER    API    TPR      AFI    TFR            PVD   PFD
                                                                                 Slides       RDT        Others   Slides         RDT        Others   Collected                   Pv        Pf          Mix       Pm       Po       Total       Pv        Pf         Mix       Pm       Po       Total   Pv        Pf        Mix       Pm       Po       Total                                                     nt Done
4 Andhra Pradesh                Alluri Sitharama Raju                   659324     290194      138935       415     289306       138935        415      429544        428656      293      1329           42          0        0    1664             0         0          0        0        0       0    293      1329        42           0        0     1664      82.39   65.01   2.52     0.39   2.08   0.31     1647    2     3
5 Andhra Pradesh                Anakapalli                             1852196     338952       55756         0     338938        55756          0      394708        394694      104       270           20          0        0      394            1         0          0        0        0       1    105       270        20           0        0      395      73.42   21.31   0.21     0.10   0.16   0.07      361    0     0
6 Andhra Pradesh                Ananthapuramu                          2403565     374643       72857        23     374643        72857         23      447523        447523           9         0           1        0        0       10            0         0          0        0        0       0         9         0         1        0        0       10      10.00   18.62   0.00     0.00   0.00   0.00        9    0     0
7 Andhra Pradesh                Annamayya                              1820343     244703       43724         0     244703        43724          0      288427        288427           1         1           0        0        0           2         0         0          0        0        0       0         1         1         0        0        0           2   50.00   15.84   0.00     0.00   0.00   0.00        1    0     0
8 Andhra Pradesh                Bapatla                                1701940     221832       78274         0     221832        78274          0      300106        300106           1         0           0        0        0           1         0         0          0        0        0       0         1         0         0        0        0           1    0.00   17.63   0.00     0.00   0.00   0.00        0    0     0
9 Andhra Pradesh                Chittoor                               2008780     311403       23670         0     311403        23670          0      335073        335073           1         1           0        0        0           2         0         0          0        0        0       0         1         1         0        0        0           2   50.00   16.68   0.00     0.00   0.00   0.00        2    0     0
10 Andhra Pradesh               Dr. B.R. Ambedkar Konaseema            1843723     258050       21815         0     258050        21815          0      279865        279865           1         2           0        0        0           3         0         0          0        0        0       0         1         2         0        0        0           3   66.67   15.18   0.00     0.00   0.00   0.00        1    0     0
11 Andhra Pradesh               East Godavari                          1965129     490631       77954       289     490631        77954        289      568874        568874           0         5           0        0        0           5         0         1          0        0        0       1         0         6         0        0        0           6 100.00    28.95   0.00     0.00   0.00   0.00        3    0     0
12 Andhra Pradesh               Eluru                                  2221884     380842      105086         1     380794       105086          1      485929        485881          47    666              9        0        0      722            2         1          0        0        0       3        49    667            9        0        0      725      93.24   21.87   0.33     0.15   0.30   0.14      720    0     0
13 Andhra Pradesh               Guntur                                 2242691     437476       51219         0     437476        51219          0      488695        488695           4         1           0        0        0           5         0         0          0        0        0       0         4         1         0        0        0           5   20.00   21.79   0.00     0.00   0.00   0.00        5    0     0
14 Andhra Pradesh               Kakinada                               2243978     339008       54579         0     339008        54579          0      393587        393587           7        36           2        0        0       45            1         2          0        0        0       3         8        38         2        0        0       48      83.33   17.54   0.02     0.01   0.02   0.01        2    0     0
15 Andhra Pradesh               Krishna                                1860883     259641       83025         0     259639        83025          0      342666        342664           1         1           0        0        0           2         0         0          0        0        0       0         1         1         0        0        0           2   50.00   18.41   0.00     0.00   0.00   0.00        2    0     0
16 Andhra Pradesh               Kurnool                                2436383     706836      149058         0     706836       149058          0      855894        855894          20         0           0        0        0       20            4         1          0        0        0       5        24         1         0        0        0       25       4.00   35.13   0.01     0.00   0.00   0.00       25    0     0
17 Andhra Pradesh               Markapuram                             1223485     162911      136772       175     162629       136772        175      299858        299576           1         4           0        0        0           5         0         0          0        0        0       0         1         4         0        0        0           5   80.00   24.49   0.00     0.00   0.00   0.00        1    0     0
18 Andhra Pradesh               Nandyal                                1910969     337325      137315         0     337325       137315          0      474640        474640           4         0           0        0        0           4         0         0          0        0        0       0         4         0         0        0        0           4    0.00   24.84   0.00     0.00   0.00   0.00        0    0     0
19 Andhra Pradesh               Ntr                                    2379434     322108       52066        66     322107        52066         66      374240        374239          20        13           1        0        0       34            1         0          0        0        0       1        21        13         1        0        0       35      40.00   15.73   0.01     0.01   0.01   0.00        0    0     0
20 Andhra Pradesh               Palnadu                                2189710     394394       83897       626     394393        83897        626      478917        478916           0         0           0        0        0           0         0         0          0        0        0       0         0         0         0        0        0           0    0.00   21.87   0.00     0.00   0.00   0.00        0    0     0
21 Andhra Pradesh               Parvathipuram Manyam                    992378     322889      236490        46     322587       236490         46      559425        559123      376      1511           43          0        0    1930             1         7          0        0        0       8    377      1518        43           0        0     1938      80.55   56.34   1.95     0.35   1.57   0.27     1897    0     1
22 Andhra Pradesh               Polavaram                               374776     403573      119970       288     401898       119970        288      523831        522156      286      1576           16          0        0    1878             0         0          0        0        0       0    286      1576        16           0        0     1878      84.77 139.32    5.01     0.36   4.25   0.30     1861    0     0
23 Andhra Pradesh               Prakasam                               1900041     233384      122749       265     232951       122749        265      356398        355965          23        14           1        0        0       38            0         0          0        0        0       0        23        14         1        0        0       38      39.47   18.73   0.02     0.01   0.01   0.00       35    0     0
24 Andhra Pradesh               Sri Potti Sriramulu Nellore            2648737     451021       72225         0     451021        72225          0      523246        523246           6         2           0        0        0           8         1         2          0        0        0       3         7         4         0        0        0       11      36.36   19.75   0.00     0.00   0.00   0.00        8    0     0
25 Andhra Pradesh               Sri Sathya Sai                         1973388     320909       54355         8     320899        54355          8      375272        375262           4         0           1        0        0           5         0         0          0        0        0       0         4         0         1        0        0           5   20.00   19.02   0.00     0.00   0.00   0.00        5    0     0
26 Andhra Pradesh               Srikakulam                             2350262     603691      353843         0     603691       353843          0      957534        957534          48        65           0        0        0      113            0         7          0        0        0       7        48        72         0        0        0      120      60.00   40.74   0.05     0.01   0.03   0.01      120    0     1
27 Andhra Pradesh               Tirupati                               2350262     459061       43267         0     459061        43267          0      502328        502328           1         0           0        0        0           1         0         0          0        0        0       0         1         0         0        0        0           1    0.00   21.37   0.00     0.00   0.00   0.00        0    0     0
28 Andhra Pradesh               Visakhapatnam                          2101551     234420       37478        16     234298        37478         16      271914        271792          97    144           54          0        0      295            7        10          1        0        0      18    104       154        55           0        0      313      66.77   12.93   0.15     0.12   0.10   0.06      156    0     0
29 Andhra Pradesh               Vizianagaram                           2070770     276829      108374        22     276819       108374         22      385225        385215      136       463           20          0        0      619            2         7          1        0        0      10    138       470        21           0        0      629      78.06   18.60   0.30     0.16   0.24   0.12      617    0     1
30 Andhra Pradesh               West Godavari                          1908931     306115       93035         2     306115        93035          2      399152        399152           0         1           0        0        0           1         0         0          0        0        0       0         0         1         0        0        0           1 100.00    20.91   0.00     0.00   0.00   0.00        1    0     0
31 Andhra Pradesh               Y.S.R. Kadapa                          2210087     630454      178899         0     630454       178899          0      809353        809353          11         1           0        0        0       12            0         0          0        0        0       0        11         1         0        0        0       12       8.33   36.62   0.01     0.00   0.00   0.00       11    0     0
     Andhra Pradesh             Total Andhra Pradesh                  53845600   10113295     2786687      2242   10109507      2786687       2242    12902224      12898436     1502      6106          210          0        0    7818            20        38          2        0        0      60   1522      6144       212           0        0     7878      80.68   23.95   0.15     0.06   0.12   0.05     7490    2     6
```
