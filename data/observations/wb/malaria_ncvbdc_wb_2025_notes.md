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
| West Bengal | 27 | 19840 | 19315 | 525 | 13144853 | 120035233 | PASS |

## Documented source exception

Unlisted failures: none.

## Exact pdftotext lines

These are the exact source lines for every CSV row. The source page index and table line are also in the CSV.

### PDF page index 12

Command: `pdftotext -layout -f 12 -l 12 data/disease-reports/ncvbdc-malaria-2025.pdf -`.

```text
                                                                   Sample Collected                      Sample Tested                Total                                         Indigenous Cases                                              Imported Cases                                           Total Cases                                                                           Treatme
SN             State                  District   Population                                                                                      Total Tested                                                                                                                                                                                      Pf%     ABER    API    TPR      AFI    TFR            PVD   PFD
                                                              Slides        RDT        Others   Slides         RDT         Others   Collected                   Pv        Pf          Mix       Pm       Po       Total       Pv        Pf         Mix       Pm       Po       Total   Pv        Pf        Mix       Pm       Po       Total                                                     nt Done
749 West Bengal        Alipurduar                   1724653    151023       262308        167    149936         262308        167      413498        412411     1039           21           4        0        0    1064             8         0          0        0        0       8   1047           21         4        0        0     1072       2.33   23.91   0.62     0.26   0.01   0.01     1023    0     0
750 West Bengal        Bankura                      2903350    289961       392350       6309    287243         392350       6309      688620        685902      157       116           32          0        0      305            0         0          0        0        0       0    157       116        32           0        0      305      48.52   23.62   0.11     0.04   0.05   0.02      271    0     0
751 West Bengal        Basirhat Hd#                  259714       2803        3295          0       2803          3295          0         6098          6098          9         1           0        0        0       10            8         1          1        0        0      10        17         2         1        0        0       20      15.00    2.35   0.08     0.33   0.01   0.03        0    0     0
752 West Bengal        Birbhum                      2228000    141786       301790       1053    140592         301790       1053      444629        443435      280           61        10          0        0      351            1         0          0        0        0       1    281           61     10           0        0      352      20.17   19.90   0.16     0.08   0.03   0.01      342    0     0
753 West Bengal        Bisnupur Hd#                  113719       1176        1574          0       1176          1183          0         2750          2359          0         0           0        0        0           0         0         0          0        0        0       0         0         0         0        0        0           0    0.00    2.07   0.00     0.00   0.00   0.00        0    0     0
754 West Bengal        Cooch Behar                  3110218    269274       313704       8006    268214         313704       8006      590984        589924          85        15           1        0        0      101            0         0          0        0        0       0        85        15         1        0        0      101      15.84   18.97   0.03     0.02   0.01   0.00      101    0     0
755 West Bengal        Dakshin Dinajpur             2083090     75120       181124        370      74827        181124        370      256614        256321          79        19           2        0        0      100            4         0          0        0        0       4        83        19         2        0        0      104      20.19   12.30   0.05     0.04   0.01   0.01      101    0     0
```

### PDF page index 13

Command: `pdftotext -layout -f 13 -l 13 data/disease-reports/ncvbdc-malaria-2025.pdf -`.

```text
                                                                       Sample Collected                      Sample Tested              Total                                         Indigenous Cases                                              Imported Cases                                           Total Cases                                                                           Treatme
SN             State                    District     Population                                                                                    Total Tested                                                                                                                                                                                      Pf%     ABER    API    TPR      AFI    TFR            PVD   PFD
                                                                  Slides      RDT         Others    Slides         RDT       Others   Collected                   Pv        Pf          Mix       Pm       Po       Total       Pv        Pf         Mix       Pm       Po       Total   Pv        Pf        Mix       Pm       Po       Total                                                     nt Done
756 West Bengal           Darjeeling                    2836525     78203     159861         181       78168       159861       181      238245        238210          42        12           7        0        0       61           14         3          1        0        0      18        56        15         8        0        0       79      29.11    8.40   0.03     0.03   0.01   0.01       75    0     0
757 West Bengal           Hooghly                      12200534    158791     394240        4657      156548       394240      4657      557688        555445      162           88           9        0        0      259            0         0          0        0        0       0    162           88         9        0        0      259      37.45    4.55   0.02     0.05   0.01   0.02      259    0     0
758 West Bengal           Howrah                        7136357    315267     297920          44      313134       297920        44      613231        611098      535       167           18          0        0      720            0         0          0        0        0       0    535       167        18           0        0      720      25.69    8.56   0.10     0.12   0.03   0.03      647    0     0
759 West Bengal           Jalpaiguri                    2818695    215204     228374         106       73324       228374       106      443684        301804      231            6           2        0        0      239            0         0          0        0        0       0    231            6         2        0        0      239       3.35   10.71   0.08     0.08   0.00   0.00      239    0     0
760 West Bengal           Jhargram                      1243300    113542       95068         97      113530        95068        97      208707        208695          51        61           1        0        0      113            0         0          0        0        0       0        51        61         1        0        0      113      54.87   16.79   0.09     0.05   0.05   0.03       36    0     0
761 West Bengal           Kalimpong                      329600     21420       21048        133       18706        21048       133       42601          39887          0         3           0        0        0           3         0         0          0        0        0       0         0         3         0        0        0           3 100.00    12.10   0.01     0.01   0.01   0.01        3    0     0
762 West Bengal           Kolkata                       9204785    274473        3775         10      274473         3775        10      278258        278258     7516       686              0        0        0    8202             0         0          0        0        0       0   7516       686            0        0        0     8202       8.36    3.02   0.89     2.95   0.07   0.25        0    0     0
763 West Bengal           Malda                         4946791    178694     373158           0      178694       373158         0      551852        551852      785       214           43          0        0    1042             2         1          0        0        0       3    787       215        43           0        0     1045      24.69   11.16   0.21     0.19   0.05   0.04      997    0     0
764 West Bengal           Murshidabad                   9000320    302806    1078209        2816      302215      1078209      2816     1383831       1383240     1502       400           72          0        0    1974            49         7          0        0        0      56   1551       407        72           0        0     2030      23.60   15.37   0.23     0.15   0.05   0.03     1933    0     2
765 West Bengal           Nadia                         6740009    321499     409230        3300      320265       409230      3300      734029        732795      207           86           5        0        0      298           15         3          0        0        0      18    222           89         5        0        0      316      29.75   10.87   0.05     0.04   0.01   0.01      235    0     0
766 West Bengal           Nandigram Hd#                  110536       3309       7806          0        3309         7806         0       11115          11115          0         0           0        0        0           0         0         0          0        0        0       0         0         0         0        0        0           0    0.00   10.06   0.00     0.00   0.00   0.00        0    0     0
767 West Bengal           North 24 Parganas            13288138    634892     670401         208      633429       670401       208     1305501       1304038      774       167           21          0        0      962            2         2          0        0        0       4    776       169        21           0        0      966      19.67    9.81   0.07     0.07   0.01   0.01      899    0     0
768 West Bengal           Paschim Bardhaman             4536780     25514     153256          50       25348       153256        50      178820        178654          64        18           1        0        0       83           19        11          1        0        0      31        83        29         2        0        0      114      27.19    3.94   0.03     0.06   0.01   0.02       94    0     0
769 West Bengal           Paschim Medinipur             6037135    237372     393833        4099      236059       393833      4099      635304        633991      109           40           8        0        0      157            0         0          0        0        0       0    109           40         8        0        0      157      30.57   10.50   0.03     0.02   0.01   0.01      157    0     0
770 West Bengal           Purba Bardhaman               5989058    110874     612769        2476      109646       612769      2476      726119        724891      221           64        10          0        0      295           31        23          3        0        0      57    252           87     13           0        0      352      28.41   12.10   0.06     0.05   0.02   0.01      331    0     0
771 West Bengal           Purba Medinipur               3991037    334031     381404         387      333407       381404       387      715822        715198      204       125           14          0        0      343            4         5          0        0        0       9    208       130        14           0        0      352      40.91   17.92   0.09     0.05   0.04   0.02      244    0     0
772 West Bengal           Purulia                       3384795    389453     461891         906      386055       461891       906      852250        848852      899       600           30          0        0    1529             2         2          0        0        0       4    901       602        30           0        0     1533      41.23   25.08   0.45     0.18   0.19   0.07     1454    0     0
773 West Bengal           Rampurhat Hd#                   63030       2407       6597          0        2407         6597         0         9004          9004          0         0           0        0        0           0         0         0          0        0        0       0         0         0         0        0        0           0    0.00   14.29   0.00     0.00   0.00   0.00        0    0     0
774 West Bengal           South 24 Parganas             6913044    331725     690356        2411      327805       690356      2411     1024492       1020572      714       139           12          0        0      865       234           60          4        0        0     298    948       199        16           0        0     1163      18.49   14.76   0.17     0.11   0.03   0.02     1086    0     0
775 West Bengal           Uttar Dinajpur                6842020    241437     198073         420      240517       198073       420      439930        439010      186           50           3        0        0      239            4         0          0        0        0       4    190           50         3        0        0      243      21.81    6.42   0.04     0.06   0.01   0.01      240    0     0
     West Bengal          Total West Bengal           120035233   5222056    8093414       38206     5051830      8093023     38206    13353676      13183059 15851         3159          305          0        0   19315        397       118          10          0        0     525 16248       3277       315           0        0    19840      18.10   10.98   0.17     0.15   0.03   0.02    10767    0     2
```
