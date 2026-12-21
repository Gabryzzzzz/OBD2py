import tm1637

TMs = []


def aggiungi_display(clk, dio):
    TMs.append(tm1637.TM1637(clk=clk, dio=dio))


def _call(tm, method, *args, **kwargs):
    """Calls a TM1637 method defensively: hardware/API differences must not crash the server."""
    fn = getattr(tm, method, None)
    if fn is None:
        print(f"⚠️ TM1637: metodo '{method}' non disponibile")
        return False
    try:
        fn(*args, **kwargs)
        return True
    except Exception as e:
        print(f"⚠️ TM1637 errore in {method}: {e}")
        return False


def show_number(tm, value):
    """Shows a single integer (up to 4 digits) on a display."""
    return _call(tm, "number", int(value))


def show_digits(tm, value1, value2):
    """Shows two 2-digit values side by side."""
    if _call(tm, "numbers", int(value1), int(value2)):
        return True
    return _call(tm, "number", int(f"{int(value1):02d}{int(value2):02d}"))


def show_temperature(tm, value):
    """Shows a temperature value."""
    return _call(tm, "temperature", int(value))


def show_text(tm, text, delay=None):
    """Scrolls text on the display when supported, otherwise shows the number."""
    kwargs = {"delay": delay} if delay is not None else {}
    if _call(tm, "scroll", text, **kwargs):
        return True
    return _call(tm, "number", 0)


def clear_blank(tm):
    """Blanks the display when the write method is available."""
    return _call(tm, "write", [0, 0, 0, 0])


def setup_led_display():
    aggiungi_display(23, 24)
    show_number(TMs[0], 0)
    aggiungi_display(25, 8)
    show_number(TMs[1], 0)
    aggiungi_display(7, 1)
    show_number(TMs[2], 0)
