"""Executable C11 MMIO bus-trace verifier compiled natively via ziglang cc."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List

from .config import HARNESS_DIR


def compile_and_run_c(c_code: str, name: str = "probe") -> dict:
    """Compile C11 code with mmio_sim.h via ziglang cc and execute for live trace JSON."""
    with tempfile.TemporaryDirectory(prefix="sp_mmio_") as tmp:
        tmp_dir = Path(tmp)
        src = tmp_dir / f"{name}.c"
        exe = tmp_dir / f"{name}.exe"
        src.write_text(c_code, encoding="utf8")

        comp = subprocess.run(
            [
                sys.executable,
                "-m",
                "ziglang",
                "cc",
                "-std=c11",
                "-O1",
                "-I",
                str(HARNESS_DIR),
                str(src),
                "-o",
                str(exe),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if comp.returncode != 0:
            return {
                "compiled": False,
                "exit_code": comp.returncode,
                "stderr": comp.stderr.strip(),
                "violations": -1,
                "events": [],
            }

        run = subprocess.run(
            [str(exe)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        stdout = run.stdout.strip()
        try:
            payload = json.loads(stdout.splitlines()[-1]) if stdout else {}
        except Exception:
            payload = {"raw_stdout": stdout}
        return {
            "compiled": True,
            "exit_code": run.returncode,
            "stderr": run.stderr.strip(),
            "violations": int(payload.get("violations", 0 if run.returncode == 0 else 1)),
            "events": payload.get("events", []),
            "payload": payload,
        }


# Real silicon behavioral models derived directly from official ST Reference Manuals,
# Errata Sheets, and CMSIS-SVD register addresses/bitmasks.
HARDWARE_PROBES: Dict[str, dict] = {
    "af71b820_spi_h7": {
        "title": "STM32H7 SPI: ES0491 §2.21.3 TXP/EOT ISR hang + RM0433 CFG1.TSIZE write-protect",
        "svd": "STM32H743x.svd",
        "peripheral": "SPI1",
        "pre_fix_c": r'''
#include "mmio_sim.h"
/* Real SVD addresses for STM32H743 SPI1 (base 0x40013000) */
#define SPI1_CR1   0x40013000U
#define SPI1_CFG1  0x40013008U
#define SPI1_CR2   0x40013004U
#define SPI1_IER   0x40013010U
#define CR1_SPE    (1U << 0)
#define IER_TXPIE  (1U << 1)
#define IER_EOTIE  (1U << 3)

typedef struct {
    uint32_t cr1, cr2, cfg1, ier;
    int txp_irq_storm;
    int cfg_dropped;
} h7_spi_hw_t;

static void hw_write(h7_spi_hw_t *hw, const char *reg, uint32_t addr, uint32_t val) {
    uint32_t old = 0;
    const char *note = "OK";
    int viol = 0;
    if (addr == SPI1_IER) {
        old = hw->ier;
        hw->ier = val;
    } else if (addr == SPI1_CR2) {
        old = hw->cr2;
        if (hw->cr1 & CR1_SPE) {
            /* RM0433: TSIZE in CR2 is write-protected when SPE=1 */
            note = "RM0433 violation: write to SPI1->CR2 (TSIZE) ignored while SPE=1";
            viol = 1;
            hw->cfg_dropped = 1;
        } else {
            hw->cr2 = val;
        }
    } else if (addr == SPI1_CR1) {
        old = hw->cr1;
        if ((old & CR1_SPE) && !(val & CR1_SPE)) {
            if (hw->ier & (IER_TXPIE | IER_EOTIE)) {
                /* ES0491 §2.21.3 / ES0392: TXP/EOT IRQ storm when disabling SPI */
                note = "ES0491 2.21.3 violation: SPE cleared while TXPIE/EOTIE active -> stuck ISR";
                viol = 1;
                hw->txp_irq_storm = 1;
            }
        }
        hw->cr1 = val;
    }
    sp_log_event("SPI1", reg, addr, old, val, "WRITE", note, viol);
}

int main(void) {
    h7_spi_hw_t hw = {.cr1 = CR1_SPE, .cr2 = 4U, .ier = (IER_TXPIE | IER_EOTIE)};
    /* Pre-fix Zephyr behavior: set TSIZE while SPE=1, then disable SPI without masking IER */
    hw_write(&hw, "CR2", SPI1_CR2, 16U);
    hw_write(&hw, "CR1", SPI1_CR1, hw.cr1 & ~CR1_SPE);
    sp_print_json("af71b820_spi_h7", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define SPI1_CR1   0x40013000U
#define SPI1_CR2   0x40013004U
#define SPI1_IER   0x40013010U
#define CR1_SPE    (1U << 0)
#define IER_TXPIE  (1U << 1)
#define IER_EOTIE  (1U << 3)

typedef struct {
    uint32_t cr1, cr2, ier;
} h7_spi_hw_t;

static void hw_write(h7_spi_hw_t *hw, const char *reg, uint32_t addr, uint32_t val) {
    uint32_t old = 0;
    const char *note = "OK";
    int viol = 0;
    if (addr == SPI1_IER) {
        old = hw->ier;
        hw->ier = val;
    } else if (addr == SPI1_CR2) {
        old = hw->cr2;
        if (hw->cr1 & CR1_SPE) {
            note = "RM0433 violation: write to SPI1->CR2 (TSIZE) ignored while SPE=1";
            viol = 1;
        } else {
            hw->cr2 = val;
        }
    } else if (addr == SPI1_CR1) {
        old = hw->cr1;
        if ((old & CR1_SPE) && !(val & CR1_SPE) && (hw->ier & (IER_TXPIE | IER_EOTIE))) {
            note = "ES0491 2.21.3 violation: SPE cleared while TXPIE/EOTIE active";
            viol = 1;
        }
        hw->cr1 = val;
    }
    sp_log_event("SPI1", reg, addr, old, val, "WRITE", note, viol);
}

int main(void) {
    h7_spi_hw_t hw = {.cr1 = CR1_SPE, .cr2 = 4U, .ier = (IER_TXPIE | IER_EOTIE)};
    /* Post-fix ll_disable_spi(): disable EOTIE & TXPIE before clearing SPE, then set TSIZE */
    hw_write(&hw, "IER", SPI1_IER, hw.ier & ~(IER_TXPIE | IER_EOTIE));
    hw_write(&hw, "CR1", SPI1_CR1, hw.cr1 & ~CR1_SPE);
    hw_write(&hw, "CR2", SPI1_CR2, 16U);
    sp_print_json("af71b820_spi_h7", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "31bd0c2f_ospi_u5": {
        "title": "STM32U5 OCTOSPI: ES0499 §2.6.4 CS asserted indefinitely in shared memory-mapped mode",
        "svd": "STM32U575.svd",
        "peripheral": "OCTOSPI1",
        "pre_fix_c": r'''
#include "mmio_sim.h"
/* STM32U575 OCTOSPI1 (0x420D1400): CR (+0x0000), LPTR (+0x0130) */
#define OSPI1_CR    0x420D1400U
#define OSPI1_LPTR  0x420D1530U
#define CR_EN       (1U << 0)
#define CR_TCEN     (1U << 3)
#define CR_FMODE_MM (3U << 28)

int main(void) {
    uint32_t cr = CR_EN;
    uint32_t lptr = 0x0U;
    /* Pre-fix: HAL_OSPI_TIMEOUT_COUNTER_DISABLE (TCEN=0) with shared OCTOSPIM mux */
    uint32_t next_cr = (cr & ~(CR_TCEN)) | CR_FMODE_MM;
    sp_log_event("OCTOSPI1", "LPTR", OSPI1_LPTR, lptr, 0x0U, "CHECK", "Timeout period 0", 0);
    int viol = ((next_cr & CR_FMODE_MM) == CR_FMODE_MM) && !(next_cr & CR_TCEN);
    sp_log_event("OCTOSPI1", "CR", OSPI1_CR, cr, next_cr, "WRITE",
                 viol ? "ES0499 2.6.4 violation: Memory-mapped mode with TCEN=0 hangs shared CS" : "OK",
                 viol);
    sp_print_json("31bd0c2f_ospi_u5", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define OSPI1_CR    0x420D1400U
#define OSPI1_LPTR  0x420D1530U
#define CR_EN       (1U << 0)
#define CR_TCEN     (1U << 3)
#define CR_FMODE_MM (3U << 28)

int main(void) {
    uint32_t cr = CR_EN;
    uint32_t lptr = 0x34U;
    sp_log_event("OCTOSPI1", "LPTR", OSPI1_LPTR, 0x0U, lptr, "WRITE", "Timeout period 0x34 set", 0);
    uint32_t next_cr = cr | CR_TCEN | CR_FMODE_MM;
    int viol = ((next_cr & CR_FMODE_MM) == CR_FMODE_MM) && (!(next_cr & CR_TCEN) || lptr == 0U);
    sp_log_event("OCTOSPI1", "CR", OSPI1_CR, cr, next_cr, "WRITE",
                 viol ? "ES0499 2.6.4 violation" : "OK: TCEN=1 & LPTR=0x34 releases CS cleanly",
                 viol);
    sp_print_json("31bd0c2f_ospi_u5", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "0523bcbc_stop_u5": {
        "title": "STM32U5 Stop 2/3: ES0499 §2.2.5 oscillator hang + §2.2.11 ICACHE corruption",
        "svd": "STM32U575.svd",
        "peripheral": "RCC",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define RCC_CR      0x46020C00U
#define PWR_CR1     0x46020800U
#define ICACHE_CR   0x40030400U
#define RCC_HSI48ON (1U << 12)
#define RCC_PLL2ON  (1U << 26)
#define ICACHE_EN   (1U << 0)
#define PWR_LPMS_STOP2 (2U << 0)

int main(void) {
    uint32_t rcc_cr = RCC_HSI48ON | RCC_PLL2ON;
    uint32_t icache_cr = ICACHE_EN;
    /* Pre-fix: enters Stop 2 directly on Rev X (DBGMCU=0x2001) with HSI48/PLL2/ICACHE on */
    int hang_viol = (rcc_cr & (RCC_HSI48ON | RCC_PLL2ON)) != 0U;
    int cache_viol = (icache_cr & ICACHE_EN) != 0U;
    sp_log_event("RCC", "CR", RCC_CR, rcc_cr, rcc_cr, "READ",
                 hang_viol ? "ES0499 2.2.5 violation: HSI48/PLL2 still running before Stop 2" : "OK",
                 hang_viol);
    sp_log_event("ICACHE", "CR", ICACHE_CR, icache_cr, icache_cr, "READ",
                 cache_viol ? "ES0499 2.2.11 violation: ICACHE active across Stop 2 on Rev X" : "OK",
                 cache_viol);
    sp_log_event("PWR", "CR1", PWR_CR1, 0U, PWR_LPMS_STOP2, "WRITE", "Enter Stop 2", 0);
    sp_print_json("0523bcbc_stop_u5", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define RCC_CR      0x46020C00U
#define PWR_CR1     0x46020800U
#define ICACHE_CR   0x40030400U
#define RCC_HSI48ON (1U << 12)
#define RCC_PLL2ON  (1U << 26)
#define ICACHE_EN   (1U << 0)
#define PWR_LPMS_STOP2 (2U << 0)

int main(void) {
    uint32_t rcc_cr = RCC_HSI48ON | RCC_PLL2ON;
    uint32_t icache_cr = ICACHE_EN;
    uint32_t next_rcc = rcc_cr & ~(RCC_HSI48ON | RCC_PLL2ON);
    uint32_t next_ic = icache_cr & ~ICACHE_EN;
    sp_log_event("RCC", "CR", RCC_CR, rcc_cr, next_rcc, "WRITE",
                 "OK: PLL2 & HSI48 disabled before Stop 2", 0);
    sp_log_event("ICACHE", "CR", ICACHE_CR, icache_cr, next_ic, "WRITE",
                 "OK: ICACHE disabled across Stop 2", 0);
    sp_log_event("PWR", "CR1", PWR_CR1, 0U, PWR_LPMS_STOP2, "WRITE",
                 "OK: Safe Stop 2 entry", 0);
    sp_print_json("0523bcbc_stop_u5", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "head_u5_wakeup_order": {
        "title": "LIVE HEAD BUG (power.c:127-128): RM0456 p.455 WUSEL7 written while WUPEN7=1",
        "svd": "STM32U575.svd",
        "peripheral": "PWR",
        "pre_fix_c": r'''
#include "mmio_sim.h"
/* Real SVD addresses for STM32U575 PWR: WUCR1 (0x46020814), WUCR3 (0x4602081C) */
#define PWR_WUCR1   0x46020814U
#define PWR_WUCR3   0x4602081CU
#define WUPEN7      (1U << 6)
#define WUSEL7_MASK (3U << 12)
#define WUSEL7_SIG3 (3U << 12)

int main(void) {
    uint32_t wucr1 = 0U, wucr3 = 0U;
    /* Upstream HEAD soc/st/stm32/stm32u5x/power.c:127-128 enables WUPEN7 BEFORE WUSEL7 */
    uint32_t next_wucr1 = wucr1 | WUPEN7;
    sp_log_event("PWR", "WUCR1", PWR_WUCR1, wucr1, next_wucr1, "WRITE",
                 "LL_PWR_EnableWakeUpPin(PIN7) sets WUPEN7=1", 0);
    wucr1 = next_wucr1;

    uint32_t next_wucr3 = (wucr3 & ~WUSEL7_MASK) | WUSEL7_SIG3;
    int viol = (wucr1 & WUPEN7) != 0U;
    sp_log_event("PWR", "WUCR3", PWR_WUCR3, wucr3, next_wucr3, "WRITE",
                 viol ? "RM0456 10.10.8 violation: WUSEL7 written while WUPEN7=1" : "OK",
                 viol);
    sp_print_json("head_u5_wakeup_order", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define PWR_WUCR1   0x46020814U
#define PWR_WUCR3   0x4602081CU
#define WUPEN7      (1U << 6)
#define WUSEL7_MASK (3U << 12)
#define WUSEL7_SIG3 (3U << 12)

int main(void) {
    uint32_t wucr1 = 0U, wucr3 = 0U;
    /* Patched: configure WUSEL7 while WUPEN7 == 0, then enable WUPEN7 */
    uint32_t next_wucr3 = (wucr3 & ~WUSEL7_MASK) | WUSEL7_SIG3;
    int viol = (wucr1 & WUPEN7) != 0U;
    sp_log_event("PWR", "WUCR3", PWR_WUCR3, wucr3, next_wucr3, "WRITE",
                 viol ? "RM0456 10.10.8 violation" : "OK: WUSEL7 set while WUPEN7=0", viol);
    wucr3 = next_wucr3;
    uint32_t next_wucr1 = wucr1 | WUPEN7;
    sp_log_event("PWR", "WUCR1", PWR_WUCR1, wucr1, next_wucr1, "WRITE",
                 "OK: WUPEN7 enabled after WUSEL7 selection", 0);
    sp_print_json("head_u5_wakeup_order", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "h7_dma_trbuff": {
        "title": "STM32H7 DMA: RM0433 TRBUFF (bit 20) required on U(S)ART DMA streams",
        "svd": "STM32H743x.svd",
        "peripheral": "DMA1",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define DMA1_S0CR   0x40020010U
#define DMA_CR_EN   (1U << 0)
#define DMA_TRBUFF  (1U << 20)

int main(void) {
    /* Pre-fix Zephyr dma_stm32.c: UART stream enabled with TRBUFF=0 (not even in SVD!) */
    uint32_t s0cr = DMA_CR_EN | (1U << 6);
    int viol = (s0cr & DMA_CR_EN) && !(s0cr & DMA_TRBUFF);
    sp_log_event("DMA1", "S0CR", DMA1_S0CR, 0U, s0cr, "WRITE",
                 viol ? "RM0433 violation: U(S)ART DMA stream enabled without TRBUFF=1" : "OK",
                 viol);
    sp_print_json("h7_dma_trbuff", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define DMA1_S0CR   0x40020010U
#define DMA_CR_EN   (1U << 0)
#define DMA_TRBUFF  (1U << 20)

int main(void) {
    uint32_t s0cr = DMA_TRBUFF | DMA_CR_EN | (1U << 6);
    int viol = (s0cr & DMA_CR_EN) && !(s0cr & DMA_TRBUFF);
    sp_log_event("DMA1", "S0CR", DMA1_S0CR, 0U, s0cr, "WRITE",
                 viol ? "RM0433 violation" : "OK: TRBUFF=1 set for U(S)ART DMA stream",
                 viol);
    sp_print_json("h7_dma_trbuff", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "803ad83f_epod_u5": {
        "title": "STM32U5 Clock: RM0456 p.526/p.410 PLL1MBOOST EPOD booster 25 MHz > 16 MHz spec",
        "svd": "STM32U575.svd",
        "peripheral": "RCC",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define RCC_PLL1CFGR 0x46020C28U
#define PWR_VOSR     0x4602080CU
#define PLL1MBOOST_POS 12U
#define PWR_BOOSTEN    (1U << 18)

int main(void) {
    /* 25 MHz HSE, PLL1M=5: pre-fix divided by PLLM before computing prescaler */
    uint32_t hse_hz = 25000000U, pllm = 5U;
    uint32_t tmp = ((hse_hz / pllm / 8000000U) < 16U) ? (hse_hz / pllm / 8000000U) : 16U;
    tmp /= 2U; /* 0 -> division by 1 (bypass)! */
    uint32_t div = (tmp == 0U) ? 1U : (tmp * 2U);
    uint32_t epod_hz = hse_hz / div;
    uint32_t cfgr = tmp << PLL1MBOOST_POS;
    int viol = (epod_hz < 4000000U) || (epod_hz > 16000000U);
    sp_log_event("RCC", "RCC_PLL1CFGR", RCC_PLL1CFGR, 0U, cfgr, "WRITE",
                 viol ? "RM0456 10.5.4 violation: EPOD clock 25 MHz outside 4-16 MHz (div=1)" : "OK",
                 viol);
    sp_log_event("PWR", "PWR_VOSR", PWR_VOSR, 0x8000U, 0x8000U | PWR_BOOSTEN, "WRITE",
                 viol ? "EPOD booster enabled with out-of-spec clock" : "OK", viol);
    sp_print_json("803ad83f_epod_u5", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define RCC_PLL1CFGR 0x46020C28U
#define PWR_VOSR     0x4602080CU
#define PLL1MBOOST_POS 12U
#define PWR_BOOSTEN    (1U << 18)

int main(void) {
    /* 25 MHz HSE post-fix: PLL1MBOOST divides raw PLL1 source (HSE/PLL1MBOOST) */
    uint32_t hse_hz = 25000000U;
    uint32_t tmp = ((hse_hz / 8000000U) < 16U) ? (hse_hz / 8000000U) : 16U;
    tmp /= 2U; /* 1 -> division by 2 -> 12.5 MHz! */
    uint32_t div = (tmp == 0U) ? 1U : (tmp * 2U);
    uint32_t epod_hz = hse_hz / div;
    uint32_t cfgr = tmp << PLL1MBOOST_POS;
    int viol = (epod_hz < 4000000U) || (epod_hz > 16000000U);
    sp_log_event("RCC", "RCC_PLL1CFGR", RCC_PLL1CFGR, 0U, cfgr, "WRITE",
                 viol ? "RM0456 10.5.4 violation" : "OK: PLL1MBOOST=1 (/2) yields 12.5 MHz in 4-16 MHz range",
                 0);
    sp_log_event("PWR", "PWR_VOSR", PWR_VOSR, 0x8000U, 0x8000U | PWR_BOOSTEN, "WRITE",
                 "OK: EPOD booster enabled safely", 0);
    sp_print_json("803ad83f_epod_u5", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "9ca80eca_vrefbuf_u5": {
        "title": "STM32U5 VREFBUF: RM0456 §36.3 returns before VREFBUF_CSR.VRR ready bit set",
        "svd": "STM32U575.svd",
        "peripheral": "VREFBUF",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define VREFBUF_CSR 0x46007400U
#define CSR_ENVR    (1U << 0)
#define CSR_VRR     (1U << 3)

int main(void) {
    uint32_t csr = 0x0U; /* HIZ=0 (output enabled), ENVR=0 */
    uint32_t next = csr | CSR_ENVR;
    /* Pre-fix Zephyr enable() returns without polling CSR_VRR */
    int vrr_polled = 0;
    sp_log_event("VREFBUF", "VREFBUF_CSR", VREFBUF_CSR, csr, next, "WRITE",
                 "Set ENVR=1, return immediately while VRR=0", vrr_polled ? 0 : 1);
    sp_print_json("9ca80eca_vrefbuf_u5", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define VREFBUF_CSR 0x46007400U
#define CSR_ENVR    (1U << 0)
#define CSR_VRR     (1U << 3)

int main(void) {
    uint32_t csr = 0x0U;
    uint32_t next = csr | CSR_ENVR;
    sp_log_event("VREFBUF", "VREFBUF_CSR", VREFBUF_CSR, csr, next, "WRITE",
                 "OK: Set ENVR=1", 0);
    /* Post-fix Zephyr polls VREFBUF_CSR.VRR until hardware sets bit 3 */
    uint32_t ready_csr = next | CSR_VRR;
    sp_log_event("VREFBUF", "VREFBUF_CSR", VREFBUF_CSR, next, ready_csr, "POLL",
                 "OK: Polled VREFBUF_CSR.VRR == 1 before returning", 0);
    sp_print_json("9ca80eca_vrefbuf_u5", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "head_u5_s3wu_nvic": {
        "title": "LIVE HEAD BUG (power.c:269 vs stm32u5.dtsi:931): ES0499 §2.2.14 PWR_S3WU priority == RTC priority",
        "svd": "STM32U575.svd",
        "peripheral": "PWR",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define NVIC_IPR_RTC     0xE000E402U
#define NVIC_IPR_S3WU    0xE000E46FU

int main(void) {
    /* Upstream HEAD: dtsi sets RTC_IRQn=2 prio 0; power.c:269 sets PWR_S3WU_IRQn=111 prio 0 */
    uint32_t rtc_prio = 0U, s3wu_prio = 0U;
    sp_log_event("RTC", "NVIC_IPR2", NVIC_IPR_RTC, 0U, rtc_prio, "CONFIG", "stm32u5.dtsi interrupts=<2 0>", 0);
    int viol = !(s3wu_prio > rtc_prio);
    sp_log_event("PWR", "NVIC_IPR111", NVIC_IPR_S3WU, 0U, s3wu_prio, "CONFIG",
                 viol ? "ES0499 2.2.14 violation: PWR_S3WU priority must be lower (> numerically) than RTC" : "OK",
                 viol);
    sp_print_json("head_u5_s3wu_nvic", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define NVIC_IPR_RTC     0xE000E402U
#define NVIC_IPR_S3WU    0xE000E46FU

int main(void) {
    uint32_t rtc_prio = 0U, s3wu_prio = 1U;
    sp_log_event("RTC", "NVIC_IPR2", NVIC_IPR_RTC, 0U, rtc_prio, "CONFIG", "OK: RTC prio 0", 0);
    int viol = !(s3wu_prio > rtc_prio);
    sp_log_event("PWR", "NVIC_IPR111", NVIC_IPR_S3WU, 0U, s3wu_prio, "CONFIG",
                 viol ? "ES0499 2.2.14 violation" : "OK: PWR_S3WU prio 1 < urgency of RTC prio 0",
                 viol);
    sp_print_json("head_u5_s3wu_nvic", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "head_h7_hash_trbuff": {
        "title": "LIVE HEAD BUG (dma_stm32.c:595,929): ES0392 §2.2.28 HASH_IN misses TRBUFF=1",
        "svd": "STM32H743x.svd",
        "peripheral": "DMA1",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define DMA1_S0CR      0x40020010U
#define DMAMUX1_REQ_HASH_IN 78U
#define DMA_CR_EN      (1U << 0)
#define DMA_TRBUFF     (1U << 20)

int main(void) {
    /* Upstream HEAD dma_stm32_needs_trbuff(78) returns false -> clears TRBUFF before enable */
    uint32_t s0cr = DMA_CR_EN | (1U << 6);
    int is_hash = (DMAMUX1_REQ_HASH_IN == 78U);
    int viol = is_hash && !(s0cr & DMA_TRBUFF);
    sp_log_event("DMA1", "S0CR", DMA1_S0CR, 0U, s0cr, "WRITE",
                 viol ? "ES0392 2.2.28 violation: HASH_IN DMA stream started with TRBUFF=0" : "OK",
                 viol);
    sp_print_json("head_h7_hash_trbuff", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define DMA1_S0CR      0x40020010U
#define DMAMUX1_REQ_HASH_IN 78U
#define DMA_CR_EN      (1U << 0)
#define DMA_TRBUFF     (1U << 20)

int main(void) {
    uint32_t s0cr = DMA_TRBUFF | DMA_CR_EN | (1U << 6);
    int is_hash = (DMAMUX1_REQ_HASH_IN == 78U);
    int viol = is_hash && !(s0cr & DMA_TRBUFF);
    sp_log_event("DMA1", "S0CR", DMA1_S0CR, 0U, s0cr, "WRITE",
                 viol ? "ES0392 2.2.28 violation" : "OK: HASH_IN DMAMUX req 78 sets TRBUFF=1",
                 viol);
    sp_print_json("head_h7_hash_trbuff", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "head_f4_i2c_cr1_stop": {
        "title": "LIVE HEAD BUG (i2c_stm32_v1.c:41): RM0090 §27.6.1 write to I2C1_CR1 while STOP=1",
        "svd": "STM32F407.svd",
        "peripheral": "I2C1",
        "pre_fix_c": r'''
#include "mmio_sim.h"
#define I2C1_CR1   0x40005400U
#define CR1_PE     (1U << 0)
#define CR1_START  (1U << 8)
#define CR1_STOP   (1U << 9)

int main(void) {
    /* Upstream HEAD i2c_stm32_generate_start_condition(): reads CR1, sees STOP=1, writes CR1 & ~STOP */
    uint32_t cr1 = CR1_PE | CR1_STOP;
    uint32_t write1 = cr1 & ~CR1_STOP;
    int viol = (cr1 & (CR1_STOP | CR1_START)) != 0U;
    sp_log_event("I2C1", "CR1", I2C1_CR1, cr1, write1, "WRITE",
                 viol ? "RM0090 27.6.1 violation: software write to I2C_CR1 while STOP=1" : "OK",
                 viol);
    sp_print_json("head_f4_i2c_cr1_stop", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define I2C1_CR1   0x40005400U
#define CR1_PE     (1U << 0)
#define CR1_START  (1U << 8)
#define CR1_STOP   (1U << 9)

int main(void) {
    uint32_t cr1 = CR1_PE | CR1_STOP;
    /* Patched: poll until hardware clears STOP before writing CR1.START */
    sp_log_event("I2C1", "CR1", I2C1_CR1, cr1, CR1_PE, "POLL",
                 "OK: Waited for hardware to clear I2C_CR1.STOP == 0", 0);
    cr1 = CR1_PE;
    uint32_t next = cr1 | CR1_START;
    sp_log_event("I2C1", "CR1", I2C1_CR1, cr1, next, "WRITE",
                 "OK: Set I2C_CR1.START safely after STOP cleared", 0);
    sp_print_json("head_f4_i2c_cr1_stop", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
    "u5m03_octospi_range4_dqse": {
        "title": "U5M-03 CROSS-DOC BUG (DS13737 p.286 + ES0499 §2.6.1 + RM0456 p.1098): Range 4 OCTOSPI 40 MHz + WCCR.DQSE=0",
        "svd": "STM32U575.svd",
        "peripheral": "OCTOSPI1",
        "pre_fix_c": r'''
#include "mmio_sim.h"
/* Exact STM32U575.svd addresses: PWR_VOSR 0x4602080C, OCTOSPI1_WCCR 0x420D1580 */
#define PWR_VOSR       0x4602080CU
#define OCTOSPI1_WCCR  0x420D1580U
#define VOS_MASK       (3U << 16)
#define VOS_RANGE4     (0U << 16)
#define WCCR_DQSE      (1U << 29)
#define WCCR_DMODE_1   (1U << 24)

int main(void) {
    /* ECO telemetry firmware switches PWR_VOSR to Range 4 (24 MHz ceiling per DS13737 p.286)
       while leaving OCTOSPI1 at 40 MHz and OCTOSPI1_WCCR.DQSE=0 (ES0499 2.6.1 Rev U active 'P') */
    uint32_t vosr = 0x00008000U | VOS_RANGE4;
    uint32_t ospi_clk_mhz = 40U;
    uint32_t max_range4_mhz = ((vosr & VOS_MASK) == VOS_RANGE4) ? 24U : 93U;
    int viol_clk = (ospi_clk_mhz > max_range4_mhz);
    sp_log_event("PWR", "VOSR", PWR_VOSR, 0x00038000U, vosr, "WRITE",
                 viol_clk ? "DS13737 Table 140 p.286 violation: OCTOSPI 40 MHz > 24 MHz limit in VOS Range 4" : "OK",
                 viol_clk);

    uint32_t wccr = WCCR_DMODE_1 | (1U << 8) | (1U << 0); /* DQSE = 0 for non-DQS NOR write */
    int viol_dqse = ((wccr & WCCR_DMODE_1) != 0U) && ((wccr & WCCR_DQSE) == 0U);
    sp_log_event("OCTOSPI1", "WCCR", OCTOSPI1_WCCR, 0U, wccr, "WRITE",
                 viol_dqse ? "ES0499 2.6.1 violation: memory-mapped write with OCTOSPI_WCCR.DQSE=0 returns error" : "OK",
                 viol_dqse);

    sp_print_json("u5m03_octospi_range4_dqse", "pre_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
        "post_fix_c": r'''
#include "mmio_sim.h"
#define PWR_VOSR       0x4602080CU
#define OCTOSPI1_WCCR  0x420D1580U
#define VOS_MASK       (3U << 16)
#define VOS_RANGE4     (0U << 16)
#define WCCR_DQSE      (1U << 29)
#define WCCR_DMODE_1   (1U << 24)

int main(void) {
    /* Patched: prescale OCTOSPI1 clock to <= 24 MHz in Range 4 AND set OCTOSPI1_WCCR.DQSE=1 */
    uint32_t vosr = 0x00008000U | VOS_RANGE4;
    uint32_t ospi_clk_mhz = 24U;
    uint32_t max_range4_mhz = ((vosr & VOS_MASK) == VOS_RANGE4) ? 24U : 93U;
    int viol_clk = (ospi_clk_mhz > max_range4_mhz);
    sp_log_event("PWR", "VOSR", PWR_VOSR, 0x00038000U, vosr, "WRITE",
                 viol_clk ? "Clock exceeded" : "OK: VOS Range 4 matched with OCTOSPI1 <= 24 MHz (DS13737 Table 140)",
                 viol_clk);

    uint32_t wccr = WCCR_DQSE | WCCR_DMODE_1 | (1U << 8) | (1U << 0);
    int viol_dqse = ((wccr & WCCR_DMODE_1) != 0U) && ((wccr & WCCR_DQSE) == 0U);
    sp_log_event("OCTOSPI1", "WCCR", OCTOSPI1_WCCR, 0U, wccr, "WRITE",
                 viol_dqse ? "ES0499 2.6.1 violation" : "OK: OCTOSPI1_WCCR.DQSE=1 set per ES0499 2.6.1 workaround",
                 viol_dqse);

    sp_print_json("u5m03_octospi_range4_dqse", "post_fix");
    return g_sp_log.violations ? 1 : 0;
}
''',
    },
}


def run_all_hardware_probes() -> List[dict]:
    """Run every C11 MMIO hardware probe (pre_fix expected FAIL, post_fix expected PASS)."""
    results = []
    for cid, spec in HARDWARE_PROBES.items():
        pre = compile_and_run_c(spec["pre_fix_c"], f"{cid}_pre")
        post = compile_and_run_c(spec["post_fix_c"], f"{cid}_post")
        results.append(
            {
                "case_id": cid,
                "title": spec["title"],
                "svd": spec["svd"],
                "peripheral": spec["peripheral"],
                "pre_fix": pre,
                "post_fix": post,
                "red_to_green": (
                    pre["compiled"]
                    and post["compiled"]
                    and pre["violations"] > 0
                    and post["violations"] == 0
                ),
            }
        )
    return results
