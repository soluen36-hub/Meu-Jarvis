"""Leitura de CPU e RAM (usada pela interface Universo). Usa psutil se existir; sem ele devolve None."""
try:
    import psutil
    psutil.cpu_percent(None)        # a primeira chamada sempre devolve 0: "aquece" o contador
except Exception:                   # psutil ausente ou quebrado
    psutil = None

GB = 1024 ** 3


def amostrar():
    """{'cpu': %|None, 'ram_pct': %|None, 'ram_usada_gb': float|None, 'ram_total_gb': float|None, 'nucleos': int|None}"""
    saida = {"cpu": None, "ram_pct": None, "ram_usada_gb": None, "ram_total_gb": None, "nucleos": None}
    if psutil is None:
        return saida
    try:
        saida["cpu"] = float(psutil.cpu_percent(None))
        saida["nucleos"] = psutil.cpu_count(logical=True)
        mem = psutil.virtual_memory()
        saida["ram_pct"] = float(mem.percent)
        saida["ram_usada_gb"] = (mem.total - mem.available) / GB
        saida["ram_total_gb"] = mem.total / GB
    except Exception:
        pass
    return saida
