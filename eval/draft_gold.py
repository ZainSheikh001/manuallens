"""Draft gold questions (phase 3). Each was written by reading the page text or the page
image; all start `verified=False` until the owner checks them.

Run: uv run python -m eval.draft_gold   (writes data/gold/questions.jsonl, refuses to
overwrite a file that already has verified questions)
"""

from __future__ import annotations

from pathlib import Path

from eval.gold import GoldQuestion, read_gold

OUT = Path("data/gold/questions.jsonl")

# (id, type, manual_id, pages, question, reference answer, numeric values)
DRAFT: list[tuple[str, str, str | None, list[int], str, str, list[str]]] = [
    # --- error codes ---
    (
        "e01",
        "error_code",
        "daikin_ftxs_fdxs_l",
        [104],
        "My Daikin FTXS LVJU heat pump shows error E7. What does it mean?",
        "E7 is an outdoor unit fault: DC fan lock.",
        [],
    ),
    (
        "e02",
        "error_code",
        "daikin_ftxs_fdxs_l",
        [104],
        "What does error code U4 mean on a Daikin FTXS/FDXS LVJU system?",
        "U4 is a signal transmission error between the indoor unit and the outdoor unit.",
        [],
    ),
    (
        "e03",
        "error_code",
        "daikin_ftxm_w",
        [101],
        "Daikin FTXM W series: what does error code CC indicate?",
        "CC is a humidity sensor abnormality (indoor unit).",
        [],
    ),
    (
        "e04",
        "error_code",
        "daikin_ftxm_w",
        [101],
        "What is error F8 on a Daikin FTXM W system?",
        "F8 is a system shutdown due to a compressor internal temperature abnormality.",
        [],
    ),
    (
        "e05",
        "error_code",
        "daikin_skyair_rzq_tb",
        [252],
        "On a Daikin SkyAir RZQ system the indoor unit reports A3. What is the fault?",
        "A3 is a drain level control system (S1L) abnormality; the operation lamp blinks.",
        [],
    ),
    (
        "e06",
        "error_code",
        "daikin_rx_w",
        [131],
        "Daikin FTXR indoor unit with an RX W outdoor unit shows C7. What does that mean?",
        "C7 on the FTXR is a front panel open/close fault.",
        [],
    ),
    (
        "e07",
        "error_code",
        "lg_wm8900hba",
        [43],
        "My LG WM8900HBA washer shows OE. What is wrong and what should I check?",
        "OE is a water outlet (drain) error: check that the drain hose is not kinked, pinched "
        "or clogged, and that its end is no more than 96 inches (2.4 m) above the bottom of the "
        "washer.",
        ["2.4 m"],
    ),
    (
        "e08",
        "error_code",
        "lg_wm8900hba",
        [43],
        "What does LE mean on an LG WM8900HBA and what should I try first?",
        "LE is a motor locked error: let the washer stand for 30 minutes, then restart the "
        "cycle; call for service if it persists.",
        ["30 minutes"],
    ),
    (
        "e09",
        "error_code",
        "fujitsu_aut30rldw",
        [20],
        "On the Fujitsu AUT30RLDW outdoor unit (AO_25RNAL series), LED 1 blinks 5 times and "
        "LED 2 stays on. What error is that?",
        "Serial communication error.",
        [],
    ),
    (
        "e10",
        "error_code",
        "fujitsu_auta45lclu",
        [18],
        "Fujitsu AUTA45LCLU indoor display: the OPERATION lamp flashes 5 times and the TIMER "
        "lamp 6 times. What is the error?",
        "Outdoor fan error.",
        [],
    ),
    (
        "e11",
        "error_code",
        "fujitsu_astg12cmca",
        [12],
        "Fujitsu ASTG12CMCA: OPERATION lamp blinks 4 times and TIMER lamp once. What does it "
        "indicate?",
        "Room temperature sensor error.",
        [],
    ),
    # --- tables ---
    (
        "t01",
        "table",
        "daikin_ftxs_fdxs_l",
        [152],
        "What is the nominal resistance of the thermistors in a Daikin FTXS LVJU at 25 °C?",
        "20 kΩ at 25 °C (77 °F); B constant 3950 K.",
        ["20 kΩ"],
    ),
    (
        "t02",
        "table",
        "daikin_ftxs_fdxs_l",
        [152],
        "What resistance should a Daikin FTXS LVJU thermistor read at 0 °C (32 °F)?",
        "65.93 kΩ.",
        ["65.93 kΩ"],
    ),
    (
        "t03",
        "table",
        "daikin_rxsq_ta",
        [280],
        "In the Daikin RXSQ TA service manual, what is the Type B thermistor resistance at 50 °C?",
        "7.1764 kΩ.",
        ["7.1764"],
    ),
    (
        "t04",
        "table",
        "daikin_ftxs_fdxs_l",
        [16],
        "What are the maximum interunit piping length and height difference for the Daikin "
        "FTXS12LVJU / RXS12LVJU?",
        "Maximum piping length 65.6 ft (20 m); maximum height difference 49.2 ft (15 m).",
        ["65.6 ft", "49.2 ft"],
    ),
    (
        "t05",
        "table",
        "daikin_ftxs_fdxs_l",
        [16],
        "How much additional refrigerant does a Daikin FTXS09LVJU need per foot of pipe beyond "
        "the chargeless length, and what is that length?",
        "0.21 oz/ft (20 g/m) beyond a chargeless length of 32.8 ft (10 m).",
        ["0.21 oz/ft", "32.8 ft"],
    ),
    (
        "t06",
        "table",
        "daikin_ftxs_fdxs_l",
        [16],
        "What is the rated cooling power consumption of the Daikin FTXS09LVJU / RXS09LVJU?",
        "590 W rated (range 320 to 590 W).",
        ["590 W"],
    ),
    (
        "t07",
        "table",
        "fujitsu_astg12cmca",
        [2],
        "What refrigerant does the Fujitsu AOTG12CMCA use and how much is precharged?",
        "R32, 850 g precharged.",
        ["850 g"],
    ),
    (
        "t08",
        "table",
        "fujitsu_astg12cmca",
        [2],
        "What are the maximum piping length and maximum piping height for the Fujitsu "
        "ASTG12CMCA / AOTG12CMCA?",
        "Maximum piping length 20 m; maximum piping height 15 m.",
        ["20 m", "15 m"],
    ),
    (
        "t09",
        "table",
        "fujitsu_astg12cmca",
        [2],
        "What is the outdoor unit noise level of the Fujitsu AOTG12CMCA?",
        "49 dB.",
        ["49 dB"],
    ),
    (
        "t10",
        "table",
        "lg_wm2077cw",
        [13],
        "On the LG WM2077CW, what are the default wash/rinse temperature and spin speed for the "
        "Wool/Silk cycle?",
        "Cold/Cold wash/rinse and Low spin speed.",
        [],
    ),
    (
        "t11",
        "table",
        "lg_wm2077cw",
        [13],
        "Which cycles on the LG WM2077CW allow the Stain Cycle option?",
        "Cotton/Towels, Normal and Perm Press.",
        [],
    ),
    (
        "t12",
        "table",
        "lg_wm2077cw",
        [13],
        "What are the default temperature and spin speed of Speed Wash on the LG WM2077CW?",
        "Hot/Cold and Extra high spin.",
        [],
    ),
    (
        "t13",
        "table",
        "daikin_ftxs_fdxs_l",
        [394],
        "What compressor command frequency does forced cooling use on a 09/12 class Daikin "
        "FTXS LVJU?",
        "58 Hz.",
        ["58 Hz"],
    ),
    # --- diagrams ---
    (
        "d01",
        "diagram",
        "fujitsu_astg12cmca",
        [10],
        "On the Fujitsu AOTG12CMCA outdoor PCB circuit diagram, which connector does the "
        "expansion valve coil plug into?",
        "CN40.",
        [],
    ),
    (
        "d02",
        "diagram",
        "fujitsu_astg12cmca",
        [10],
        "What is the rating of the reactor in the Fujitsu AOTG12CMCA outdoor unit circuit?",
        "13 mH, 8 A.",
        ["13 mH", "8 A"],
    ),
    (
        "d03",
        "diagram",
        "fujitsu_astg12cmca",
        [10],
        "What is the main PCB part number for the Fujitsu AOTG12CMCA outdoor unit?",
        "K10BO-1302WUE-C1.",
        [],
    ),
    (
        "d04",
        "diagram",
        "fujitsu_astg12cmca",
        [10],
        "On the Fujitsu AOTG outdoor main PCB, which connector do the pipe and discharge "
        "temperature thermistors connect to?",
        "CN71.",
        [],
    ),
    (
        "d05",
        "diagram",
        "fujitsu_astg12cmca",
        [4],
        "According to the Fujitsu ASTG12CMCA refrigerant system diagram, what are the liquid "
        "and gas pipe diameters?",
        'Liquid 1/4" (6.35 mm), gas 3/8" (9.52 mm).',
        ["6.35 mm", "9.52 mm"],
    ),
    (
        "d06",
        "diagram",
        "daikin_ftxs_fdxs_l",
        [31],
        "What is the rating of fuse FU3 on the filter PCB of the Daikin RXS09/12LVJU outdoor unit?",
        "20 A, 250 V.",
        ["20 A"],
    ),
    (
        "d07",
        "diagram",
        "daikin_ftxs_fdxs_l",
        [23],
        "On the Daikin FTXS09/12LVJU indoor control PCB, which connector is for the DC fan "
        "motor, and what is fuse FU1 rated at?",
        "S1 is the DC fan motor connector; FU1 is 3.15 A, 250 V.",
        ["3.15 A"],
    ),
    (
        "d08",
        "diagram",
        "daikin_ftxs_fdxs_l",
        [31],
        "Which connector on the Daikin RXS09/12LVJU outdoor main PCB is for the four-way valve "
        "coil?",
        "S80.",
        [],
    ),
    # --- text ---
    (
        "x01",
        "text",
        "daikin_ftxs_fdxs_l",
        [393],
        "How do I pump down a Daikin FTXS LVJU system before relocating it?",
        "Remove the valve caps, run forced cooling, close the liquid stop valve after 5 to 10 "
        "minutes, then after 2 to 3 minutes close the gas stop valve and stop forced cooling.",
        [],
    ),
    (
        "x02",
        "text",
        "daikin_ftxs_fdxs_l",
        [394],
        "How long does forced cooling run before it ends automatically on a Daikin FTXS LVJU?",
        "15 minutes.",
        ["15 minutes"],
    ),
    (
        "x03",
        "text",
        "daikin_ftxs_fdxs_l",
        [10],
        "What minimum insulation resistance does Daikin require after a repair on the FTXS series?",
        "1 MΩ or higher.",
        ["1 MΩ"],
    ),
    (
        "x04",
        "text",
        "daikin_ftxs_fdxs_l",
        [90],
        "What cooling temperature setting does Daikin recommend for FDXS units?",
        "78 to 82 °F (26 to 28 °C).",
        [],
    ),
    (
        "x05",
        "text",
        "lg_wm8900hba",
        [39],
        "How do I remove the drain pump filter on an LG WM8900HBA?",
        "Turn off and unplug the washer, open the filter cover, drain remaining water through "
        "the small drain hose, then twist the pump filter counterclockwise to remove it.",
        [],
    ),
    (
        "x06",
        "text",
        "lg_wm8900hba",
        [12],
        "What water supply pressure does the LG WM8900HBA need?",
        "Between 20 and 120 psi (138 to 827 kPa); above 120 psi install a pressure-reducing valve.",
        ["120 psi"],
    ),
    (
        "x07",
        "text",
        "lg_wm8900hba",
        [13],
        "How high can the end of the drain hose be above the bottom of an LG WM8900HBA?",
        "Minimum 24 in (61 cm), maximum 96 in (244 cm); best no higher than 66 in (168 cm).",
        ["244 cm"],
    ),
    (
        "x08",
        "text",
        "lg_wm8000",
        [28],
        "Child Lock is still on after the cycle ended on my LG WM8000. How do I turn it off?",
        "Press and hold the RINSE+SPIN button for 3 seconds.",
        ["3 seconds"],
    ),
    (
        "x09",
        "text",
        "lg_wm2077cw",
        [16],
        "How do I turn on SPINSENSE on an LG WM2077CW?",
        "While a cycle is running, press and hold the Stain Cycle button for 3 seconds.",
        ["3 seconds"],
    ),
    (
        "x10",
        "text",
        "lg_wm2077cw",
        [16],
        "How much time does the Prewash option add on an LG WM2077CW?",
        "16 minutes of prewash and drain.",
        ["16 minutes"],
    ),
    (
        "x11",
        "text",
        "whirlpool_w11254174",
        [9],
        "How do I level a Whirlpool W11254174 top-load washer? Which feet are adjustable?",
        "Lay the washer on its back and adjust the large black rubber leveling foot with a "
        "crescent wrench; the 3 smaller feet are not adjustable.",
        [],
    ),
    (
        "x12",
        "text",
        "whirlpool_w11254174",
        [20],
        "My Whirlpool washer is noisy on an uneven floor. What does the manual suggest?",
        "Put a 3/4 in (19 mm) piece of plywood under the washer, and make sure it is level.",
        ["19 mm"],
    ),
    (
        "x13",
        "text",
        "daikin_ftxs_fdxs_l",
        [90],
        "How often should the air filters be cleaned on a Daikin FDXS unit?",
        "About once every 2 weeks.",
        [],
    ),
    # --- unanswerable (not in the corpus) ---
    (
        "u01",
        "unanswerable",
        None,
        [],
        "What is the refrigerant charge of a Mitsubishi MSZ-FH12NA?",
        "Not covered: no Mitsubishi manuals are in the corpus.",
        [],
    ),
    (
        "u02",
        "unanswerable",
        None,
        [],
        "What does error 5E mean on a Samsung front-load washer?",
        "Not covered: no Samsung manuals are in the corpus.",
        [],
    ),
    (
        "u03",
        "unanswerable",
        None,
        [],
        "What refrigerant does the LG WM8900HBA washer use?",
        "Not covered: the WM8900HBA manual describes no refrigerant circuit.",
        [],
    ),
    (
        "u04",
        "unanswerable",
        None,
        [],
        "How much does a replacement indoor control PCB for a Daikin FTXM W cost?",
        "Not covered: the manuals give no prices.",
        [],
    ),
    (
        "u05",
        "unanswerable",
        None,
        [],
        "What is the compressor warranty period for a Fujitsu ASTG12CMCA?",
        "Not covered: the service manual has no warranty terms.",
        [],
    ),
    (
        "u06",
        "unanswerable",
        None,
        [],
        "What torque should I use on the drive pulley bolt of a Whirlpool W11254174 washer?",
        "Not covered: the owner's guide has no service torque values.",
        [],
    ),
    (
        "u07",
        "unanswerable",
        None,
        [],
        "What are the wiring diagrams for the Daikin Emura FTXJ series?",
        "Not covered: no FTXJ manual is in the corpus.",
        [],
    ),
]

# 30 dev / 20 test, stratified by type; the first 20 dev questions are the smoke set.
TEST_IDS = {
    "e02",
    "e04",
    "e08",
    "e10",
    "t02",
    "t05",
    "t09",
    "t11",
    "d02",
    "d04",
    "d06",
    "x02",
    "x04",
    "x07",
    "x10",
    "x12",
    "u02",
    "u04",
    "u06",
    "u07",
}


def smoke_ids(n: int = 20) -> set[str]:
    """Round-robin over question types so the smoke set mirrors the type mix."""
    by_type: dict[str, list[str]] = {}
    for qid, type_, *_ in DRAFT:
        if qid not in TEST_IDS:
            by_type.setdefault(type_, []).append(qid)
    picked: list[str] = []
    while len(picked) < n and any(by_type.values()):
        for ids in by_type.values():
            if ids and len(picked) < n:
                picked.append(ids.pop(0))
    return set(picked)


def build() -> list[GoldQuestion]:
    out: list[GoldQuestion] = []
    smoke_set = smoke_ids()
    for qid, type_, manual, pages, question, answer, values in DRAFT:
        split = "test" if qid in TEST_IDS else "dev"
        smoke = qid in smoke_set
        out.append(
            GoldQuestion(
                id=qid,
                question=question,
                type=type_,
                manual_id=manual,
                gold_pages=pages,
                reference_answer=answer,
                numeric_values=values,
                split=split,
                smoke=smoke,
            )
        )
    return out


def main() -> None:
    if OUT.exists() and any(q.verified for q in read_gold(OUT)):
        raise SystemExit(f"{OUT} has verified questions; edit it by hand instead")
    questions = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for q in questions:
            f.write(q.model_dump_json() + "\n")
    by_type: dict[str, int] = {}
    for q in questions:
        by_type[q.type] = by_type.get(q.type, 0) + 1
    splits = {s: sum(q.split == s for q in questions) for s in ("dev", "test")}
    print(
        f"wrote {len(questions)} questions to {OUT}: {by_type}, {splits}, "
        f"smoke={sum(q.smoke for q in questions)}"
    )


if __name__ == "__main__":
    main()
