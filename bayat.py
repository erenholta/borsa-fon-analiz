# Yazar: erenholta (github.com/erenholta) · 2026 · Tüm hakları saklıdır.
"""Hızlı önbellek: süresi dolan veriyi hemen gösterir, yenisini arka planda çeker.

Sayfa değiştirirken internetten veri beklenmez. Veri süresi dolmuşsa eldeki son değer anında
döner, aynı anda arka planda tazelenir; bir sonraki yenilemede (en geç 30 sn) yeni değer görünür.
Veri çok eskiyse (en_bayat) ya da hiç yoksa beklenir.
"""
from __future__ import annotations

import copy
import functools
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import logging
from pathlib import Path

_hiz = logging.getLogger("hiz")
if not _hiz.handlers:
    (Path(__file__).parent / "kayitlar").mkdir(exist_ok=True)
    _h = logging.FileHandler(Path(__file__).parent / "kayitlar" / "hiz.log", encoding="utf-8")
    _h.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    _hiz.addHandler(_h)
    _hiz.setLevel(logging.INFO)
    _hiz.propagate = False


def hiz_kaydi(metin: str):
    _hiz.info(metin)


_HAVUZ = ThreadPoolExecutor(max_workers=6, thread_name_prefix="tazele")
_KAYIT: dict[str, tuple] = {}  # app.py her etkileşimde yeniden çalışır; depo fonksiyon adına bağlı kalır


def hizli(ttl: float, max_entries: int = 200, en_bayat: float | None = None):
    en_bayat = en_bayat if en_bayat is not None else max(ttl * 20, 900)

    def deko(f):
        ad = f"{f.__module__}.{f.__qualname__}:{hash(f.__code__.co_code)}"
        depo, suruyor, kilit = _KAYIT.setdefault(ad, ({}, set(), threading.Lock()))

        def _koy(k, v):
            with kilit:
                depo.pop(k, None)
                depo[k] = (time.time(), v)
                while len(depo) > max_entries:
                    depo.pop(next(iter(depo)))

        def _tazele(k, a, kw):
            try:
                _koy(k, f(*a, **kw))
            except Exception:  # noqa: BLE001 - eski değer kalır, sonraki istekte yeniden denenir
                pass
            finally:
                with kilit:
                    suruyor.discard(k)

        @functools.wraps(f)
        def sar(*a, **kw):
            k = (a, tuple(sorted(kw.items())))
            with kilit:
                kayit = depo.get(k)
            yas = time.time() - kayit[0] if kayit else None
            if kayit is None or yas > en_bayat:
                t0 = time.perf_counter()
                v = f(*a, **kw)
                sure = time.perf_counter() - t0
                if sure > 0.3:
                    _hiz.info(f"BEKLEDİ {sure:5.1f} sn  {f.__name__}{a}")
                _koy(k, v)
                return copy.deepcopy(v)
            if yas > ttl:
                with kilit:
                    basla = k not in suruyor
                    suruyor.add(k)
                if basla:
                    _HAVUZ.submit(_tazele, k, a, kw)
            return copy.deepcopy(kayit[1])

        def bekletmeden(*a, **kw):
            """Eldeki değeri (eski olsa da) hemen döndürür; yoksa None döner ve arka planda çeker."""
            k = (a, tuple(sorted(kw.items())))
            with kilit:
                kayit = depo.get(k)
                basla = (kayit is None or time.time() - kayit[0] > ttl) and k not in suruyor
                if basla:
                    suruyor.add(k)
            if basla:
                _HAVUZ.submit(_tazele, k, a, kw)
            return copy.deepcopy(kayit[1]) if kayit else None

        sar.bekletmeden = bekletmeden
        sar.clear = depo.clear
        return sar

    return deko


def temizle():
    for depo, _, _ in _KAYIT.values():
        depo.clear()
