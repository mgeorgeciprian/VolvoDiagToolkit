"""The dashboard backend: reads the car over the Volvo A6 link for `serve`.

Extracted from cli.py so the CLI stays about argument parsing and command glue.
`VolvoBackend` is a web.Backend that polls the selected parameters, switches CAN
buses, and reads configuration and trouble codes — all on the single adapter
thread web.serve drives.
"""

from __future__ import annotations

import argparse

from . import web
from .categories import category_for
from .poll import PollScheduler
from .volvo import parameters as pdb


def _open_bus_link(args: argparse.Namespace, bus):
    """Open a raw-CAN J2534 link for a Bus from the vehicle profile."""
    from .transport.j2534 import J2534CanLink

    link = J2534CanLink(args.library, baudrate=bus.baudrate, protocol=bus.protocol,
                        vendor_params=bus.vendor_params, sample_point=bus.sample_point)
    link.open()   # J2534CanLink.open closes the device itself on failure
    return link


def open_volvo_ecm(args: argparse.Namespace, database, bus_id: str | None = None):
    """Opens a raw-CAN VolvoEcm on a profile bus and returns (link, ecm).
    read_block/read take an explicit group per call."""
    from .transport.volvo_ecm import VolvoEcm

    bus = database.bus(bus_id) if bus_id else database.primary_bus()
    link = _open_bus_link(args, bus)
    default_group = database.ecus["ECM"].volvo_group if "ECM" in database.ecus else 0x11
    return link, VolvoEcm(link, group=default_group)


class VolvoBackend:
    """A web.Backend that reads the car over the Volvo A6 link, one CAN bus at a
    time. Switching bus reopens the J2534 link at the new baud rate.

    The VXDIAG J2534 driver only works on the thread that opened the device, so
    web.serve drives every adapter call from the main thread (the terminal
    monitor does the same and works). Do not call these methods from the HTTP
    or poller threads directly - web.serve marshals config/bus commands onto the
    main loop.
    """

    def __init__(self, args: argparse.Namespace, database: pdb.Database) -> None:
        self.args = args
        self.db = database
        self._bus = database.primary_bus().id
        self._link = None
        self._ecm = None
        # The live poll (fast/slow lanes, back-off, cache, stats) lives in the
        # shared PollScheduler; the read callback resolves self._ecm lazily so it
        # keeps working across a bus switch (which reopens the link).
        # Over a Bluetooth ELM327 an answer takes longer than the 0.1 s the live
        # poll allows a trusted id on a wired link; too tight a wait reads as a
        # miss, three misses back the id off, and its value then sits stale.
        # A longer wait costs nothing when the answer comes: the read returns
        # at the adapter's prompt.
        floor = 0.35 if getattr(args, "transport", "") == "elm" else 0.0
        self._poller = PollScheduler(
            lambda p, timeout: self._ecm.read(p, timeout=max(timeout, floor)))
        self._open()

    def _open(self) -> None:
        from .transport.volvo_ecm import VolvoEcm

        group = self.db.ecus["ECM"].volvo_group if "ECM" in self.db.ecus else 0x11
        if self.args.transport == "elm":
            from .transport.elm_can import ElmCanLink
            elm_port = getattr(self.args, "elm_port", None) or self.args.port
            # 125k over an ELM-type adapter is the experimental MS-CAN path
            # (--elm-ms-can): only adapters wired to OBD pins 3/11 can do it.
            ms_can = self.db.bus(self._bus).baudrate == 125000
            link = ElmCanLink(elm_port, baud=getattr(self.args, "elm_baud", 38400),
                              ms_can=ms_can, fast=getattr(self.args, "elm_fast", False))
            link.open()   # closes its own serial port if the adapter setup fails
            self._link = link
            self._ecm = VolvoEcm(self._link, group=group, timeout=1.0)  # ELM is slower
            return

        self._link = _open_bus_link(self.args, self.db.bus(self._bus))
        # A short read timeout keeps the poll snappy: the ECM answers in ~20 ms,
        # so a missed frame recovers next tick instead of stalling for a second.
        self._ecm = VolvoEcm(self._link, group=group, timeout=0.4)

    def description(self) -> str:
        lib = self._link.describe() if self._link else "J2534"
        return f"{lib} (Volvo A6) \u2014 {self.db.bus(self._bus).label}"

    def buses(self) -> list:
        # An ELM327 reaches only OBD-accessible buses (no vendor bus switch), so
        # offer just those; a J2534 device can switch every bus in the profile.
        buses = self.db.serve_buses()
        if self.args.transport == "elm" and not getattr(self.args, "elm_ms_can", False):
            buses = [b for b in buses if b.obd]
        return [{"id": b.id, "label": b.label, "baudrate": b.baudrate} for b in buses]

    def current_bus(self) -> str:
        return self._bus

    def switch_bus(self, bus_id: str) -> None:
        from .transport.base import TransportError

        bus = self.db.bus(bus_id)  # validate before touching the link
        if (self.args.transport == "elm" and not bus.obd
                and not getattr(self.args, "elm_ms_can", False)):
            raise ValueError("ELM327 only reaches OBD-accessible buses "
                             "(--elm-ms-can enables the experimental 125k path)")
        # Atomic: if the new bus fails to open (the 125k low-speed connect is
        # driver-dependent and may be rejected), roll back to the bus that was
        # working so the dashboard keeps polling instead of getting stuck on a
        # dead link that answers every read with "link is not open".
        prev = self._bus
        if self._link:
            self._link.close()
        # Nothing may use the closed link while the new one is being opened.
        self._link = self._ecm = None
        self._bus = bus_id
        try:
            self._open()
        except Exception as exc:  # noqa: BLE001
            self._bus = prev
            try:
                self._open()  # reopen the previous, known-good bus
            except Exception:  # noqa: BLE001 — nothing left to fall back to
                self._link = self._ecm = None
            raise TransportError(f"could not open {bus_id} bus: {exc}") from exc

    def _bus_params(self) -> list:
        mods = set(self.db.bus(self._bus).modules)
        return sorted((p for p in self.db if p.is_volvo and p.ecu.upper() in mods),
                      key=lambda p: (p.ecu, p.identifier or 0))

    def list_params(self) -> list:
        out = []
        for p in self._bus_params():
            _rank, label = category_for(p)
            out.append({"key": p.key, "name": p.name, "unit": web._pretty_unit(p.unit),
                        "ecu": p.ecu, "status": p.status, "category": label})
        return out

    def last_stats(self) -> dict:
        return self._poller.stats.as_dict()

    def _row(self, r) -> dict:
        """Map a PollResult to a dashboard row: format the value, render the age
        so a cached value dims, or a miss row."""
        p = r.param
        _rank, label = category_for(p)
        if not r.ok:
            return web._row(p.key, p.name, p.unit, p.ecu, p.status, label, False,
                            error=r.error)
        num = (round(float(r.value), 4)
               if isinstance(r.value, (int, float)) and not isinstance(r.value, bool)
               else None)
        # Unit is rendered separately (r.unit on the row), so keep value unit-less.
        vstr = p.format(r.value, with_unit=False)
        return web._row(p.key, p.name, p.unit, p.ecu, p.status, label, True,
                        value=vstr, num=num, age=r.age)

    def read_selected(self, keys: list) -> list:
        if self._ecm is None:
            return [web._row(k, k, "", "", "error", "", False,
                             error="link is down — reconnect the adapter") for k in keys]
        params = [p for p in (self.db.parameters.get(k) for k in keys) if p is not None]
        return [self._row(r) for r in self._poller.cycle(params)]

    def read_config(self) -> dict:
        from .transport.base import TransportError
        from .volvo import config as configmod

        if self._ecm is None:
            return {"error": "link is down — reconnect the adapter"}
        topo = self.db.config_topology()
        group = (self.db.ecus[topo.ecu].volvo_group
                 if topo.ecu in self.db.ecus else 0x50)
        # The configuration module answers its identity/config blocks on one
        # specific bus (the CEM on 500k here — silent on 125k, per the write-clock
        # capture). Switch to that bus regardless of the dashboard's current one,
        # then restore whatever was selected.
        prev = self._bus
        if self._bus != topo.bus:
            try:
                self.switch_bus(topo.bus)
            except Exception as exc:  # noqa: BLE001
                return {"error": f"configuration needs the {topo.bus} bus: {exc}"}
        try:
            cmap = configmod.load_map(profile_dir=self.db.profile_dir)
            # The live poll timeout (~0.4 s) is tuned for a fast single ECM read;
            # the identity/config blocks are large multi-frame answers routed
            # through the gateway and start later, so give them a generous window.
            cfg_timeout = 2.0

            def read_block_retry(ident, attempts=4):
                # These are large multi-frame blocks read through the gateway. A
                # dropped frame shifts every byte after it and the fixed-offset
                # decode then prints garbage (a diesel once showed "Fuel: Petrol").
                # Read a few times: return the first clean (unbroken) block; if
                # none is clean, return the most complete (longest) one seen — so
                # we never do worse than a single read, and never an empty block
                # while a partial is in hand.
                best = b""
                last = None
                for _ in range(attempts):
                    try:
                        raw, ok = self._ecm.read_block_checked(
                            ident, group=group, timeout=cfg_timeout)
                    except TransportError as exc:
                        last = exc
                        continue
                    if ok:
                        return raw
                    if len(raw) > len(best):
                        best = raw
                if best:
                    return best
                raise last if last else TransportError(f"no answer for block {ident:#04x}")

            identity, car = [], []
            try:
                raw_fb = read_block_retry(topo.identity_block)
                identity = [{"name": f.name, "value": f.value}
                            for f in configmod.decode_identity(raw_fb, cmap)]
            except TransportError as exc:
                return {"error": f"identity read failed: {exc}"}
            try:
                raw_fc = read_block_retry(topo.config_block)
                car = [{"name": o.name, "value": o.label, "raw": o.raw}
                       for o in configmod.decode_car_config(raw_fc, cmap)]
            except TransportError:
                car = []
            return {"identity": identity, "car_config": car}
        finally:
            if prev != topo.bus and self._bus == topo.bus:
                try:
                    self.switch_bus(prev)
                except Exception:  # noqa: BLE001
                    pass

    def observed(self) -> dict:
        """Verdicts of a reference car's sensor check for the current bus, from
        observed/<bus>.csv under the definitions directory (comment lines start
        with #). Only keys that are still defined are returned."""
        import csv
        from pathlib import Path

        root = Path(getattr(self.args, "definitions", None) or pdb.default_path())
        known = {p.key for p in self._bus_params()}
        rows = []
        for path in sorted(root.rglob(f"observed/{self._bus}.csv")) if root.is_dir() else []:
            with open(path, newline="", encoding="utf-8") as handle:
                lines = [line for line in handle if not line.startswith("#")]
            for row in csv.DictReader(lines):
                if row.get("key") in known and row.get("verdict"):
                    rows.append({"key": row["key"], "verdict": row["verdict"]})
        return {"bus": self._bus, "rows": rows}

    def check_params(self, offset: int, count: int) -> dict:
        """The CLI's `verify` sweep, one slice at a time (read-only)."""
        from . import discover
        from .poll import read_timeout
        from .transport.base import TransportError

        if self._ecm is None:
            return {"error": "link is down — reconnect the adapter"}
        params = [p for p in self._bus_params() if p.identifier is not None]
        default_group = self.db.ecus["ECM"].volvo_group if "ECM" in self.db.ecus else 0x11
        rows = []
        for p in params[offset:offset + count]:
            group = p.group or default_group
            raw_hex, value = "", ""
            raw = None
            # One-off sweep, so wait longer than the live poll does, and ask a
            # second time before calling an id unanswered: the verdict decides
            # whether the app keeps polling this sensor at all.
            for _attempt in range(2):
                try:
                    raw = self._ecm.read_identifier(p.identifier, group,
                                                    max(read_timeout(p.status), 0.4))
                    break
                except TransportError:
                    continue
            if raw is None:
                verdict = "no-answer"
            else:
                raw_hex = raw.hex().upper()
                try:
                    decoded = p.decode_value(raw)
                    verdict = discover.classify(raw, decoded)
                    value = (str(round(decoded, 4)) if isinstance(decoded, float)
                             else str(decoded))
                except Exception as exc:  # noqa: BLE001 — a bad decode is a result
                    verdict, value = "error", str(exc)
            rows.append({"ecu": p.ecu, "group": f"0x{group:02X}",
                         "identifier": f"0x{p.identifier:04X}", "status": p.status,
                         "key": p.key, "name": p.name, "unit": web._pretty_unit(p.unit),
                         "verdict": verdict, "raw": raw_hex, "value": value})
        return {"bus": self._bus, "total": len(params), "offset": offset, "rows": rows}

    def read_dtcs(self) -> dict:
        from .transport.base import TransportError
        from .volvo import dtc as dtcmod

        if self._ecm is None:
            return {"error": "link is down — reconnect the adapter"}
        # Sweep the modules reachable on the current bus (ECM/ABS/CEM on 500k,
        # DIM/ICM/BPM/CEM on 125k); switch the bus to scan the other half.
        mods = set(self.db.bus(self._bus).modules)
        modules = sorted(((n, e.volvo_group) for n, e in self.db.ecus.items()
                          if e.is_volvo and n.upper() in mods), key=lambda m: m[1])
        cats: dict = {}
        out = []
        no_answer = []
        for name, group in modules:
            try:
                codes = self._ecm.read_dtcs(group=group)
            except TransportError:
                # Reported, not hidden: after a clear, a module that did not
                # answer the re-read must not look like "no codes".
                no_answer.append(name)
                continue
            cat = cats.setdefault(name, dtcmod.load_catalogue(name, self.db.profile_dir))
            for code in codes:
                out.append({"ecu": name, "code": f"{code:04X}",
                            "text": dtcmod.describe(code, cat) or "(not in catalogue)"})
        return {"bus": self._bus, "dtcs": out, "no_answer": no_answer}

    def writes_enabled(self) -> bool:
        return bool(getattr(self.args, "enable_writes", False))

    def clear_dtcs(self) -> dict:
        """WRITE: clears stored codes on every module of the current bus (AF 11).
        Returns {cleared:[ecu], failed:[ecu]} or {error}."""
        from .transport.base import TransportError

        if not self.writes_enabled():
            return {"error": "writes are disabled — restart serve with --enable-writes"}
        if self._ecm is None:
            return {"error": "link is down — reconnect the adapter"}
        mods = set(self.db.bus(self._bus).modules)
        modules = sorted(((n, e.volvo_group) for n, e in self.db.ecus.items()
                          if e.is_volvo and n.upper() in mods), key=lambda m: m[1])
        cleared, failed = [], []
        for name, group in modules:
            try:
                (cleared if self._ecm.clear_dtcs(group=group) else failed).append(name)
            except TransportError:
                failed.append(name)
        # Let backed-off params retry after a clear. (This used to reference a
        # non-existent self._miss: the AF 11 had already gone out, then an
        # AttributeError reported the successful write as a failure.)
        self._poller.reset_backoff()
        return {"bus": self._bus, "cleared": cleared, "failed": failed}

    def close(self) -> None:
        if self._link:
            self._link.close()
            self._link = self._ecm = None
