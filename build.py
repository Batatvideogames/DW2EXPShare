"""Digimon World 2 EXP Share (US, SLUS-01193)"""

import hashlib
import os
from pathlib import Path
import shutil
import struct

SOURCE = Path(os.environ.get("DW2_BIN", "Digimon World 2/Digimon World 2.bin"))
SOURCE_SHA256 = "c8c8646d5c137cbd35115f954b97f812e8613c419a651a906962e9e9b48d586a"
NAME = "Digimon World 2 - EXP Share"
OUTPUT = Path(NAME + ".bin")

# Add 0x80000000 if you're looking these up in a PS1 debugger
ROSTER = 0x5E704
SLOT_SIZE = 0x5C
ACTIVE_SLOTS = 3
TOTAL_SLOTS = 36
RESERVE = 2

# Offsets from the start of a Digimon's slot
STATUS = 0
LEVEL = 0x0D
LEVEL_CAP = 0x0F
EXP = 0x10
CURRENT_HP = 0x16

EXP_REMAINING = 0x1E984
LEVEL_UP = 0x71538
REWARD_HOOK = 0x71A10
RESUME_BITS = REWARD_HOOK + 8

# Turns out three SDK version strings have just enough room for the loop and its flags
SETUP = 0x101E8
FLAGS = 0x101F8
SCAN = 0x10910
AWARD = 0x10998
CHECK_SLOT = SCAN
NEXT_SLOT = AWARD + 6 * 4

zero, v0, v1, a0, a1, a2 = 0, 2, 3, 4, 5, 6
s0, s1, s2, s3, s4, s7 = 16, 17, 18, 19, 20, 23
t0, a3, sp = 8, 7, 29


def words(*values):
    return struct.pack(f"<{len(values)}I", *values)


def immediate(opcode, target, base, value):
    return (opcode << 26) | (base << 21) | (target << 16) | (value & 0xFFFF)


def branch(opcode, left, right, pc, destination):
    # MIPS counts from the next instruction, hence the extra -4
    distance = (destination - pc - 4) // 4
    if not -32768 <= distance <= 32767:
        raise ValueError("Branch target out of reach")
    return immediate(opcode, right, left, distance)


def jump(address):
    return 0x08000000 | (address // 4)


def call(address):
    return 0x0C000000 | (address // 4)


def addu(dest, left, right):
    return (left << 21) | (right << 16) | (dest << 11) | 0x21


def multu(left, right):
    return (left << 21) | (right << 16) | 0x19


def mflo(dest):
    return (dest << 11) | 0x12


SB, SH, SLTIU = 0x28, 0x29, 0x0B
ADDIU, LUI = 0x09, 0x0F
LH, LW, LBU, SW = 0x21, 0x23, 0x24, 0x2B
BEQ, BNE = 0x04, 0x05


def reserve_loop():
    # The bank and the Digi-Beetle share all 36 slots, so even with an
    # upgraded Beetle we only need to look for status 2
    scan = words(
        immediate(SB, zero, s3, FLAGS - 0x10000),
        immediate(ADDIU, s3, s3, 1),
        immediate(LBU, v0, s0, STATUS),
        immediate(ADDIU, v1, zero, RESERVE),
        branch(BNE, v0, v1, SCAN + 16, NEXT_SLOT),
        immediate(LH, v0, s0, CURRENT_HP),
        immediate(LW, a2, s0, EXP),
        branch(BEQ, v0, zero, SCAN + 28, NEXT_SLOT),
        immediate(LW, v1, s2, 0),  # s2 still points to the full battle reward
        immediate(LBU, a0, s0, LEVEL),
        0x00C33021,  # addu a2, a2, v1
        branch(BEQ, zero, zero, SCAN + 44, AWARD),
        immediate(LBU, a1, s0, LEVEL_CAP),
    )

    # At the cap you still bank EXP, so save it even if the level check says no
    award = words(
        call(EXP_REMAINING),
        immediate(SW, a2, s0, EXP),  # Delay slot, this actually runs before the call
        branch(BNE, v0, zero, AWARD + 8, NEXT_SLOT),
        0x02002021,  # move a0, s0
        call(LEVEL_UP),
        # We only need a nonzero flag, and the low byte of s3 already runs from 1 to 33
        immediate(SB, s3, s3, FLAGS - 0x10000 - 1),
        immediate(ADDIU, s0, s0, SLOT_SIZE),
        branch(BNE, s0, s1, AWARD + 28, CHECK_SLOT),
        immediate(LUI, v0, zero, 0x8006),
        jump(RESUME_BITS),
        immediate(LUI, a1, zero, 0x05F5),  # Our jump took this instruction's spot
    )
    if len(scan) > 52 or len(award) > 48:
        raise ValueError("The reserve loop no longer fits in the SDK strings")
    return scan, award


# Only the first three Digimon get battle copies, so reserves still live in the roster
BATTLE_TEAM = 0x73CD8
MENU_RECORD = 0x72180
FINISH_MOVES = 0x67CA4
ADVANCE = 0x67D7C
WAIT_FOR_MENU = 0x67BD4


def move_sequence():
    # Turns out leveling up only handles the stats
    # The game checks who gets to learn moves after you close the results screen
    return {
        0x67978: words(
            immediate(LW, a2, s7, 0x1C),
            immediate(LUI, v1, zero, 0x8007),
            branch(BEQ, a2, zero, 0x67980, 0x679A4),
            immediate(SLTIU, v0, a2, 4),
            branch(BNE, v0, zero, 0x67988, 0x679CC),
            addu(v0, v1, a2),
            # Skip the gaps in one go, otherwise each empty slot costs a frame
            immediate(LUI, v1, zero, 0x8001),
            addu(v0, v1, a2),
            immediate(LBU, v0, v0, FLAGS - 0x10000 - 4),
            jump(0x679D8),
            immediate(SLTIU, t0, a2, TOTAL_SLOTS + 1),
        ),
        0x679C4: words(
            jump(0x67978),
            0,
            immediate(LBU, v0, v0, 0x400B),  # Slot 1 reads 0x7400C
            jump(0x679F4),
            immediate(ADDIU, v1, v1, BATTLE_TEAM - 0x70000 - SLOT_SIZE),
            branch(BEQ, t0, zero, 0x679D8, FINISH_MOVES),
            immediate(LUI, v1, zero, 0x8006),
            branch(BNE, v0, zero, 0x679E0, 0x679F4),
            immediate(ADDIU, v1, v1, ROSTER - 0x60000 - SLOT_SIZE),
            immediate(ADDIU, a2, a2, 1),
            jump(0x67990),
            immediate(SW, a2, s7, 0x1C),
            branch(BEQ, v0, zero, 0x679F4, ADVANCE),
            immediate(LW, a0, s7, 0x20),
            immediate(ADDIU, v0, zero, 1),
            branch(BEQ, a0, v0, 0x67A00, WAIT_FOR_MENU),
            immediate(ADDIU, v0, zero, SLOT_SIZE),
            multu(a2, v0),
            immediate(ADDIU, s0, sp, 0x18),
            addu(a0, s0, zero),
            immediate(ADDIU, a1, zero, 0x1C),
            mflo(v0),
            call(0x22F8C),  # Clear the last Digimon's offers
            addu(s4, v0, v1),
            immediate(LW, v0, s7, 0x1C),
            0,
            immediate(ADDIU, v0, v0, -1),  # Results count from 1, the move menu counts from 0
            immediate(SW, v0, sp, 0x18),
            0,
            # Vanilla takes it from here, including which inherited moves are up for grabs
        ),
    }


def move_menu():
    # Fixing the name alone still leaves the menu writing moves to the battle team
    # Both ends of the menu need the same Digimon, so they share MENU_RECORD
    return {
        0x72144: words(
            call(MENU_RECORD),
            immediate(LW, v1, s1, 0),
            immediate(LBU, v0, a2, 1),  # Species
            addu(a1, s1, zero),
            immediate(SW, v0, s2, 0xC),
            addu(a0, zero, zero),
            addu(v0, a2, a0),
            immediate(LBU, v0, v0, 0x22),
            immediate(ADDIU, a0, a0, 1),
            immediate(SH, v0, a1, 0x8C),
            immediate(SLTIU, v0, a0, 12),
            branch(BNE, v0, zero, 0x72170, 0x7215C),
            immediate(ADDIU, a1, a1, 2),
            jump(0x721B8),
            0,
        ),
        MENU_RECORD: words(
            immediate(ADDIU, v0, zero, SLOT_SIZE),
            multu(v1, v0),
            immediate(SLTIU, v0, v1, ACTIVE_SLOTS),
            branch(BEQ, v0, zero, 0x7218C, 0x7219C),
            immediate(LUI, a2, zero, 0x8007),
            jump(0x721A4),
            immediate(ADDIU, a2, a2, BATTLE_TEAM - 0x70000),
            immediate(LUI, a2, zero, 0x8006),
            immediate(ADDIU, a2, a2, ROSTER - 0x60000),
            mflo(v0),
            0x03E00008,  # jr ra
            addu(a2, a2, v0),
        ),
        0x7221C: words(
            immediate(ADDIU, a1, a2, 0x4C),  # Nickname
            jump(0x72244),
            immediate(ADDIU, a2, zero, 0x10),
            # Reserves don't have a portrait to highlight
            immediate(SLTIU, v0, a0, ACTIVE_SLOTS),
            branch(BEQ, v0, zero, 0x7222C, 0x726C8),
            0,
            call(0x70D14),
            immediate(ADDIU, a0, a0, 2),
            jump(0x726C8),
            0,
        ),
        0x722D0: words(jump(0x72228), 0),
        0x72680: words(
            call(MENU_RECORD),
            immediate(LW, v1, s1, 0),
            addu(a1, zero, zero),
            addu(a3, a2, zero),
            addu(a2, s1, zero),
            immediate(LBU, a0, a2, 0x8C),
            addu(v0, a3, a1),
            immediate(SB, a0, v0, 0x22),
            immediate(ADDIU, a1, a1, 1),
            immediate(SLTIU, v0, a1, 12),
            branch(BNE, v0, zero, 0x726A8, 0x72694),
            immediate(ADDIU, a2, a2, 2),
            jump(0x726C8),
            0,
        ),
    }


def sector_edits():
    scan, award = reserve_loop()
    # The active three already got their EXP, so start at slot 4
    setup = words(
        immediate(LUI, s3, zero, 0x8001),
        immediate(ADDIU, s0, v0, ROSTER + ACTIVE_SLOTS * SLOT_SIZE - 0x60000),
        jump(SCAN),
        immediate(ADDIU, s1, s0, (TOTAL_SLOTS - ACTIVE_SLOTS) * SLOT_SIZE),
    )

    changes = {}

    def place(sector, base, address, code):
        index, offset = divmod(address - base, 2048)
        changes.setdefault(sector + index, []).append((offset, code))

    # Keep a zero up front so the SDK still sees an empty string
    for address, code in [(SETUP, setup), (SCAN, scan), (AWARD, award)]:
        place(25, 0x10000, address - 4, words(0) + code)

    overlay = {REWARD_HOOK: words(jump(SETUP)), **move_sequence(), **move_menu()}
    for address, code in sorted(overlay.items()):
        place(140758, 0x63360, address, code)
    return changes


edits = sector_edits()

# Of the 2352 bytes in a sector, only 2048 are game data
SECTOR_SIZE = 2352
DATA_START = 24
DATA_END = DATA_START + 2048

DOUBLE = [(x << 1) ^ (0x11D if x >= 128 else 0) for x in range(256)]
DIVIDE_BY_THREE = {x ^ DOUBLE[x]: x for x in range(256)}


def parity(data, rows, columns, stride, step):
    result = bytearray(rows * 2)
    for row in range(rows):
        position = (row // 2) * stride + (row & 1)
        accumulator = checksum = 0
        for _ in range(columns):
            value = data[position]
            position = (position + step) % (rows * columns)
            accumulator = DOUBLE[accumulator ^ value]
            checksum ^= value
        first = DIVIDE_BY_THREE[DOUBLE[accumulator] ^ checksum]
        result[row] = first
        result[row + rows] = first ^ checksum
    return result


def repair(sector):
    crc = 0
    for value in sector[16:DATA_END]:
        crc ^= value
        for _ in range(8):
            crc = (crc >> 1) ^ (0xD8018001 if crc & 1 else 0)
    sector[DATA_END:2076] = words(crc)

    # Mode 2 counts the address and mode as zero here
    # Q covers P too, so swapping these two writes breaks the sector
    data = bytes(4) + sector[16:2076]
    sector[2076:2248] = parity(data, rows=86, columns=24, stride=2, step=86)
    sector[2248:] = parity(data + sector[2076:2248], rows=52, columns=43, stride=86, step=88)
    return sector


def patch_sector(original, changes):
    if repair(bytearray(original)) != original:
        raise ValueError("Invalid source sector checksum or parity")
    modified = bytearray(original)
    for offset, code in changes:
        start = DATA_START + offset
        if start < DATA_START or start + len(code) > DATA_END:
            raise ValueError("Edit crosses a sector boundary")
        modified[start:start + len(code)] = code
    return repair(modified)


def ppf_records(file_offset, original, modified):
    # PPF3 uses offsets into the raw BIN, headers and all
    for index, value in enumerate(modified):
        if value != original[index]:
            yield struct.pack("<QBB", file_offset + index, 1, value)


def verify_source(source):
    digest = hashlib.sha256()
    for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
        digest.update(block)
    if digest.hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected a clean US Digimon World 2 BIN (SLUS-01193)")
    source.seek(0)


def build():
    description = b"DW2 US - EXP Share".ljust(50)
    patch = bytearray(b"PPF30\x02" + description + bytes(4))

    with SOURCE.open("rb") as source:
        verify_source(source)
        with OUTPUT.open("xb") as output:
            shutil.copyfileobj(source, output, 4 * 1024 * 1024)
            for sector_number, changes in edits.items():
                offset = sector_number * SECTOR_SIZE
                source.seek(offset)
                original = source.read(SECTOR_SIZE)
                modified = patch_sector(original, changes)
                output.seek(offset)
                output.write(modified)
                for record in ppf_records(offset, original, modified):
                    patch.extend(record)

    cue = (
        f'FILE "{OUTPUT.name}" BINARY\n'
        '  TRACK 01 MODE2/2352\n'
        '    INDEX 01 00:00:00\n'
    )
    Path(NAME + ".cue").write_text(cue, encoding="ascii")
    Path(NAME + ".ppf").write_bytes(patch)


if __name__ == "__main__":
    build()
