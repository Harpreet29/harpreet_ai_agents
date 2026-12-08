"""Market data from Yahoo Finance (yfinance): technical indicators and fundamentals as plain text."""
import yfinance as yf


def rsi(close, n=14):
    d = close.diff()
    gain = d.clip(lower=0).rolling(n).mean()
    loss = (-d.clip(upper=0)).rolling(n).mean()
    return float((100 - 100 / (1 + gain / loss)).iloc[-1])


def indicators(symbol):
    """One line of computed price/technical numbers for a ticker."""
    h = yf.Ticker(symbol).history(period="1y").dropna(subset=["Close"])
    if len(h) < 60:
        raise RuntimeError("not enough price history")
    c, v = h["Close"], h["Volume"]
    last = float(c.iloc[-1])
    chg = lambda n: (last / float(c.iloc[-1 - n]) - 1) * 100
    ma20, ma50 = float(c.rolling(20).mean().iloc[-1]), float(c.rolling(50).mean().iloc[-1])
    hi, lo = float(c.max()), float(c.min())
    v20 = float(v.rolling(20).mean().iloc[-1])
    vol = float(v.iloc[-1]) / v20 if v20 else float("nan")
    return (f"{symbol}: last close {last:.2f} ({h.index[-1]:%d %b}); change 1d {chg(1):+.1f}%, 5d {chg(5):+.1f}%, "
            f"1m {chg(21):+.1f}%, 3m {chg(63):+.1f}%; vs 20DMA {(last / ma20 - 1) * 100:+.1f}%, "
            f"vs 50DMA {(last / ma50 - 1) * 100:+.1f}%; RSI14 {rsi(c):.0f}; "
            f"{(last / hi - 1) * 100:.1f}% from 52w high, {(last / lo - 1) * 100:+.1f}% above 52w low; "
            f"volume {vol:.1f}x its 20d average")


INFO = [("longName", "Name"), ("sector", "Sector"), ("industry", "Industry"), ("marketCap", "Market cap"),
        ("currentPrice", "Price"), ("trailingPE", "Trailing P/E"), ("forwardPE", "Forward P/E"),
        ("priceToBook", "P/B"), ("enterpriseToEbitda", "EV/EBITDA"), ("debtToEquity", "Debt/Equity"),
        ("returnOnEquity", "ROE"), ("profitMargins", "Net margin"), ("operatingMargins", "Operating margin"),
        ("revenueGrowth", "Revenue growth (yoy, latest quarter)"), ("earningsGrowth", "Earnings growth (yoy)"),
        ("heldPercentInsiders", "Insider/promoter holding"), ("heldPercentInstitutions", "Institutional holding"),
        ("dividendYield", "Dividend yield"), ("fiftyTwoWeekHigh", "52w high"), ("fiftyTwoWeekLow", "52w low"),
        ("totalCash", "Total cash"), ("totalDebt", "Total debt")]
MONEY = {"marketCap", "totalCash", "totalDebt"}


def units(symbol):
    """Indian listings are shown in rupees crore, everything else in millions of the reporting currency."""
    return (1e7, "₹ crore") if symbol.upper().endswith((".NS", ".BO")) else (1e6, "millions, reporting currency")


def key_ratios(symbol):
    div, label = units(symbol)
    try:
        info = yf.Ticker(symbol).info or {}
    except Exception as e:
        return f"not available ({str(e)[:80]})"
    out = []
    for key, name in INFO:
        v = info.get(key)
        if v is None:
            continue
        if key in MONEY and isinstance(v, (int, float)):
            out.append(f"{name}: {v / div:,.0f} ({label})")
        elif isinstance(v, float):
            out.append(f"{name}: {v:.4g}")
        else:
            out.append(f"{name}: {v}")
    return "\n".join(out) or "not available"


def frame_text(df, div):
    if df is None or getattr(df, "empty", True):
        return "not available"
    d = (df / div).round(1)
    d.columns = [c.strftime("%b %Y") if hasattr(c, "strftime") else str(c) for c in d.columns]
    return d.to_string()


def data_pack(symbol, peers=()):
    """Everything numeric we can get for the research modes, as one text block."""
    div, label = units(symbol)
    t = yf.Ticker(symbol)

    def part(title, fn):
        try:
            body = fn()
        except Exception as e:
            body = f"not available ({str(e)[:80]})"
        return f"=== {title} ===\n{body}\n"

    out = [part("Price and technicals", lambda: indicators(symbol)),
           part("Key ratios (Yahoo Finance)", lambda: key_ratios(symbol)),
           part(f"Annual income statement ({label})", lambda: frame_text(t.financials, div)),
           part(f"Annual balance sheet ({label})", lambda: frame_text(t.balance_sheet, div)),
           part(f"Annual cash flow ({label})", lambda: frame_text(t.cashflow, div)),
           part(f"Quarterly income statement ({label})", lambda: frame_text(t.quarterly_financials, div))]
    for p in peers:
        out.append(part(f"Peer {p}: ratios", lambda p=p: key_ratios(p)))
        out.append(part(f"Peer {p}: price and technicals", lambda p=p: indicators(p)))
    return "\n".join(out)


def price_history(symbol, period="5y"):
    return yf.Ticker(symbol).history(period=period).dropna(subset=["Close"])
