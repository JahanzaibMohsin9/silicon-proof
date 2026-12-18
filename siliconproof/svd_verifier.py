"""ARM CMSIS-SVD hardware register & bitfield deterministic verifier."""

from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


def _parse_int(val: Optional[str], default: int = 0) -> int:
    if not val:
        return default
    s = val.strip().lower()
    if s.startswith("#"):
        return int(s[1:], 2)
    if s.startswith(("0x", "0b", "0o")):
        return int(s, 0)
    return int(s, 10)


def _text(elem: Optional[ET.Element], tag: str, default: str = "") -> str:
    if elem is None:
        return default
    child = elem.find(tag)
    if child is None or child.text is None:
        return default
    return child.text.strip()


@dataclass
class BitField:
    name: str
    bit_offset: int
    bit_width: int
    access: str
    description: str = ""

    @property
    def msb(self) -> int:
        return self.bit_offset + self.bit_width - 1

    @property
    def lsb(self) -> int:
        return self.bit_offset

    @property
    def mask(self) -> int:
        return ((1 << self.bit_width) - 1) << self.bit_offset

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "lsb": self.lsb,
            "msb": self.msb,
            "width": self.bit_width,
            "mask_hex": f"0x{self.mask:08X}",
            "access": self.access,
            "description": " ".join(self.description.split())[:220],
        }


@dataclass
class RegisterDef:
    name: str
    address_offset: int
    size: int
    reset_value: int
    access: str
    description: str = ""
    fields: Dict[str, BitField] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "offset_hex": f"0x{self.address_offset:04X}",
            "size": self.size,
            "reset_value_hex": f"0x{self.reset_value:08X}",
            "access": self.access,
            "fields": [
                f.to_dict()
                for f in sorted(self.fields.values(), key=lambda x: x.bit_offset)
            ],
        }


@dataclass
class PeripheralDef:
    name: str
    base_address: int
    group_name: str
    description: str = ""
    registers: Dict[str, RegisterDef] = field(default_factory=dict)


class SvdDevice:
    """Parsed CMSIS-SVD hardware register database for an MCU."""

    def __init__(self, name: str, peripherals: Dict[str, PeripheralDef]):
        self.name = name
        self.peripherals = peripherals

    @classmethod
    def from_file(cls, path: Path) -> "SvdDevice":
        tree = ET.parse(str(path))
        root = tree.getroot()
        dev_name = _text(root, "name", path.stem)
        default_access = _text(root, "access", "read-write")
        default_size = _parse_int(_text(root, "size", "32"), 32)
        default_reset = _parse_int(_text(root, "resetValue", "0x0"), 0)

        raw_periphs: Dict[str, ET.Element] = {}
        periphs: Dict[str, PeripheralDef] = {}
        periph_list = root.find("peripherals")
        if periph_list is None:
            return cls(dev_name, {})

        for p_elem in periph_list.findall("peripheral"):
            pname = _text(p_elem, "name")
            if not pname:
                continue
            raw_periphs[pname] = p_elem

        def resolve_periph(pname: str, seen: set[str] | None = None) -> PeripheralDef:
            if pname in periphs:
                return periphs[pname]
            seen = seen or set()
            if pname in seen:
                raise ValueError(f"Circular derivedFrom in SVD: {pname}")
            seen.add(pname)
            elem = raw_periphs[pname]
            derived = elem.attrib.get("derivedFrom")
            if derived and derived in raw_periphs:
                parent = resolve_periph(derived, seen)
                regs = copy.deepcopy(parent.registers)
                group = _text(elem, "groupName") or parent.group_name
                desc = _text(elem, "description") or parent.description
                p_acc = _text(elem, "access") or default_access
            else:
                regs = {}
                group = _text(elem, "groupName", pname)
                desc = _text(elem, "description", "")
                p_acc = _text(elem, "access") or default_access

            base_addr = _parse_int(_text(elem, "baseAddress", "0x0"), 0)
            p_size = _parse_int(_text(elem, "size"), default_size)
            p_reset = _parse_int(_text(elem, "resetValue"), default_reset)

            regs_elem = elem.find("registers")
            if regs_elem is not None:
                for r_elem in regs_elem.findall("register"):
                    rname = _text(r_elem, "name")
                    if not rname:
                        continue
                    r_offset = _parse_int(_text(r_elem, "addressOffset", "0"), 0)
                    r_size = _parse_int(_text(r_elem, "size"), p_size)
                    r_reset = _parse_int(_text(r_elem, "resetValue"), p_reset)
                    r_acc = _text(r_elem, "access") or p_acc
                    r_desc = _text(r_elem, "description", "")
                    fields: Dict[str, BitField] = {}
                    f_list = r_elem.find("fields")
                    if f_list is not None:
                        for f_elem in f_list.findall("field"):
                            fname = _text(f_elem, "name")
                            if not fname:
                                continue
                            if f_elem.find("bitRange") is not None:
                                br = _text(f_elem, "bitRange").strip("[]")
                                hi, lo = (int(x) for x in br.split(":"))
                                lsb, width = lo, hi - lo + 1
                            else:
                                lsb = _parse_int(_text(f_elem, "bitOffset", "0"), 0)
                                width = _parse_int(_text(f_elem, "bitWidth", "1"), 1)
                            f_acc = _text(f_elem, "access") or r_acc
                            f_desc = _text(f_elem, "description", "")
                            fields[fname.upper()] = BitField(
                                name=fname,
                                bit_offset=lsb,
                                bit_width=width,
                                access=f_acc,
                                description=f_desc,
                            )
                    regs[rname.upper()] = RegisterDef(
                        name=rname,
                        address_offset=r_offset,
                        size=r_size,
                        reset_value=r_reset,
                        access=r_acc,
                        description=r_desc,
                        fields=fields,
                    )

            pdef = PeripheralDef(
                name=pname,
                base_address=base_addr,
                group_name=group,
                description=desc,
                registers=regs,
            )
            periphs[pname] = pdef
            return pdef

        for pname in raw_periphs:
            resolve_periph(pname)

        return cls(dev_name, periphs)

    def _lookup_single(
        self, peripheral: str, register: str, bitfield: Optional[str] = None
    ) -> dict:
        """Deterministically verify a single peripheral, register, and optional bitfield."""
        p_key = peripheral.strip().upper()
        r_key = register.strip().upper()
        # Allow matching either exact peripheral (e.g., SPI1) or prefix (SPI -> SPI1)
        pdef = None
        for k, v in self.peripherals.items():
            if k.upper() == p_key:
                pdef = v
                break
        if pdef is None:
            # Handle trailing unit index like DCACHE1 -> DCACHE or SPI1 -> SPI
            stripped = p_key.rstrip("0123456789")
            if stripped and stripped != p_key:
                for k, v in self.peripherals.items():
                    if k.upper() == stripped:
                        pdef = v
                        break
        if pdef is None:
            candidates = [
                v for k, v in self.peripherals.items() if k.upper().startswith(p_key)
            ]
            if candidates:
                pdef = sorted(candidates, key=lambda x: x.name)[0]
        if pdef is None:
            return {"found": False, "reason": f"Peripheral {peripheral!r} not in SVD"}

        reg = pdef.registers.get(r_key)
        if reg is None and "_" in r_key:
            reg = pdef.registers.get(r_key.split("_", 1)[1])
        if reg is None:
            reg = pdef.registers.get(f"{pdef.name.upper()}_{r_key}")
        if reg is None:
            # Handle prefixes like ICache -> ICACHE_CR or SEC_RCC -> RCC_CR
            base_p = pdef.name.upper().removeprefix("SEC_")
            reg = pdef.registers.get(f"{base_p}_{r_key}")
        if reg is None:
            # Handle ST Reference Manual indexed register templates like DMA_SxCR -> S0CR, GPDMA_CxCR -> GPDMA_C0CR
            r_pref, r_base = r_key.split("_", 1) if "_" in r_key else ("", r_key)
            if "X" in r_base:
                cand_x = re.sub(r"(?<=^[A-Z])X(?=[A-Z0-9])|(?<=[A-Z0-9])X(?=[A-Z])", "0", r_base)
                cands = [cand_x, f"{pdef.name.upper()}_{cand_x}"]
                if r_pref:
                    cands.append(f"{r_pref}_{cand_x}")
                stripped_p = pdef.name.upper().rstrip("0123456789")
                if stripped_p:
                    cands.append(f"{stripped_p}_{cand_x}")
                for c_name in cands:
                    reg = pdef.registers.get(c_name)
                    if reg is not None:
                        break
        if reg is None:
            return {
                "found": False,
                "peripheral": pdef.name,
                "reason": f"Register {register!r} not in {pdef.name}",
            }

        out = {
            "found": True,
            "peripheral": pdef.name,
            "base_address_hex": f"0x{pdef.base_address:08X}",
            "register": reg.name,
            "absolute_address_hex": f"0x{pdef.base_address + reg.address_offset:08X}",
            "offset_hex": f"0x{reg.address_offset:04X}",
            "reset_value_hex": f"0x{reg.reset_value:08X}",
            "access": reg.access,
            "register_schema": reg.to_dict(),
        }
        if bitfield:
            bf_raw = re.sub(r"\s*\([^)]*\)", "", bitfield).strip().upper()
            bf_parts = [re.sub(r"\[\d+(?::\d+)?\]$", "", x.strip()) for x in re.split(r"[/,]", bf_raw) if x.strip()]
            bf = None
            for cand in bf_parts:
                bf = reg.fields.get(cand)
                if bf is None and "_" in cand:
                    bf = reg.fields.get(cand.rsplit("_", 1)[-1])
                if bf is not None:
                    break
            if bf is None:
                out["bitfield_found"] = False
                out["reason"] = f"Bitfield {bitfield!r} not in {pdef.name}->{reg.name}"
            else:
                out["bitfield_found"] = True
                out["bitfield"] = bf.to_dict()
        return out

    def lookup(
        self, peripheral: str, register: str, bitfield: Optional[str] = None
    ) -> dict:
        """Deterministically verify a peripheral, register, and optional bitfield."""
        res = self._lookup_single(peripheral, register, bitfield)
        if res.get("found"):
            return res

        # Support valid slash/comma-separated compound specs like 'RCC/PWR' + 'RCC_CR / PWR_CR1'
        p_cands = [re.sub(r"\s*\([^)]*\)", "", x).strip() for x in re.split(r"[/,]", peripheral) if x.strip()]
        r_cands = [re.sub(r"\s*\([^)]*\)", "", x).strip() for x in re.split(r"[/,]", register) if x.strip()]
        if len(p_cands) > 1 or len(r_cands) > 1:
            for pc in p_cands:
                for rc in r_cands:
                    cand = self._lookup_single(pc, rc, bitfield)
                    if cand.get("found"):
                        return cand
        return res

    def find_w1c_or_rc_hazards(self) -> List[dict]:
        """Find registers in SVD whose fields use write-once / rc_w0 / rc_w1 semantics."""
        hazards: List[dict] = []
        for pdef in self.peripherals.values():
            for reg in pdef.registers.values():
                special = [
                    bf
                    for bf in reg.fields.values()
                    if any(
                        tok in bf.description.lower()
                        or tok in bf.access.lower()
                        for tok in ("w1c", "rc_w0", "rc_w1", "cleared by writing", "write 1 to clear")
                    )
                ]
                if special:
                    hazards.append(
                        {
                            "peripheral": pdef.name,
                            "register": reg.name,
                            "offset_hex": f"0x{reg.address_offset:04X}",
                            "fields": [f.name for f in special],
                        }
                    )
        return hazards
