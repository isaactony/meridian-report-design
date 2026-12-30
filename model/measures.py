"""Every measure of the model: name -> (folder, format, DAX)."""
GBP, PCT, PCT1, INT = "£#,0;-£#,0;£0", "0%", "0.0%", "#,0"
HOT, INK, BAR, MUTED = "%23c2410c", "%231b2733", "%238fa1b0", "%23e9edf0"
LAST_YEAR = "SAMEPERIODLASTYEAR ( 'Calendar'[date] )"
M = {}


def add(folder, name, dax, fmt=None, image=False):
    M[name] = {"folder": folder, "format": fmt, "dax": dax.strip("\n"), "image": image}


# ---- the basics
for n, dax, fmt in (("Net sales", "SUM ( Sales[net_sales] )", GBP), ("Gross sales", "SUM ( Sales[gross_sales] )", GBP),
                    ("Discount given", "SUM ( Sales[discount] )", GBP), ("Profit", "SUM ( Sales[profit_amount] )", GBP), ("Units", "SUM ( Sales[quantity] )", INT),
                    ("List value", "SUM ( Sales[list_value] )", GBP), ("Orders", "DISTINCTCOUNT ( Sales[order_id] )", INT),
                    ("Refunds", "SUM ( Returns[refund] )", GBP), ("Discount rate", "DIVIDE ( [Discount given], [Gross sales] )", PCT1),
                    ("Refund rate", "DIVIDE ( [Refunds], [Net sales] )", PCT1), ("Gross basket", "DIVIDE ( [Gross sales], [Orders] )", GBP)):
    add("Base", n, dax, fmt)
    add("Last year", n + " LY", f"CALCULATE ( [{n}], {LAST_YEAR} )", fmt)
add("Base", "Margin", "DIVIDE ( [Profit], [Net sales] )", PCT1)
add("Base", "Target", "SUM ( Targets[target] )", GBP)
add("Base", "Of target", "DIVIDE ( [Net sales], [Target] )", PCT)

# ---- the gap to target or to last year, and what caused it
add("Gap", "Baseline", 'IF ( SELECTEDVALUE ( Basis[compare_with], "Target" ) = "Last year", [Net sales LY], [Target] )', GBP)
add("Gap", "Of baseline", "DIVIDE ( [Net sales], [Baseline] )", PCT)
add("Gap", "Gap", "IF ( NOT ISBLANK ( [Baseline] ), [Net sales] - [Baseline] )", GBP)
add("Gap", "Effect of orders", """
SUMX ( VALUES ( Store[store_id] ), [Orders] * [Gross basket LY] * ( 1 - [Discount rate LY] ) - [Baseline] )""", GBP)
add("Gap", "Effect of basket size", """
SUMX ( VALUES ( Store[store_id] ), ( [Gross sales] - [Orders] * [Gross basket LY] ) * ( 1 - [Discount rate LY] ) )""", GBP)
add("Gap", "Effect of discount", "SUMX ( VALUES ( Store[store_id] ), - [Gross sales] * ( [Discount rate] - [Discount rate LY] ) )", GBP)
add("Gap", "Effect of refunds", "SUMX ( VALUES ( Store[store_id] ), - [Net sales] * ( [Refund rate] - [Refund rate LY] ) )", GBP)
add("Gap", "Refunds jumped", "INT ( [Refund rate] - [Refund rate LY] > 0.05 )", "0")
add("Gap", "Below 90%", "INT ( [Of baseline] < 0.9 )", "0")
add("Gap", "Largest cause", """
VAR o = [Effect of orders]
VAR b = [Effect of basket size]
VAR d = [Effect of discount]
VAR r = [Effect of refunds]
VAR worst = MIN ( MIN ( o, b ), MIN ( d, r ) )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [Net sales] ), BLANK (),
        [Below 90%] = 0 && [Refunds jumped] = 1, "more refunds",
        [Gap] >= 0, "no shortfall",
        worst = o, "fewer orders",
        worst = b, "smaller baskets",
        worst = d, "deeper discounts",
        "more refunds"
    )""")
add("Gap", "Largest sales cause", """
VAR o = [Effect of orders]
VAR b = [Effect of basket size]
VAR d = [Effect of discount]
RETURN
    SWITCH ( MIN ( MIN ( o, b ), d ), o, "fewer orders", b, "smaller baskets", "deeper discounts" )""")
add("Gap", "Rank", "IF ( HASONEVALUE ( Store[store] ) && NOT ISBLANK ( [Net sales] ), RANKX ( ALLSELECTED ( Store ), [Of baseline],, DESC ) )", "0")
add("Gap", "Rank before", "CALCULATE ( [Rank], DATEADD ( 'Calendar'[date], -6, MONTH ) )", "0")
add("Gap", "Rank move", 'IF ( NOT ISBLANK ( [Rank] ), [Rank before] & " → " & [Rank] )')

# ---- rows for the two waterfalls
add("Charts", "Step value", """
SWITCH (
    SELECTEDVALUE ( Step[chart] ) & SELECTEDVALUE ( Step[step_sort] ),
    "gap1", [Baseline],
    "gap2", [Effect of orders],
    "gap3", [Effect of basket size],
    "gap4", [Effect of discount],
    "gap5", [Net sales],
    "mix1", [Net sales LY],
    "mix2", [Effect of volume],
    "mix3", [Effect of mix],
    "mix4", [Net sales] - [Net sales LY] - [Effect of volume] - [Effect of mix],
    "mix5", [Net sales]
)""", GBP)
add("Charts", "Step name", """
VAR s = SELECTEDVALUE ( Step[step] )
RETURN SWITCH ( s, "Baseline", SELECTEDVALUE ( Basis[compare_with], "Target" ), "Last year", [Period LY], "This year", [Period], s )""")
add("Charts", "Period", "MAX ( 'Calendar'[period] )")
add("Charts", "Period LY", f"CALCULATE ( [Period], {LAST_YEAR} )")
add("Mix", "Effect of volume", "( [Units] - [Units LY] ) * DIVIDE ( [Net sales LY], [Units LY] )", GBP)
add("Mix", "Effect of mix", """
( DIVIDE ( [List value], [Units] ) - DIVIDE ( [List value LY], [Units LY] ) ) * [Units] * DIVIDE ( [Net sales LY], [List value LY] )""", GBP)
add("Mix", "Pair lift", """
VAR a = SELECTEDVALUE ( 'Pair A'[subcategory_a] )
VAR b = SELECTEDVALUE ( 'Pair B'[subcategory_b] )
VAR allOrders = CALCULATE ( [Orders], REMOVEFILTERS () )
VAR withA = CALCULATETABLE ( VALUES ( Sales[order_id] ), REMOVEFILTERS (), Product[subcategory] = a )
VAR withB = CALCULATETABLE ( VALUES ( Sales[order_id] ), REMOVEFILTERS (), Product[subcategory] = b )
RETURN IF ( a < b, DIVIDE ( COUNTROWS ( INTERSECT ( withA, withB ) ) * allOrders, COUNTROWS ( withA ) * COUNTROWS ( withB ) ) )""", "0.0")

# ---- normal range of a store: mean of the first 18 months plus or minus three sigma from the moving range
BASE = """
VAR history =
    CALCULATETABLE (
        ADDCOLUMNS ( VALUES ( 'Calendar'[month_start] ), "@share", CALCULATE ( [Of target] ) ),
        REMOVEFILTERS ( 'Calendar' ),
        'Calendar'[date] < DATE ( 2024, 7, 1 )
    )"""
add("Normal range", "Normal share", BASE + "\nRETURN AVERAGEX ( history, [@share] )", PCT)
add("Normal range", "Usual spread", BASE + """
VAR monthlyMoves =
    ADDCOLUMNS (
        FILTER ( history, 'Calendar'[month_start] > DATE ( 2023, 1, 1 ) ),
        "@move",
            VAR priorMonth = EDATE ( 'Calendar'[month_start], -1 )
            RETURN ABS ( [@share] - MAXX ( FILTER ( history, 'Calendar'[month_start] = priorMonth ), [@share] ) )
    )
RETURN AVERAGEX ( monthlyMoves, [@move] ) / 1.128""", PCT1)
add("Normal range", "Lower limit", "[Normal share] - 3 * [Usual spread]", PCT)
add("Normal range", "Upper limit", "[Normal share] + 3 * [Usual spread]", PCT)
add("Normal range", "Months below range", """
VAR limit = [Lower limit]
RETURN COUNTROWS ( FILTER ( VALUES ( 'Calendar'[month_start] ), CALCULATE ( [Of target] ) < limit ) ) + 0""", "0")
add("Normal range", "Orders 52 weeks earlier", "CALCULATE ( [Orders], DATEADD ( 'Calendar'[date], -364, DAY ) )", INT)

# ---- similar stores: the four shops closest in sales last year
add("Similar stores", "Metric value", """
SWITCH (
    SELECTEDVALUE ( Metric[metric_sort] ),
    1, [Of target],
    2, DIVIDE ( [Orders], [Orders LY] ) - 1,
    3, [Gross basket],
    4, [Discount rate],
    5, [Refund rate],
    6, [Margin]
)""", "0.000")
PEERS = """
VAR me = SELECTEDVALUE ( Store[store_id] )
VAR mine = [Net sales LY]
VAR peers =
    CALCULATETABLE (
        TOPN ( 4, FILTER ( ADDCOLUMNS ( VALUES ( Store[store_id] ), "@far", ABS ( [Net sales LY] - mine ) ), Store[store_id] <> me ), [@far], ASC ),
        REMOVEFILTERS ( Store ),
        Store[channel] = "Store"
    )"""
add("Similar stores", "Similar store value", PEERS + """
VAR other = SELECTEDVALUE ( 'Compare store'[compare_id] )
VAR isShop = SELECTEDVALUE ( Store[channel] ) = "Store"
RETURN
    IF (
        isShop && ( other = me || other IN SELECTCOLUMNS ( peers, "id", Store[store_id] ) ),
        CALCULATE ( [Metric value], REMOVEFILTERS ( Store ), Store[store_id] = other )
    )""", "0.000")
add("Similar stores", "Is this store", "INT ( SELECTEDVALUE ( 'Compare store'[compare_id] ) = SELECTEDVALUE ( Store[store_id] ) )", "0")
add("Similar stores", "Similar store label", """
VAR v = [Similar store value]
RETURN IF ( NOT ISBLANK ( v ), FORMAT ( v, SWITCH ( SELECTEDVALUE ( Metric[metric_sort] ), 3, "£#,0", 1, "0%", "0.0%" ) ) )""")
add("Similar stores", "Similar stores named", PEERS + """
RETURN
    IF (
        SELECTEDVALUE ( Store[channel] ) = "Store",
        "Against " & CALCULATE ( CONCATENATEX ( VALUES ( Store[store] ), Store[store], ", ", Store[store] ), REMOVEFILTERS ( Store ),
            TREATAS ( SELECTCOLUMNS ( peers, "id", Store[store_id] ), Store[store_id] ) ) & ", the closest in sales last year",
        "Online is the only store of its kind"
    )""")

# ---- what if
SCEN = """
VAR d0 = [Discount rate]
VAR d1 = MIN ( 0.95, MAX ( 0, d0 + {d} / 100 ) )
VAR keep = MAX ( 0, 1 - ( d0 - d1 ) * {loss} )
VAR size = 1 + SELECTEDVALUE ( 'Basket change'[basket_percent], 0 ) / 100
VAR net = [Gross sales] * keep * size * ( 1 - d1 )
VAR cost = ( [Net sales] - [Profit] ) * keep * size
VAR refunds = MIN ( 1, MAX ( 0, [Refund rate] + SELECTEDVALUE ( 'Refund change'[refund_points], 0 ) / 100 ) )
RETURN {out}"""
PICKED = {"d": "SELECTEDVALUE ( 'Discount change'[discount_points], 0 )", "loss": "SELECTEDVALUE ( 'Order loss'[loss_percent], 1 )"}
add("What if", "Profit after refunds", "[Profit] - [Refunds]", GBP)
add("What if", "Scenario net sales", SCEN.format(out="net", **PICKED), GBP)
add("What if", "Scenario profit", SCEN.format(out="net - cost - net * refunds", **PICKED), GBP)
add("What if", "Scenario grid", SCEN.format(d="SELECTEDVALUE ( 'Grid discount'[grid_points] )", loss="SELECTEDVALUE ( 'Grid loss'[grid_loss] )",
                                            out="ROUND ( net - cost - net * refunds - [Profit after refunds], 0 )"), GBP)

# ---- sentences
K = 'VAR big = ABS ( {v} )\nRETURN IF ( {v} < 0, "−" ) & IF ( big >= 1000000, FORMAT ( big / 1000000, "£0.00" ) & "m", IF ( big >= 1000, FORMAT ( big / 1000, IF ( big < 10000, "£0.0", "£0" ) ) & "k", FORMAT ( big, "£0" ) ) )'
add("Sentences", "Gap in words", K.format(v="[Gap]"))
add("Sentences", "Headline 1", """
VAR shops = CALCULATETABLE ( ADDCOLUMNS ( VALUES ( Store[store] ), "@low", [Below 90%], "@gap", [Gap], "@why", [Largest cause] ), Store[channel] = "Store" )
VAR low = FILTER ( shops, [@low] = 1 )
VAR n = COUNTROWS ( low ) + 0
VAR reasons = COUNTROWS ( DISTINCT ( SELECTCOLUMNS ( low, "why", [@why] ) ) )
VAR what = SELECTEDVALUE ( Basis[compare_with], "Target" )
RETURN
    IF (
        n = 0,
        "Every shop reached at least 90% of " & LOWER ( what ),
        n & IF ( n = 1, " shop", " shops" ) & " fell short of " & LOWER ( what ) & " by " & FORMAT ( - SUMX ( low, [@gap] ) / 1000, "£#,0" ) & "k"
            & IF ( n > 1, " between them, for " & reasons & IF ( reasons = 1, " reason", " different reasons" ) )
    )""")
add("Sentences", "Headline 2", """
VAR who = SELECTEDVALUE ( Store[store], "All stores" )
VAR what = LOWER ( SELECTEDVALUE ( Basis[compare_with], "Target" ) )
RETURN
    who & IF ( [Gap] < 0, " missed ", " beat " ) & what & " by " & SUBSTITUTE ( [Gap in words], "−", "" )
        & IF ( [Gap] < 0, ", mostly from " & [Largest sales cause] )""")
add("Sentences", "Refund note", """
"Refunds are not part of the target. They took " & FORMAT ( [Refund rate], "0.0%" ) & " of sales against " & FORMAT ( [Refund rate LY], "0.0%" ) & " a year earlier, "
    & IF ( [Effect of refunds] < 0, "costing a further ", "which is better by " ) & FORMAT ( ABS ( [Effect of refunds] ) / 1000, "£0.0" ) & "k." """)
add("Sentences", "Headline 3", """
VAR who = SELECTEDVALUE ( Store[store] )
VAR n = [Months below range]
VAR history = COUNTROWS ( VALUES ( 'Calendar'[month_start] ) )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( who ), "Right-click a store on the Performance page and choose Drill through",
        n > 0, who & " was below its normal range in " & n & " of " & history & " months",
        [Refunds jumped] = 1, who & "'s sales look normal, but refunds rose from " & FORMAT ( [Refund rate LY], "0%" ) & " to " & FORMAT ( [Refund rate], "0%" ) & " of sales",
        who & " stayed inside its normal range"
    )""")
add("Sentences", "Headline 4", """
VAR who = SELECTEDVALUE ( Store[store], "All stores" )
VAR v = [Effect of volume]
VAR m = [Effect of mix]
VAR d = [Net sales] - [Net sales LY] - v - m
VAR largest = MAX ( MAX ( ABS ( v ), ABS ( m ) ), ABS ( d ) )
VAR amount = SWITCH ( largest, ABS ( v ), v, ABS ( m ), m, d )
RETURN
    who & ": " & SWITCH ( largest, ABS ( v ), "units sold", ABS ( m ), "product mix", "discounts" ) & " moved sales most, "
        & IF ( amount < 0, "taking away ", "adding " ) & FORMAT ( ABS ( amount ) / 1000, "£#,0" ) & "k" """)
add("Sentences", "Headline 5", """
VAR who = SELECTEDVALUE ( Store[store], "All stores" )
VAR change = [Scenario profit] - [Profit after refunds]
RETURN
    IF (
        ABS ( change ) < 50,
        who & " made " & FORMAT ( [Profit after refunds] / 1000, "£#,0" ) & "k after refunds. What would change that?",
        "These changes would " & IF ( change > 0, "add ", "cost " ) & FORMAT ( ABS ( change ) / 1000, "£#,0" ) & "k of profit at " & who & ", reaching "
            & FORMAT ( DIVIDE ( [Scenario net sales], [Target] ), "0%" ) & " of target"
    )""")

# ---- small charts drawn inside table cells
URI = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='24' viewBox='0 0 {w} 24'>"
N = 'FORMAT ( {0}, "0.0", "en-US" )'.format
add("Cell charts", "Trend", f"""
VAR lastDay = MAX ( 'Calendar'[date] )
VAR shares =
    CALCULATETABLE (
        ADDCOLUMNS ( VALUES ( 'Calendar'[month_start] ), "@share", CALCULATE ( [Of target] ) ),
        REMOVEFILTERS ( 'Calendar' ),
        'Calendar'[date] > EDATE ( lastDay, -24 ) && 'Calendar'[date] <= lastDay
    )
VAR firstMonth = MINX ( shares, 'Calendar'[month_start] )
VAR drawn =
    ADDCOLUMNS (
        shares,
        "@x", 4 + DATEDIFF ( firstMonth, 'Calendar'[month_start], MONTH ) * 4.8,
        "@y", 22 - ( MIN ( 1.2, MAX ( 0.5, [@share] ) ) - 0.5 ) / 0.7 * 20
    )
VAR lastPoint = TOPN ( 1, drawn, 'Calendar'[month_start], DESC )
VAR colour = IF ( MAXX ( lastPoint, [@share] ) < [Lower limit], "{HOT}", "{INK}" )
RETURN
    IF (
        HASONEVALUE ( Store[store] ) && NOT ISBLANK ( [Net sales] ),
        "{URI.format(w=124)}<line x1='0' x2='124' y1='7.7' y2='7.7' stroke='%23c9d1d7'/><polyline fill='none' stroke='{INK}' stroke-width='1.4' points='"
            & CONCATENATEX ( drawn, {N("[@x]")} & "," & {N("[@y]")}, " ", 'Calendar'[month_start] )
            & "'/><circle r='2.8' fill='" & colour & "' cx='" & {N("MAXX ( lastPoint, [@x] )")} & "' cy='" & {N("MAXX ( lastPoint, [@y] )")} & "'/></svg>"
    )""", image=True)
add("Cell charts", "Bullet", f"""
VAR share = MIN ( 1.2, [Of baseline] )
RETURN
    IF (
        NOT ISBLANK ( share ) && HASONEVALUE ( Store[store] ),
        "{URI.format(w=150)}<rect y='5' width='125' height='14' fill='{MUTED}'/><rect y='9' height='6' width='" & {N("share * 125")}
            & "' fill='" & IF ( share < 0.9, "{HOT}", "%234a5d6d" ) & "'/><rect x='124' y='2' width='2' height='20' fill='{INK}'/></svg>"
    )""", image=True)
add("Cell charts", "Gap bar", f"""
VAR gap = [Gap]
VAR biggest = MAXX ( ALLSELECTED ( Store ), ABS ( [Gap] ) )
VAR size = DIVIDE ( ABS ( gap ), biggest ) * 68
VAR colour = IF ( [Of baseline] < 0.9, "{HOT}", "{BAR}" )
VAR ink = IF ( [Of baseline] < 0.9, "{HOT}", "{INK}" )
VAR words = IF ( gap >= 0, "+" ) & [Gap in words]
RETURN
    IF (
        NOT ISBLANK ( gap ) && HASONEVALUE ( Store[store] ),
        "{URI.format(w=190)}<line x1='120' x2='120' y1='0' y2='24' stroke='%239aa7b1'/><rect y='6' height='12' x='" & {N("IF ( gap < 0, 120 - size, 120 )")} & "' width='" & {N("size")}
            & "' fill='" & colour & "'/><text font-family='Segoe UI,sans-serif' font-size='12' y='16' fill='" & ink & "' text-anchor='" & IF ( gap < 0, "end", "start" )
            & "' x='" & {N("IF ( gap < 0, 115 - size, 125 + size )")} & "'>" & words & "</text></svg>"
    )""", image=True)

# ---- the same figures for every shop, whatever store is picked, and colours for table text
OTHER = "REMOVEFILTERS ( Store ), TREATAS ( VALUES ( 'Compare store'[compare_id] ), Store[store_id] )"
add("Charts", "Step value of each store", f"CALCULATE ( [Step value], {OTHER} )", GBP)
add("Charts", "Gap of each store", f"CALCULATE ( [Gap], {OTHER} )", GBP)
add("Charts", "Colour of share", 'IF ( [Of baseline] < 0.9, "#c2410c", "#1b2733" )')
add("Charts", "Colour of refunds", 'IF ( [Refunds jumped] = 1, "#c2410c", "#1b2733" )')
