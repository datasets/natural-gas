US natural gas cost $30.72 per million BTU on 23 January 2026, the highest price in this record and ten times what it cost a week before. Ten days later it was back near $4. This dataset has the price at Henry Hub in Louisiana, the benchmark for American gas, by trading day and by month since January 1997.

## What stands out

- **The two biggest spikes both came with severe cold.** The US Energy Information Administration (EIA) [says](https://www.eia.gov/todayinenergy/detail.php?id=67124) the January 2026 cold raised demand for heating while freezing equipment cut production. In the [winter storm of February 2021](https://www.eia.gov/todayinenergy/detail.php?id=50778) the price reached $23.86.
- **Monthly averages flatten the spikes.** January 2026 averaged $7.72. By month, the peak is still October 2005, at $13.42.
- **Gas was cheapest in March 2024**, at $1.49 for the month. The lowest single day was 4 December 1998, at $1.05.
- **In late 2026 gas was cheap again.** It cost $2.70 on 22 December.

## Stories from this data

- [Natural gas price history since 1997: booms, busts, shale](https://datahub.io/blog/natural-gas-prices-a-story-of-booms-busts-and-shale): US natural gas reached nearly $15 per million Btu in late 2005, after Hurricanes Katrina and Rita. It fell from about $13 in 2008 to under $2 in 2012 as shale drilling took off.

## Data

- `data/daily.csv`: one row per trading day. Weekends and most US holidays have no row.
- `data/monthly.csv`: the average for each month, with the month written as `2026-11`.
- `data/monthly-processed.csv`: the same monthly figures with a full date, `2026-11-01`, for charting tools that need one.

Prices are in US dollars per million British thermal units (MMBtu).

## Caveats

- **Prices are not adjusted for inflation.** $13.42 in 2005 bought far more than it would in 2026.
- **This is a wholesale price at one place.** Homes pay much more, and prices elsewhere in America and abroad can differ widely.
- **It is the spot price**, for gas delivered the next day, not the futures price often quoted in the news.
- **Some older days are no longer in the EIA's own daily file**: about 1,800 between 1997 and 2011, including the $1.05 low of December 1998. We keep them as the EIA first published them. They agree with its monthly averages.
- **A few days are missing**: there is no price from 23 September to 6 October 2005, and 5 January 2018 is blank.
- **For gas in store**, see [US natural gas storage](https://datahub.io/core/us-natural-gas-storage).

## Source and licence

US Energy Information Administration, Henry Hub natural gas spot price, [daily](https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm) and [monthly](https://www.eia.gov/dnav/ng/hist/rngwhhdM.htm). The EIA's data is [in the public domain](https://www.eia.gov/about/copyrights_reuse.php). It asks to be credited with the date of publication, and names Refinitiv as its source for these prices. The public domain dedication on this dataset is ours.

## Upkeep

Updated daily by a job that fetches the EIA's files and checks them before publishing. The EIA itself posts new daily prices about once a week. Figures quoted here and in the chart text are as of 22 December 2026.

To rebuild it yourself, with Python 3.12: `cd scripts && pip install -r requirements.txt && make`.
