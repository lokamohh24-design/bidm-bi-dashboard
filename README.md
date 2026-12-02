# Executive BI Dashboard

Streamlit + Plotly dashboard on the Kaggle Superstore dataset (data/superstore.csv).

**Live app:** https://bidm-bi-dashboard-cnarbfuthpquzczmebz3av.streamlit.app/
**Screenshot:** <img src="Screenshot%20(1).png" alt="Dashboard screenshot" width="900">

## Features
- Sidebar filters: date, region, category, sub-category, segment (empty-filter warning, no traceback)
- 5 KPI cards with deltas vs previous equal-length period
- 3 Plotly charts: monthly trend, ranked sub-category comparison, discount vs margin bubble
- Automated insight callout when a sub-category loses money
- Filtered CSV download

## Run locally
    pip install -r requirements.txt
    streamlit run app.py

## Recommendations
1. Review pricing and discounting on loss-making sub-categories (e.g. Tables).
2. Protect margin in months where it dips despite high revenue.
3. Double down on the top-performing region while fixing the weakest.
